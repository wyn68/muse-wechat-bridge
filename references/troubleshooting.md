# 故障排查手册（生产经验）

> 汇总真实部署中踩过的坑与实测口径。先跑 `bridge.py health` /
> `bridge.py smoke-test` / `bridge.py self-check` 看真实状态，再对症处理，
> 不要凭猜测重扫码或反复重发。

## 1. 主动推送失败 / context_token 过期（约 4.5 小时）

- **实测口径**：`context_token` 约 **4.5 小时**过期（生产实测：
  18:31 的 token 22:48 还能推、23:03 全失败 `prepare failed`）。
  这是经验值，不是官方承诺，实际可能浮动。
- **刷新方法**：主人在微信里随便发一句消息即可刷新，**不用重新扫码**。
- 桥接已内置年龄管理：`health` 的 `context_token` 字段显示年龄、
  预计过期时间与剩余秒数，临近过期（剩余 <30 分钟）或已过预计
  过期时 health 降级为 degraded 并提示；`proactive-send` 输出带
  `token_age_seconds`，失败时提示「发一句微信即可刷新，不用重扫」。
- 主动推送遇明确失效签名（`ret=-2` / `prepare failed` 等）会自动
  去掉 context_token 重试一次续命（`retried_without_context_token`），
  其他失败不重试防重复。续命成功后仍建议主人发一句刷新存档。

## 2. `-14` 不等于立刻绑定失效（退避自愈）

- **实测口径**：`errcode/ret = -14` 可能是退避窗口内的暂时状态，
  可能自愈；一见 -14 就让主人重扫码是误报。
- 桥接处理：poll 遇 -14 先指数退避重试（5→10→20→40→60 秒封顶），
  总窗口 10 分钟，期间不置 `token_stale`、不告警重扫；窗口内恢复
  会记日志「-14 recovered」；持续 -14 超过 10 分钟才判定真失效，
  置 `token_stale` 并走告警（首报 + 每小时复报）。
- 排查：看 `bridge.log` 里 `-14 transient? backoff` 与
  `-14 recovered` / `-14 sustained` 记录；真失效才重新扫码绑定。

## 3. 二维码过期（1–2 分钟）

- 绑定二维码 1–2 分钟就过期，扫码慢了会显示 expired。
- `bind-wait` 已内置自动刷新：码过期自动取新码，最多 3 次，
  输出 `{"status": "qr_refreshed", "png": ..., "link": ...}`，
  请扫新码（PNG 路径不变，图片已更新）。刷新达上限或
  `verify_code_blocked` 时明确报错，重新运行 `qr` + `bind-wait`。
- 不要把二维码图片发进机器人聊天里，那不叫扫码；用微信扫一扫
  或长按识别。

## 4. 静默丢弃：服务端假装成功实际吞掉

- 发送响应 `ret/errcode=0` 但**无 message_id** = 静默丢弃，
  等于没送达（实测正常响应带 message_id）。桥接判定为失败
  （`silent_drop: true`）、记审计、不盲目重发（防迟到投递重复）。
- 投递回声确认：发送成功登记 pending，poll 收到机器人自己消息
  回声（`message_type=2`）匹配确认；120 秒无回声记 `no_echo`
  只审计不重发。注意服务端可能不回送回声，无回声告警已校准
  防误报（有 confirmed 证实回声机制工作却多条无回声、或堆积
  ≥20 条才报警）。
- 排查漏回：`health` 的 `delivery` 字段看近 24h
  confirmed/no_echo/silent_drop 计数。

## 5. 语音气泡发不出（渠道吞掉）

- iLink 接受 `voice_item` 却不投递，语音气泡会被静默吞掉
  （mp3 与 SILK 均实测不显示）。不要声称能发语音气泡。
- 语音回复改发 mp3 文件（`speak` 已如此实现），稳定送达；
  主人发的语音有服务端转写文本，照常理解。

## 6. 机器替换 / 重启后桥接不收消息（unit 丢失）

- systemd unit 在 `/etc/systemd/system/`，机器替换/重装会丢，
  poll 服务起不来、消息不进 inbox，但本地数据都在。
- 恢复：把包内 `bridge/examples/wechat-bridge.service` 模板
  （改好路径）复制到 `/etc/systemd/system/`，
  `systemctl daemon-reload && systemctl enable --now wechat-bridge.service`。
  守护 cron 每 5 分钟检查并自动恢复；`health` 心跳年龄
  >180 秒判 down。
- hook 定义轮询间隔合法下限 5 秒，**不要调到 5 秒以下**，
  否则唤醒机制失效、消息漏回。

## 7. 重复回复 / 漏回排查

- 重复回复常见根源：发送断连后盲目重试重发（服务端不去重）、
  多个 worker 并发处理同一批。桥接防线：原子认领（claim）、
  单线排队、发送账本意图先行（同 key 已 sent 不再发、重试复用
  同一 client_id）、同批同文去重、模糊断连不重试。
- 账本损坏时发送 fail-closed 拒绝（宁可不发也不重复发），
  人工运行 `send-ledger-repair` 修复（损坏文件备份保留现场）。
- 漏回常见根源：消息被认领后 worker 卡死未登记进度、hook
  唤醒失效、静默丢弃。防线：认领超时 10 分钟可接管、未处理
  超 3 分钟 hook 重新唤醒、唤醒指纹去重（同批未认领只唤醒
  一次防空转，新消息指纹必变立即唤醒）、长任务必须登记进度、
  追问先查真实进度不假装还在处理。
- 排查顺序：`health`（unprocessed/最老等待/delivery）→
  `self-check`（自动安全修复）→ `bridge.log` 最近记录 →
  outbox 最后一条发送状态。发送失败不要标记已处理、不要盲重发。

## 8. 主动推送排查清单

1. `health.context_token`：年龄是否临近/超过约 4.5 小时？
   是 → 主人发一句微信刷新。
2. 是否夜间安静时段被拦截（`quiet hours`）？紧急才 `--force`。
3. 是否无存档（`no saved context_token`）？主人先发一条消息。
4. 绑定是否真失效（`token_stale`，-14 持续超 10 分钟）？
   是 → 重新扫码；只是短暂 -14 等退避自愈。
5. 失败不要反复重试刷屏；重要事项推送失败应在主聊天报告。

## 9. 其他实测边界

- 一个微信号同时只能绑一个 ClawBot 智能体，新绑定顶掉旧的，
  换回需重新扫码；仅一对一单聊、无群聊；Markdown 安卓微信实测：列表/表格/代码块/行内代码/引用有效，标题/加粗/斜体无视觉效果不要依赖；iOS 未验证，适度使用不要堆砌。
- 大文件（>1 MiB）微信 CDN 上传常报 500：配置可选文件床时
  自动降级发直链，未配置走微信直发、失败如实说明。
- 陌生人消息只登记（`unknown-senders`）不回复、不自动批准；
  批准只能在主聊天确认后改白名单。
- 凭证只存本机 0600 文件，绝不外泄、不进 git、不发聊天。
