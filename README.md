
<div align="center">

# 集合下载器 (astrbot_plugin_parser)

_✨ 高性能低耦合的集合下载器：链接解析 + 媒体下载 + 小说下载上架 ✨_

[![License](https://img.shields.io/badge/License-MIT-green.svg)](https://opensource.org/licenses/MIT)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![AstrBot](https://img.shields.io/badge/AstrBot-3.4%2B-orange.svg)](https://github.com/Soulter/AstrBot)

</div>

## 📖 介绍

本项目是基于 [astrbot_plugin_parser](https://github.com/Zhalslar/astrbot_plugin_parser)（原作者 [Zhalslar](https://github.com/Zhalslar)）二次开发的**衍生插件**，在原版全部解析能力之上新增：

- 🔐 **B 站新版登录认证**：适配 B 站最新的 Set-Cookie 登录令牌下发方式，扫码登录后可持久化凭证并自动刷新，支持下载高画质视频
- 🖥️ **异机 NapCat 文件发送**：当 NapCat 与 AstrBot 不在同一台服务器时，自动将文件/视频转为 HTTP URL 由 NapCat 自行下载发送，不再依赖 NapCat 机器上的本地路径
- 📚 **小说下载 + 自动上架书架**：调用 [so-novel](https://github.com/freeok/so-novel) 下载小说为 EPUB，自动上架到同机的 read-shelf 书架网站（自动扫描书库目录），返回网页阅读链接

当前支持的解析平台和类型：

| 平台    | 触发的消息形态                    | 视频 | 图集 | 音频 |
| ------- | --------------------------------- | ---- | ---- | ---- |
| B 站    | av 号/BV 号/链接/短链/卡片/小程序 | ✅​  | ✅​  | ✅​  |
| 抖音    | 链接(分享链接，兼容电脑端链接)    | ✅​  | ✅​  | ❌️  |
| 微博    | 链接(博文，视频，show, 文章)      | ✅​  | ✅​  | ❌️  |
| 小红书  | 链接(含短链)/卡片                 | ✅​  | ✅​  | ❌️  |
| 小黑盒  | 链接/卡片                         | ✅​  | ✅​  | ❌️  |
| 知乎    | 链接/卡片                         | ✅​  | ✅​  | ❌️  |
| 快手    | 链接(包含标准链接和短链)          | ✅​  | ✅​  | ❌️  |
| 微信视频号 | 链接(含短链)                   | ✅​  | ✅​  | ❌️  |
| acfun   | 链接                              | ✅​  | ❌️  | ❌️  |
| youtube | 链接(含短链)                      | ✅​  | ❌️  | ✅​  |
| tiktok  | 链接                              | ✅​  | ❌️  | ❌️  |
| instagram | 链接                            | ✅​  | ✅​  | ❌️  |
| twitter | 链接                              | ✅​  | ✅​  | ❌️  |
| Iwara | 链接                              | ✅​  | ✅​  | ❌️  |
| Pixiv | 链接 / pid                         | ✅​  | ✅​  | ❌️  |
| QQ空间 | 公开分享链接/卡片                 | ✅​  | ✅​  | ❌️  |

本插件目标：凡是链接皆可解析！尽请期待更新（如果可以,请提交PR）

---

## 💿 安装

1. 在 AstrBot 插件市场搜索 `astrbot_plugin_parser` 安装（或手动放入 `data/plugins/` 目录）
2. 服务器（可选，小说功能需要）：部署 so-novel 与 novel-helper 主机助手服务，详见下方「📚 小说下载」章节

## ⚙️ 配置

请在 astrbot 的插件配置面板查看并修改，新增配置项：

| 配置项 | 说明 | 默认值 |
| --- | --- | --- |
| `remote_file_server_url` | 异机 NapCat 场景下，AstrBot 所在服务器文件服务的 HTTP 地址；留空则使用本地 `file://` 方式 | `http://<服务器IP>:28080/f` |
| `novel_helper_url` | 小说下载主机助手服务地址 | `http://<服务器IP>:28080` |
| `novel_helper_token` | 小说下载主机助手访问令牌（与 helper 服务配置保持一致） | `chq201019-novel` |

### 🖥️ 异机 NapCat 文件发送

当 NapCat 与 AstrBot 不在同一台服务器时，AstrBot 无法让 NapCat 直接读取本地绝对路径（旧行为会报 `ENOENT`）。本插件将发送的文件/视频转成 HTTP URL，NapCat 侧会自动下载后发送：

1. 在 AstrBot 所在服务器部署文件服务（将插件缓存目录以 HTTP 暴露，参考 `scripts/novel_helper.py` 的 `/f/` 路由）
2. 配置 `remote_file_server_url` 指向该服务

### 📚 小说下载

**引导式下载（推荐）**：发送 `/下载小说` 不带链接，机器人会引导你一步步操作：

```
用户: /下载小说
Bot : 📖 小说下载引导开始！请发送【书名或作者】关键词进行搜索（如：剑来）…
用户: 剑来
Bot : 🔍 找到 12 本候选，回复编号即可下载：
     (悠久小说网) 1. 《剑来》烽火戏诸侯 ｜ 更新:第78章 睡起一篇新 连载 1000万字
     (燃文小说网) 2. 《剑来》天蚕土豆 ｜ …
用户: 1
Bot : 📥 开始下载《剑来》（烽火戏诸侯），整本下载需要几分钟…
Bot : ✅ 《剑来(烽火戏诸侯).epub》下载完成，已上架到书架网站：
     https://read.chennet.dpdns.org/book/22ce9981992e9ee8
```

也可以直接附带详情页链接一步到位：`/下载小说 https://www.xxx.com/book/123/`

小说功能依赖主机侧 `novel-helper` 服务（so-novel Web 常驻容器 + 文件服务二合一）：

```bash
# 1. 拉取 so-novel 镜像（国内网络可用 ghcr.dockerproxy.net 镜像加速）
docker pull ghcr.io/freeok/sonovel:latest

# 2. 部署 so-novel Web 常驻容器（聚合搜索 + 下载）
docker run -d --name sonovel-web --restart unless-stopped \
  -p 127.0.0.1:7765:7765 \
  -v /opt/read/books:/sonovel/downloads \
  -v /opt/novel-helper/config-web.ini:/sonovel/config.ini:ro \
  -e JAVA_OPTS="-Dmode=web" \
  ghcr.io/freeok/sonovel:latest

# 3. 部署 novel-helper（Python3 标准库，无额外依赖）
cp scripts/novel_helper.py /opt/novel-helper/novel_helper.py
cp scripts/config.ini /opt/novel-helper/config.ini
cp scripts/config-web.ini /opt/novel-helper/config-web.ini
# systemd 托管：
systemctl enable --now novel-helper   # 见 scripts/novel-helper.service
```

- 下载产物直接写入 read-shelf 书架书库目录（`/opt/read/books`），书架网站自动扫描上架
- 支持 so-novel 全部书源规则（11 个免费书源，可扩展 rules）
- 书架网站：通过域名访问（如 `https://read.chennet.dpdns.org`）

## 🎉 指令

|   指令   |         权限      |        说明        |
| :------: | :---------------: |  :---------------: |
| 开启解析 |      ADMIN        |     开启当前会话的解析功能      |
| 关闭解析 |      ADMIN        |    关闭当前会话的解析功能      |
|  blogin  |      ADMIN        |   扫码获取 B 站凭证 |
| 下载小说 |      ADMIN        |   引导式下载小说并上架书架（支持别名：小说下载/novel/下小说；附带链接可直接下载） |

---

## 🧠 插件工作流程

当插件运行后，每一条消息的处理流程如下：

1. **消息接收**  
   监听所有消息事件，获取消息链与原始文本内容  
   - 支持普通文本、链接、卡片（Json 组件）

2. **基础过滤**  
   - 跳过已被禁用的会话  
   - 跳过空消息  
   - 若消息首段为 `@` 且目标不是本 Bot，则不解析

3. **链接提取与匹配**  
   - 若为卡片消息，先从 Json 中提取 URL  
   - 使用「关键词 + 正则」双重匹配，定位对应解析器  
   - 未匹配到解析规则则直接退出

4. **仲裁判定（Emoji Like Arbiter）**  
   - 仅在 `aiocqhttp` 平台生效  
   - 通过固定表情进行 Bot 间仲裁  
   - 未胜出的 Bot 自动放弃解析

5. **防抖判定（Link Debouncer）**  
   - 对同一会话内的相同链接进行时间窗口限制  
   - 命中防抖规则则跳过解析，避免短时间重复处理

6. **内容解析**  
   - 调用对应平台解析器获取媒体信息  
   - 生成统一的 `ParseResult` 数据结构

7. **媒体下载与消息构建**  
   - 下载视频 / 图片 / 音频 / 文件  
   - 根据配置决定音频发送方式  
   - 可按配置提示下载失败项

8. **卡片渲染（可选）**  
   - 在非简洁模式或无直传媒体时生成媒体卡片  
   - 使用 PIL 渲染并缓存图片

9. **消息合并与发送**  
   - 当消息段数量超过阈值时自动合并为转发消息  
   - 最终将结果发送到对应会话

---

## 🧩 扩展

插件支持自定义解析器，通过继承 `BaseParser` 类并实现 `platform`, `handle` 即可。

示例解析器请看 `core/parsers/example.py`

---

## 🎉 致谢

本项目为**衍生插件**，核心代码来自以下开源项目，在此致以诚挚感谢：

- **[astrbot_plugin_parser](https://github.com/Zhalslar/astrbot_plugin_parser)**（作者 [Zhalslar](https://github.com/Zhalslar)）：本项目的解析架构、各平台解析器、下载器、渲染器与消息发送器均基于该项目，本项目在其之上修复了 B 站新版登录、新增异机 NapCat 文件发送与小说下载能力
- **[nonebot-plugin-parser](https://github.com/fllesser/nonebot-plugin-parser)**（作者 [fllesser](https://github.com/fllesser)）：astrbot_plugin_parser 的核心代码源自该项目
- **[so-novel](https://github.com/freeok/so-novel)**（作者 [freeok](https://github.com/freeok)）：小说下载引擎，本项目通过其 Web/CLI 模式实现小说聚合搜索与 EPUB 下载

本项目遵循 MIT 许可（见 [LICENSE](LICENSE)），请前往原仓库给作者们点个 Star！

> 本仓库中未使用原项目 logo 等宣传资源，仅保留代码实现。
