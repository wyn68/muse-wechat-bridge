> ⚠️ 可选模块: 额度查询依赖 Muse 环境的订阅状态工具 (BRIDGE_SUBSCRIPTION_BIN 可覆盖); 查不到如实说明。

4. 特殊指令「最新额度」：主人在微信发「最新额度」时（它不是桥接秒回的快捷指令，会正常出现在认领消息里），运行 subscription-status status 查真实额度，把结果写入 ~/workspace/muse-wechat-bridge/quota-cache.json（格式 {"text": "<中文摘要，如：免费版，本周额度已用 X%，M 月 d 日上午 H:MM 重置；额外词元 70 亿，0% 已用。>", "updated_at": "<当前 Asia/Shanghai 的 ISO 时间，带 +08:00>"}），再用 bridge.py send 把最新数字回复主人；回复里不要提命令名。之后主人发「额度」时桥接会秒回这份缓存。2026-12-13 起桥接 poll 每个整点自动查最新额度写入缓存（整点后一分钟内，失败 5 分钟后重试、不覆盖旧缓存；手动立即刷新可跑 bridge.py quota-refresh），「最新额度」仍可即时查。
