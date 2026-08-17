import asyncio
import time
from dataclasses import dataclass, field

import aiohttp

from astrbot.api import logger

from .config import PluginConfig


@dataclass
class NovelResult:
    """小说下载结果"""

    ok: bool
    message: str
    name: str = ""
    book_id: str = ""
    book_url: str = ""
    elapsed: float = 0.0
    output_tail: str = field(default="", repr=False)


class NovelDownloader:
    """小说下载器

    通过主机侧 novel-helper 服务调用 so-novel(Docker) 下载小说，
    下载产物直接落入 read-shelf 书架目录（/opt/read/books），
    书架网站自动扫描上架。
    """

    def __init__(self, config: PluginConfig):
        self.cfg = config
        self.base_url = (config.novel_helper_url or "").rstrip("/")
        self.token = config.novel_helper_token or ""

    async def download(self, url: str, ext: str = "epub") -> NovelResult:
        if not self.base_url:
            return NovelResult(
                ok=False,
                message="未配置 novel_helper_url，请在插件配置中填写主机助手地址",
            )

        headers = {"X-Novel-Token": self.token} if self.token else {}
        timeout = aiohttp.ClientTimeout(total=960)
        try:
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.post(
                    f"{self.base_url}/novel/download",
                    json={"url": url, "ext": ext},
                    headers=headers,
                ) as resp:
                    payload = await resp.json(content_type=None)
        except asyncio.TimeoutError:
            return NovelResult(ok=False, message="下载超时，请稍后重试")
        except Exception as e:
            logger.error(f"[novel] 调用 novel-helper 失败: {e}")
            return NovelResult(
                ok=False,
                message=f"无法连接主机助手服务({self.base_url})：{e}",
            )

        if not isinstance(payload, dict):
            return NovelResult(ok=False, message=f"主机助手返回异常: {payload}")

        result = NovelResult(
            ok=bool(payload.get("ok")),
            message=str(payload.get("message") or ""),
            name=str(payload.get("name") or ""),
            book_id=str(payload.get("book_id") or ""),
            book_url=str(payload.get("book_url") or ""),
            elapsed=float(payload.get("elapsed") or 0),
            output_tail=str(payload.get("output_tail") or ""),
        )
        if not result.ok and result.output_tail:
            logger.warning(f"[novel] so-novel 输出尾部: {result.output_tail[-500:]}")
        return result
