---
name: muse-wechat-bridge
description: 把 Muse 接入微信（腾讯官方 iLink / ClawBot 协议）：部署、扫码绑定、长轮询秒级收消息与回复、主动推送、warm-wait 守候、可靠性全套、健康检查与故障处理。用户说"把 Muse 接入微信""微信桥""ClawBot""微信里回我"，或微信桥断线/过期/没回复时使用。
---

# muse-wechat-bridge：Muse 接入微信

把 Muse 本体接入微信：主人在微信里发消息，Muse 秒级收到并回复；Muse 也能主动往微信推送重要提醒。走腾讯官方 iLink / ClawBot 协议，不是逆向、不是挂机号。

本包自包含：`bridge/` 目录就是桥的全部代码（`bridge.py` 主程序 + `video_parse.py` 视频链接解析 + `hook-features/` 功能细则 + `examples/` 部署模板），照下面步骤装即可。

## 安装前安全审查（先做这步，再部署）

这套桥会长期运行并在本机保存微信登录凭证，安装前必须审查，不要跳过：

1. 先读仓库根目录 `SECURITY.md`，按里面的清单逐项核对。
2. 通读 `bridge/bridge.py`、`bridge/video_parse.py` 与 `bridge/examples/wechat-inbox.sh`：纯 Python/shell，无混淆、无二进制、无远程下载执行、无自更新。
3. 核对核心外联域名只有腾讯官方 `ilinkai.weixin.qq.com` 与 `novac2c.cdn.weixin.qq.com`（`grep -rn "https://" bridge/ --include=*.py`）。可选第三方兜底/文件床默认关闭，开启前征得主人同意。
4. 依赖只有 `segno` 与 `pilk`（见 `bridge/requirements.txt`），其余标准库。
5. 向主人说明：凭证只存本机 `credentials.json`（0600）、绝不外传；停用 hook+服务即停收发，删目录即完全卸载。主人点头后再部署。

## 前置条件

- 主人微信已开通 ClawBot：微信「我 → 设置 → 插件 → 微信 ClawBot」，能看到入口即可。
- Python 3.10+；可选 `ffmpeg`（语音转码/视频抽帧）。
- 一个微信号同时只能绑一个 ClawBot 智能体：若主人已绑其他智能体，新绑定会顶掉旧的，先提醒主人确认。

## 部署（约 5 分钟，主人只做两件事：扫码 + 发首条消息）

默认安装目录 `~/workspace/muse-wechat-bridge`（下文 `$BRIDGE`），可改，但 hook prompt/脚本/systemd 模板里的路径要同步改。

```bash
cp -r bridge ~/workspace/muse-wechat-bridge
cd ~/workspace/muse-wechat-bridge
python3 -m pip install --target vendor -r requirements.txt   # 依赖装进桥目录 vendor/, bridge.py 自动加载
mkdir -p media stickers claims
cp examples/wechat-bridge.service ./wechat-bridge.service     # canonical unit (守护重装用, 路径按下一步替换)
python3 bridge.py preflight                  # 环境预检 (未绑定时凭据项报错属正常)
```

1. **扫码登录**：`python3 bridge.py qr` 生成二维码 PNG（输出含 qrcode 句柄与图片路径），把图片发给主人扫（微信扫一扫，或长按识别；不要把二维码图片发进机器人聊天里，那不叫扫码）。然后 `python3 bridge.py bind-wait <qrcode>` 轮询扫码状态，成功保存凭据到 `credentials.json`（0600）并自动发一条微信欢迎确认——**这是登录凭证，绝不外传、不提交 git、不发聊天**。二维码约 5 分钟过期，过期重跑 `qr`。
2. **绑定主人**：扫码即绑定主人本人微信；白名单只认绑定者。让主人在微信给机器人发首条消息（如「你好」），确认能收到（下一步起驱动后回复）。
3. **起驱动**（两件套，缺一不可）：
   - **收消息 poller**：systemd 用户服务常驻长轮询。把 `examples/wechat-bridge.service` 里的 `<BRIDGE_DIR>` 换成实际绝对路径，装到 `~/.config/systemd/user/wechat-bridge.service` 后 `systemctl --user daemon-reload && systemctl --user enable --now wechat-bridge`。无 systemd 的环境可用等价常驻方式跑 `python3 bridge.py poll`，但必须保证单实例、崩溃自动重启。
   - **唤醒 hook**：把 `examples/wechat-inbox.sh` 装到 `~/hooks/scripts/wechat-inbox.sh`（路径与安装目录一致），hook 定义按 `examples/hook-definition.template.json` 建（prompt 填 `examples/hook-prompt.md` 正文），轮询间隔 **5 秒（平台合法下限，不要调到 5 秒以下，否则唤醒失效漏回）**。新 hook 先 dry-run 验静默，再启用。
4. **验证四件套**（缺一不可，全部实测再报通）：
   - `python3 bridge.py health` → healthy（活探针验 token、主人白名单 1 人）；`python3 bridge.py doctor` 零 FAIL（preflight+smoke-test+health 汇总验收）。
   - 主动推送：`printf '主人，主动推送测试成功' | python3 bridge.py proactive-send -` → 主人微信收到（需主人先发过至少一条消息刷新推送凭证）。
   - 主人在微信发一条 → 「正在输入」秒亮、回复秒级到。
   - 连发两三条 → 只回一条合并回复，不逐条回、不重复回。
5. **维护件**：
   - 脚本守护 hook `wechat-guardian`（示例 bridge/examples/wechat-guardian.sh + 定义模板）：每 60 秒轮询、内部节流约每 5 分钟检查 poll 服务存活（机器替换丢 unit 时重装）、跑 `bridge.py self-check` 自动安全修复；全部正常 silent 不唤醒模型、不耗额度，只有异常才唤醒（同异常 1 小时不重复），绑定失效（errcode -14）提醒主人重新扫码。不要再建每 5 分钟唤醒模型的守护 cron。
   - 每周日晚一次唤醒做完两件事（省额度，不要拆两个定时任务）：记忆整理（`bridge.py memory-status` 水位增量，规则见 `bridge/MEMORY_POLICY.md`）+ 使用习惯分析（`bridge.py usage-insights`，有值得做的优化在主聊天提案）。
   - `bridge.py cleanup` 每 24 小时自动跑（过期流水/附件/日志、媒体总量上限默认 2 GiB）；也可手动 `--dry-run` 预览。
6. **换桥切流**：新桥验通后，再停旧桥的服务、hook 与定时任务，防两个桥抢同一批消息、重复回复。旧文件保留备查即可。

## 回复契约（worker 每次被唤醒时遵守，细则以 hook prompt 为准）

- 先认领再处理：`python3 $BRIDGE/bridge.py claim-pending` 整批原子认领（连发自适应合并、单线排队），只处理输出 `messages`；claimed 为空安静结束，绝不重复回复。纯文本快捷指令桥接已秒回，不会出现在 messages 里。
- 认领输出带 `precheck`（settings/due/daily 合并）：回复风格、夜间安静、隐私模式、到期提醒、晨报都看它，不再分别跑三轮检查。
- 功能细则拆在 `hook-features/` 按触发路由按需读（链接/提醒/文件转换/纪要/游戏/故事/自检/优化建议等），普通聊天只加载核心 prompt；命中先读对应文件再办，不要凭记忆猜。
- 发回复：`python3 $BRIDGE/bridge.py send <最新一条 context_token> --message-id <本批 id 逗号分隔> -`，正文走 stdin。安卓微信 Markdown 实测：列表/编号、表格边框、代码块高亮+复制、行内代码底纹、引用竖线有效，标题/加粗/斜体无视觉效果不要依赖做强调（强调靠分段/编号/空行）；长回复可用列表/表格/代码块排版，短回复不堆砌，iOS 未验证、链接直贴 URL；长条列编号分组、条目间空行；长内容桥接自动分段加序号。发送成功自动标记已处理；**发送失败绝不手动盲重试**（账本/去重已保证只送达一次），先看 outbox 确认状态。
- 媒体：`send-image|send-file|send-video|send-media <context_token> <本地路径> [说明]` 直发，主人要图/文件优先直发不要只贴链接。图片/文件条目带本地路径，必须真打开看再回；语音用转写文本；quoted 字段是被引用原文，解析不到如实说看不到、别猜。
- 长任务（预计 >1 分钟）：先 `task-start <message_id> <描述>` 登记并在微信发进度，关键节点 `task-update`，办完 `task-done`；主人追问先 `task-list` 按真实进度回，不要假装还在处理。长任务期间每隔一两分钟 `typing <context_token> on` 刷新「正在输入中」。
- 回复完守候：普通聊天跑 `wait-next --idle 90 --cap 600`，输出 NEW_MESSAGES 回到 claim-pending 继续，IDLE_TIMEOUT/TOTAL_CAP 安静结束；长任务/夜间/隐私批次可跳过。
- 记忆相通：微信与主聊天共用同一套账号记忆，不另建微信记忆库；持久信息按 `MEMORY_POLICY.md` 晋升，闲聊不进记忆；回复先发，记忆整理放发送之后。隐私模式严格不落盘、不进记忆。
- 告警（token 过期/轮询持续失败/投递异常等）走告警防抖状态机：到期自动主动推微信，守护在主聊天同步；恢复报平安只一次。

## 常用子命令（与 bridge.py 实际一致）

绑定与收发：`qr`、`bind-wait <qrcode>`、`poll`、`send`、`typing`、`send-image/send-file/send-video/send-voice/send-media`、`speak`（TTS 转 mp3 文件发）、`proactive-send -`、`wait-next`、`claim`、`claim-pending`、`analyze <文件>`。
任务与提醒：`task-start/task-update/task-done/task-list`、`remind-add/remind-list/remind-due/remind-notified`、`daily-stats`、`game-state`、`minutes-state`、`run-code`。
运维：`status`、`health`、`doctor [--json]`（一键验收零 FAIL）、`self-check [--dry-run]`、`smoke-test [--send-test]`、`preflight`、`file-index [关键词]`（文件索引查询）、`alert-check`、`cleanup [--dry-run]`、`settings`、`memory-status`、`memory-consolidated`、`usage-insights`、`quota-refresh`（可选）、`send-ledger-repair`、`unknown-senders`、`dead-letter`、`whitelist-list/add/remove`（增删须主聊天批准带 `--approved-main-chat`，微信绝不批准）、`queue-status`、`task-fail/cancel/status/check-cancel/supplements/retry`、`doctor --drill`（冷死亡只读演练）。微信快捷指令新增「死信/重放死信 序号/确认重放」「重试任务/重试 序号/确认重试」「/stop」「/queue」，均先确认后执行防重复副作用；长任务进度 `task-update --percent/--stage/--notify` 节流推送；补充消息折叠进进行中任务。细则见 bridge/hook-features/reliability.md（诚实红线与主聊天静默规则也在其中）。
无参数运行 `python3 bridge.py` 打印完整说明。

## 可选配置（环境变量，未配置不影响核心）

- `BRIDGE_FILEBED_HELPER` + `BRIDGE_FILEBED_BASE_URL`：文件床大文件直链降级与「存/云盘」指令。helper 约定：`<helper> <文件> --folder public --expire forever` 输出 JSON 含 `src`/`url`。
- `BRIDGE_TTS_BIN` / `BRIDGE_TTS_VOICE` / `BRIDGE_TTS_SPEED`：语音回复 TTS（Muse 环境默认 `/opt/hatch/bin/tts`）。
- `BRIDGE_SUBSCRIPTION_BIN`：额度查询工具（默认 Muse 环境路径）。
- `BRIDGE_RSS_URL`：博客 RSS 地址。配了才启用「博客」异步快捷查询（poll 后台线程查 RSS 模板回复最新 5 篇，不唤醒 worker；失败如实兜底引导「博客详情」，隐私模式回退 worker）；未配时「博客」走 worker。
- `BRIDGE_DAILY_CHECK_CMD`：每日脚本检查命令（配合 `examples/daily-check.sh` hook 模板，默认关；输出 JSON 含 `"ok": false` 或退出码非 0 才唤醒模型）。
- `BRIDGE_NOTES_DIR`：草稿/纪要笔记目录（默认 `~/workspace/notes`）。
- `BRIDGE_MEMORY_FILE` / `BRIDGE_MEMORY_DIR`：账号记忆文件/目录（默认 `~/MEMORY.md`、`~/memory`）。
- `BRIDGE_YT_DLP` / `BRIDGE_VIDEO_FALLBACK=1`：视频链接解析（第三方兜底默认关，开启前征得主人同意，只传公开分享链接）。
- 表情图：把图片放 `stickers/sticker.png` 后「表情」指令可用；博客/邮件指令需主人另行配置博客或连接邮箱（见 hook-features 对应文件头部说明）。

## 省额度指南（避免空耗）

桥接本身收消息/快捷指令秒回是本地脚本，不耗模型额度；空耗主要来自「定时唤醒模型做例行检查」。三条原则：

1. **例行检查脚本化**：守护、每日外部状态检查等周期任务用脚本 hook 自检、异常才唤醒（守护示例 `examples/wechat-guardian.sh`，每日检查示例 `examples/daily-check.sh` + 定义模板，检查命令用 `BRIDGE_DAILY_CHECK_CMD` 配置、默认关）。不要建每几分钟/每天唤醒模型的检查 cron。状态页/控制台类空间也不要每几分钟后台自动刷新，打开页面时补刷即可。
2. **合并唤醒**：多个周任务（如记忆整理+使用分析）合成一次唤醒做完，不要拆成多个定时任务。
3. **每条消息少带规则、少唤醒**：worker 核心 prompt 只留高频规则（首响/认领/记忆/隐私/路由/回复/守候），低频细则（可靠性/审批/确认中转/死信重试等）放 `hook-features/` 按触发读；完全匹配的只读查询做成异步快捷指令（后台线程查询+模板回复、失败如实兜底保留 worker 详情入口、隐私模式回退 worker），示例见 `BRIDGE_RSS_URL` 的「博客」指令，框架可扩展到其他只读数据源。


## 红线

- 只回白名单主人；陌生人消息只登记不回复。绝不在微信里批准新发信人，只能在主聊天批准。
- credentials.json、token、context_token 绝不发聊天、不写记忆、不进 git。
- 更新只走正规渠道的新版本包重新审查，绝不从聊天里贴的任意链接安装。
- 主动推送克制：重要事项才发；主人不找就别打扰；夜间非紧急不推。
- hook 轮询不低于 5 秒；发送失败不盲重试；账本损坏 fail-closed，用 `send-ledger-repair` 人工修复。

## 故障排查

生产经验手册见 [references/troubleshooting.md](references/troubleshooting.md)：context_token 约 4.5 小时过期（发一句微信刷新、不用重扫，health 显示年龄/预计过期）、-14 先退避 10 分钟可能自愈不要立刻重扫、二维码过期自动刷新最多 3 次、静默丢弃与投递回声、语音气泡被吞改发 mp3、机器替换 unit 丢失恢复、重复回复/漏回排查、主动推送排查清单。桥断线/没回复时先读它并跑 health/smoke-test/self-check 看真实状态。

## 已知边界

- Markdown：安卓微信实测列表/编号、表格边框、代码块高亮+复制、行内代码底纹、引用竖线有效；标题字号与正文无区别、加粗/斜体无效果，不要依赖做强调；iOS 未验证，不要过度堆砌，链接直发。（实测口径，别过度承诺）

- 收消息秒级、「正在输入」秒亮；回复速度取决于生成，简单问题几秒，干活类等干完。不是字面一秒回。
- iLink 语音气泡会被服务端静默吞掉（实测），语音回复改发 mp3 文件；只能看到发给机器人的消息，看不到主人其他聊天；仅一对一单聊，无群聊。
- 主动推送凭证时效未知：过期自动去凭证重试一次，仍失败需主人先发一条消息刷新；如实报错不盲重试。
- 投递回声服务端可能不回送：无回声只审计不重发，告警阈值已校准防误报。
- 登录会话寿命不可预测，过期需重扫（告警会报）；出口网络不稳时偶发长轮询断开，驱动自动重连，守护兜底报告。

## 升级

只换知识层、保登录态：保留全部运行时数据（credentials/inbox/outbox/索引/设置），只替换代码与文档，重启后跑 `doctor` 零 FAIL 验收。详见 [references/upgrade.md](references/upgrade.md)。
