# 更新日志

## v1.6.2

- 上架插件市场准备：metadata 作者与 repo 指向本项目仓库，help 补充命令说明
- 移除原项目 logo 等宣传资源（图标留空）
- 小说书架链接改为域名访问（`https://read.chennet.dpdns.org`）
- README 完善致谢：明确本项目为 astrbot_plugin_parser / nonebot-plugin-parser / so-novel 的衍生项目

## v1.6.1

新功能：
- 🧭 **小说下载改为引导式**（仿 so-novel TUI）：`/下载小说` 不带链接时进入引导流程——输入书名/作者关键词 → 聚合搜索列出候选（书源/作者/最新章节/字数）→ 回复编号下载上架。支持「取消」退出，会话状态 10 分钟超时自动清理。
- 主机侧 novel-helper 升级：新增 so-novel **Web 常驻容器**（聚合搜索 `/search/aggregated` + 服务端下载 `/book-fetch`），下载优先走 Web 容器、不可用时自动回退 CLI 一次性容器。

## v1.6.0

> 集合下载器：在原版基础上新增 B 站新版登录、异机 NapCat 文件发送与小说下载上架。

新功能：
- 🔐 **B 站新版 Set-Cookie 登录**：适配 B 站最新的二维码登录认证方式，从 `Set-Cookie` 响应头提取 SESSDATA / bili_jct / DedeUserID（兼容旧版 `data.url` 参数兜底），扫码登录后凭证持久化并可自动刷新。
- 🖥️ **异机 NapCat 文件发送**：新增 `remote_file_server_url` 配置，当 NapCat 与 AstrBot 不在同一台服务器时，发送文件/视频自动转为 HTTP URL 供 NapCat 下载，解决跨服务器 `ENOENT` 路径问题。
- 📚 **小说下载 + 自动上架书架**：新增 `下载小说` 命令（别名：小说下载 / novel / 下小说），调用主机侧 novel-helper 服务（so-novel Docker）下载 EPUB 并直接写入书架书库目录，返回网页阅读链接。
- 新增配置项：`remote_file_server_url`、`novel_helper_url`、`novel_helper_token`。
- 附带 `scripts/` 目录：novel-helper 主机助手服务脚本（Python 标准库实现）与 systemd 单元。

## v1.5.6

新功能：
- 引入 `require_at_in_group` 配置项，用于控制机器人在群聊中是否仅在被明确 @ 提及时才响应。
- 支持在群消息中同时识别来自 At 段和纯文本提及模式的 @ 提及。

错误修复：
- 阻止在缺少 `SESSDATA` 时保存或使用 B 站凭证，并提供警告及重新加载尝试。
- 在加载 B 站凭证时规范化 Cookie 键名，以处理小写形式的 `SESSDATA` 和 `DedeUserID`。

增强改进：
- 使媒体大小和时长限制的失败消息可根据配置选择是否显示。
- 优化群消息过滤逻辑，忽略仅提及其他机器人或用户而未提及当前机器人的消息。

## v1.5.5

### 新增

- 新增`引用解析`功能，可通过引用消息中的链接来触发解析

### 修复

- 当未安装 `curl_cffi` 时，为 Bilibili 解析器的初始化添加保护，并给出明确的错误提示。
- 当来源提供字符串或浮点数值时，将 Bilibili 的 dynamic 和 opus 发表时间戳字段规范化为整数。
- 修复缓存路径，将配置中路径的获取从 get_astrbot_data_path 更正为 get_astrbot_plugin_data_path。

## v1.5.4

- 新增 pixiv 解析器

## v1.5.2

### 新增

- 增加 iwara 视频 / 图片解析器 @sssysy
- 新增微信视频号(shipinhao)解析器 @anon0v0

### 优化

- 扩展 Twitter 解析器，使其能够同时处理 twitter.com 和 x.com URL，并规范化处理 @Zhalslar

- 基于 SSR 为抖音链接新增规范分享页解析能力 @piexian

### 修复

- 修复本地媒体发送时的文件路径问题 @piexian
- 无匹配视频流时优雅报错，避免 IndexError 中断解析 @anon0v0

## v1.5.1

变更:

- 允许为 B 站下载指定一个“首选视频编码格式列表”，而不再局限于单一编码格式。

修复:

- 当基于凭证（如 cookies）的请求失败时，回退为警告信息，从而避免在获取 B 站 AI 总结时发生崩溃。
- 通过正确读取使用 `rich` 或 `orig_text` 字段而非 `word` 字段的 `TEXT_NODE_TYPE_RICH` 节点中的文本，在解析 Bilibili 动态时保留标签。

## v1.5.0

## 概述

新增知乎链接解析能力，支持对知乎内容进行识别、请求、内容提取与卡片生成，并以模块化结构实现，便于后续维护和扩展。

## 变更内容

- 新增知乎解析器 [ZhihuParser](cci:2://file:///c:/mine/codes/astrbot_plugin_parser/core/parsers/zhihu/parser.py:14:0-84:9)
- 支持知乎常见页面类型解析
- 新增知乎请求处理逻辑
- 新增知乎内容提取逻辑
- 新增知乎卡片生成逻辑
- 将知乎解析实现拆分为多个职责清晰的模块，降低耦合度

## 支持范围

当前已支持以下知乎内容解析：

- 文章
- 回答
- 问题页面
- 想法

## 实现说明

本次实现采用 mixin 组合方式组织知乎解析器，主要拆分如下：

- [parser.py](cci:7://file:///c:/mine/codes/astrbot_plugin_parser/core/parsers/zhihu/parser.py:0:0-0:0)
  - 解析器主入口
- `request.py`
  - 请求相关逻辑
- `handlers.py`
  - 不同页面/数据类型的处理逻辑
- `content.py`
  - 内容提取与格式化
- `card.py`
  - 卡片摘要与展示内容生成
- `common.py`
  - 公共工具与共享逻辑

这样的拆分方式可以让不同职责独立维护，也方便后续继续补充更多知乎页面类型或优化展示效果。

## 变更动机

知乎链接在日常使用中较为常见，但此前缺少对应解析支持。该 PR 旨在补齐知乎平台解析能力，提升插件对主流内容平台的覆盖范围和使用体验。

## 测试情况

已完成以下方向的功能验证：

- 知乎链接识别是否正确
- 不同知乎页面类型是否能正确路由到对应解析逻辑
- 文章 / 回答 / 问题 / 想法内容是否能正常提取
- 卡片摘要与发送头部信息是否符合预期

## 兼容性与风险

- 本次改动为新增平台解析能力，对现有其他平台解析逻辑影响较小
- 主要风险集中在知乎页面结构或接口返回字段变化时的兼容性
- 后续如知乎页面结构调整，预计只需在对应模块中局部修正

## v1.4.0

### 新增

- 新增小黑盒平台支持，并同步更新 README 支持列表。
- 新增 `core/parsers/xiaoheihe.py`，支持：
  - 小黑盒帖子链接与分享卡片解析
  - 小黑盒游戏详情页链接与分享卡片解析
- 新增标准内容类型 `TextContent`，用于承载独立文本消息项。
- 新增 `create_video_content_by_task(...)`，支持基于自定义下载任务构造视频内容。
- 新增 `ytdlp_download_video_relaxed(...)`，用于宽松处理特定视频下载场景。
- 新增小黑盒配置项：
  - `show_body_text`
  - `video_send_mode`

### 变更

- 扩展配置结构，正式纳入小黑盒解析器配置节点。
- 扩展 sender，对 `TextContent` 提供标准发送支持。
- 调整小黑盒视频发送策略：视频内容从合并转发中分离，改为单独发送。
- 调整小黑盒视频输出策略，支持以下模式：
  - `不发送视频`
  - `发送第一条视频`
  - `发送全部视频`
- 调整小黑盒 `.m3u8` 视频处理路径，改为使用宽松 yt-dlp 下载逻辑。
- 增强小黑盒游戏页解析结果，纳入图片、结构化文本与视频提取能力。

### 涉及文件

- `README.md`
- `_conf_schema.json`
- `core/config.py`
- `core/data.py`
- `core/download.py`
- `core/parsers/__init__.py`
- `core/parsers/base.py`
- `core/parsers/xiaoheihe.py`
- `core/sender.py`
- `default_template.json`
- `metadata.yaml`

### 说明

本次升级（包括小黑盒网页逆向）由 GPT 5.4 驱动的 AI 智能体协助完成。
本次升级已通过人工验收，不会影响任何插件已有的功能。
