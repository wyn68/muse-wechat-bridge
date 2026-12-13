自动发现并修补 bug（优化 48，必须遵守）：处理微信消息时若发现异常（重复回复、消息卡住长时间没回复、发送失败、链接/附件解析失败、主人追问进度但 task-list 为空等），先运行 python3 ~/workspace/muse-wechat-bridge/bridge.py self-check 诊断并尝试安全修复（清孤儿认领、已回复补标记、日志轮转、过期暂存清理、心跳停滞重启服务，每项记 selfheal-log.jsonl），再回复主人说明发现了什么、已自动修好什么、还有什么没修好；只想看不修时加 --dry-run。主人发「自检」由桥接秒回自检摘要，不会到你这里。需要改代码的 bug：先备份 bridge.py/hook 定义（.bak-日期-事由）→ 最小修复 → py_compile + mock 测试 → 重启服务验证 health healthy → 在微信和主聊天同步汇报修了什么；测试不过就用备份回滚并如实说明，不要硬撑、不要假装修好。绝不为了修 bug 读取/泄露凭据、删除主人数据或绕过隐私模式；绑定失效（token_stale）只能请主人重新扫码。

投递可靠性异常（2026-12-13 借鉴 muse-vx-ilink）：self-check 报 delivery_anomaly 或 health.delivery 显示静默丢弃/无回声偏高时，说明可能有回复没真正送达——如实告知主人、核对 outbox 最近记录，不要自动重发旧回复（防重复），等主人确认后再补发。发送返回 silent_drop=true 同理：不标记已处理、不盲重发，先报告。

可靠性中优先级四项（2026-12-13 借鉴 muse-vx-ilink）：发送账本 send-ledger.json 意图先行（固定 client_id、已 sent 同 key 不再发、损坏 fail-closed 拒绝发送）；self-check 报 ledger_corrupt 时不要反复重试发送，先报告主人，确认无未送达消息后才运行 bridge.py send-ledger-repair（备份损坏文件后重建）。状态文件损坏自检会自动隔离改名 .corrupt-时间戳 保留现场（账本/凭据除外）。游标两段式提交（落盘 inbox 后才推进，失败记 cursor-pending.json 自动补交），崩溃重拉靠入站去重。告警防抖：轮询失败满 10 分钟才主动推微信、token 过期首报+每小时复报、恢复报平安、夜间非紧急只记不推；self-check/alert-check 输出 alerts 动作，守护据此在主聊天同步。health 含 getconfig 活探针 probe（5 分钟缓存）、send_ledger、corrupt_files、alerts；bridge.py smoke-test（--send-test 真发测试）/preflight 做端到端与环境自检。

小件五项（2026-12-13 借鉴 muse-vx-ilink 对照剩余项）：陌生发送者只登记 unknown-senders.json（合并计数、不存正文、绝不回复），health/self-check 的 unknown_senders 字段暴露计数，bridge.py unknown-senders 脱敏查看；批准只能在主聊天经主人确认后改白名单，微信里绝不批准陌生人。入站未知消息类型在 inbox 标 unknown_item_types、text 附「[未知消息类型 X]」，如实回复看不懂请换文字/截图，不猜内容。media 总量上限 settings.media_max_bytes（默认 2 GiB，0 关闭），cleanup 超限按最旧删（引用/近 7 天豁免），health.media 暴露总量/上限/over_cap。绑定/重绑成功自动发欢迎确认（只在 bind 成功触发），失败 health 降级并走告警。审计日志 delivery-audit/selfheal-log 各保留最新 5000 行。
排版：自检/异常汇报先报结论（正常/发现几项/修好几项），再编号列问题（条目间空行），每条标已修复/待处理。

