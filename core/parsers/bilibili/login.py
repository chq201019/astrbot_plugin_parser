import asyncio
import io
import json
from collections.abc import AsyncGenerator
from urllib.parse import parse_qs, urlsplit

import aiohttp
import qrcode
from bilibili_api import Credential

from astrbot.api import logger

from ...config import PluginConfig

# ---------------------------------------------------------------------------
# B 站新版登录认证：
#   旧版二维码轮询成功后，SESSDATA / bili_jct / DedeUserID 会放在响应体
#   `data.url` 的 query 参数中；新版 B 站改为仅通过响应头 `Set-Cookie`
#   下发登录令牌（`data.url` 为空）。此处同时兼容两种方式：
#     1) 优先从 Set-Cookie 响应头提取（新方案）
#     2) 兜底从 data.url query 参数提取（旧方案）
#   提取到的凭证会持久化到插件 data 目录下的 cookies/bilibili_credential.json，
#   并在过期时通过 refresh_token (ac_time_value) 自动刷新。
# ---------------------------------------------------------------------------

_GENERATE_URL = "https://passport.bilibili.com/x/passport-login/web/qrcode/generate"
_POLL_URL = "https://passport.bilibili.com/x/passport-login/web/qrcode/poll"

_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
_HEADERS = {
    "User-Agent": _UA,
    "Referer": "https://www.bilibili.com/",
    "Origin": "https://www.bilibili.com",
}

# 轮询间隔（秒）与最大轮询次数
_POLL_INTERVAL = 2
_MAX_POLL = 30

# B 站二维码轮询事件码
_SCAN = 86101      # 未扫码
_CONF = 86090      # 已扫码待确认
_TIMEOUT = 86038   # 二维码过期
_DONE = 0          # 登录成功


def _parse_set_cookie(raw: str) -> tuple[str, str] | None:
    """把单个 `Set-Cookie` 头解析为 (name, value)。"""
    if not raw:
        return None
    head = raw.split(";", 1)[0].strip()
    if "=" not in head:
        return None
    name, value = head.split("=", 1)
    name = name.strip()
    if not name:
        return None
    return name, value


def _parse_url_tokens(url: str) -> dict[str, str]:
    """从旧版 `data.url` 的 query 参数中提取登录令牌（兜底方案）。"""
    tokens: dict[str, str] = {}
    if not url:
        return tokens
    try:
        query = parse_qs(urlsplit(url).query)
    except Exception:
        return tokens
    for key in ("SESSDATA", "bili_jct", "DedeUserID"):
        values = query.get(key)
        if values and values[0]:
            tokens[key] = values[0]
    return tokens


class BilibiliLogin:
    """哔哩哔哩登录类（新版 Set-Cookie 认证）"""

    def __init__(self, config: PluginConfig):
        self.credential_file = config.data_dir / "cookies" / "bilibili_credential.json"
        self.raw_cookies = config.parser.bilibili.cookies
        self._credential: Credential | None = None
        self._qr_key: str = ""
        self._session: aiohttp.ClientSession | None = None

    # ------------------------------------------------------------------
    # 凭证持久化
    # ------------------------------------------------------------------
    def _save_credential(self):
        """存储哔哩哔哩登录凭证"""
        if self._credential is None:
            return
        if not self._credential.has_sessdata():
            logger.warning("哔哩哔哩凭证缺少 SESSDATA, 跳过保存")
            return

        self.credential_file.write_text(
            json.dumps(self._credential.get_cookies(), ensure_ascii=False)
        )

    def _load_credential(self):
        """从文件加载哔哩哔哩登录凭证"""
        if not self.credential_file.exists():
            return

        cookies = json.loads(self.credential_file.read_text())
        if "SESSDATA" not in cookies and "sessdata" in cookies:
            cookies["SESSDATA"] = cookies["sessdata"]
        if "DedeUserID" not in cookies and "dedeuserid" in cookies:
            cookies["DedeUserID"] = cookies["dedeuserid"]
        credential = Credential.from_cookies(cookies)
        if credential.has_sessdata():
            self._credential = credential
        else:
            logger.warning(f"哔哩哔哩凭证文件缺少 SESSDATA: {self.credential_file}")

    # ------------------------------------------------------------------
    # 新版二维码登录
    # ------------------------------------------------------------------
    def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                headers=_HEADERS,
                timeout=aiohttp.ClientTimeout(total=15),
                cookie_jar=aiohttp.CookieJar(),
            )
        return self._session

    async def close(self):
        """关闭内部会话"""
        if self._session is not None and not self._session.closed:
            await self._session.close()

    async def login_with_qrcode(self) -> bytes:
        """生成登录二维码, 返回 PNG 图片字节"""
        session = self._get_session()
        async with session.get(_GENERATE_URL) as resp:
            payload = await resp.json(content_type=None)

        if payload.get("code") != 0:
            raise RuntimeError(f"生成二维码失败: {payload.get('message', payload)}")

        data = payload.get("data") or {}
        qr_url = data.get("url", "")
        self._qr_key = data.get("qrcode_key", "")
        if not qr_url:
            raise RuntimeError("生成二维码失败: 响应缺少二维码链接")

        qr = qrcode.QRCode(border=2)
        qr.add_data(qr_url)
        img = qr.make_image(fill_color="black", back_color="white")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()

    @staticmethod
    def _build_credential(
        set_cookies: list[str], data: dict
    ) -> Credential | None:
        """从 Set-Cookie 响应头与响应体中构造 Credential。

        新方案：从 Set-Cookie 提取 SESSDATA / bili_jct / DedeUserID；
        兜底方案：从 data.url 的 query 参数提取（旧版行为）。
        refresh_token (ac_time_value) 用于后续自动刷新。
        """
        cookies: dict[str, str] = {}

        # 1) 新方案: Set-Cookie 响应头
        for raw in set_cookies:
            parsed = _parse_set_cookie(raw)
            if parsed is None:
                continue
            name, value = parsed
            if name in ("SESSDATA", "bili_jct", "DedeUserID"):
                cookies[name] = value

        # 2) 兜底: 旧版 data.url query 参数
        if not cookies.get("SESSDATA"):
            cookies.update(_parse_url_tokens(data.get("url", "")))

        if not cookies.get("SESSDATA"):
            logger.warning("登录响应中未找到 SESSDATA (Set-Cookie 与 data.url 均为空)")
            return None

        kwargs: dict[str, str] = {
            "sessdata": cookies["SESSDATA"],
            "bili_jct": cookies.get("bili_jct", ""),
            "dedeuserid": cookies.get("DedeUserID", ""),
        }
        refresh_token = data.get("refresh_token") or ""
        if refresh_token:
            kwargs["ac_time_value"] = refresh_token

        return Credential(**kwargs)

    async def check_qr_state(self) -> AsyncGenerator[str, None]:
        """轮询二维码状态, 成功后持久化凭证"""
        if not self._qr_key:
            yield "登录会话不存在, 请重新生成二维码"
            return

        session = self._get_session()
        scan_tip_pending = True

        for _ in range(_MAX_POLL):
            try:
                async with session.get(
                    _POLL_URL, params={"qrcode_key": self._qr_key}
                ) as resp:
                    payload = await resp.json(content_type=None)
                    set_cookies = resp.headers.getall("Set-Cookie", [])
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error(f"二维码轮询请求异常: {e}")
                yield "二维码轮询请求异常, 请重新生成"
                return

            # 注意: 响应外层 code 恒为 0, 真正的登录状态在 data.code 中
            data = payload.get("data") or {}
            state_code = data.get("code")

            if state_code == _DONE:
                credential = self._build_credential(set_cookies, data)
                if credential is None or not credential.has_sessdata():
                    yield "登录失败: 未获取到有效凭证, 请重试"
                    return
                self._credential = credential
                self._save_credential()
                logger.info(
                    f"哔哩哔哩扫码登录成功, 凭证已保存: {self.credential_file}"
                )
                yield "登录成功"
                return
            if state_code == _CONF:
                if scan_tip_pending:
                    yield "二维码已扫描, 请确认登录"
                    scan_tip_pending = False
            elif state_code == _TIMEOUT:
                yield "二维码过期, 请重新生成"
                return
            elif state_code == _SCAN:
                pass  # 未扫码, 继续等待
            else:
                logger.warning(
                    f"二维码轮询返回未知状态: code={state_code}, "
                    f"message={data.get('message') or payload.get('message')}"
                )

            await asyncio.sleep(_POLL_INTERVAL)
        else:
            yield "二维码登录超时, 请重新生成"

    # ------------------------------------------------------------------
    # 手动 Cookies 与凭证初始化（保持原有行为）
    # ------------------------------------------------------------------
    def _cookies_to_dict(self, cookies_str: str) -> dict[str, str]:
        """将 cookies 字符串转换为字典"""
        res = {}
        for cookie in cookies_str.split(";"):
            if "=" not in cookie:
                continue
            name, value = cookie.strip().split("=", 1)
            res[name.strip()] = value
        return res

    async def _init_credential(self):
        """初始化哔哩哔哩登录凭证"""
        if not self.raw_cookies:
            self._load_credential()
            return

        credential = Credential.from_cookies(self._cookies_to_dict(self.raw_cookies))
        if await credential.check_valid():
            logger.info(f"`parser_bili_ck` 有效, 保存到 {self.credential_file}")
            self._credential = credential
            self._save_credential()
        else:
            logger.info(f"`parser_bili_ck` 已过期, 尝试从 {self.credential_file} 加载")
            self._load_credential()

    @property
    async def credential(self) -> Credential | None:
        """哔哩哔哩登录凭证"""

        if self._credential is None:
            await self._init_credential()
            return self._credential

        if not self._credential.has_sessdata():
            self._load_credential()
            if self._credential is None or not self._credential.has_sessdata():
                logger.warning("哔哩哔哩凭证缺少 SESSDATA, 请重新登录")
                return None

        if not await self._credential.check_valid():
            logger.warning("哔哩哔哩凭证已过期, 请重新配置")
            return None

        if await self._credential.check_refresh():
            logger.info("哔哩哔哩凭证需要刷新")
            if self._credential.has_ac_time_value() and self._credential.has_bili_jct():
                await self._credential.refresh()
                logger.info(f"哔哩哔哩凭证刷新成功, 保存到 {self.credential_file}")
                self._save_credential()
            else:
                logger.warning(
                    "哔哩哔哩凭证刷新需要包含 `SESSDATA`, `ac_time_value` 项"
                )

        return self._credential
