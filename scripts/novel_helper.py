#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
novel-helper: AstrBot 解析下载插件的主机侧助手服务

功能：
  1. POST /novel/download  -- 调用 so-novel(Docker) 下载小说为 EPUB 并直接
                             上架到 read-shelf 书库目录（/opt/read/books），
                             返回书名、book_id 与网页链接。
  2. GET  /f/<path>        -- 提供 AstrBot 插件缓存目录内文件的 HTTP 下载，
                             供异机 NapCat 通过 URL 拉取后发送（跨服务器文件发送）。

依赖：Python 3 标准库 + 宿主机 Docker（ghcr.io/freeok/sonovel:latest 镜像）。
用法：python3 novel_helper.py [--port 28080]
"""

import argparse
import hashlib
import json
import logging
import os
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

# ---------------------------------------------------------------------------
# 配置
# ---------------------------------------------------------------------------
HOST = "0.0.0.0"
PORT = 28080

# so-novel 镜像与书籍下载目标目录（read-shelf 书库，宿主路径）
SONOVEL_IMAGE = "ghcr.io/freeok/sonovel:latest"
BOOKS_DIR = "/opt/read/books"          # 宿主: read-shelf 容器 /app/books 的挂载源
CONTAINER_BOOKS_DIR = "/app/books"     # 容器内视角，用于计算 book_id
CONFIG_INI = "/opt/novel-helper/config.ini"  # 覆盖配置(关闭进度条)

# AstrBot 插件缓存目录（宿主路径，容器 /AstrBot/data/plugin_data/astrbot_plugin_parser/cache）
CACHE_ROOT = "/opt/1panel/apps/astrbot/astrbot/data/plugin_data/astrbot_plugin_parser/cache"

# 小说网站对外地址（read-shelf, 与 AstrBot 同机）
SITE_URL = "http://192.168.1.167:8000"

# 下载接口的简单令牌（插件侧配置保持一致）
TOKEN = "chq201019-novel"

DOWNLOAD_TIMEOUT = 900  # 秒

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger("novel-helper")

_lock = threading.Lock()


def book_id_from_path(container_path: str) -> str:
    """与 read-shelf scanner 保持一致: sha1(容器内绝对路径)[:16]"""
    return hashlib.sha1(container_path.encode("utf-8")).hexdigest()[:16]


def list_epubs(root: str) -> dict[str, float]:
    """扫描目录下所有 epub 文件: {abs_path: mtime}"""
    found = {}
    for dirpath, _dirs, files in os.walk(root):
        for fn in files:
            if fn.lower().endswith((".epub", ".txt", ".pdf")):
                p = os.path.join(dirpath, fn)
                try:
                    found[p] = os.stat(p).st_mtime
                except OSError:
                    pass
    return found


def run_novel_download(url: str, ext: str) -> dict:
    """调用 so-novel 容器下载小说，返回结果字典"""
    ext = (ext or "epub").lower()
    if ext not in ("epub", "txt", "pdf", "html"):
        return {"ok": False, "message": f"不支持的下载格式: {ext}"}

    before = list_epubs(BOOKS_DIR)

    container_name = f"sonovel-dl-{int(time.time())}"
    cmd = [
        "docker", "run", "--rm",
        "--name", container_name,
        "--entrypoint", "java",
        "-v", f"{BOOKS_DIR}:/sonovel/downloads",
        "-v", f"{CONFIG_INI}:/sonovel/config.ini:ro",
        SONOVEL_IMAGE,
        "-Dmode=cli",
        "-Dfile.encoding=UTF-8",
        "-Duser.timezone=GMT+08",
        "-jar", "/sonovel/app.jar",
        "-u", url,
        "-e", ext,
    ]
    log.info("执行: %s", " ".join(cmd))

    proc = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
    )
    try:
        output, _ = proc.communicate(timeout=DOWNLOAD_TIMEOUT)
        timed_out = False
    except subprocess.TimeoutExpired:
        timed_out = True
        output = ""
        proc.kill()
        try:
            subprocess.run(
                ["docker", "rm", "-f", container_name],
                capture_output=True, timeout=30,
            )
        except Exception:
            pass

    tail = output[-1500:] if output else ""
    if timed_out:
        return {
            "ok": False,
            "message": f"下载超时(>{DOWNLOAD_TIMEOUT}s)，已清理容器",
            "output_tail": tail,
        }
    if proc.returncode != 0:
        return {
            "ok": False,
            "message": f"so-novel 退出码 {proc.returncode}",
            "output_tail": tail,
        }

    after = list_epubs(BOOKS_DIR)
    new_files = [
        p for p, mt in after.items()
        if p not in before or after[p] != before[p]
    ]
    if not new_files:
        return {
            "ok": False,
            "message": "so-novel 运行结束但未发现新书文件",
            "output_tail": tail,
        }

    # 优先 epub，其次其他
    new_files.sort(key=lambda p: (p.lower().endswith(ext), after[p]), reverse=True)
    path = new_files[0]
    rel = os.path.relpath(path, BOOKS_DIR)
    container_path = os.path.join(CONTAINER_BOOKS_DIR, rel).replace("\\", "/")
    book_id = book_id_from_path(container_path)
    name = os.path.basename(path)

    return {
        "ok": True,
        "name": name,
        "path": path,
        "book_id": book_id,
        "book_url": f"{SITE_URL}/book/{book_id}",
        "output_tail": tail,
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "novel-helper/1.0"

    def log_message(self, fmt, *args):
        log.info("%s %s", self.address_string(), fmt % args)

    def _send_json(self, status: int, obj: dict):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _check_token(self) -> bool:
        token = self.headers.get("X-Novel-Token", "")
        if token != TOKEN:
            self._send_json(403, {"ok": False, "message": "invalid token"})
            return False
        return True

    # ------------------------------------------------------------------
    def do_GET(self):
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        if path == "/health":
            self._send_json(200, {"ok": True, "service": "novel-helper"})
            return

        if path.startswith("/f/"):
            rel = path[len("/f/"):]
            # 防目录穿越
            full = os.path.realpath(os.path.join(CACHE_ROOT, rel))
            if not (full == CACHE_ROOT or full.startswith(CACHE_ROOT + os.sep)):
                self._send_json(403, {"ok": False, "message": "forbidden path"})
                return
            if not os.path.isfile(full):
                self._send_json(404, {"ok": False, "message": "not found"})
                return
            size = os.path.getsize(full)
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(size))
            self.send_header(
                "Content-Disposition",
                f'attachment; filename="{os.path.basename(full)}"',
            )
            self.end_headers()
            with open(full, "rb") as f:
                while True:
                    chunk = f.read(65536)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
            return

        self._send_json(404, {"ok": False, "message": "not found"})

    # ------------------------------------------------------------------
    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/novel/download":
            if not self._check_token():
                return
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0 or length > 65536:
                self._send_json(400, {"ok": False, "message": "bad body"})
                return
            try:
                req = json.loads(self.rfile.read(length).decode("utf-8"))
            except Exception as e:
                self._send_json(400, {"ok": False, "message": f"bad json: {e}"})
                return

            url = (req.get("url") or "").strip()
            ext = (req.get("ext") or "epub").strip()
            if not url:
                self._send_json(400, {"ok": False, "message": "url required"})
                return
            if not url.startswith(("http://", "https://")):
                self._send_json(400, {"ok": False, "message": "url must be http(s)"})
                return

            # 同一时间只允许一个下载任务
            if not _lock.acquire(blocking=False):
                self._send_json(
                    429, {"ok": False, "message": "已有下载任务进行中，请稍后再试"}
                )
                return
            try:
                start = time.time()
                result = run_novel_download(url, ext)
                result["elapsed"] = round(time.time() - start, 1)
                self._send_json(200 if result.get("ok") else 502, result)
            except Exception as e:
                log.exception("download error")
                self._send_json(500, {"ok": False, "message": str(e)})
            finally:
                _lock.release()
            return

        self._send_json(404, {"ok": False, "message": "not found"})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=PORT)
    args = ap.parse_args()

    for d in (BOOKS_DIR, CACHE_ROOT):
        if not os.path.isdir(d):
            log.warning("目录不存在: %s", d)

    server = ThreadingHTTPServer((HOST, args.port), Handler)
    log.info("novel-helper listening on %s:%s", HOST, args.port)
    server.serve_forever()


if __name__ == "__main__":
    main()
