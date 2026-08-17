"""小说下载引导状态机

仿照 so-novel TUI 的交互方式，把「直接丢 URL」改成引导式三步流程：

    1. 用户发送 /下载小说
    2. 机器人提示输入书名/作者关键词
    3. 机器人聚合搜索并列出候选（编号 + 书名 + 作者 + 书源 + 最新章节）
    4. 用户回复编号 -> 机器人下载并上架书架网站，返回阅读链接

状态按会话(umo)隔离，超时(默认 10 分钟)自动清理。
"""

import re
import time
from typing import Any

from astrbot.api import logger
from astrbot.core.platform.astr_message_event import AstrMessageEvent
from astrbot.core.message.components import Plain

from .novel import NovelDownloader

_MAX_CANDIDATES = 12      # 一次最多展示的候选数量
_IDLE_TIMEOUT = 600       # 引导状态空闲超时（秒）
_MAX_RESULTS = 30         # 聚合搜索条数上限


class NovelWizard:
    """小说下载引导器"""

    def __init__(self, novel: NovelDownloader):
        self.novel = novel
        # umo -> {"step": "await_kw"|"pick", "kw": str, "candidates": list, "ts": float}
        self._states: dict[str, dict[str, Any]] = {}

    # ------------------------------------------------------------------
    def _get_state(self, umo: str) -> dict[str, Any] | None:
        st = self._states.get(umo)
        if not st:
            return None
        if time.time() - st["ts"] > _IDLE_TIMEOUT:
            self._states.pop(umo, None)
            return None
        return st

    def _clear(self, umo: str):
        self._states.pop(umo, None)

    # ------------------------------------------------------------------
    @staticmethod
    def _format_candidates(results: list) -> str:
        """把搜索结果格式化为候选列表文本"""
        lines = [
            f"🔍 找到 {len(results)} 本候选，回复编号即可下载（或发送「取消」退出）："
        ]
        for i, r in enumerate(results[: _MAX_CANDIDATES], start=1):
            source = r.sourceName or f"书源{r.sourceId}"
            line = f"{i}. 《{r.bookName}》{r.author}"
            extra = []
            if r.latestChapter:
                extra.append(f"更新:{r.latestChapter[:24]}")
            if r.status:
                extra.append(r.status)
            if r.wordCount:
                extra.append(f"{r.wordCount}字")
            if extra:
                line += " ｜ " + " ".join(extra)
            lines.append(f"   ({source}) {line}")
        if len(results) > _MAX_CANDIDATES:
            lines.append(f"…共 {len(results)} 条，仅显示前 {_MAX_CANDIDATES} 条")
        return "\n".join(lines)

    # ------------------------------------------------------------------
    async def start(self, event: AstrMessageEvent):
        """命令入口：进入引导流程"""
        umo = event.unified_msg_origin
        self._states[umo] = {
            "step": "await_kw",
            "kw": "",
            "candidates": [],
            "ts": time.time(),
        }
        await event.send(
            event.chain_result(
                [
                    Plain(
                        "📖 小说下载引导开始！\n"
                        "请发送【书名或作者】关键词进行搜索（如：剑来），"
                        "发送「取消」可随时退出。"
                    )
                ]
            )
        )

    async def handle(self, event: AstrMessageEvent) -> bool:
        """处理引导流程中的普通消息；已消费则返回 True"""
        umo = event.unified_msg_origin
        st = self._get_state(umo)
        if st is None:
            return False

        text = (event.message_str or "").strip()
        if not text:
            return True

        # 忽略命令类消息（"/xxx" 或以命令词开头的），避免引导状态误消费命令本身
        if text.startswith(("/", "。")):
            return False
        if re.fullmatch(r"(下载小说|小说下载|下小说|novel)( .*)?", text, re.IGNORECASE):
            return False

        # 取消
        if text in ("取消", "退出", "算了", "cancel"):
            self._clear(umo)
            await event.send(event.chain_result([Plain("已取消小说下载 👌")]))
            return True

        st["ts"] = time.time()

        # ---------------- 步骤 1：等待关键词 ----------------
        if st["step"] == "await_kw":
            if len(text) > 50:
                await event.send(
                    event.chain_result([Plain("关键词太长了，请精简后重试～")])
                )
                return True

            await event.send(
                event.chain_result([Plain(f"🔎 正在聚合搜索「{text}」，请稍候…")])
            )
            results = await self.novel.search(text)
            if not results:
                await event.send(
                    event.chain_result(
                        [
                            Plain(
                                "❌ 没有找到相关小说。换一个关键词试试？"
                                "（发送「取消」退出）"
                            )
                        ]
                    )
                )
                return True

            st["step"] = "pick"
            st["kw"] = text
            st["candidates"] = results
            await event.send(
                event.chain_result([Plain(self._format_candidates(results))])
            )
            return True

        # ---------------- 步骤 2：等待编号 ----------------
        if st["step"] == "pick":
            m = re.fullmatch(r"(\d{1,3})", text)
            if not m:
                await event.send(
                    event.chain_result(
                        [
                            Plain(
                                "请直接回复【编号】选择要下载的书"
                                f"（1-{min(len(st['candidates']), _MAX_CANDIDATES)}），"
                                "发送「取消」退出～"
                            )
                        ]
                    )
                )
                return True

            idx = int(m.group(1)) - 1
            candidates = st["candidates"]
            if not (0 <= idx < len(candidates)) or idx >= _MAX_CANDIDATES:
                await event.send(
                    event.chain_result(
                        [
                            Plain(
                                f"编号超出范围（1-{min(len(candidates), _MAX_CANDIDATES)}），请重新回复～"
                            )
                        ]
                    )
                )
                return True

            target = candidates[idx]
            self._clear(umo)
            await event.send(
                event.chain_result(
                    [
                        Plain(
                            f"📥 开始下载《{target.bookName}》"
                            f"{('（' + target.author + '）') if target.author else ''}，"
                            "整本下载需要几分钟，请耐心等待…"
                        )
                    ]
                )
            )

            try:
                result = await self.novel.download(target.url, ext="epub")
            except Exception as e:
                logger.error(f"[novel] 下载异常: {e}")
                await event.send(event.chain_result([Plain(f"❌ 小说下载异常：{e}")]))
                return True

            if not result.ok:
                await event.send(
                    event.chain_result([Plain(f"❌ 小说下载失败：{result.message}")])
                )
                return True

            elapsed = f"（耗时 {result.elapsed}s）" if result.elapsed else ""
            await event.send(
                event.chain_result(
                    [
                        Plain(
                            f"✅ 《{result.name}》下载完成，已上架到书架网站{elapsed}：\n"
                            f"{result.book_url}"
                        )
                    ]
                )
            )
            return True

        return False
