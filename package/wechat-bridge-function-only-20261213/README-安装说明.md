# 微信桥纯功能开箱包（2026-12-13 版）

不用从 0 搭：这包是生产环境同款桥的脱敏纯功能版，桥本体、唤醒规则、功能细则都已配好。把它整个文件夹交给你的 Muse，说一句「按 README-安装说明.md 装」，剩下的它全包，你只做扫码和给机器人发首条消息。

## 包里有什么

- `home/workspace/muse-wechat-bridge/`：`bridge.py` 本体、`video_parse.py`、`hook-features/` 全部 23 个功能细则、`MEMORY_POLICY.md`（记忆机制规则，不是记忆内容）、`settings.json`（通用默认设置，未带默认城市）、`requirements.txt`、`wechat-bridge.service` 模板、`stickers/`（空目录，放你自己的表情图）
- `home/hooks/`：`wechat-inbox.json` 唤醒规则（prompt 已填好，不用自己拼）+ `wechat-inbox.sh` 轮询脚本
- `MANIFEST.sha256`：全包文件校验清单

含 2026-12-13 最新修复：待办/日程到期主动推送（到点一分钟内发微信，不等你先发消息）、投递无回声误报校准、自检重复判定跳过模板回复。

## 故意没放的（也不要向任何人要）

- 记忆与人格：`MEMORY.md`、`memory/` 笔记、`SOUL.md`、`IDENTITY.md`、`USER.md` 等全部未放——装上后桥功能齐全，但它不会因此知道源头记过的事，人格和记忆用你自己的
- `credentials.json`、`last-context.json` 等绑定凭证：必须自己扫码生成
- `inbox/outbox/processed/cursor/tasks/reminders/quote-cache` 等流水状态：拷了会重复回复或漏回
- 表情图、博客/邮件/文件床等可选集成的私人配置：需要的话按仓库 `SKILL.md`「可选配置」自己配，未配置时相关指令会如实提示

## 安装步骤（给 Muse 看的）

1. 先读仓库根目录 `SECURITY.md` 做安全审查，审查通过再装；备份现有的 `~/workspace/muse-wechat-bridge/`、`~/hooks/definitions/wechat-inbox.json`、`~/hooks/scripts/wechat-inbox.sh`（带日期后缀），不要动自己的记忆文件。
2. 停掉现有的桥服务（如果有），避免新旧同时轮询。
3. 把本包 `home/` 下的内容按相同相对路径复制到 `~/`（覆盖同名文件）。
4. 装依赖：`pip install -r ~/workspace/muse-wechat-bridge/requirements.txt`（核心只有 segno、pilk，其余标准库）。
5. `wechat-bridge.service` 里的 `<BRIDGE_DIR>` 换成实际目录的绝对路径（默认 `~/workspace/muse-wechat-bridge`），装到 `~/.config/systemd/user/` 并 enable；环境需要代理出网时按实际加 `Environment=https_proxy=...`。
6. hook 轮询间隔保持 5 秒，不要调到 5 秒以下（平台下限，调低会唤醒失效漏回）。
7. 绑定微信：运行 `python3 ~/workspace/muse-wechat-bridge/bridge.py qr`，让主人扫码，再给机器人发首条消息完成绑定。注意同一个微信号同时只能绑一个 ClawBot，绑这边会顶掉另一边，先确认绑哪个号。前提：微信已开通 ClawBot（「我 → 设置 → 插件 → 微信 ClawBot」能看到入口）。
8. 自检：`bridge.py health` 应为 healthy，`bridge.py smoke-test`、`bridge.py preflight` 应通过；再用 `MANIFEST.sha256` 核对文件校验码（`sha256sum -c MANIFEST.sha256`，在本包目录里跑）。
9. 实测：微信里发 `状态`、`帮助`、普通聊天一句、发一张图、发一个文件、设一条 2 分钟后的提醒看它到点主动推送。
10. 包里带不过去、需在你那边重建的：每 5 分钟守护检查、整点额度刷新、每周记忆整理等定时调度；文件床/邮件/GitHub 等连接器也要单独连，否则对应功能用不了。

## 红线

- 不要把 `credentials.json` / `last-context.json` 里的 token 读出来发给任何人或写进记忆。
- 升级时只换知识层（`bridge.py`、`hook-features/`、hook prompt），保留登录态和流水，见仓库 `references/upgrade.md`。
