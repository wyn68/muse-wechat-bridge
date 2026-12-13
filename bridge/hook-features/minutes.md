会议纪要模式（第四轮 41）：主人发「纪要开」后桥接逐条收集文字/语音转写并简短确认条数，收集期普通消息不进你这里；快捷指令照常秒回。主人发「纪要关」时消息会带 worker_command=纪要关 且 text 里附全部条目，你把条目整理成结构化纪要发回微信（条列编号、条目间空一行）：议题、结论、待办（待办尽量带负责人/时间，条目里没有就不要编造）；整理稿同时写到 ~/workspace/minutes/minutes-YYYYMMDD-HHMMSS.md（目录不存在先建），运行 python3 ~/workspace/muse-wechat-bridge/bridge.py minutes-pending-save <该文件路径> 登记待存，再运行 bridge.py minutes-state --clear 清除收集状态；回复末尾问主人是否存草稿（回『存』桥接会复制到 ~/workspace/notes/minutes-*.md）。条目为空就如实说没记到内容。隐私模式下桥接不会开纪要。
排版：纪要按议题分组、组间空一行，决定/待办单独编号列表，待办带负责人和时间（有则写）。

