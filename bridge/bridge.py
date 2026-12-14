#!/usr/bin/env python3
"""微信 ClawBot (iLink) 桥接程序 (muse-wechat-bridge)。

通用开源版: 称呼默认「主人」; 博客/邮件/文件床/额度等为可选集成,
未配置时相关指令如实提示未配置, 核心收发不受影响。

子命令:
  qr            取绑定二维码, 渲染成 PNG, 打印 qrcode 句柄和图片路径
  bind-wait     轮询扫码状态, 成功后保存凭据 (用法: bind-wait <qrcode>)
  poll          长轮询收消息, 追加写入 inbox.jsonl (前台常驻, 由 systemd 托管);
                图片/文件/视频/语音附件下载解密后存到 media/ 目录,
                本地路径记在 inbox 记录的 attachments 字段和 text 里;
                普通聊天只显示"正在输入中"; 带附件/链接/任务型长请求/
                有进行中长任务时才发一句即时确认 (文案轮换, 连发时
                45 秒内只回一条)
  send          给绑定用户发文本消息 (用法: send <context_token> <文本...>; 文本也可从 stdin 读)
  typing        显示/取消"正在输入中"状态 (用法: typing <context_token> on|off;
                长任务期间 worker 每隔一两分钟刷新一次 on, 发完回复自动取消)
  send-image    发图片 (用法: send-image <context_token> <本地路径> [说明文字...])
  send-file     发文件 (用法: send-file <context_token> <本地路径> [说明文字...])
  send-video    发视频 (用法: send-video <context_token> <本地路径> [说明文字...])
  send-voice    发语音气泡 (用法: send-voice <context_token> <本地 mp3/silk/amr 路径> [说明文字...])
  speak         文字转语音后发语音气泡 (用法: speak <context_token> -，正文走 stdin)
  send-media    按扩展名自动判断图片/视频/语音/文件后发送 (用法同上)
  analyze       文件深度处理 (用法: analyze <本地路径>): 提取正文/表格/结构信息,
                生成 <路径>.extracted.txt 和 <路径>.analysis.json 并打印 JSON 摘要;
                收到的文件附件会自动跑一遍, 摘要记入 inbox 的 attachments.analysis
  task-start    登记长任务进度 (用法: task-start <message_id> [--waiting-until <epoch|HH:MM>] [--no-heartbeat] <任务描述...>; 定时/守候等等待型任务带标记免心跳刷屏)
  task-update   更新长任务进度 (用法: task-update <message_id> <当前进度...>)
  task-done     标记长任务完成 (用法: task-done <message_id> [结果...])
  task-list     列出进行中的长任务 (加 --all 连最近完成的也列)
  link-cache-get 查链接总结缓存 (用法: link-cache-get <链接或分享文本> [--force];
                命中回上次总结不重跑解析, 7 天过期, 隐私模式不查)
  link-cache-put 存链接总结缓存 (用法: link-cache-put <链接> -, 总结走 stdin;
                隐私模式不入缓存)
  claim         原子认领指定消息 (用法: claim <message_id...>)
  claim-pending 一步认领全部未处理消息并输出整批记录 (连发合并, 见优化 5)
  cleanup       定期清理过期记录/附件/日志 (见优化 7; --dry-run 只预览不删)
  health        打印健康指标 JSON (见优化 8; 状态 down 时退出码为 1)
  self-check    自动发现并修补常见 bug (优化 48; --dry-run 只检测
                不改动; 默认执行安全修复并记 selfheal-log.jsonl;
                有未修复问题时退出码为 1)
  memory-status 打印记忆整理状态 JSON (见优化 9: 整理水位/待整理数/记忆文件大小)
  memory-consolidated 标记已整理到某条消息 (用法: memory-consolidated <message_id> [备注...])
  settings      打印设置 JSON (voice_reply 语音回复开关/reply_style
                回复风格等, 不含凭据)
  daily-stats   打印昨日收发/完成任务统计 JSON (第三梯队 9; --mark-sent
                标记今日小结已发送, 保证一天只附一次; 含未完成待办数)
  remind-add    登记待办提醒 (用法: remind-add <due_at_iso> -, 内容走 stdin;
                新第一梯队 3, worker 解析「提醒我…」的时间后调用;
                加 --type schedule 登记日程, 第三轮第二梯队 4)
  remind-list   列出未完成待办提醒 JSON (按到期时间排序, 含序号;
                --type reminder|schedule 可按类型过滤)
  remind-due    列出已到期且未提醒过的待办 JSON (worker 回复前检查)
  remind-notified 标记某条待办已提醒 (用法: remind-notified <id>;
                只标记已提醒, 不自动完成)
  status        打印桥接状态 (不含任何凭据值, 含 health 健康指标)
  quota-refresh 立刻查最新额度并写入 quota-cache.json (poll 每个整点
                自动跑一次, 失败 5 分钟后重试且不覆盖旧缓存)
  proactive-send 主动推送文本到微信 (用法: proactive-send -, 正文走 stdin;
                借鉴 muse-vx-ilink: 用最近一条用户消息存下的 context_token
                发送, 无需主人先发; 仅重要事项克制使用, 夜间安静时段
                非紧急不推; context_token 约 4.5 小时过期 (生产实测经验值), health 显示
                年龄/预计过期, 临近过期 degraded; 过期发一句微信即刷新不用重扫)
  可靠性三项 (2026-12-13 借鉴 muse-vx-ilink, 只借机制):
    投递回声确认: 发送成功记 delivery_pending, poll 收到机器人自己
    消息回声 (message_type=2) 匹配确认; 120 秒无回声记 no_echo 审计
    (只审计不重发); 响应 ret/errcode=0 但无 message_id 判定静默
    丢弃失败 (实测正常响应带 message_id), 明确报错不盲重试。
    主动推送去 token 重试: proactive-send 遇 context_token 失效
    明确签名 (ret=-2 / prepare failed 等) 去掉 context_token 重试
    一次, 其他失败不重试防重复。
    引用回复缓存: quote-cache.json (0600) 缓存近 30 天入站+出站
    原文映射 (隐私模式不入), 引用消息解析 quoted_text/被引用媒体
    路径进 inbox; cleanup 时被引用媒体豁免删除。
  approval-remind 待审批微信提醒 (用法: approval-remind -, 事项摘要走
                stdin; 微信任务卡在 Muse App 审批卡时 worker 调用,
                主动推微信提醒主人打开 App 点允许, 微信回「允许」无效;
                同事项 30 分钟内只推一次去重, 夜间安静时段也推
                ——主人正在等这件事, 属紧急例外, 文案会注明)
  confirm-request 自有确认中转登记 (用法: confirm-request [--kind 类型]
                [--ttl 秒] -, 摘要走 stdin、细节以 --- 分隔; 主动推
                微信一条带随机口令, 主人回「确认 <口令>」执行、
                「取消 <口令>」放弃, 默认 30 分钟超时自动取消;
                Muse 原生审批卡仍只能 App 点, 见 approval-remind)
  confirm-list  列待确认事项 JSON
  confirm-resolve 按口令确认/取消 (用法: confirm-resolve <口令>
                confirm|cancel; 微信回复由桥接自动处理, 此为兜底)
  confirm-done  标记确认事项已执行 (用法: confirm-done <确认id>)
  smoke-test    端到端自检 (只读; --send-test 才真发主动推送测试)
  doctor        一键验收 (preflight+smoke-test+health 汇总,
                零 FAIL 通过; --json 输出 JSON)
  file-index    按关键词查文件索引 JSON (找文件/再发文件的数据源)
  preflight     环境预检 (Python/依赖/目录权限/服务文件, 只读)
  alert-check   告警防抖评估 (到期主动推微信, 输出供主聊天同步;
                --dry-run 只看不发)
  send-ledger-repair 人工修复损坏的发送账本 (备份 .corrupt-时间戳
                后重建; 账本健康时拒绝, --force 强制)
  可靠性中优先级四项 (2026-12-13 借鉴 muse-vx-ilink, 只借机制):
    发送账本意图先行: send-ledger.json (0600) 发送前落意图+
    固定 client_id, 重试复用靠服务端去重; 已 sent 同 key 不再
    发; 账本损坏 fail-closed 拒绝发送 (send-ledger-repair 人工
    修复)。两段式游标: 批次先落盘 inbox 再 commit 游标, 失败
    记 cursor-pending.json 补交, 崩溃重拉入站去重; 状态文件
    损坏隔离改名保留现场 (账本/凭据除外)。告警防抖: 轮询失败
    满 10 分钟才报、token 过期首报+每小时复报、恢复报平安、
    夜间非紧急只记不推 (alert-state.json)。health 活探针:
    getconfig 验 token (5 分钟缓存限频, 不动游标)。
  unknown-senders 查看非白名单陌生发送者登记 (脱敏展示; 批准只能
                在主聊天确认后由助手改白名单, 微信里绝不批准/回复
                陌生人; --clear-all 审阅后清空登记)
  小件五项 (2026-12-13 借鉴 muse-vx-ilink 对照剩余项, 只借机制):
    陌生发送者登记 unknown-senders.json (0600, 合并计数不存正文);
    未知 item 类型显式标注进 inbox 不静默丢弃; media 总量上限
    (settings.media_max_bytes, 默认 2 GiB, cleanup 超限删最旧,
    引用/近 7 天豁免); 绑定/重绑成功自动发欢迎确认 (只在 bind
    成功事件触发, 重启不误发, 失败走告警); 审计日志行数帽
    (delivery-audit/selfheal-log 各保留最新 5000 行)。
  wait-next     守候下一批消息 (用法: wait-next [--idle 秒] [--cap 秒];
                借鉴 muse-vx-ilink warm-wait: 回复完一批后轮询 inbox,
                有未处理新消息输出 NEW_MESSAGES 立即继续 claim-pending,
                空闲超时输出 IDLE_TIMEOUT, 总时长封顶输出 TOTAL_CAP)

发送可靠性 (2026-12-12 优化 1/2/3):
  1. send/send-media/speak/即时确认失败自动重试 (同一 client_id, 最多 3 次,
     退避等待; token 失效 -14 不重试)。
  2. 长任务用 task-start/task-update/task-done 登记在 tasks.json; 主人追问
     进度时先 task-list 看真实进度, 即时确认也会带上进行中任务的进度。
  3. 每次发送 (文本/媒体/语音/即时确认, 成功或失败) 都追加一条记录到
     outbox.jsonl (0600, 不存 context_token 原文, 只存其哈希前缀),
     方便回看到底发过什么、发成功没有。

响应与合并 (2026-12-12 优化 4/5/6):
  4. 响应速度: hook 轮询 20 秒改 5 秒; 收到带附件的消息先发即时确认再
     下载/解析附件; 长轮询断连退避改 1/2/5/10/15 秒封顶 (原 2 秒后直接
     30 秒); claim-pending 一步完成找未处理+认领, worker 少跑几步; 2026-12-12
     提速: claim-pending 输出带 precheck (settings/due/daily 合并), worker
     不再分别跑三轮检查; hook 核心规则瘦身, 功能细则拆 hook-features/
     按触发条件按需读。2026-12-12 提速第一档: hook 轮询 5 秒改 1 秒;
     普通聊天短回复先发、记忆整理放发送之后 (hook 规则); 单线排队——
     上一批普通回复没发完时新消息在 claim-pending 里排队等它完成再
     整批认领 (已登记的长任务不挡路, 追问可并行回复), 每条消息仍靠
     原子认领+processed.log+发送去重保证只处理一次。
  5. 连发合并 (2026-12-12 改自适应等待): claim-pending 把当前所有未处理
     消息按发送时间排序后整批原子认领, 整批只回一次。等待不再一刀切:
     单条完整的话只等最新一条满 0.2 秒 (提速第一档, 原 1 秒); 明显没说完的 (只发附件没配文字、
     短碎片、结尾逗号或「等下/还有」等) 等满 2.5 秒 (原 6 秒); 已经连发两条以上时
     每来一条只续等 0.2 秒、总等待封顶 4 秒 (原 8 秒)。
     消息已等了一阵的单条不额外等待。
  6. 大文件自动降级文件床: 超过 1 MiB 的图片/文件/视频不再走微信 CDN
     (实测常报 500), 自动传文件床 public 目录并把直链发到微信; 小文件
     微信直发上传失败时也自动改走文件床直链。语音气泡不降级。

清理与健康 (2026-12-12 优化 7/8):
  7. 定期清理: poll 启动时和之后每 24 小时自动跑一次 cleanup (也可手动
     跑, --dry-run 预览)。只清过期且可再生/已处理的数据: 90 天前的已处理
     inbox 记录和 outbox 记录 (各至少保留最近 200 条, 未处理消息永不删)、
     90 天前的 media 附件、已处理超过 7 天的认领标记、30 天前且超出最近
     3 份的 bridge.py 备份、超过 5 MiB 的 bridge.log 轮转保留 3 份、1 天前
     的临时文件、30 天前的已完成任务。credentials/cursor/state/processed.log
     和语音参考样本永不触碰。
  8. 健康指标: poll 把心跳 (启动/最近轮询成功与失败/连续失败/最近收到
     消息) 写到 health-state.json; health 命令汇总心跳新鲜度、未处理消息
     及最老等待时长、近 24 小时发送成功率、进行中任务、各文件与 media
     占用、最近清理时间, 给出 healthy/degraded/down 总状态和原因。

记忆相通 (2026-12-12 优化 9): 不另建微信记忆库。inbox/outbox 只是短期
  原始流水; 持久信息晋升到账号共享记忆 (~/memory/当日笔记 + ~/MEMORY.md),
  微信与主聊天读同一份。规则见同目录 MEMORY_POLICY.md; 每周定时任务
  wechat-memory-consolidation 按 memory-state.json 的水位增量整理去重,
  memory-status 看待整理数, 整理完用 memory-consolidated 推进水位。

体验第一梯队 (2026-12-12 优化 10/11/12):
  10. "正在输入中": 收到消息后 poll 自动发 sendtyping status=1 (typing_ticket
      经 getconfig 获取并缓存), 正式回复发送成功后自动 status=2 取消;
      长任务期间 worker 用 typing <context_token> on 刷新。失败只记日志。
  11. 快捷指令秒回: 主人发纯文本"状态/任务/额度/帮助/菜单"时 poll 直接
      回复并标记已处理, 不进 worker 待处理队列 (仍写 inbox 留流水)。
      「额度」秒回 quota-cache.json 缓存并标注截至时间, 附「最新额度」
      提示; 「最新额度」不走快捷指令, 由 worker 查真实数字、更新缓存
      后回复。
  12. 回复分段: 长文本按段落切分, 每段尽量 ≤1200 字符并带 (i/n) 序号,
      代码块/链接行不拆断; 短文本行为不变。

体验第三梯队 (2026-12-12 优化 13/14/15):
  13. 断线自愈提示: poll 启动时发现上次心跳距今超过 3 分钟 (或运行中
      长轮询连续失败超过 3 分钟后恢复), 记录一次待提示事件; 恢复后
      第一条回复 (即时确认/快捷指令秒回/正式回复 whichever 先发) 开头
      附一句断了约多久已恢复, 只提示一次。正常重启不提示。
  14. 每日小结: daily-stats 输出昨日 (Asia/Shanghai) 微信收/发条数、
      完成任务数和桥接状态; worker 在当天第一条普通消息的回复末尾附
      简短小结, 发成功后 daily-stats --mark-sent 标记, 一天只附一次
      (快捷指令不触发, 顺延到第一条普通消息)。
  15. 控制台直达: 快捷指令「控制台」秒回说明去 Muse App 打开
      「微信桥接控制台（可选自建空间）」空间看状态/流水 (微信里发不了 App 内入口,
      不编造 URL); 「帮助」菜单含控制台一行。

体验新第一梯队 (2026-12-12 优化 16/17/18):
  16. 发链接自动总结: 含链接消息会发即时确认 (文案轮换, 如"收到
      链接啦主人, 正在看…"); 抓取与总结由 worker 按 hook 指令
      执行 (无明确其他要求时自动总结, 抓不到如实说明不编造)。
  17. 消息搜索: 快捷指令「搜 关键词」(或「搜索 关键词」, 必须带
      空格防误伤正常聊天) 在 inbox/outbox 流水里不区分大小写匹配,
      最近优先最多回 5 条 (时间/方向/摘要, 链接完整保留);
      不回显 context_token 等字段。
  18. 待办提醒: 「提醒我…」由 worker 解析时间后 remind-add 登记到
      reminders.json (0600); 「待办」秒回未完成列表, 「完成 序号」/
      「删提醒 序号」秒回处理。桥接不能主动推送, 到期提醒由 worker
      在下一次正式回复开头带出 (remind-due 查、remind-notified 标记),
      每日小结也带未完成待办数。

体验新第二梯队 (2026-12-12 优化 19/20/21/22):
  19. 回复风格切换: 快捷指令「简洁模式/详细模式/正常模式」切换
      settings.json 的 reply_style (concise/detailed/normal); worker
      回复前读 settings 按风格写, 固定内容 (提醒/小结) 不受影响。
  20. 图片转文字: 「转文字」针对最近一批附件里的图片; 有图片时不
      秒回, 落正常流程并在消息里标注图片路径, worker 提取文字回复
      (表格可附 Excel); 无最近图片时秒回提示先发图片。
  21. 文件格式转换: 「转 PDF」/「压缩」同理针对最近一批附件, 有
      对应附件转 worker 处理 (本机有 LibreOffice 可转 PDF, 压缩图片
      用 PIL、文件打包 zip), 无附件秒回提示; 大文件走文件床直链。
  22. 博客联动存草稿: 「存草稿 <内容>」由 worker 存为本地草稿文件
      ~/workspace/notes/wechat-*.md 并回复确认; 只存本地,
      绝不登录博客发布。只发「存草稿」秒回用法提示。

体验新第三梯队 (2026-12-12 优化 23/24/25):
  23. 表情包回复: 快捷指令「表情」由桥接直接发表情图
      (stickers/sticker.png, 现头像缩小图), 发送失败回文字兜底;
      worker 在闲聊等轻松场景偶尔附发表情, 严肃/任务/报错不发。
  24. 晨报附带: 每日小结升级, daily-stats 输出 weather/blog 占位
      (null), worker 附小结时核实今日天气与博客最新动态后填充,
      所在地城市未知/抓不到就不写、绝不编造; 仍一天一次。
  25. 夜间安静模式: settings.json 的 quiet_hours (默认开启,
      23:00-07:00 Asia/Shanghai); 「安静模式开/关」秒回切换;
      settings 输出含 quiet_now, 安静时段 worker 暂停语音回复、
      回复更简短, 时段外自动恢复不改原设置。
  26. 即时确认 ack 优化 (慢才发+文案轮换): 普通纯文本聊天不再发
      ack, 只靠"正在输入中"; 带附件/含链接/任务型长请求 (>80 字
      或明确任务词, 保守判定)/有进行中长任务 (带进度) 时才发,
      每类多句口语化变体随机轮换且不与上次相同, 45 秒节流保留。

体验第三轮第一梯队 (2026-12-12 优化 27/28/29):
  27. 语音智能处理: 语音转文字消息由 worker 按内容智能处理 (长语音
      提炼要点、含指令意图直接执行、关键信息不确定先确认);
      桥接侧语音 ack 文案沿用附件类轮换, 不大改。
  28. 改写润色/翻译: 「润色 <内容>」「翻译 <内容>」带空格前缀走
      worker (润色给得体版本、翻译自动判断中英方向); 只发「润色」/
      「翻译」秒回用法提示; 无空格如「润色一下」不触发防误伤。
  29. 秒回小工具: 「天气 <城市>」「汇率 <币种>」/金额换算 (如
      「100美元」完全匹配) 走 worker 查真实数据回复, 桥接不抓取
      不编造; 只发「天气」/「汇率」秒回用法提示。单位换算 (如
      「10公里」「100华氏度」完全匹配) 是确定性计算, 桥接直接
      秒回结果。

体验第三轮第二梯队 (2026-12-12 优化 30/31/32):
  30. 日程管理: 与待办共用 reminders.json, type 字段区分
      reminder/schedule (旧数据无 type 默认 reminder)。「日程 <内容>」
      带空格走 worker 解析时间后 remind-add --type schedule 登记;
      「日程」秒回未来日程列表, 「取消日程 序号」秒回删除。
      到期日程与待办一样由 remind-due 带出、worker 下次回复开头
      提醒 (日程措辞「到点了」)。
  31. 习惯打卡: habits.json (0600) 记各习惯打卡日期。「打卡 <习惯>」
      带空格桥接直接登记今日并秒回连续/累计天数 (今日已打卡不重复
      记); 只发「打卡」秒回用法+习惯列表, 「习惯」秒回各习惯
      连续/累计/今日状态; daily-stats 输出 habits 摘要供晨报带一句,
      断签温柔提醒不说教。
  32. 图片相册: album.json (0600) 记录主人发过的图片 (本地路径/时间/
      文件床直链); 收到图片附件时登记, 「存」上传文件床成功后回填直链。
      「相册」秒回最近 10 张 (日期+直链, 未存文件床的标注提示);
      历史图片从 media 目录扫描补登记 (文件存在且为图片, 时间用
      mtime, 无直链标注未存, 不编造链接)。

体验第三轮第三梯队 (2026-12-12 优化 33/34/35/36):
  33. 小游戏: 「玩游戏」走 worker 回游戏菜单 (成语接龙/猜数字/
      脑筋急转弯), 「不玩了」结束; 游戏进度存 games.json (0600,
      game-state/game-state-set 子命令读写), 跨消息不丢失。
      「玩游戏去」等无空格说法不触发, 正常聊天。
  34. 每日一学: daily-stats 输出 daily_learn 占位 (null), worker
      附晨报时在小结末尾加一条小知识/好文/实用技巧 (按博客/技术/
      生活兴趣), 内容须准确, 不确定不写。
  35. 隐私模式: settings.json 的 privacy_mode (默认关)。「隐私开」
      后用户消息只在 inbox 写脱敏占位「[隐私模式消息]」(不含原文/
      附件/引用), 原文暂存 privacy-pending.json (0600) 供 worker
      认领时取回、处理完自动清除; 回复 outbox 只记占位不记内容;
      附件不登记相册/pending-save, 「存」在隐私时拒绝传文件床;
      worker 不写任何记忆。隐私开/关指令本身可记流水。「隐私关」
      恢复正常。附件文件本身仍下载到 media 供处理 (不登记不入流水)。
  36. 晚安故事: 「讲故事」/「讲故事 <主题>」走 worker 讲短故事
      (文字版 + speak 温柔女声语音版, 安静时段用户主动要也照常发
      语音); 故事原创/公版。「讲故事书」不触发。

体验第四轮第一梯队 (2026-12-12 优化 37/38/39):
  37. 博客数据指令: 配置了 BRIDGE_RSS_URL 时「博客」完全匹配由
      poll 后台线程异步查 RSS 模板回复最新 5 篇 (标题/日期/链接),
      不唤醒 worker、不阻塞收消息, 失败如实兜底; 未配置或隐私
      模式回退 worker。「博客详情」走 worker 抓博客首页核实
      作者/阅读数等 RSS 没有的字段; 「评论」走 worker 看公开页面
      可见的评论情况, 待审核评论需登录后台的不擅自登录、如实
      说明可见范围。只读, 绝不改动文章/评论。「博客写得不错」
      等说法不触发。异步快捷查询框架可扩展到其他只读数据源。
  38. 邮件摘要指令: 「邮件」完全匹配走 worker 用 Gmail 连接器查
      未读邮件 (<主人邮箱>), 回未读数+最近 5 封发件人/
      主题/要点, 重要邮件标注; 验证码类只说有验证码邮件、不回显
      验证码数字。
  39. 视频理解: 主人发视频附件时 worker 用 ffmpeg 按时长抽 3-6 帧
      看画面+结合文件名/时长描述内容提炼要点; 抽帧失败如实说明。
      桥接侧视频 ack 沿用附件类文案轮换。
  40. 微信发邮件: 主人说「发邮件…」走 worker 先写草稿回微信确认
      (收件人/主题/正文全文), 主人明确回「发送」后才用 Gmail
      连接器发送, 绝不直接发; 草稿待确认状态存 email-draft.json
      (0600), 发送/取消后清除, 超 24 小时过期需重新确认; 无待
      确认草稿时「发送」按普通聊天处理; 隐私模式下不发邮件。
      桥接侧只在「帮助」菜单加一行说明, 流程在 hook 指令里。

体验第四轮第二+第三梯队 (2026-12-12 优化 41-47):
  41. 会议纪要模式: 「纪要开」后文字/语音转写逐条收集存
      minutes-state.json (0600), 简短确认第 N 条; 「纪要关」转
      worker 整理结构化纪要 (议题/结论/待办) 并问是否存草稿
      (回「存」存 ~/workspace/notes/minutes-*.md);
      「纪要取消」放弃。隐私模式不开纪要, 收集期快捷指令仍可用。
  42. 文件床云盘管理: 「云盘」走 worker 汇总本地已知直链 (album/
      pending-save/outbox); Filebed 连接器只有上传、无列目录/删除
      接口 (已读 CONNECTOR.md 确认), 不编造。「删文件 <文件名>」
      先回确认存 delete-pending.json, 主人回「确认删」才处理,
      因 API 不支持删除如实说明直链仍有效, 绝不无确认删除。
  43. 代码运行: 「运行」/「运行 <代码>」走 worker, 用 run-code
      子命令限时 10 秒跑 Python/JS 纯计算片段; 危险模式 (删文件/
      网络/读凭据/import os 等) 直接拒绝, 输出截断。
  44. 二维码/名片识别: worker 指令, 发二维码图优先本地工具解码
      (本机无 zbarimg/pyzbar/opencv 时用视觉读), 名片整理联系人。
  45. 网页截图: 「截图 <链接>」/发链接回「截图」走 worker 打开
      页面截图发回微信; 打不开如实说明。
  46. 自选股/基金: 「股票 <代码或名称>」走 worker 查真实行情;
      「加自选/删自选 <代码>」「自选股」桥接维护 watchlist.json
      (0600), daily-stats 输出 watchlist 供晨报带涨跌 (worker 查)。
  47. 长聊总结: 「总结」完全匹配走 worker 提炼最近一小时流水
      要点 (隐私占位跳过), 可存当日笔记。
  48. 自动发现并修补 bug: self-check 子命令检测 health 异常、
      未处理消息等待过久、孤儿认领、近 1 小时重复同文发送、
      发送失败率异常、心跳停滞、绑定失效、日志/磁盘过大、
      pending 积压、过期暂存; 默认只做安全修复 (清孤儿认领、
      已回复消息补标记、日志轮转、过期暂存清理、心跳停滞时
      重启 poll 服务), 每项记 selfheal-log.jsonl, --dry-run 只
      检测。微信发「自检」秒回结果摘要; 守护 cron 每 5 分钟
      顺带跑 self-check; worker 发现异常先自检修复再回复。
      代码级修复仍须备份+测试+失败回滚, 不自动改代码。
  49. 从历史对话识别常用功能/优化机会: usage-insights 子命令
      分析近 30 天 inbox/outbox 流水的聚合统计 (指令频次、消息
      类型、意图模式、重复请求、追问信号、时段分布), 不输出
      消息原文全文, 隐私模式占位不纳入。微信发「优化建议」走
      worker 基于统计提案 3-5 条, 用户批准后才实现 (小而安全
      的文案/阈值微调可自动做并汇报); 每周日晚分析 cron 存
      insights-日期.md 并在主聊天提案, 不主动发微信。

中优先级 6-15 (2026-12-13, 只借机制):
  6 死信队列 dead-letter.json (0600): 最终发送失败/静默丢弃/
    积压超时入队 (隐私模式不入), 「死信」看列表, 「重放死信 序号」
    先确认再「确认重放」, 账本幂等防重复重放; health 暴露计数。
  7 媒体 Range 断点续传: CDN 下载分段 Range + .part 临时文件与
    offset 记录, 中断续传, Range 不支持时回退整包下载。
  8 多发送者白名单 allowed-senders.json: 默认只有绑定主人;
    whitelist-add/remove 必须带 --approved-main-chat (只能主聊天
    批准, 微信里绝不批准); per-sender last-contexts.json 存档,
    proactive-send --to <sender-id> 选目标 (默认主人)。
  9 失败任务重试: task-fail 登记失败, 「重试任务」列失败任务,
    「重试 序号」确认后重新唤醒 worker (防重复副作用)。
  10 阶梯进度: task-update --percent/--stage/--notify 主动推送
    进度, 阶段变化或约 2 分钟节流, 夜间安静抑制非紧急。
  11 会话控制: 「/stop」/「停下当前任务」只取消当前长任务
    (绝不停服务/守护), worker 用 task-check-cancel 检查点确认;
    「/queue」/「队列」看排队批次/未处理/进行中。
  12 冷死亡演练: doctor --drill 只读模拟 (服务恢复路径/游标
    损坏隔离/账本损坏 fail-closed/token 过期), 不真停服务。
  13 补充折叠: 长任务进行中以「补充/另外/还有/对了/顺便」开头的
    消息登记为该任务 supplement, claim-pending 带出, worker
    检查点 task-supplements 读取, 不另开重复任务。
  14/15 诚实红线与主聊天静默规则: 见 hook 指令与
    hook-features/reliability.md。

凭据存放在同目录 credentials.json (0600), 含 bot_token, 切勿外泄。
协议来源: 腾讯官方 @tencent-weixin/openclaw-weixin 包的公开协议规格。
"""
import base64
import csv
import fcntl
import hashlib
import html as html_lib
import io
import json
import mimetypes
import os
import random
import re
import secrets
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "vendor"))

FIXED_BASE = "https://ilinkai.weixin.qq.com"
CRED_FILE = os.path.join(HERE, "credentials.json")
CURSOR_FILE = os.path.join(HERE, "cursor.json")
INBOX_FILE = os.path.join(HERE, "inbox.jsonl")
PROCESSED_FILE = os.path.join(HERE, "processed.log")
CLAIMS_DIR = os.path.join(HERE, "claims")
ACTIVE_BATCHES_FILE = os.path.join(HERE, "active-batches.json")
OUTBOX_FILE = os.path.join(HERE, "outbox.jsonl")
TASKS_FILE = os.path.join(HERE, "tasks.json")
STATE_FILE = os.path.join(HERE, "state.json")
HEALTH_FILE = os.path.join(HERE, "health-state.json")
CLEANUP_STATE_FILE = os.path.join(HERE, "cleanup-state.json")
MEMORY_STATE_FILE = os.path.join(HERE, "memory-state.json")
MEMORY_POLICY_FILE = os.path.join(HERE, "MEMORY_POLICY.md")
QUOTA_CACHE_FILE = os.path.join(HERE, "quota-cache.json")
LINK_CACHE_FILE = os.path.join(HERE, "link-cache.json")
PENDING_SAVE_FILE = os.path.join(HERE, "pending-save.json")
SETTINGS_FILE = os.path.join(HERE, "settings.json")
DISCONNECT_FILE = os.path.join(HERE, "disconnect-state.json")
REMINDERS_FILE = os.path.join(HERE, "reminders.json")
HABITS_FILE = os.path.join(HERE, "habits.json")
ALBUM_FILE = os.path.join(HERE, "album.json")
PRIVACY_PENDING_FILE = os.path.join(HERE, "privacy-pending.json")
GAMES_FILE = os.path.join(HERE, "games.json")
MINUTES_FILE = os.path.join(HERE, "minutes-state.json")
MINUTES_PENDING_FILE = os.path.join(HERE, "minutes-pending-save.json")
WATCHLIST_FILE = os.path.join(HERE, "watchlist.json")
DELETE_PENDING_FILE = os.path.join(HERE, "delete-pending.json")
SELFHEAL_LOG_FILE = os.path.join(HERE, "selfheal-log.jsonl")
LAST_CONTEXT_FILE = os.path.join(HERE, "last-context.json")
DELIVERY_PENDING_FILE = os.path.join(HERE, "delivery-pending.json")
DELIVERY_AUDIT_FILE = os.path.join(HERE, "delivery-audit.jsonl")
QUOTE_CACHE_FILE = os.path.join(HERE, "quote-cache.json")
SEND_LEDGER_FILE = os.path.join(HERE, "send-ledger.json")
ALERT_STATE_FILE = os.path.join(HERE, "alert-state.json")
CURSOR_PENDING_FILE = os.path.join(HERE, "cursor-pending.json")
PROBE_STATE_FILE = os.path.join(HERE, "probe-state.json")
UNKNOWN_SENDERS_FILE = os.path.join(HERE, "unknown-senders.json")
FILE_INDEX_FILE = os.path.join(HERE, "file-index.json")
FILE_INDEX_SEARCH_FILE = os.path.join(HERE, "file-index-search.json")
DEAD_LETTER_FILE = os.path.join(HERE, "dead-letter.json")
ALLOWED_SENDERS_FILE = os.path.join(HERE, "allowed-senders.json")
LAST_CONTEXTS_FILE = os.path.join(HERE, "last-contexts.json")
PENDING_CONFIRM_FILE = os.path.join(HERE, "pending-confirmations.json")
APPROVAL_REMINDERS_FILE = os.path.join(HERE, "approval-reminders.json")
CONFIRMATIONS_FILE = os.path.join(HERE, "confirmations.json")
REPLY_QUOTA_FILE = os.path.join(HERE, "reply-quota.json")
FILE_INDEX_MAX = 500
BACKLOG_ALERT_SECONDS = 300  # 未处理超 5 分钟且无活跃认领=Agent 积压
DELIVERY_ECHO_TIMEOUT_SECONDS = 120
KNOWN_ITEM_TYPES = {1, 2, 3, 4, 5}  # 文本/图片/语音/文件/视频
UNKNOWN_SENDERS_MAX = 100           # 登记上限, 超出淘汰最久未见
AUDIT_LOG_MAX_LINES = 5000          # 审计日志行数帽 (保留最新)
MEDIA_TOTAL_MAX_BYTES = 2 * 1024 ** 3  # media 总量上限默认 2 GiB
MEDIA_RECENT_EXEMPT_DAYS = 7        # 总量清理豁免近 7 天文件
QUOTE_CACHE_RETENTION_DAYS = 30
ACCOUNT_MEMORY_FILE = os.path.expanduser(os.environ.get("BRIDGE_MEMORY_FILE", "~/MEMORY.md"))
DAILY_MEMORY_DIR = os.path.expanduser(os.environ.get("BRIDGE_MEMORY_DIR", "~/memory"))
LOG_FILE = os.path.join(HERE, "bridge.log")
MEDIA_DIR = os.path.join(HERE, "media")
STICKERS_DIR = os.path.join(HERE, "stickers")
STICKER_FILE = os.path.join(STICKERS_DIR, "sticker.png")
CDN_BASE = "https://novac2c.cdn.weixin.qq.com/c2c"
MAX_MEDIA_BYTES = 100 * 1024 * 1024

CHANNEL_VERSION = "1.0.0"
BOT_AGENT = "Muse/1.0 (personal-wechat-bridge)"
CLIENT_VERSION = str((1 << 16) | (0 << 8) | 0)  # 1.0.0 -> 65536


def log(msg):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def load_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save_json(path, data, mode=None):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    if mode is not None:
        os.chmod(tmp, mode)
    os.replace(tmp, path)


# ---------- 主动推送存档 (借鉴 muse-vx-ilink, 2026-12-13) ----------
# 每次收到绑定用户消息, 把最新 context_token+from_user_id 存入
# last-context.json (0600), 供 proactive-send 在主人没先发消息时
# 主动推送重要事项。context_token 只存本机此文件, 绝不进聊天/记忆/
# 日志明文 (日志只记 message_id)。时效未知, 过期时发送会报错。

CONTEXT_TOKEN_TTL_SECONDS = int(4.5 * 3600)  # 生产实测经验值
CONTEXT_TOKEN_WARN_SECONDS = 1800  # 剩余 <30 分钟预警


def context_token_age_info(now=None, sender_id=None):
    """context_token 年龄/预计过期 (不含 token 明文)。
    借鉴 muse-wechat-ilink-skill 生产经验: context_token 约
    4.5 小时过期, 发任意一句微信即刷新、不用重扫。"""
    now = now or time.time()
    if sender_id:
        data = (load_json(LAST_CONTEXTS_FILE) or {}).get(str(sender_id)) or {}
    else:
        data = load_json(LAST_CONTEXT_FILE) or {}
    saved_at = data.get("saved_at")
    if not data.get("context_token") or not saved_at:
        return {"saved": False, "age_seconds": None,
                "expected_ttl_seconds": CONTEXT_TOKEN_TTL_SECONDS,
                "remaining_seconds_est": None, "near_expiry": False,
                "expired_est": False,
                "hint": f"尚无存档; 主人发一句微信即可刷新, 不用重扫"}
    age = max(0, int(now - saved_at))
    remaining = CONTEXT_TOKEN_TTL_SECONDS - age
    return {"saved": True, "saved_at": int(saved_at),
            "age_seconds": age,
            "expected_ttl_seconds": CONTEXT_TOKEN_TTL_SECONDS,
            "expires_at_est": int(saved_at) + CONTEXT_TOKEN_TTL_SECONDS,
            "remaining_seconds_est": remaining,
            "near_expiry": 0 <= remaining < CONTEXT_TOKEN_WARN_SECONDS,
            "expired_est": remaining < 0,
            "stale": bool(data.get("context_token_stale")),
            "hint": (f"临近/已过预计过期; 主人发一句微信即可刷新, "
                     "不用重扫") if remaining < CONTEXT_TOKEN_WARN_SECONDS
                    else "预计仍在有效期内 (4.5 小时为经验值)"}


def save_last_context(from_user, context_token, message_id=None,
                      saved_at=None):
    if not from_user or not context_token:
        return False
    entry = {
        "from_user_id": from_user,
        "context_token": context_token,
        "message_id": str(message_id) if message_id else None,
        "saved_at": int(saved_at or time.time()),
    }
    save_json(LAST_CONTEXT_FILE, entry, mode=0o600)
    # 新入站消息刷新回复配额 (补种旧存档 saved_at 为旧时间时不重置,
    # 防把已计数上下文清零绕过上限)
    if message_id and int(time.time()) - entry["saved_at"] < 600:
        reply_quota_reset(context_token, message_id)
    # 8: per-sender 存档, proactive-send --to 按发送者选目标
    try:
        archive = load_json(LAST_CONTEXTS_FILE) or {}
        if not isinstance(archive, dict):
            archive = {}
        archive[str(from_user)] = entry
        save_json(LAST_CONTEXTS_FILE, archive, mode=0o600)
    except Exception as e:
        log(f"last-contexts: archive failed err={e}")
    return True


def load_last_context(sender_id=None):
    if sender_id:
        archive = load_json(LAST_CONTEXTS_FILE) or {}
        entry = archive.get(str(sender_id)) if isinstance(archive, dict) else None
        if isinstance(entry, dict) and entry.get("context_token"):
            return entry
        legacy = load_json(LAST_CONTEXT_FILE) or {}
        if str(legacy.get("from_user_id")) == str(sender_id) \
                and legacy.get("context_token"):
            return legacy
        return None
    data = load_json(LAST_CONTEXT_FILE)
    if isinstance(data, dict) and data.get("context_token") \
            and data.get("from_user_id"):
        return data
    # 存档缺失 (如功能上线前收到的消息): 从 inbox 最新一条带
    # context_token 的记录补种存档, 之后 poll 会持续刷新。
    try:
        with open(INBOX_FILE, encoding="utf-8") as f:
            lines = [ln for ln in f if ln.strip()]
    except OSError:
        return None
    for line in reversed(lines):
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if rec.get("context_token") and rec.get("from_user_id"):
            save_last_context(rec["from_user_id"], rec["context_token"],
                              rec.get("message_id"),
                              saved_at=rec.get("received_at"))
            return load_json(LAST_CONTEXT_FILE)
    return None


# ---------- 陌生发送者登记 (小件 1, 借鉴 muse-vx-ilink) ----------
# 非白名单入站消息不回复、不进 inbox, 只登记到 unknown-senders.json
# (0600): 发送者 id (供主聊天人工批准时核对, 展示一律脱敏)、首次/
# 最近时间、合并计数、消息类型计数。不存正文。防刷屏: 同一发送者
# 合并计数, 登记上限 UNKNOWN_SENDERS_MAX 个, 超出淘汰最久未见者。
# 批准只能在主聊天经主人确认后由助手改白名单 (credentials 的
# ilink_user_id), 微信里绝不批准、绝不回复陌生人。

def _mask_sender_id(sender_id):
    s = str(sender_id or "")
    if len(s) <= 8:
        return (s[:2] + "***") if s else "(空)"
    return f"{s[:4]}***{s[-4:]}"


def _unknown_senders_locked(fn):
    fd = os.open(UNKNOWN_SENDERS_FILE + ".lock",
                 os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        data = load_json(UNKNOWN_SENDERS_FILE) or {}
        if not isinstance(data, dict) \
                or not isinstance(data.get("senders"), dict):
            data = {"senders": {}, "dropped_senders": 0}
        result, changed = fn(data)
        if changed:
            save_json(UNKNOWN_SENDERS_FILE, data, mode=0o600)
        return result
    finally:
        os.close(fd)


def record_unknown_sender(msg, now=None):
    """登记一条非白名单消息 (合并计数, 不存正文)。返回该发送者
    的脱敏摘要。登记失败抛异常由调用方记日志, 不影响 poll。"""
    now = int(now or time.time())
    sender_id = str(msg.get("from_user_id") or "")
    item_types = [str(i.get("type")) for i in msg.get("item_list") or []
                  if isinstance(i, dict)]

    def fn(data):
        senders = data["senders"]
        entry = senders.get(sender_id)
        if entry is None:
            entry = {"sender_id": sender_id,
                     "first_seen_at": now, "count": 0,
                     "item_type_counts": {}}
            senders[sender_id] = entry
        entry["count"] = int(entry.get("count") or 0) + 1
        entry["last_seen_at"] = now
        counts = entry.setdefault("item_type_counts", {})
        for t in item_types:
            counts[t] = int(counts.get(t) or 0) + 1
        # 上限防刷屏撑爆: 淘汰最久未见的 (刚登记的 last 最新, 不会被淘汰)
        while len(senders) > UNKNOWN_SENDERS_MAX:
            oldest = min(senders.values(),
                         key=lambda e: e.get("last_seen_at") or 0)
            senders.pop(str(oldest.get("sender_id")), None)
            data["dropped_senders"] = \
                int(data.get("dropped_senders") or 0) + 1
        return {"sender_masked": _mask_sender_id(sender_id),
                "count": entry["count"]}, True
    return _unknown_senders_locked(fn)


def unknown_senders_summary():
    """health/self-check 暴露的计数 (不含完整 id/正文)。"""
    data = load_json(UNKNOWN_SENDERS_FILE) or {}
    senders = data.get("senders") if isinstance(data, dict) else None
    if not isinstance(senders, dict):
        senders = {}
    return {
        "senders": len(senders),
        "messages": sum(int(e.get("count") or 0)
                        for e in senders.values()
                        if isinstance(e, dict)),
        "last_seen_at": max(
            (e.get("last_seen_at") or 0 for e in senders.values()
             if isinstance(e, dict)), default=None) or None,
        "dropped_senders": int(data.get("dropped_senders") or 0)
        if isinstance(data, dict) else 0,
    }


def cmd_unknown_senders(args):
    """查看陌生发送者登记 (默认脱敏)。批准流程: 主人在主聊天确认
    是本人新号后, 由助手把 credentials.json 的 ilink_user_id 改为
    该发送者 id (或重新扫码绑定); 微信里绝不批准陌生人。
    --clear-all: 审阅后清空登记。--full: 显示完整 id 供主聊天核对。"""
    if "--clear-all" in args:
        def _clear(data):
            n = len(data["senders"])
            data["senders"] = {}
            return n, True
        cleared = _unknown_senders_locked(_clear)
        print(json.dumps({"ok": True, "cleared": cleared},
                         ensure_ascii=False))
        return 0
    data = load_json(UNKNOWN_SENDERS_FILE) or {}
    senders = data.get("senders") if isinstance(data, dict) else {}
    if not isinstance(senders, dict):
        senders = {}
    full = "--full" in args
    rows = []
    for e in sorted(senders.values(),
                    key=lambda x: x.get("last_seen_at") or 0,
                    reverse=True):
        if not isinstance(e, dict):
            continue
        row = {"sender_masked": _mask_sender_id(e.get("sender_id")),
               "first_seen_at": e.get("first_seen_at"),
               "last_seen_at": e.get("last_seen_at"),
               "count": e.get("count"),
               "item_type_counts": e.get("item_type_counts") or {}}
        if full:
            row["sender_id"] = e.get("sender_id")
        rows.append(row)
    print(json.dumps({
        "ok": True,
        "summary": unknown_senders_summary(),
        "senders": rows,
        "approve_hint": ("批准只能在主聊天经主人确认后由助手改白名单"
                         " (whitelist-add <id> --approved-main-chat)"
                         " 或重新扫码绑定; 微信里绝不批准/回复陌生人。"
                         "审阅后可用 unknown-senders --clear-all 清空"),
    }, ensure_ascii=False))
    return 0



# ---------- 中优先级 6/8/9/11: 死信/白名单/确认流/队列 ----------
# 只借机制。死信/白名单/确认文件均 0600; 隐私模式内容绝不入死信;
# 白名单增删只能主聊天批准 (--approved-main-chat), 微信绝不批准。

DEAD_LETTER_MAX = 200
BACKLOG_DEAD_LETTER_SECONDS = 1800  # 未处理超 30 分钟入死信
CONFIRM_TTL_SECONDS = 300


def _locked_json(path, default, fn):
    fd = os.open(path + ".lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        data = load_json(path)
        if not isinstance(data, type(default)):
            data = json.loads(json.dumps(default))
        result, changed = fn(data)
        if changed:
            save_json(path, data, mode=0o600)
        return result
    finally:
        os.close(fd)


# ---------- iLink 单条入站回复配额保护 (2026-12-14 借鉴教程) ----------
# 教程称每条用户消息最多回 10 条, 第 11 条 ret=-2 prepare failed。
# 本地按 context_token 哈希计数同一入站上下文的出站条数 (不存 token
# 原文): 非必要系统消息 (ack/心跳/审批提醒/积压说明/进度) 计数>=7
# 时抑制让位正式回复; 正式回复到 10 停下并记 last_blocked 供 health/
# 主聊天说明, 等主人新消息 (save_last_context 新 message_id) 刷新。
# 主动推送 (proactive, 无入站上下文) 豁免不误伤; 心跳/审批/提醒等
# 经 proactive 通道但带明确 source 的按其类别计数。
REPLY_QUOTA_LIMIT = 10
REPLY_QUOTA_NONESSENTIAL_AT = 7
REPLY_QUOTA_NONESSENTIAL_SOURCES = {
    "ack", "heartbeat", "approval-remind", "backlog", "task-progress",
    "confirm-expire", "alert", "minutes",
}
REPLY_QUOTA_EXEMPT_SOURCES = {"proactive", "proactive-notoken",
                              "bind-welcome"}


def _reply_quota_key(context_token):
    if not context_token:
        return None
    return hashlib.sha256(str(context_token).encode()).hexdigest()[:16]


def _reply_quota_locked(fn):
    return _locked_json(REPLY_QUOTA_FILE, {"contexts": {}}, fn)


def reply_quota_reset(context_token, message_id=None):
    """新入站消息刷新配额: 同 token 复用时清零计数。"""
    key = _reply_quota_key(context_token)
    if not key:
        return
    def fn(data):
        ctxs = data.setdefault("contexts", {})
        old = ctxs.get(key) or {}
        if message_id and str(old.get("inbound_id")) == str(message_id):
            return False, False
        ctxs[key] = {"count": 0, "inbound_id": str(message_id) if message_id else None,
                     "updated_at": int(time.time()), "last_blocked_at": None,
                     "last_blocked_source": None}
        # 只保留最近 20 个上下文防文件膨胀
        if len(ctxs) > 20:
            for k in sorted(ctxs, key=lambda k: ctxs[k].get("updated_at") or 0)[:-20]:
                ctxs.pop(k, None)
        return True, True
    try:
        _reply_quota_locked(fn)
    except Exception as e:
        log(f"reply-quota: reset failed err={e}")


def reply_quota_reserve(context_token, source):
    """发送前预留一条配额。返回 (allowed, count, reason)。
    豁免/无 token 直接放行不计数; 失败时调用方 refund。"""
    if source in REPLY_QUOTA_EXEMPT_SOURCES:
        return True, None, "exempt"
    key = _reply_quota_key(context_token)
    if not key:
        return True, None, "no_context"
    nonessential = source in REPLY_QUOTA_NONESSENTIAL_SOURCES
    def fn(data):
        ctxs = data.setdefault("contexts", {})
        ent = ctxs.setdefault(key, {"count": 0, "updated_at": int(time.time())})
        count = int(ent.get("count") or 0)
        limit = (REPLY_QUOTA_NONESSENTIAL_AT if nonessential
                 else REPLY_QUOTA_LIMIT)
        if count >= limit:
            ent["last_blocked_at"] = int(time.time())
            ent["last_blocked_source"] = source
            ent["updated_at"] = int(time.time())
            return (False, count, "nonessential_suppressed" if nonessential
                    else "quota_exhausted"), True
        ent["count"] = count + 1
        ent["updated_at"] = int(time.time())
        return (True, count + 1, "ok"), True
    try:
        return _reply_quota_locked(fn)
    except Exception as e:
        log(f"reply-quota: reserve failed err={e}, allowing send")
        return True, None, "error_allow"


def reply_quota_refund(context_token, source):
    if source in REPLY_QUOTA_EXEMPT_SOURCES:
        return
    key = _reply_quota_key(context_token)
    if not key:
        return
    def fn(data):
        ent = (data.get("contexts") or {}).get(key)
        if ent and int(ent.get("count") or 0) > 0:
            ent["count"] = int(ent["count"]) - 1
            ent["updated_at"] = int(time.time())
            return True, True
        return False, False
    try:
        _reply_quota_locked(fn)
    except Exception:
        pass


def reply_quota_remaining(context_token, source="send"):
    if source in REPLY_QUOTA_EXEMPT_SOURCES:
        return None
    key = _reply_quota_key(context_token)
    if not key:
        return None
    data = load_json(REPLY_QUOTA_FILE) or {}
    ent = (data.get("contexts") or {}).get(key) or {}
    return max(0, REPLY_QUOTA_LIMIT - int(ent.get("count") or 0))


def reply_quota_summary(now=None):
    now = now or time.time()
    data = load_json(REPLY_QUOTA_FILE) or {}
    ctxs = data.get("contexts") or {}
    if not ctxs:
        return {"limit": REPLY_QUOTA_LIMIT, "contexts": 0,
                "max_count": 0, "last_blocked_at": None,
                "blocked_recently": False}
    latest = max(ctxs.values(), key=lambda e: e.get("updated_at") or 0)
    blocked = [e.get("last_blocked_at") for e in ctxs.values()
               if e.get("last_blocked_at")]
    last_blocked = max(blocked) if blocked else None
    return {"limit": REPLY_QUOTA_LIMIT, "contexts": len(ctxs),
            "max_count": max(int(e.get("count") or 0) for e in ctxs.values()),
            "latest_count": int(latest.get("count") or 0),
            "last_blocked_at": last_blocked,
            "blocked_recently": bool(last_blocked
                                     and now - last_blocked < 3600)}



def dead_letter_add(kind="text", source="send", reason="send_failed",
                    text=None, path=None, batch_ids=None, error=None,
                    message_id=None, replayable=True, now=None):
    """最终失败入死信 (0600, 元信息+摘要+可重放正文截断 4000 字)。
    隐私模式不入; 同 message_id+reason 的积压死信去重。失败不抛。"""
    try:
        if privacy_mode_on() and not _outbox_privacy_exempt:
            return None
    except Exception:
        pass
    now = int(now or time.time())
    summary = (text or path or "")[:200]
    def fn(data):
        entries = data.setdefault("entries", [])
        if message_id and any(e.get("message_id") == str(message_id)
                              and e.get("reason") == reason
                              and e.get("status") == "pending"
                              for e in entries):
            return None, False
        entry = {
            "id": f"dl-{now}-{secrets.token_hex(3)}",
            "kind": kind, "source": source, "reason": reason,
            "status": "pending", "created_at": now,
            "summary": summary,
            "text": (text or "")[:4000] or None,
            "path": path,
            "batch_ids": [str(b) for b in (batch_ids or [])],
            "message_id": str(message_id) if message_id else None,
            "error": str(error)[:300] if error else None,
            "replayable": bool(replayable and (text or message_id)),
            "replay_attempts": 0,
        }
        entries.append(entry)
        del entries[:-DEAD_LETTER_MAX]
        return entry, True
    try:
        entry = _locked_json(DEAD_LETTER_FILE, {"entries": []}, fn)
        if entry:
            log(f"dead-letter: added id={entry['id']} reason={reason} "
                f"source={source}")
        return entry
    except Exception as e:
        log(f"dead-letter: add failed err={e}")
        return None


def dead_letter_list(status="pending"):
    data = load_json(DEAD_LETTER_FILE) or {}
    entries = data.get("entries") if isinstance(data, dict) else []
    rows = [e for e in (entries or []) if isinstance(e, dict)]
    if status:
        rows = [e for e in rows if e.get("status") == status]
    return sorted(rows, key=lambda e: e.get("created_at") or 0)


def dead_letter_summary():
    rows = dead_letter_list(status=None)
    return {"pending": sum(1 for e in rows if e.get("status") == "pending"),
            "total": len(rows),
            "oldest_pending_at": min(
                (e.get("created_at") or 0 for e in rows
                 if e.get("status") == "pending"), default=None) or None}


def dead_letter_sweep_backlog(now=None):
    """积压超时 (未处理 >30 分钟) 入死信, 去重; 隐私占位不入正文。"""
    now = now or time.time()
    processed = _processed_ids()
    added = 0
    for line in _read_lines(INBOX_FILE):
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        mid = str(rec.get("message_id"))
        if mid in processed or rec.get("privacy"):
            continue
        if now - (rec.get("received_at") or now) > BACKLOG_DEAD_LETTER_SECONDS:
            if dead_letter_add(kind="inbound", source="backlog",
                               reason="backlog_timeout",
                               text=(rec.get("text") or "")[:500],
                               message_id=mid, now=int(now)):
                added += 1
    return added


def _dead_letter_set(entry_id, **fields):
    def fn(data):
        for e in data.get("entries") or []:
            if e.get("id") == entry_id:
                e.update(fields)
                return dict(e), True
        return None, False
    return _locked_json(DEAD_LETTER_FILE, {"entries": []}, fn)


def dead_letter_replay(index=None, entry_id=None):
    """确认后重放一条死信。出站文本走发送账本幂等键 dead-letter:<id>,
    已重放成功的不再发; 入站积压重放=清认领让 worker 重新认领。"""
    rows = dead_letter_list()
    entry = None
    if entry_id:
        entry = next((e for e in rows if e.get("id") == entry_id), None)
    elif index and 1 <= index <= len(rows):
        entry = rows[index - 1]
    if not entry:
        return {"ok": False, "error": "死信不存在或已处理"}
    if not entry.get("replayable"):
        return {"ok": False, "error": "这条死信只有元信息, 不能自动重放, "
                                      "请手动补发"}
    _dead_letter_set(entry["id"], status="replaying",
                     replay_attempts=int(entry.get("replay_attempts") or 0) + 1,
                     last_replay_at=int(time.time()))
    if entry.get("kind") == "inbound" and entry.get("message_id"):
        claim = os.path.join(CLAIMS_DIR, str(entry["message_id"]))
        try:
            os.utime(claim, (0, 0))  # 认领失效, worker 可接管
        except OSError:
            pass
        _dead_letter_set(entry["id"], status="replayed",
                         replayed_at=int(time.time()))
        return {"ok": True, "replayed": entry["id"], "kind": "inbound",
                "note": "已放行重新认领, worker 下一轮会处理"}
    ctx = load_last_context()
    c = creds()
    if not ctx or not c or not c.get("bot_token"):
        _dead_letter_set(entry["id"], status="pending")
        return {"ok": False, "error": "无可用 context_token 存档, "
                                      "先发一句微信刷新再重放"}
    result = send_text_with(
        c["bot_token"], api_base(c), ctx["from_user_id"], entry["text"],
        ctx["context_token"], source="dead-letter-replay",
        idempotency_key=f"dead-letter:{entry['id']}")
    if result.get("ok"):
        _dead_letter_set(entry["id"], status="replayed",
                         replayed_at=int(time.time()))
        return {"ok": True, "replayed": entry["id"], **result}
    _dead_letter_set(entry["id"], status="pending",
                     error=str(result.get("error") or result.get("errmsg"))[:300])
    return {"ok": False, "error": result.get("error") or result.get("errmsg"),
            "note": "重放仍失败, 死信保留待再次确认重放"}


def _confirm_set(kind, ref):
    def fn(data):
        data[kind] = {"ref": ref, "created_at": int(time.time()),
                      "expires_at": int(time.time()) + CONFIRM_TTL_SECONDS}
        return True, True
    return _locked_json(PENDING_CONFIRM_FILE, {}, fn)


def _confirm_take(kind):
    def fn(data):
        item = data.pop(kind, None)
        if not item or time.time() > (item.get("expires_at") or 0):
            return None, bool(item)
        return item.get("ref"), True
    return _locked_json(PENDING_CONFIRM_FILE, {}, fn)


def _quick_dead_letter_text():
    rows = dead_letter_list()
    if not rows:
        return "主人，死信队列是空的，没有发送失败积压。"
    lines = [f"主人，死信队列有 {len(rows)} 条（待处理）："]
    for n, e in enumerate(rows[-10:], max(1, len(rows) - 9)):
        when = time.strftime("%m-%d %H:%M",
                             time.localtime(e.get("created_at") or 0))
        lines.append(f"{n}. [{e.get('reason')}] {when} "
                     f"{(e.get('summary') or '')[:60]}")
    lines.append("重放发 `重放死信 序号`，我会先跟你确认再发，"
                 "不会重复发送。")
    return "\n\n".join(lines)


def _quick_dead_letter_replay_ask(index):
    rows = dead_letter_list()
    if not (1 <= index <= len(rows)):
        return "主人，这个序号不在死信列表里，发 `死信` 看最新列表。"
    e = rows[index - 1]
    if not e.get("replayable"):
        return "主人，这条死信只有元信息、没有可重放正文，没法自动重发。"
    _confirm_set("dead_letter_replay", e["id"])
    return (f"主人，确认重放这条吗？\n\n> {(e.get('summary') or '')[:120]}"
            "\n\n回 `确认重放` 我就发（5 分钟内有效，账本防重复）；"
            "回 `取消` 放弃，不回也不会发。")


def _quick_dead_letter_replay_confirm():
    ref = _confirm_take("dead_letter_replay")
    if not ref:
        return "主人，没有待确认的重放（可能已过期），先发 `重放死信 序号`。"
    result = dead_letter_replay(entry_id=ref)
    if result.get("ok"):
        return "主人，死信已重放成功。"
    return f"主人，重放没成功：{result.get('error')}。死信还留着，可稍后再试。"


# ----- 8 多发送者白名单 -----
def owner_sender_id():
    c = creds() or {}
    return str(c.get("ilink_user_id")) if c.get("ilink_user_id") else None


def allowed_senders():
    """默认只有绑定主人; allowed-senders.json 里的经主聊天批准者追加。"""
    result = []
    owner = owner_sender_id()
    if owner:
        result.append(owner)
    data = load_json(ALLOWED_SENDERS_FILE) or {}
    for sid in (data.get("senders") or []) if isinstance(data, dict) else []:
        if sid and str(sid) not in result:
            result.append(str(sid))
    return result


def cmd_whitelist(action, args):
    approved = "--approved-main-chat" in args
    ids = [a for a in args if not a.startswith("--")]
    if action == "list":
        owner = owner_sender_id()
        rows = [{"sender_masked": _mask_sender_id(s),
                 "is_owner": s == owner} for s in allowed_senders()]
        print(json.dumps({"ok": True, "senders": rows,
                          "note": "增删只能主聊天批准后用 "
                                  "whitelist-add/remove "
                                  "--approved-main-chat; 微信绝不批准"},
                         ensure_ascii=False))
        return 0
    if not approved:
        print(json.dumps({"ok": False, "error":
                          "拒绝: 白名单增删必须经主聊天批准并带 "
                          "--approved-main-chat; 微信里绝不批准"},
                         ensure_ascii=False))
        return 1
    if not ids:
        print(json.dumps({"ok": False, "error": "missing sender id"},
                         ensure_ascii=False))
        return 1
    sid = ids[0]
    if action == "remove" and sid == owner_sender_id():
        print(json.dumps({"ok": False, "error": "不能移除绑定主人"},
                         ensure_ascii=False))
        return 1
    def fn(data):
        senders = [str(x) for x in (data.get("senders") or [])]
        if action == "add" and sid not in senders:
            senders.append(sid)
        if action == "remove":
            senders = [x for x in senders if x != sid]
        data["senders"] = senders
        data["updated_at"] = int(time.time())
        return senders, True
    senders = _locked_json(ALLOWED_SENDERS_FILE, {"senders": []}, fn)
    print(json.dumps({"ok": True, "action": action,
                      "sender_masked": _mask_sender_id(sid),
                      "extra_senders": len(senders)}, ensure_ascii=False))
    return 0


def resolve_to_user(context_token, default=None):
    """按 context_token 在 per-sender 存档里找收件人 (多发送者回复
    发回原发送者); 找不到回退主人。不打印 token。"""
    if context_token:
        archive = load_json(LAST_CONTEXTS_FILE) or {}
        if isinstance(archive, dict):
            for sid, entry in archive.items():
                if isinstance(entry, dict) and \
                        entry.get("context_token") == context_token:
                    return sid
    return default or owner_sender_id()


# ----- 11 队列 -----
def queue_status():
    entries = load_json(ACTIVE_BATCHES_FILE) or []
    batches = [e for e in entries if isinstance(e, dict)] \
        if isinstance(entries, list) else []
    unprocessed = _unprocessed_ids()
    try:
        active = task_list()
    except Exception:
        active = []
    return {"queued_batches": len(batches),
            "batch_message_ids": [e.get("message_ids") or []
                                  for e in batches],
            "unprocessed": len(unprocessed),
            "active_tasks": [{"message_id": t.get("message_id"),
                              "description": t.get("description"),
                              "progress": t.get("progress"),
                              "percent": t.get("percent"),
                              "stage": t.get("stage")} for t in active],
            "dead_letter_pending": dead_letter_summary()["pending"]}


def _quick_queue_text():
    q = queue_status()
    lines = ["主人，现在的队列：", "",
             "| 项目 | 数量 |", "| --- | --- |",
             f"| 排队批次 | {q['queued_batches']} |",
             f"| 未处理消息 | {q['unprocessed']} |",
             f"| 进行中任务 | {len(q['active_tasks'])} |",
             f"| 死信待处理 | {q['dead_letter_pending']} |"]
    for t in q["active_tasks"]:
        pct = f" {t['percent']}%" if t.get("percent") is not None else ""
        lines += ["", f"- {t.get('description', '')}{pct}"
                      f"（{t.get('progress', '')}）"]
    return "\n".join(lines)


# ---------- 发件记录 (优化 3) + 长任务登记 (优化 2) ----------

# 第三轮第三梯队 35: 隐私开/关确认回复豁免 outbox 脱敏的临时标志
# (poll 单线程, handle_quick_command 发送前后置位/复位)。
_outbox_privacy_exempt = False

# ---------- 高优先级五项 (2026-12-13 借鉴同类仓库, 只借机制) ----------
# 2) 文件索引找回 3) Agent 积压反向告警 4) 发送正文守卫
# 5) doctor 一键验收 (见 smoke/preflight 后)。Markdown 渲染实测
# 安卓实测 Markdown: 列表/表格/代码块/行内代码/引用有效,
# 标题/加粗/斜体无视觉效果不要依赖; iOS 未验证, 不要堆砌。

_SEND_GUARD_FLAG_RE = re.compile(
    r"(?:^|\s)--(message-id|context-token|key|force|idle|cap)"
    r"(?:=|\s|$)")
_SEND_GUARD_TOKEN_LABEL_RE = re.compile(
    r"(?i)(context_token|bot_token)\s*[:=]\s*\S{8,}")
_SEND_GUARD_BARE_TOKEN_RE = re.compile(r"^[A-Za-z0-9_\-+/=]{40,}$")


def validate_outbound_text(text, source="send"):
    """发送正文守卫: 空正文/参数滑入/token 形态直接拒绝。
    只拦明确形态: 正文以 -- 开头、含桥接参数标志串、带
    context_token=/bot_token= 标签值、或整条就是一串长 token。
    正常代码/链接/讨论参数名 (无 -- 前缀) 不误拦。返回拒绝
    原因或 None; 拒绝记审计 (不记正文/token)。"""
    reason = None
    if text is None or not str(text).strip():
        reason = "empty text"
    else:
        t = str(text).strip()
        if t.startswith("--"):
            reason = "text starts with -- (参数滑入?)"
        elif _SEND_GUARD_FLAG_RE.search(t):
            reason = "text contains bridge flag (参数滑入?)"
        elif _SEND_GUARD_TOKEN_LABEL_RE.search(t):
            reason = "text contains token label value"
        elif _SEND_GUARD_BARE_TOKEN_RE.match(t):
            reason = "text looks like a bare token"
    if reason:
        try:
            delivery_audit("send_guard_reject", source=source,
                           reason=reason)
        except Exception:
            pass
        log(f"send-guard: rejected source={source} reason={reason}")
    return reason


def _file_index_locked(fn):
    fd = os.open(FILE_INDEX_FILE + ".lock",
                 os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        data = load_json(FILE_INDEX_FILE)
        items = data if isinstance(data, list) else []
        result, changed = fn(items)
        if changed:
            items.sort(key=lambda i: i.get("at") or 0, reverse=True)
            del items[FILE_INDEX_MAX:]
            save_json(FILE_INDEX_FILE, items, mode=0o600)
        return result
    finally:
        os.close(fd)


def load_file_index():
    data = load_json(FILE_INDEX_FILE)
    return data if isinstance(data, list) else []


def register_file_index(path, direction, name=None, kind=None,
                        now=None):
    """登记入站/出站媒体文件供「找文件」找回。隐私模式不登记。
    按 path+direction 去重更新时间。失败只记日志返回 False。"""
    if not path:
        return False
    try:
        if privacy_mode_on():
            return False
    except Exception:
        pass
    now = int(now or time.time())
    try:
        size = os.path.getsize(path) if os.path.isfile(path) else None
    except OSError:
        size = None

    def fn(items):
        for item in items:
            if isinstance(item, dict) and item.get("path") == path \
                    and item.get("direction") == direction:
                item["at"] = now
                if name:
                    item["name"] = name
                if size is not None:
                    item["size"] = size
                return True, True
        items.append({
            "name": name or os.path.basename(str(path)),
            "path": path, "direction": direction,
            "kind": kind, "size": size, "at": now})
        return True, True

    try:
        return _file_index_locked(fn)
    except Exception as e:
        log(f"file-index: register failed err={e}")
        return False


def register_attachments_file_index(attachments, now=None):
    added = 0
    for att in attachments or []:
        if att.get("path") and register_file_index(
                att["path"], "in", name=att.get("file_name"),
                kind=att.get("type"), now=now):
            added += 1
    return added


def file_index_backfill():
    """从 inbox 附件/outbox 路径回填历史文件 (隐私条目无路径,
    天然不入)。只补缺失, 返回回填条数。"""
    known = {(i.get("path"), i.get("direction"))
             for i in load_file_index() if isinstance(i, dict)}
    added = 0
    for line in _read_lines(INBOX_FILE):
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if rec.get("privacy"):
            continue
        for att in rec.get("attachments") or []:
            p = att.get("path")
            if p and (p, "in") not in known and register_file_index(
                    p, "in", name=att.get("file_name"),
                    kind=att.get("type"),
                    now=int(rec.get("received_at") or time.time())):
                known.add((p, "in"))
                added += 1
    for line in _read_lines(OUTBOX_FILE):
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        p = rec.get("path")
        if p and rec.get("ok") and not rec.get("privacy") \
                and (p, "out") not in known and register_file_index(
                    p, "out", kind=rec.get("kind"),
                    now=int(rec.get("sent_at") or time.time())):
            known.add((p, "out"))
            added += 1
    return added


def search_file_index(keyword, limit=10):
    """按文件名/路径不区分大小写匹配, 最近优先, 只回仍存在文件。"""
    try:
        file_index_backfill()
    except Exception as e:
        log(f"file-index: backfill failed err={e}")
    kw = str(keyword or "").strip().lower()
    items = [i for i in load_file_index()
             if isinstance(i, dict) and i.get("path")
             and os.path.isfile(i["path"])
             and (not kw or kw in str(i.get("name", "")).lower()
                  or kw in str(i["path"]).lower())]
    items.sort(key=lambda i: i.get("at") or 0, reverse=True)
    return items[:limit]


def _fmt_file_size(size):
    if size is None:
        return "大小不明"
    if size >= 1024 * 1024:
        return f"{size / 1024 / 1024:.1f} MB"
    if size >= 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size} B"


def _quick_find_file_text(keyword):
    keyword = str(keyword or "").strip()
    if not keyword:
        return ("主人，格式是『找文件 关键词』，比如『找文件 报告』，"
                "我列出匹配文件，再回『再发文件 序号』重发。")
    items = search_file_index(keyword)
    if not items:
        return (f"主人，没找到名字里带『{keyword}』的文件。"
                "换个关键词试试，或先发个文件给我登记。")
    try:
        save_json(FILE_INDEX_SEARCH_FILE, {
            "keyword": keyword, "at": int(time.time()),
            "paths": [i["path"] for i in items]}, mode=0o600)
    except Exception as e:
        log(f"file-index: save search failed err={e}")
    lines = [f"主人，找到 {len(items)} 个带『{keyword}』的文件"
             "（最近在前）："]
    for n, item in enumerate(items, 1):
        ts = item.get("at")
        stamp = ""
        if ts:
            try:
                dt = datetime.fromtimestamp(ts, SHANGHAI_TZ)
                stamp = f"{dt.month}月{dt.day}日 {dt:%H:%M} "
            except Exception:
                stamp = ""
        direction = "你发的" if item.get("direction") == "in" else "我发的"
        lines.append(f"{n}. {item.get('name')}\n"
                     f"   {direction} · {stamp}"
                     f"{_fmt_file_size(item.get('size'))}")
    lines.append("回 `再发文件 序号` 我就重发，比如 `再发文件 1`。")
    return "\n\n".join(lines)


def _resend_file_path(index):
    data = load_json(FILE_INDEX_SEARCH_FILE) or {}
    paths = data.get("paths") or []
    if 1 <= index <= len(paths):
        return paths[index - 1]
    return None


def agent_backlog_info(now=None):
    """Agent 积压: 桥活着但没人处理。未处理消息最老等待超
    阈值且无活跃认领/活跃批次时成立。与自检卡住检测区分:
    自检看孤儿认领/心跳, 这里看无人认领的滞留。"""
    now = now or time.time()
    processed = _processed_ids()
    unprocessed = []
    for line in _read_lines(INBOX_FILE):
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if str(rec.get("message_id")) not in processed:
            unprocessed.append(rec)
    if not unprocessed:
        return {"backlog": False, "unprocessed": 0,
                "oldest_wait_seconds": None, "active_claim": False}
    oldest = min((r.get("received_at") or now) for r in unprocessed)
    oldest_wait = int(now - oldest)
    active_claim = False
    for rec in unprocessed:
        claim = os.path.join(CLAIMS_DIR, str(rec.get("message_id")))
        try:
            if now - os.path.getmtime(claim) <= CLAIM_STALE_SECONDS:
                active_claim = True
                break
        except OSError:
            continue
    if not active_claim:
        entries = load_json(ACTIVE_BATCHES_FILE) or []
        if isinstance(entries, list):
            for e in entries:
                if isinstance(e, dict) and now - float(
                        e.get("claimed_at") or 0) <= CLAIM_STALE_SECONDS:
                    active_claim = True
                    break
    return {
        # 2026-12-14: 活跃认领只抑制 5-10 分钟窗口; 超 10 分钟仍未处理
        # 说明认领者已死/被拦截, 必须告警 (今早积压被 active_claim 抑制漏报)
        "backlog": bool(oldest_wait > BACKLOG_ALERT_SECONDS
                        and (not active_claim
                             or oldest_wait > 2 * BACKLOG_ALERT_SECONDS)),
        "unprocessed": len(unprocessed),
        "oldest_wait_seconds": oldest_wait,
        "active_claim": active_claim,
        "threshold_seconds": BACKLOG_ALERT_SECONDS,
    }



def record_outbox(kind, ok, text=None, path=None, size=None, source="send",
                  context_token=None, attempts=None, error=None, extra=None):
    """把一次发送的最终结果追加到 outbox.jsonl。只记哈希前缀关联会话,
    不存 context_token 原文。记录失败绝不影响发送本身。"""
    entry = {
        "sent_at": int(time.time()),
        "kind": kind,
        "source": source,
        "ok": bool(ok),
    }
    # 第三轮第三梯队 35 隐私模式: 开启时回复内容不进 outbox 流水,
    # 只记时间/类型/方向占位 (路径/错误/extra 里的链接一并去掉,
    # 防文件名和直链泄漏)。隐私开/关确认本身可记流水, 由
    # handle_quick_command 临时置 _outbox_privacy_exempt 豁免。
    if not _outbox_privacy_exempt and privacy_mode_on():
        entry["text"] = "[隐私模式回复]"
        entry["privacy"] = True
        text = path = error = extra = None
    if text is not None:
        entry["text"] = text
    if path is not None:
        entry["path"] = path
    if size is not None:
        entry["size"] = size
    if attempts is not None:
        entry["attempts"] = attempts
    if error:
        entry["error"] = str(error)[:300]
    if context_token:
        entry["context_hash"] = hashlib.sha256(
            str(context_token).encode()).hexdigest()[:12]
    if extra:
        entry.update(extra)
    # 引用缓存: 出站成功且带服务端 message_id 时登记原文映射,
    # 主人引用我的回复时可解析; 隐私模式 text 已脱敏, put 内再把关
    if ok and text and extra and extra.get("server_message_ids"):
        for _mid in extra["server_message_ids"]:
            quote_cache_put(_mid, text,
                            [path] if path else None, direction="out")
    if ok and path and kind in ("image", "file", "video", "voice"):
        register_file_index(path, "out", kind=kind)
    try:
        # 共享锁: 与 cleanup 重写 outbox 时的独占锁互斥 (优化 7),
        # 防止清理换文件瞬间追加的记录写进旧文件丢失。
        lock_fd = os.open(OUTBOX_FILE + ".lock",
                          os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_SH)
            fd = os.open(OUTBOX_FILE,
                         os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            try:
                os.fchmod(fd, 0o600)
                os.write(fd, (json.dumps(entry, ensure_ascii=False)
                              + "\n").encode())
            finally:
                os.close(fd)
        finally:
            os.close(lock_fd)
    except OSError as e:
        log(f"outbox: record failed err={e}")


# ---------- 可靠性三项 (2026-12-13 借鉴 muse-vx-ilink) ----------
# 1) 投递回声确认+静默丢弃识别 2) 主动推送去 token 重试(见
# cmd_proactive_send) 3) 引用回复缓存解析。审计/缓存只记元信息与
# 文本摘要, 绝不记 bot_token/context_token; 隐私模式消息不入引用
# 缓存 (调用方与本层双重把关)。

def _append_jsonl_0600(path, entry):
    lock_fd = os.open(path + ".lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.fchmod(fd, 0o600)
            os.write(fd, (json.dumps(entry, ensure_ascii=False)
                          + "\n").encode())
        finally:
            os.close(fd)
    finally:
        os.close(lock_fd)


def delivery_audit(event, **fields):
    """投递审计: confirmed/no_echo/silent_drop。只记 id/时间/来源,
    不记正文与任何 token。失败绝不影响发送本身。"""
    entry = {"at": int(time.time()), "event": event}
    entry.update({k: v for k, v in fields.items() if v is not None})
    try:
        _append_jsonl_0600(DELIVERY_AUDIT_FILE, entry)
    except OSError as e:
        log(f"delivery: audit failed err={e}")


def _delivery_locked(fn):
    fd = os.open(DELIVERY_PENDING_FILE + ".lock",
                 os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        data = load_json(DELIVERY_PENDING_FILE) or {}
        if not isinstance(data, dict):
            data = {}
        result, changed = fn(data)
        if changed:
            save_json(DELIVERY_PENDING_FILE, data, mode=0o600)
        return result
    finally:
        os.close(fd)


def _text_hash(text):
    return hashlib.sha256((text or "").strip().encode()).hexdigest()[:16]


def extract_server_message_id(resp):
    """从 sendmessage 响应提取服务端 message_id (含嵌套形态)。"""
    if not isinstance(resp, dict):
        return None
    for key in ("message_id", "msg_id", "server_msg_id", "svr_id"):
        if resp.get(key) not in (None, "", 0):
            return str(resp[key])
    data = resp.get("data")
    if isinstance(data, dict):
        return extract_server_message_id(data)
    return None


def delivery_register(client_id, message_id, kind="text", source="send",
                      text=None, batch_ids=None, now=None):
    """发送成功后登记待回声确认。text 只存哈希供回声文本匹配。"""
    if not client_id and not message_id:
        return False
    key = str(client_id or message_id)
    entry = {"client_id": str(client_id) if client_id else None,
             "message_id": str(message_id) if message_id else None,
             "kind": kind, "source": source,
             "sent_at": int(now or time.time()),
             "text_hash": _text_hash(text) if text else None,
             "batch_ids": [str(b) for b in (batch_ids or [])]}
    def fn(data):
        data[key] = entry
        return True, True
    try:
        return _delivery_locked(fn)
    except Exception as e:
        log(f"delivery: register failed err={e}")
        return False


def delivery_confirm_echo(msg, now=None):
    """poll 收到机器人自己消息 (message_type=2) 时匹配待确认投递。
    匹配顺序: client_id -> message_id -> 文本哈希 (仅唯一候选时)。
    命中清除 pending 并记 confirmed 审计; 未命中返回 False。"""
    if not isinstance(msg, dict):
        return False
    echo_client = msg.get("client_id")
    echo_mid = msg.get("message_id")
    echo_hash = _text_hash(extract_text(msg)) if extract_text(msg) else None
    def fn(data):
        hit = None
        for key, e in data.items():
            if echo_client and e.get("client_id") == str(echo_client):
                hit = key; break
            if echo_mid and e.get("message_id") == str(echo_mid):
                hit = key; break
        if hit is None and echo_hash:
            cands = [k for k, e in data.items()
                     if e.get("text_hash") == echo_hash]
            if len(cands) == 1:
                hit = cands[0]
        if hit is None:
            return None, False
        return data.pop(hit), True
    try:
        entry = _delivery_locked(fn)
    except Exception as e:
        log(f"delivery: echo confirm failed err={e}")
        return False
    if entry:
        delivery_audit("confirmed", client_id=entry.get("client_id"),
                       message_id=entry.get("message_id"),
                       source=entry.get("source"),
                       waited_seconds=int((now or time.time())
                                          - entry.get("sent_at", 0)))
        return True
    return False


def delivery_sweep(now=None):
    """超 120 秒无回声的 pending 记 no_echo 审计并清除 (只审计
    不重发: 可能已送达只是回声没回来, 重发会重复)。返回条数。"""
    now = now or time.time()
    def fn(data):
        expired = [e for e in data.values()
                   if now - (e.get("sent_at") or 0)
                   > DELIVERY_ECHO_TIMEOUT_SECONDS]
        for e in expired:
            data.pop(str(e.get("client_id") or e.get("message_id")), None)
        return expired, bool(expired)
    try:
        expired = _delivery_locked(fn)
    except Exception as e:
        log(f"delivery: sweep failed err={e}")
        return 0
    for e in expired:
        delivery_audit("no_echo", client_id=e.get("client_id"),
                       message_id=e.get("message_id"),
                       source=e.get("source"), kind=e.get("kind"),
                       waited_seconds=int(now - (e.get("sent_at") or now)))
    return len(expired)


def delivery_stats(now=None):
    """近 24h 投递审计计数 + 当前 pending (含已超时的待审计数)。"""
    now = now or time.time()
    day_ago = now - 86400
    counts = {"confirmed_24h": 0, "no_echo_24h": 0,
              "silent_drop_24h": 0}
    for line in _read_lines(DELIVERY_AUDIT_FILE):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if (e.get("at") or 0) >= day_ago and e.get("event") in (
                "confirmed", "no_echo", "silent_drop"):
            counts[e["event"] + "_24h"] += 1
    pending = load_json(DELIVERY_PENDING_FILE) or {}
    if not isinstance(pending, dict):
        pending = {}
    overdue = sum(1 for e in pending.values()
                  if now - (e.get("sent_at") or 0)
                  > DELIVERY_ECHO_TIMEOUT_SECONDS)
    counts["pending"] = len(pending)
    counts["pending_overdue"] = overdue
    return counts


def delivery_anomaly(dstats, no_echo_total=None):
    """投递异常判定 (2026-12-13 校准): iLink 实测从不回送机器人
    自己的消息 (confirmed 恒 0、每条都 no_echo, 但主人实际都收到),
    无回声本身不构成漏回证据, 堆到多少条都不报。只有回声机制被
    证实工作过 (confirmed>=1) 却多条无回声, 或静默丢弃 >=3,
    才算异常。no_echo_total 可含 pending_overdue。"""
    if no_echo_total is None:
        no_echo_total = dstats.get("no_echo_24h") or 0
    return (dstats.get("silent_drop_24h") or 0) >= 3 or (
        no_echo_total >= 5
        and (dstats.get("confirmed_24h") or 0) >= 1)


def is_context_token_failure(result):
    """context_token 失效的明确失败签名 (借鉴 muse-vx-ilink 实测):
    ret/errcode=-2, 或 errmsg 含 prepare failed / context_token 相关
    失效措辞。只认明确签名, 其他失败不触发去 token 重试防重复。"""
    if not isinstance(result, dict) or result.get("ok"):
        return False
    if result.get("ret") == -2 or result.get("errcode") == -2:
        return True
    blob = " ".join(str(result.get(k) or "")
                    for k in ("errmsg", "error")).lower()
    return ("prepare failed" in blob
            or ("context_token" in blob and any(
                w in blob for w in ("expired", "invalid", "stale",
                                    "not found", "失效", "过期"))))


# ---------- 可靠性中优先级四项 (2026-12-13 借鉴 muse-vx-ilink) ----------
# 4) 发送账本意图先行 5) 两段式游标提交+损坏隔离
# 6) 告警防抖状态机 7) health 活探针+smoke-test/preflight
# 只借机制不装其代码。账本/告警/探针文件均 0600, 只记元信息与
# 文本哈希, 绝不记 bot_token/context_token/正文。

class LedgerCorruptError(Exception):
    """发送账本损坏: fail-closed 拒绝发送, 绝不降级为空账本重发。"""


LEDGER_REPAIR_HINT = (
    "发送账本损坏, 已拒绝发送 (fail-closed, 防重复)。"
    "人工修复: 运行 bridge.py send-ledger-repair"
    " (把损坏文件备份为 .corrupt-时间戳 后重建空账本), "
    "确认没有未送达消息后再重发")


def _ledger_prune(data, now):
    changed = False
    for key in list(data):
        e = data.get(key) or {}
        age = now - (e.get("updated_at") or e.get("created_at") or now)
        if e.get("status") in ("sent", "failed") and age > 7 * 86400:
            data.pop(key, None); changed = True
        elif e.get("status") in ("intent", "unknown") \
                and age > 30 * 86400:
            data.pop(key, None); changed = True
    return changed


def _ledger_locked(fn):
    """账本读写 (独占锁)。文件存在但解析失败/类型不对 ->
    LedgerCorruptError, 调用方必须拒绝发送。"""
    fd = os.open(SEND_LEDGER_FILE + ".lock",
                 os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        if os.path.exists(SEND_LEDGER_FILE):
            try:
                with open(SEND_LEDGER_FILE, encoding="utf-8") as f:
                    data = json.load(f)
            except (OSError, ValueError) as e:
                raise LedgerCorruptError(
                    f"{LEDGER_REPAIR_HINT} (原因: {type(e).__name__})")
            if not isinstance(data, dict):
                raise LedgerCorruptError(
                    f"{LEDGER_REPAIR_HINT} (原因: 账本不是对象)")
        else:
            data = {}
        result, changed = fn(data)
        if _ledger_prune(data, time.time()):
            changed = True
        if changed:
            save_json(SEND_LEDGER_FILE, data, mode=0o600)
        return result
    finally:
        os.close(fd)


def ledger_begin(key, kind="text", source="send", text=None,
                 batch_ids=None, now=None):
    """发送前先落意图: 固定 client_id, 重试/跨进程重跑复用同一
    client_id 靠服务端去重。已 sent 的同 key 返回 duplicate_sent,
    调用方不得再发。同文不同批次 key 不同, 不误伤。"""
    now = int(now or time.time())
    text_hash = _text_hash(text) if text else None

    def fn(data):
        entry = data.get(key)
        if entry:
            if text_hash and entry.get("text_hash") \
                    and entry["text_hash"] != text_hash:
                raise LedgerCorruptError(
                    "发送账本幂等键冲突 (同 key 不同内容), 已拒绝发送; "
                    "换 key 或人工核对 send-ledger.json 后再发")
            entry = dict(entry)
            entry["attempts"] = (entry.get("attempts") or 0) + 1
            entry["updated_at"] = now
            if entry.get("status") != "sent":
                entry["status"] = "intent"
            data[key] = entry
            out = dict(entry)
            out["_duplicate_sent"] = entry.get("status") == "sent"
            out["_reused"] = True
            return out, True
        entry = {
            "key": key,
            "client_id": (f"muse-wechat:{int(time.time() * 1000)}-"
                          f"{secrets.token_hex(4)}"),
            "kind": kind, "source": source,
            "text_hash": text_hash,
            "batch_ids": [str(b) for b in (batch_ids or [])],
            "status": "intent", "attempts": 1,
            "created_at": now, "updated_at": now,
            "server_message_id": None, "error": None,
        }
        data[key] = entry
        out = dict(entry)
        out["_duplicate_sent"] = False
        out["_reused"] = False
        return out, True
    return _ledger_locked(fn)


def ledger_finish(key, status, server_message_id=None, error=None,
                  now=None):
    """回写账本终态 sent/failed/unknown。失败只记日志不抛:
    消息可能已发出去, 不能因账本回写失败把成功报成失败。"""
    if not key:
        return False
    now = int(now or time.time())

    def fn(data):
        entry = data.get(key)
        if not entry:
            return False, False
        entry["status"] = status
        entry["updated_at"] = now
        if server_message_id:
            entry["server_message_id"] = str(server_message_id)
        entry["error"] = str(error)[:300] if error else None
        data[key] = entry
        return True, True
    try:
        return _ledger_locked(fn)
    except Exception as e:
        log(f"ledger: finish failed status={status} err={e}")
        return False


def ledger_status():
    """账本只读状态 (smoke/health 用), 损坏如实报告不抛。"""
    if not os.path.exists(SEND_LEDGER_FILE):
        return {"ok": True, "exists": False, "entries": 0, "by_status": {}}
    try:
        with open(SEND_LEDGER_FILE, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError("not an object")
    except (OSError, ValueError) as e:
        return {"ok": False, "exists": True, "corrupt": True,
                "error": type(e).__name__, "hint": LEDGER_REPAIR_HINT}
    by_status = {}
    for e in data.values():
        s = (e or {}).get("status") or "?"
        by_status[s] = by_status.get(s, 0) + 1
    return {"ok": True, "exists": True, "entries": len(data),
            "by_status": by_status}


def cmd_send_ledger_repair(args):
    """人工修复损坏账本: 备份为 .corrupt-时间戳 后重建空账本。
    账本健康时拒绝 (除非 --force), 防误删去重记录导致重发。"""
    status = ledger_status()
    if status.get("ok") and "--force" not in args:
        print(json.dumps(
            {"ok": False, "error": "账本健康, 无需修复; "
                                   "确要重建加 --force (会失去去重记录)"},
            ensure_ascii=False))
        return 1
    backup = None
    if os.path.exists(SEND_LEDGER_FILE):
        backup = isolate_corrupt_file(SEND_LEDGER_FILE,
                                      "manual ledger repair")
    save_json(SEND_LEDGER_FILE, {}, mode=0o600)
    print(json.dumps({"ok": True, "backup": backup,
                      "note": "已重建空账本; 重发前确认无未送达消息"},
                     ensure_ascii=False))
    return 0


# ----- 损坏状态文件隔离 -----

def isolate_corrupt_file(path, reason=""):
    """把损坏文件改名保留现场 (.corrupt-时间戳), 返回新路径。
    不删数据; 改名失败返回 None。"""
    if not os.path.exists(path):
        return None
    stamp = time.strftime("%Y%m%d%H%M%S")
    dest = f"{path}.corrupt-{stamp}"
    n = 1
    while os.path.exists(dest):
        n += 1
        dest = f"{path}.corrupt-{stamp}-{n}"
    try:
        os.replace(path, dest)
    except OSError as e:
        log(f"corrupt-isolate: rename failed file={os.path.basename(path)}"
            f" err={e}")
        return None
    log(f"corrupt-isolate: {os.path.basename(path)} -> "
        f"{os.path.basename(dest)} reason={reason}")
    return dest


# (文件名, 期望类型, 可否自动隔离) 账本/凭据绝不自动隔离:
# 账本要 fail-closed+人工修复, 凭据隔离等于解绑。
_STATE_JSON_SPECS = [
    ("cursor.json", dict, True),
    ("state.json", dict, True),
    ("health-state.json", dict, True),
    ("settings.json", dict, True),
    ("reminders.json", list, True),
    ("habits.json", dict, True),
    ("tasks.json", dict, True),
    ("active-batches.json", list, True),
    ("delivery-pending.json", dict, True),
    ("quote-cache.json", dict, True),
    ("last-context.json", dict, True),
    ("privacy-pending.json", dict, True),
    ("games.json", dict, True),
    ("minutes-state.json", dict, True),
    ("pending-save.json", dict, True),
    ("quota-cache.json", dict, True),
    ("link-cache.json", dict, True),
    ("disconnect-state.json", dict, True),
    ("cleanup-state.json", dict, True),
    ("memory-state.json", dict, True),
    ("sent-replies.json", dict, True),
    ("alert-state.json", dict, True),
    ("cursor-pending.json", dict, True),
    ("probe-state.json", dict, True),
    ("unknown-senders.json", dict, True),
    ("dead-letter.json", dict, True),
    ("allowed-senders.json", dict, True),
    ("last-contexts.json", dict, True),
    ("pending-confirmations.json", dict, True),
    ("confirmations.json", dict, True),
    ("file-index.json", list, True),
    ("file-index-search.json", dict, True),
    ("send-ledger.json", dict, False),
    ("credentials.json", dict, False),
]


def _file_json_status(path, expect):
    if not os.path.exists(path):
        return "missing"
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return "corrupt"
    return "ok" if isinstance(data, expect) else "wrong_type"


def check_state_files(isolate=False):
    """扫描状态 JSON 文件损坏情况。isolate=True 时把可自动隔离的
    损坏文件改名保留现场 (自检修复), 账本/凭据只报告。
    返回 [{file, status, isolated_to?}] 只含异常项, 不含内容。"""
    problems = []
    for name, expect, auto in _STATE_JSON_SPECS:
        path = os.path.join(HERE, name)
        status = _file_json_status(path, expect)
        if status in ("ok", "missing"):
            continue
        item = {"file": name, "status": status, "auto_isolate": auto}
        if isolate and auto:
            dest = isolate_corrupt_file(path, f"state check {status}")
            if dest:
                item["isolated_to"] = os.path.basename(dest)
        problems.append(item)
    return problems


# ----- 两段式游标提交 -----
# poll 拉到批次后先逐条原子落盘 inbox (quick/minutes 先标记
# processed 再写 inbox), 全部落盘后才 commit 游标; commit 失败
# 记 cursor-pending.json 待提交账本, 下轮/重启先补交。崩溃重拉
# 靠入站去重 (inbox 已有 id + processed.log) 防重复处理/回复。

def _seen_message_ids():
    seen = set(_processed_ids())
    for line in _read_lines(INBOX_FILE):
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if rec.get("message_id") is not None:
            seen.add(str(rec["message_id"]))
    return seen


def _append_inbox_record(record):
    """inbox 原子追加: 共享锁 + flush + fsync, 落盘才算收到。"""
    lock_fd = os.open(INBOX_FILE + ".lock",
                      os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_SH)
        fd = os.open(INBOX_FILE,
                     os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.write(fd, (json.dumps(record, ensure_ascii=False)
                          + "\n").encode())
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        os.close(lock_fd)


def commit_cursor(new_cursor, message_ids=None):
    """第二段: 推进游标。成功清待提交账本; 失败记账本待补交,
    返回 False (调用方不得推进内存游标, 下轮重拉靠去重)。"""
    try:
        save_json(CURSOR_FILE, {"get_updates_buf": new_cursor})
    except Exception as e:
        try:
            save_json(CURSOR_PENDING_FILE, {
                "get_updates_buf": new_cursor,
                "message_ids": [str(m) for m in (message_ids or [])],
                "failed_at": int(time.time()),
                "error": str(e)[:200],
            }, mode=0o600)
        except Exception as e2:
            log(f"cursor: pending ledger write failed err={e2}")
        log(f"cursor: commit failed, pending ledger recorded err={e}")
        return False
    try:
        if os.path.exists(CURSOR_PENDING_FILE):
            os.remove(CURSOR_PENDING_FILE)
    except OSError:
        pass
    return True


def retry_pending_cursor_commit():
    """补交待提交游标。返回 (cursor_or_None, ok):
    无待提交 -> (None, True); 补交成功 -> (cursor, True);
    仍失败 -> (None, False)。账本损坏则隔离后按无待提交处理
    (inbox 已落盘, 重拉去重兜底)。"""
    if not os.path.exists(CURSOR_PENDING_FILE):
        return None, True
    data = load_json(CURSOR_PENDING_FILE)
    if not isinstance(data, dict) or not data.get("get_updates_buf"):
        isolate_corrupt_file(CURSOR_PENDING_FILE, "pending commit corrupt")
        return None, True
    if commit_cursor(data["get_updates_buf"], data.get("message_ids")):
        log("cursor: pending commit applied")
        return data["get_updates_buf"], True
    return None, False


# ----- 告警防抖状态机 -----
# 轮询连续失败满 10 分钟才报; token 过期/账本损坏首报+每小时
# 复报; 恢复报平安只一次; 夜间非紧急只记不推 (pending, 天亮
# 再报)。状态存 alert-state.json 防守护每 5 分钟刷屏。
# 告警动作含 channels: proactive (微信主动推送) + main_chat
# (守护 cron 读 self-check/alert-check 输出在主聊天同步)。

ALERT_RULES = {
    # code: (首次延迟秒, 复报间隔秒, 紧急)
    "poll_failing": (600, 1800, False),
    "token_stale": (0, 3600, True),
    "ledger_corrupt": (0, 3600, True),
    "corrupt_files": (0, 3600, False),
    "delivery_anomaly": (0, 3600, False),
    "pending_backlog": (600, 3600, False),
    "agent_backlog": (0, 1800, False),  # 条件本身已含 5 分钟阈值
    "bind_welcome_failed": (0, 3600, False),
}


def _alert_load():
    data = load_json(ALERT_STATE_FILE)
    if isinstance(data, dict) and isinstance(
            data.get("conditions"), dict):
        return data
    if os.path.exists(ALERT_STATE_FILE):
        isolate_corrupt_file(ALERT_STATE_FILE, "alert state corrupt")
    return {"conditions": {}}


def _alert_save(data):
    data["updated_at"] = int(time.time())
    save_json(ALERT_STATE_FILE, data, mode=0o600)


def _alert_conditions(health, now):
    """从 health 快照推导当前成立的告警条件 {code: 说明}。"""
    conds = {}
    poll = health.get("poll") or {}
    hb = load_json(HEALTH_FILE) or {}
    down_since = hb.get("down_since")
    fail_streak = poll.get("fail_streak") or 0
    heartbeat_age = poll.get("heartbeat_age_seconds")
    if fail_streak > 0 and down_since:
        conds["poll_failing"] = (
            f"长轮询连续失败 {fail_streak} 次, "
            f"已持续 {int(now - down_since)} 秒")
        conds["poll_failing_since"] = down_since
    elif heartbeat_age is not None and heartbeat_age > 180:
        conds["poll_failing"] = f"poll 心跳已 {heartbeat_age} 秒未更新"
        conds["poll_failing_since"] = now - heartbeat_age
    if health.get("token_stale"):
        conds["token_stale"] = "微信绑定已失效, 需要重新扫码"
    ledger = ledger_status()
    if not ledger.get("ok"):
        conds["ledger_corrupt"] = LEDGER_REPAIR_HINT
    corrupt = [p for p in check_state_files(isolate=False)
               if p["file"] not in ("send-ledger.json",)]
    if corrupt:
        conds["corrupt_files"] = (
            "状态文件损坏: "
            + ", ".join(p["file"] for p in corrupt)
            + " (自检会隔离保留现场)")
    d = health.get("delivery") or {}
    if delivery_anomaly(d):
        conds["delivery_anomaly"] = (
            f"近 24 小时静默丢弃 {d.get('silent_drop_24h', 0)} 次、"
            f"投递无回声 {d.get('no_echo_24h', 0)} 次, 可能有漏回")
    # Agent 积压反向告警: 桥活着但 Agent 没处理 (无活跃认领)
    backlog = health.get("agent_backlog") or agent_backlog_info(now)
    if backlog.get("backlog"):
        conds["agent_backlog"] = (
            f"消息积压: {backlog.get('unprocessed', 0)} 条未处理、"
            f"最老已等待 {backlog.get('oldest_wait_seconds')} 秒且无"
            "活跃认领, Agent 可能卡住, 正在尝试恢复")
        conds["agent_backlog_since"] = now - (
            backlog.get("oldest_wait_seconds") or 0)
    # 小件 4: 绑定欢迎发送失败 (state 标记, 收到主人消息后清除)
    welcome_failed = (load_json(STATE_FILE) or {}).get(
        "bind_welcome_failed_at")
    if welcome_failed:
        conds["bind_welcome_failed"] = (
            "绑定欢迎消息发送失败, 新绑定可能未真正通; "
            "请主人在微信发一条消息验证, 或重新扫码绑定")
    return conds


def evaluate_alerts(now=None, health=None, dispatch=True,
                    notify_fn=None):
    """告警状态机一轮: 返回动作列表并更新 alert-state.json。
    dispatch=True 时经 notify_fn (默认主动推送) 真发微信;
    main_chat 同步由守护读返回值完成。dry-run 传 dispatch=False
    且不落状态? —— 为防抖准确, dispatch=False 仍更新状态但
    标记 last_notified 的动作带 dispatched=False, 调用方
    (self-check --dry-run) 应传 dry_run=True 完全不落盘。"""
    return _evaluate_alerts(now=now, health=health,
                            dispatch=dispatch, notify_fn=notify_fn,
                            dry_run=False)


def _evaluate_alerts(now=None, health=None, dispatch=True,
                     notify_fn=None, dry_run=False):
    now = now or time.time()
    if health is None:
        health = collect_health(now, with_probe=False)
    conds = _alert_conditions(health, now)
    state = _alert_load()
    conditions = state["conditions"]
    actions = []
    quiet = False
    try:
        quiet = is_quiet_now(now)
    except Exception:
        quiet = False

    for code, (delay, repeat, urgent) in ALERT_RULES.items():
        detail = conds.get(code)
        entry = conditions.get(code)
        if detail:
            since = conds.get(code + "_since") or (
                entry or {}).get("since") or now
            if entry is None:
                entry = {"since": int(since), "last_notified_at": None,
                         "notified_count": 0, "level": 1}
                conditions[code] = entry
            entry["detail"] = detail
            entry["last_seen_at"] = int(now)
            duration = now - entry["since"]
            entry["level"] = 3 if duration >= 3600 else \
                2 if duration >= 1800 else 1
            due = duration >= delay and (
                entry.get("last_notified_at") is None
                or now - entry["last_notified_at"] >= repeat)
            if due and quiet and not urgent:
                entry["pending_notify"] = True
                actions.append({
                    "code": code, "kind": "suppressed_quiet",
                    "level": entry["level"], "detail": detail,
                    "channels": [], "dispatched": False})
            elif due:
                action = {
                    "code": code, "kind": "alert",
                    "level": entry["level"], "detail": detail,
                    "channels": ["proactive", "main_chat"],
                    "dispatched": False}
                if dispatch and not dry_run:
                    fn = notify_fn or _alert_notify_proactive
                    try:
                        action["dispatched"] = bool(fn(
                            f"主人，微信桥接告警：{detail}",
                            urgent=urgent))
                    except Exception as e:
                        log(f"alert: notify failed code={code} err={e}")
                entry["last_notified_at"] = int(now)
                entry["notified_count"] = \
                    (entry.get("notified_count") or 0) + 1
                entry["pending_notify"] = False
                actions.append(action)
        elif entry is not None:
            # 条件消失: 报过警的报平安一次, 没报过的静默清除
            if entry.get("last_notified_at"):
                action = {
                    "code": code, "kind": "recovered",
                    "level": entry.get("level", 1),
                    "detail": f"{code} 已恢复",
                    "channels": ["proactive", "main_chat"],
                    "dispatched": False}
                if quiet:
                    action["channels"] = ["main_chat"]
                elif dispatch and not dry_run:
                    fn = notify_fn or _alert_notify_proactive
                    try:
                        action["dispatched"] = bool(fn(
                            f"主人，微信桥接恢复正常：{code} 已恢复",
                            urgent=False))
                    except Exception as e:
                        log(f"alert: recovery notify failed err={e}")
                actions.append(action)
            conditions.pop(code, None)
    if not dry_run:
        try:
            _alert_save(state)
        except Exception as e:
            log(f"alert: state save failed err={e}")
    return actions


def _alert_notify_proactive(text, urgent=False):
    """告警优先主动推微信。夜间非紧急由状态机已拦截;
    urgent 时 --force 越过安静检查。失败如实返回 False 不重试。"""
    result = _proactive_send_core(text, force=urgent, source="alert")
    return bool(result.get("ok"))


def alert_summary():
    state = _alert_load()
    return {"active": [
        {"code": code, "since": e.get("since"),
         "level": e.get("level"),
         "last_notified_at": e.get("last_notified_at"),
         "notified_count": e.get("notified_count"),
         "pending_notify": bool(e.get("pending_notify"))}
        for code, e in (state.get("conditions") or {}).items()]}


def cmd_alert_check(args):
    """守护用: 评估告警并主动推微信, 输出 JSON 供主聊天同步。"""
    actions = evaluate_alerts(dispatch="--dry-run" not in args)
    print(json.dumps({"ok": True, "actions": actions,
                      "summary": alert_summary()},
                     ensure_ascii=False))
    return 0


# ----- health 活探针 + smoke-test / preflight -----

PROBE_CACHE_SECONDS = 300


def probe_token(now=None, force=False):
    """getconfig 无副作用活探针验 token 真活着 (不动游标)。
    结果缓存 5 分钟限频。status: ok/stale/error/no_credentials。
    只记 ret/errcode/耗时, 不记任何 token。"""
    now = now or time.time()
    cached = load_json(PROBE_STATE_FILE)
    if not force and isinstance(cached, dict) \
            and now - (cached.get("checked_at") or 0) \
            < PROBE_CACHE_SECONDS:
        cached = dict(cached)
        cached["cached"] = True
        return cached
    c = creds()
    if not c or not c.get("bot_token"):
        result = {"status": "no_credentials", "ok": False,
                  "checked_at": int(now), "cached": False}
        try:
            save_json(PROBE_STATE_FILE, result, mode=0o600)
        except Exception:
            pass
        return result
    ctx = load_last_context() or {}
    started = time.time()
    try:
        resp = http_json(
            "POST", f"{api_base(c)}/ilink/bot/getconfig",
            body={"ilink_user_id": c.get("ilink_user_id"),
                  "context_token": ctx.get("context_token") or "",
                  "base_info": base_info()},
            headers=post_headers(c["bot_token"]), timeout=5)
        ret, errcode = resp.get("ret", 0), resp.get("errcode", 0)
        if ret == -14 or errcode == -14:
            status = "stale"
        elif ret == 0 and errcode == 0:
            status = "ok"
        else:
            status = "error"
        result = {"status": status, "ok": status == "ok",
                  "ret": ret, "errcode": errcode,
                  "checked_at": int(now), "cached": False,
                  "latency_ms": int((time.time() - started) * 1000)}
    except Exception as e:
        result = {"status": "error", "ok": False,
                  "error": type(e).__name__,
                  "checked_at": int(now), "cached": False,
                  "latency_ms": int((time.time() - started) * 1000)}
    try:
        save_json(PROBE_STATE_FILE, result, mode=0o600)
    except Exception:
        pass
    return result


def _hook_definition_status():
    path = os.path.expanduser("~/hooks/definitions/wechat-inbox.json")
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        return {"ok": False, "detail": f"hook 定义不可读: "
                                       f"{type(e).__name__}"}
    interval = data.get("poll_interval_secs")
    ok = isinstance(interval, (int, float)) \
        and 5 <= interval <= 604800
    return {"ok": ok, "poll_interval_secs": interval,
            "detail": "合法" if ok else "轮询间隔不合法 (须 5..604800)"}


def _service_status():
    try:
        proc = subprocess.run(
            ["systemctl", "is-active", "wechat-bridge.service"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
        state = proc.stdout.decode("utf-8", "replace").strip()
        return {"ok": state == "active", "state": state or "unknown"}
    except Exception as e:
        return {"ok": False, "state": f"unknown ({type(e).__name__})"}


def smoke_test(send_test=False):
    """端到端自检 (只读; --send-test 才真发一条主动推送)。"""
    checks = []

    def add(name, ok, detail, critical=True):
        checks.append({"name": name, "ok": bool(ok),
                       "detail": detail, "critical": critical})

    c = creds()
    add("credentials", bool(c and c.get("bot_token")),
        "已绑定 (不显示凭据)" if c and c.get("bot_token")
        else "未绑定/无凭据")
    probe = probe_token(force=True)
    add("token_probe", probe.get("ok"),
        f"getconfig 活探针 status={probe.get('status')}"
        f" latency={probe.get('latency_ms')}ms")
    ledger = ledger_status()
    add("send_ledger", ledger.get("ok"),
        f"条目 {ledger.get('entries', 0)} "
        f"by_status={ledger.get('by_status')}"
        if ledger.get("ok") else ledger.get("hint", "账本损坏"))
    cursor_status = _file_json_status(CURSOR_FILE, dict)
    pending = os.path.exists(CURSOR_PENDING_FILE)
    add("cursor", cursor_status in ("ok", "missing") and not pending,
        f"cursor={cursor_status} 待提交账本={'有' if pending else '无'}",
        critical=not pending)
    corrupt = check_state_files(isolate=False)
    add("state_files", not corrupt,
        "全部正常" if not corrupt else
        "损坏: " + ", ".join(p["file"] for p in corrupt))
    hook = _hook_definition_status()
    add("hook_definition", hook["ok"], hook["detail"])
    svc = _service_status()
    add("poll_service", svc["ok"], f"systemd 状态 {svc['state']}")
    bad_lines = 0
    for line in _read_lines(INBOX_FILE):
        try:
            json.loads(line)
        except ValueError:
            bad_lines += 1
    add("inbox_parse", bad_lines == 0,
        f"损坏行 {bad_lines}" if bad_lines else "全部可解析",
        critical=False)
    health = collect_health(with_probe=False)
    add("health", health["status"] != "down",
        f"status={health['status']} reasons={health['reasons']}")
    if send_test:
        result = _proactive_send_core(
            "主人，桥接 smoke-test 主动推送测试，收到说明发送路径正常。")
        add("proactive_send", result.get("ok"),
            "已发送" if result.get("ok")
            else f"失败: {result.get('error') or result.get('errmsg')}")
    ok = all(ch["ok"] for ch in checks if ch["critical"])
    return {"ok": ok, "checks": checks, "checked_at": int(time.time())}


def cmd_smoke_test(args):
    report = smoke_test(send_test="--send-test" in args)
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report["ok"] else 1


def preflight():
    """环境预检 (只读): Python/依赖/目录权限/服务文件/磁盘。"""
    checks = []

    def add(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    add("python", sys.version_info >= (3, 10),
        f"Python {sys.version.split()[0]}")
    for mod in ("segno", "pilk"):
        try:
            __import__(mod)
            add(f"dep_{mod}", True, "可导入")
        except Exception as e:
            add(f"dep_{mod}", False, f"不可导入: {type(e).__name__}")
    for name, path in (("bridge_dir", HERE), ("media_dir", MEDIA_DIR),
                       ("claims_dir", CLAIMS_DIR)):
        add(name, os.path.isdir(path) and os.access(path, os.W_OK),
            f"{path} 可写" if os.access(path, os.W_OK) else f"{path} 不可写")
    unit = os.path.join(HERE, "wechat-bridge.service")
    add("service_unit_file", os.path.isfile(unit),
        "canonical unit 存在" if os.path.isfile(unit) else "unit 文件缺失")
    hook = _hook_definition_status()
    add("hook_definition", hook["ok"], hook["detail"])
    if os.path.exists(CRED_FILE):
        mode = os.stat(CRED_FILE).st_mode & 0o777
        add("credentials_perms", mode == 0o600,
            f"权限 {oct(mode)}" + ("" if mode == 0o600 else " (应 0600)"))
    else:
        add("credentials_perms", False, "凭据文件不存在 (未绑定)")
    try:
        free = shutil.disk_usage(HERE).free
        add("disk_free", free >= 1024 ** 3,
            f"可用 {free // (1024 ** 2)} MiB")
    except OSError as e:
        add("disk_free", False, f"查询失败 {type(e).__name__}")
    return {"ok": all(ch["ok"] for ch in checks), "checks": checks,
            "checked_at": int(time.time())}


def cmd_preflight(args):
    report = preflight()
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report["ok"] else 1


def doctor():
    """doctor 一键验收: preflight+smoke-test+health 汇总,
    零 FAIL 才算通过 (critical 项)。只读不发消息。"""
    checks = []

    def add(section, name, ok, detail, critical=True):
        checks.append({"section": section, "name": name,
                       "ok": bool(ok), "detail": detail,
                       "critical": bool(critical),
                       "verdict": "PASS" if ok else "FAIL"})

    try:
        pre = preflight()
        for ch in pre["checks"]:
            add("preflight", ch["name"], ch["ok"], ch["detail"])
    except Exception as e:
        add("preflight", "preflight", False, f"异常 {type(e).__name__}")
    try:
        smoke = smoke_test(send_test=False)
        for ch in smoke["checks"]:
            add("smoke-test", ch["name"], ch["ok"], ch["detail"],
                critical=ch.get("critical", True))
    except Exception as e:
        add("smoke-test", "smoke-test", False,
            f"异常 {type(e).__name__}")
    try:
        health = collect_health(with_probe=False)
        add("health", "status", health["status"] != "down",
            f"status={health['status']} reasons={health['reasons']}")
        backlog = health.get("agent_backlog") or {}
        add("health", "agent_backlog", not backlog.get("backlog"),
            f"unprocessed={backlog.get('unprocessed')} "
            f"oldest_wait={backlog.get('oldest_wait_seconds')}s "
            f"active_claim={backlog.get('active_claim')}",
            critical=False)
    except Exception as e:
        add("health", "health", False, f"异常 {type(e).__name__}")
    fails = [c for c in checks if not c["ok"] and c["critical"]]
    return {"ok": not fails, "fail_count": len(fails),
            "pass_count": sum(1 for c in checks if c["ok"]),
            "checks": checks, "checked_at": int(time.time())}


def doctor_drill():
    """12 冷死亡演练 (只读模拟, 不真停服务): 服务恢复路径/游标损坏
    隔离/账本损坏 fail-closed/token 过期/白名单默认/死信可读。
    临时文件在系统 temp 目录, 演练完删除, 不动真实状态。"""
    import tempfile
    checks = []
    def add(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail,
                       "verdict": "PASS" if ok else "FAIL"})
    svc = _service_status()
    unit_path = os.path.join(HERE, "wechat-bridge.service")
    unit_text = ""
    try:
        with open(unit_path, encoding="utf-8") as f:
            unit_text = f.read()
    except OSError:
        pass
    add("service_recovery_path",
        svc["ok"] and "Restart=" in unit_text,
        f"systemd={svc['state']}, unit 含 Restart 策略="
        f"{'Restart=' in unit_text} (模拟: 进程死后 systemd 拉起, "
        "守护 cron 复检; 未真停服务)")
    with tempfile.TemporaryDirectory() as tmp:
        cursor = os.path.join(tmp, "cursor.json")
        with open(cursor, "w", encoding="utf-8") as f:
            f.write("{corrupt")
        status = _file_json_status(cursor, dict)
        isolated = isolate_corrupt_file(cursor, "drill")
        add("cursor_corrupt_isolation",
            status == "corrupt" and isolated
            and os.path.exists(isolated) and not os.path.exists(cursor),
            "损坏游标可隔离保留现场, poll 从空游标重拉靠 inbox 去重")
        ledger = os.path.join(tmp, "send-ledger.json")
        with open(ledger, "w", encoding="utf-8") as f:
            f.write("not json")
        global SEND_LEDGER_FILE
        saved = SEND_LEDGER_FILE
        try:
            SEND_LEDGER_FILE = ledger
            try:
                ledger_begin("drill:key")
                add("ledger_corrupt_fail_closed", False,
                    "损坏账本未拒绝发送!")
            except LedgerCorruptError:
                add("ledger_corrupt_fail_closed", True,
                    "损坏账本 fail-closed 拒绝发送, 需人工 repair")
        finally:
            SEND_LEDGER_FILE = saved
    info = context_token_age_info(
        now=time.time() + CONTEXT_TOKEN_TTL_SECONDS + 3600)
    add("context_token_stale_detection",
        (not info["saved"]) or info["expired_est"],
        "token 超预计 TTL 能被识别为过期 (发一句微信刷新, 不用重扫)"
        if info["saved"] else "尚无 token 存档, 过期判定逻辑就绪")
    owner = owner_sender_id()
    add("whitelist_default_owner_only",
        bool(owner) and owner in allowed_senders(),
        f"白名单共 {len(allowed_senders())} 人 (默认仅主人, "
        "增删须主聊天批准)")
    add("dead_letter_readable", isinstance(dead_letter_summary(), dict),
        f"死信待处理 {dead_letter_summary()['pending']} 条")
    ok = all(c["ok"] for c in checks)
    return {"ok": ok, "drill": True,
            "pass_count": sum(1 for c in checks if c["ok"]),
            "fail_count": sum(1 for c in checks if not c["ok"]),
            "checks": checks, "checked_at": int(time.time())}


def cmd_doctor(args):
    if "--drill" in args:
        report = doctor_drill()
        if "--json" in args:
            print(json.dumps(report, ensure_ascii=False))
        else:
            for ch in report["checks"]:
                print(f"{ch['verdict']} [drill] {ch['name']}: {ch['detail']}")
            print(f"doctor --drill: "
                  f"{'全部 PASS' if report['ok'] else '有 FAIL'}"
                  f"（PASS {report['pass_count']}/{len(report['checks'])}，"
                  "只读模拟未停服务）")
        return 0 if report["ok"] else 1
    report = doctor()
    if "--json" in args:
        print(json.dumps(report, ensure_ascii=False))
    else:
        for ch in report["checks"]:
            print(f"{ch['verdict']} [{ch['section']}] {ch['name']}: "
                  f"{ch['detail']}")
        print(f"doctor: {'零 FAIL, 验收通过' if report['ok'] else str(report['fail_count']) + ' 项 FAIL, 未通过'}"
              f"（PASS {report['pass_count']}/{len(report['checks'])}）")
    return 0 if report["ok"] else 1


def cmd_file_index(args):
    keyword = " ".join(args).strip()
    items = search_file_index(keyword, limit=20)
    print(json.dumps({"ok": True, "keyword": keyword,
                      "count": len(items), "items": items},
                     ensure_ascii=False))
    return 0


# ---------- 引用回复缓存 (可靠性三项之三) ----------

def _quote_locked(fn):
    fd = os.open(QUOTE_CACHE_FILE + ".lock",
                 os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        data = load_json(QUOTE_CACHE_FILE) or {}
        if not isinstance(data, dict):
            data = {}
        result, changed = fn(data)
        if changed:
            save_json(QUOTE_CACHE_FILE, data, mode=0o600)
        return result
    finally:
        os.close(fd)


def quote_cache_put(message_id, text, media_paths=None, direction="in",
                    at=None, svr_id=None):
    """缓存一条消息原文映射供引用解析。隐私模式/占位文本不入;
    只留 30 天, 文本截断 2000 字。失败绝不影响收发。"""
    if not message_id and not svr_id:
        return False
    text = (text or "").strip()
    if text in ("[隐私模式消息]", "[隐私模式回复]"):
        return False
    try:
        if privacy_mode_on():
            return False
    except Exception:
        pass
    now = int(at or time.time())
    entry = {"text": text[:2000],
             "media_paths": [str(x) for x in (media_paths or []) if x],
             "direction": direction, "at": now,
             "message_id": str(message_id) if message_id else None,
             "svr_id": str(svr_id) if svr_id else None}
    cutoff = time.time() - QUOTE_CACHE_RETENTION_DAYS * 86400
    def fn(data):
        for old in [k for k, v in data.items()
                    if (v.get("at") or 0) < cutoff]:
            data.pop(old, None)
        if message_id:
            data[str(message_id)] = entry
        if svr_id:
            data[str(svr_id)] = entry
        if text:
            data["texthash:" + _text_hash(text)] = entry
        return True, True
    try:
        return _quote_locked(fn)
    except Exception as e:
        log(f"quote: cache put failed err={e}")
        return False


def quote_cache_lookup(keys, text=None):
    """按 id 列表/文本哈希查缓存, 命中更新 last_referenced_at
    (cleanup 豁免被引用媒体)。返回 entry 或 None。"""
    candidates = [str(k) for k in (keys or []) if k]
    if text:
        candidates.append("texthash:" + _text_hash(text))
    if not candidates:
        return None
    def fn(data):
        for k in candidates:
            if k in data:
                data[k]["last_referenced_at"] = int(time.time())
                return dict(data[k]), True
        return None, False
    try:
        return _quote_locked(fn)
    except Exception as e:
        log(f"quote: cache lookup failed err={e}")
        return None


def quoted_media_exempt_paths(now=None):
    """cleanup 豁免: 引用缓存 (30 天内) 里的媒体路径不删, 保证
    主人引用旧图/旧文件时还能打开。"""
    now = now or time.time()
    cutoff = now - QUOTE_CACHE_RETENTION_DAYS * 86400
    data = load_json(QUOTE_CACHE_FILE) or {}
    paths = set()
    if isinstance(data, dict):
        for e in data.values():
            if (e.get("at") or 0) >= cutoff or \
                    (e.get("last_referenced_at") or 0) >= cutoff:
                paths.update(e.get("media_paths") or [])
    return paths


def quote_cache_backfill(now=None):
    """从现有 inbox/outbox 回填近 30 天可回填部分 (inbox 有
    message_id; outbox 旧记录无服务端 id, 只能靠文本哈希索引,
    新记录带 server_message_ids 后可按 id 命中)。隐私占位跳过。
    返回回填条数。"""
    now = now or time.time()
    cutoff = now - QUOTE_CACHE_RETENTION_DAYS * 86400
    entries = {}
    for line in _read_lines(INBOX_FILE):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("privacy") or (r.get("received_at") or 0) < cutoff:
            continue
        text = (r.get("text") or "").strip()
        if not text or text == "[隐私模式消息]":
            continue
        paths = [a.get("path") for a in (r.get("attachments") or [])
                 if isinstance(a, dict) and a.get("path")]
        entries[str(r.get("message_id"))] = {
            "text": text[:2000], "media_paths": paths,
            "direction": "in", "at": int(r.get("received_at") or now),
            "message_id": str(r.get("message_id")), "svr_id": None}
    for line in _read_lines(OUTBOX_FILE):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("privacy") or (r.get("sent_at") or 0) < cutoff:
            continue
        text = (r.get("text") or "").strip()
        if not text or text == "[隐私模式回复]" or not r.get("ok"):
            continue
        entry = {"text": text[:2000],
                 "media_paths": [r["path"]] if r.get("path") else [],
                 "direction": "out", "at": int(r.get("sent_at") or now),
                 "message_id": None, "svr_id": None}
        ids = r.get("server_message_ids") or []
        if ids:
            for mid in ids:
                e = dict(entry); e["message_id"] = str(mid)
                entries[str(mid)] = e
        entries["texthash:" + _text_hash(text)] = entry
    def fn(data):
        added = 0
        for k, v in entries.items():
            if k not in data:
                data[k] = v; added += 1
        for old in [k for k, v in data.items()
                    if (v.get("at") or 0) < cutoff]:
            data.pop(old, None)
        return added, True
    try:
        return _quote_locked(fn)
    except Exception as e:
        log(f"quote: backfill failed err={e}")
        return 0



def _tasks_locked(fn):
    """在文件锁内读-改-写 tasks.json, 防多个 worker 同时登记互相覆盖。"""
    lock_path = TASKS_FILE + ".lock"
    fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        tasks = load_json(TASKS_FILE) or {}
        if not isinstance(tasks, dict):
            tasks = {}
        result, changed = fn(tasks)
        if changed:
            # 已完成任务只留最近 20 条, 防文件无限长
            for _st in ("done", "failed", "cancelled"):
                done = sorted((t for t in tasks.values()
                               if t.get("status") == _st),
                              key=lambda t: t.get("finished_at", 0))
                for old in done[:-20]:
                    tasks.pop(old.get("message_id"), None)
            save_json(TASKS_FILE, tasks, mode=0o600)
        return result
    finally:
        os.close(fd)


# ---------- 同一事项系统消息防重复 (2026-12-14 主人投诉) ----------
# 一件事只说一遍: 确认回复/审批提醒/进度心跳短时间内同事项只保留
# 信息最全一条。强标识 (邮箱/时刻/引号内原文) 重合或中文二元组
# 相似度高即判同事项; 只查 outbox 近期成功发出的文本, 隐私占位跳过。

_SAME_MATTER_STOP = {"主人", "已经", "可以", "需要", "这个", "那个",
                     "一下", "时候", "进行", "处理", "任务", "事项",
                     "微信", "告诉", "马上", "正在", "完成", "确认"}


def _matter_strong_ids(text):
    text = str(text or "")
    ids = set(re.findall(r"[\w.+-]+@[\w-]+\.[\w.]+", text.lower()))
    ids |= set(re.findall(r"\b\d{1,2}:\d{2}\b", text))
    ids |= {q.strip() for q in
            re.findall(r"[「『“]([^」』”]{2,30})[」』”]", text)}
    return {i for i in ids if i}


def _matter_bigrams(text):
    text = re.sub(r"[^\u4e00-\u9fff]", "", str(text or ""))
    return {text[i:i + 2] for i in range(len(text) - 1)} - _SAME_MATTER_STOP


def _same_matter(a, b):
    if _matter_strong_ids(a) & _matter_strong_ids(b):
        return True
    ba, bb = _matter_bigrams(a), _matter_bigrams(b)
    if not ba or not bb:
        return False
    common = len(ba & bb)
    return common >= 4 and common / min(len(ba), len(bb)) >= 0.35


def _recent_outbox_texts(now, window_seconds):
    rows = []
    try:
        lines = _read_lines(OUTBOX_FILE)[-60:]
    except Exception:
        return rows
    for line in lines:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if not r.get("ok") or r.get("privacy"):
            continue
        if now - (r.get("sent_at") or 0) > window_seconds:
            continue
        text = (r.get("text") or "").strip()
        if text and text != "[隐私模式回复]":
            rows.append(text)
    return rows


def _recent_same_matter(text, now, window_seconds, must_contain=()):
    """近期已发同事项消息则返回该文本, 否则 None。"""
    for prev in reversed(_recent_outbox_texts(now, window_seconds)):
        if must_contain and not any(k in prev for k in must_contain):
            continue
        if _same_matter(text, prev):
            return prev
    return None



def task_start(message_id, description, waiting_until=None,
               no_heartbeat=False):
    now = int(time.time())

    def fn(tasks):
        tasks[str(message_id)] = {
            "message_id": str(message_id),
            "description": description,
            "progress": "已开始处理",
            "status": "active",
            "started_at": now,
            "updated_at": now,
            "supplements": [],
            "retry_count": 0,
            "percent": None,
            "stage": None,
            "privacy": privacy_mode_on(),
            "waiting_until": waiting_until,
            "no_heartbeat": bool(no_heartbeat or waiting_until),
            "heartbeat_count": 0,
            "heartbeat_last_at": None,
            "heartbeat_last_attempt_at": None,
        }
        return tasks[str(message_id)], True
    return _tasks_locked(fn)


PROGRESS_NOTIFY_MIN_SECONDS = 120  # 阶梯进度节流: 同阶段约 2 分钟一次


def task_update(message_id, progress, percent=None, stage=None,
                notify=False):
    """更新进度; --percent/--stage 阶梯进度, notify 时主动推送
    (阶段变化立即推, 同阶段 2 分钟节流, 夜间安静抑制非紧急)。"""
    def fn(tasks):
        task = tasks.get(str(message_id))
        if not task:
            return None, False
        if task.get("status") == "cancelled":
            return dict(task), False
        task["progress"] = progress
        task["status"] = "active"
        if percent is not None:
            task["percent"] = max(0, min(100, int(percent)))
        if stage:
            task["stage"] = stage
        task["updated_at"] = int(time.time())
        return dict(task), True
    task = _tasks_locked(fn)
    if task is None or not notify:
        return task
    if task.get("status") == "cancelled":
        task["_notify"] = {"sent": False, "reason": "cancelled"}
        return task
    now = time.time()
    stage_changed = bool(stage) and \
        stage != task.get("last_notified_stage")
    throttled = not stage_changed and \
        now - (task.get("last_notify_at") or 0) < PROGRESS_NOTIFY_MIN_SECONDS
    if throttled:
        task["_notify"] = {"sent": False, "reason": "throttled"}
        return task
    try:
        quiet = is_quiet_now()
    except Exception:
        quiet = False
    if quiet:
        task["_notify"] = {"sent": False, "reason": "quiet_hours"}
        return task
    pct = f"（{task['percent']}%）" if task.get("percent") is not None else ""
    text = (f"主人，任务进度：{task.get('description', '')}{pct}\n"
            f"{task.get('stage') or progress}")
    # 同一事项刚说过 (确认/审批/心跳) 就不再叠一条进度, 防刷屏
    if _recent_same_matter(task.get("description", ""), now, 120):
        task["_notify"] = {"sent": False, "reason": "recent_same_matter"}
        return task
    result = _proactive_send_core(text, source="task-progress")
    def mark(tasks):
        t = tasks.get(str(message_id))
        if t and result.get("ok"):
            t["last_notify_at"] = int(now)
            t["last_notified_stage"] = task.get("stage")
            return dict(t), True
        return dict(t) if t else None, False
    updated = _tasks_locked(mark) or task
    updated["_notify"] = {"sent": bool(result.get("ok")),
                          "error": result.get("error")}
    return updated


# ---------- 长任务进度心跳 (2026-12-14 主人批准, 使用分析建议 1) ----------
# poll 每轮检查: active 任务距上次真实进度 (updated_at/last_notify_at)
# 或上次心跳满 3 分钟无更新, 主动推一句心跳, 之后每约 3 分钟一次;
# 有真实进度更新自动重置计时。夜间安静抑制心跳 (完成通知照常);
# 隐私任务只发泛称不带描述/阶段。done/failed/cancelled 立即停。
# 发送失败也记 attempt 时间节流, 防每轮 poll 重试刷屏。

TASK_HEARTBEAT_SECONDS = 180
TASK_HEARTBEAT_MAX_PER_SWEEP = 3


_WAITING_TEXT_RE = re.compile(
    r"守候|等待|等到\s*\d|定时(发送|发|执行)|到点(再|发|执行)|"
    r"\d{1,2}:\d{2}\s*(再|发|执行|提醒)")


def _task_is_waiting(task, now):
    """等待型任务 (定时发送/守候到点/等确认) 不是在干活, 不发心跳。
    显式标记优先; 旧任务靠描述/阶段文案启发式识别。waiting_until
    到点后恢复正常心跳 (到点还没做完才需要催进度)。"""
    if task.get("no_heartbeat") and not task.get("waiting_until"):
        return True
    wu = task.get("waiting_until")
    if wu:
        return now < wu
    text = " ".join(str(task.get(k) or "") for k in
                    ("description", "stage", "progress"))
    return bool(_WAITING_TEXT_RE.search(text))


def _task_heartbeat_due(task, now):
    if task.get("status") != "active":
        return False
    if _task_is_waiting(task, now):
        return False
    last = max(task.get("started_at") or 0,
               task.get("waiting_until") or 0,
               task.get("updated_at") or 0,
               task.get("last_notify_at") or 0,
               task.get("heartbeat_last_at") or 0,
               task.get("heartbeat_last_attempt_at") or 0)
    return now - last >= TASK_HEARTBEAT_SECONDS


def task_heartbeat_text(task, now, privacy=False):
    minutes = max(1, int((now - (task.get("started_at") or now)) // 60))
    if privacy or task.get("privacy"):
        return (f"主人，有个长任务还在做，已进行约{minutes}分钟，"
                "做完我马上汇报。")
    desc = " ".join(str(task.get("description") or "长任务").split())[:60]
    stage = " ".join(str(task.get("stage")
                         or task.get("progress") or "").split())[:60]
    pct = (f"（{task['percent']}%）"
           if task.get("percent") is not None else "")
    text = f"主人，{desc}还在做{pct}，已进行约{minutes}分钟"
    if stage and stage != "已开始处理":
        text += f"，当前阶段：{stage}"
    return text + "。做完马上汇报。"


def maybe_task_heartbeats(now=None, send_fn=None):
    """poll 每轮调用。返回本次心跳结果列表 (含抑制原因)。"""
    now = time.time() if now is None else now
    try:
        active = task_list()
    except Exception:
        return []
    due = [t for t in active if _task_heartbeat_due(t, now)]
    if not due:
        return []
    try:
        quiet = is_quiet_now(now)
    except Exception:
        quiet = False
    if quiet:
        return [{"message_id": t.get("message_id"), "sent": False,
                 "reason": "quiet_hours"} for t in due]
    try:
        privacy = privacy_mode_on()
    except Exception:
        privacy = False
    send = send_fn or (lambda text: _proactive_send_core(text, source="heartbeat"))
    results = []
    for task in due[:TASK_HEARTBEAT_MAX_PER_SWEEP]:
        mid = str(task.get("message_id"))
        # 发送前复核仍 active 且仍到期 (防刚 done 又发心跳)
        fresh = task_status(mid)
        if not fresh or not _task_heartbeat_due(fresh, now):
            results.append({"message_id": mid, "sent": False,
                            "reason": "no_longer_due"})
            continue
        # 同一事项 2 分钟内刚发过确认/审批/进度, 心跳先押后一轮节流
        if _recent_same_matter(fresh.get("description", ""), now, 120):
            def _defer(tasks, mid=mid):
                t = tasks.get(mid)
                if t and t.get("status") == "active":
                    t["heartbeat_last_attempt_at"] = int(now)
                    return dict(t), True
                return None, False
            _tasks_locked(_defer)
            results.append({"message_id": mid, "sent": False,
                            "reason": "recent_same_matter"})
            continue
        result = send(task_heartbeat_text(fresh, now, privacy)) or {}
        ok = bool(result.get("ok")) and not result.get("silent_drop")
        def mark(tasks, mid=mid, ok=ok):
            t = tasks.get(mid)
            if not t or t.get("status") != "active":
                return None, False
            t["heartbeat_last_attempt_at"] = int(now)
            if ok:
                t["heartbeat_last_at"] = int(now)
                t["heartbeat_count"] = int(t.get("heartbeat_count")
                                           or 0) + 1
            return dict(t), True
        _tasks_locked(mark)
        log(f"heartbeat: task={mid} ok={ok}")
        results.append({"message_id": mid, "sent": ok,
                        "error": result.get("error")})
    return results


def task_heartbeat_summary(now=None):
    now = time.time() if now is None else now
    try:
        active = task_list()
    except Exception:
        active = []
    lasts = [t["heartbeat_last_at"] for t in active
             if t.get("heartbeat_last_at")]
    next_due = None
    for t in active:
        if _task_is_waiting(t, now):
            continue
        last = max(t.get("started_at") or 0, t.get("updated_at") or 0,
                   t.get("last_notify_at") or 0,
                   t.get("heartbeat_last_at") or 0,
                   t.get("heartbeat_last_attempt_at") or 0)
        wait = max(0, int(last + TASK_HEARTBEAT_SECONDS - now))
        next_due = wait if next_due is None else min(next_due, wait)
    try:
        quiet = is_quiet_now(now)
    except Exception:
        quiet = False
    return {"interval_seconds": TASK_HEARTBEAT_SECONDS,
            "active_tasks": len(active),
            "waiting_tasks": sum(1 for t in active
                                 if _task_is_waiting(t, now)),
            "due_now": sum(1 for t in active
                           if _task_heartbeat_due(t, now)),
            "quiet_suppressed": quiet,
            "last_heartbeat_at": max(lasts) if lasts else None,
            "heartbeats_sent_active": sum(
                int(t.get("heartbeat_count") or 0) for t in active),
            "next_due_in_seconds": next_due}


# ---------- 链接去重缓存 (2026-12-14 主人批准, 使用分析建议 2) ----------
# 同一链接重复发直接给上次总结不重跑解析。缓存 link-cache.json
# (0600): 链接规范化后 sha256 作键, 存总结/时间/命中数, 7 天过期,
# 上限 200 条。隐私模式不查不存; 主人说「重新解析」worker 带
# --force 绕过。只存 worker 生成的总结, 不存页面原文。

LINK_CACHE_TTL_SECONDS = 7 * 86400
LINK_CACHE_MAX_ENTRIES = 200
_LINK_TRACKING_PARAMS = ("utm_source", "utm_medium", "utm_campaign",
                         "utm_term", "utm_content", "spm", "from",
                         "share_token", "timestamp")


def normalize_link(raw):
    m = re.search(r"https?://[^\s<>\"']+", str(raw or ""))
    if not m:
        return None
    url = m.group(0).rstrip("，。；：、）】》.!?;:,)")
    try:
        p = urllib.parse.urlsplit(url)
    except ValueError:
        return None
    if not p.netloc:
        return None
    query = [(k, v) for k, v in urllib.parse.parse_qsl(p.query)
             if k not in _LINK_TRACKING_PARAMS]
    return urllib.parse.urlunsplit(
        (p.scheme.lower(), p.netloc.lower(),
         p.path.rstrip("/") or "/", urllib.parse.urlencode(query), ""))


def _link_cache_locked(fn):
    fd = os.open(LINK_CACHE_FILE + ".lock",
                 os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        data = load_json(LINK_CACHE_FILE) or {}
        if not isinstance(data, dict):
            data = {}
        result, changed = fn(data)
        if changed:
            save_json(LINK_CACHE_FILE, data, mode=0o600)
        return result
    finally:
        os.close(fd)


def _link_cache_prune(data, now):
    for key in [k for k, v in data.items()
                if not isinstance(v, dict)
                or now - (v.get("cached_at") or 0)
                > LINK_CACHE_TTL_SECONDS]:
        data.pop(key, None)
    if len(data) > LINK_CACHE_MAX_ENTRIES:
        oldest = sorted(data.items(),
                        key=lambda kv: kv[1].get("cached_at") or 0)
        for key, _ in oldest[:len(data) - LINK_CACHE_MAX_ENTRIES]:
            data.pop(key, None)


def link_cache_get(raw, force=False, now=None):
    now = time.time() if now is None else now
    url = normalize_link(raw)
    if not url:
        return {"ok": False, "hit": False, "error": "没找到链接"}
    if privacy_mode_on():
        return {"ok": True, "hit": False, "url": url,
                "reason": "privacy_mode"}
    if force:
        return {"ok": True, "hit": False, "url": url,
                "reason": "forced_reparse"}
    key = hashlib.sha256(url.encode("utf-8")).hexdigest()
    def fn(data):
        _link_cache_prune(data, now)
        entry = data.get(key)
        if not entry:
            return {"ok": True, "hit": False, "url": url}, True
        entry["hits"] = int(entry.get("hits") or 0) + 1
        entry["last_hit_at"] = int(now)
        return {"ok": True, "hit": True, "url": url,
                "summary": entry.get("summary"),
                "cached_at": entry.get("cached_at"),
                "age_seconds": int(now - (entry.get("cached_at") or now)),
                "hits": entry["hits"]}, True
    return _link_cache_locked(fn)


def link_cache_put(raw, summary, now=None):
    now = time.time() if now is None else now
    url = normalize_link(raw)
    summary = str(summary or "").strip()
    if not url:
        return {"ok": False, "error": "没找到链接"}
    if not summary:
        return {"ok": False, "error": "总结为空"}
    if privacy_mode_on():
        return {"ok": True, "stored": False, "reason": "privacy_mode"}
    key = hashlib.sha256(url.encode("utf-8")).hexdigest()
    def fn(data):
        _link_cache_prune(data, now)
        old = data.get(key) or {}
        data[key] = {"url": url, "summary": summary[:4000],
                     "cached_at": int(now),
                     "hits": int(old.get("hits") or 0),
                     "last_hit_at": old.get("last_hit_at")}
        _link_cache_prune(data, now)
        return {"ok": True, "stored": True, "url": url,
                "entries": len(data)}, True
    return _link_cache_locked(fn)


def link_cache_summary(now=None):
    now = time.time() if now is None else now
    data = load_json(LINK_CACHE_FILE) or {}
    if not isinstance(data, dict):
        data = {}
    fresh = [v for v in data.values() if isinstance(v, dict)
             and now - (v.get("cached_at") or 0)
             <= LINK_CACHE_TTL_SECONDS]
    return {"entries": len(fresh),
            "ttl_days": LINK_CACHE_TTL_SECONDS // 86400,
            "total_hits": sum(int(v.get("hits") or 0) for v in fresh)}


def cmd_link_cache(action, args):
    force = "--force" in args
    rest = [a for a in args if a != "--force"]
    if action == "get":
        result = link_cache_get(" ".join(rest), force=force)
    else:
        if not rest:
            print(json.dumps({"ok": False, "error": "missing link"},
                             ensure_ascii=False))
            return 1
        summary = sys.stdin.read() if len(rest) < 2 or rest[1] == "-" \
            else " ".join(rest[1:])
        result = link_cache_put(rest[0], summary)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result.get("ok") else 1



def task_fail(message_id, error=""):
    def fn(tasks):
        task = tasks.get(str(message_id))
        if not task:
            # 允许直接登记失败 (worker 没先 start 就失败)
            task = {"message_id": str(message_id), "description": "",
                    "started_at": int(time.time()), "supplements": []}
            tasks[str(message_id)] = task
        task["status"] = "failed"
        task["error"] = str(error)[:500]
        task["progress"] = f"失败: {str(error)[:120]}"
        task["finished_at"] = int(time.time())
        task["updated_at"] = task["finished_at"]
        return dict(task), True
    return _tasks_locked(fn)


def failed_task_list():
    def fn(tasks):
        items = [t for t in tasks.values() if t.get("status") == "failed"]
        items.sort(key=lambda t: t.get("finished_at", 0), reverse=True)
        return items, False
    try:
        return _tasks_locked(fn)
    except Exception:
        return []


def task_cancel(message_id=None):
    """取消指定/最近一个进行中任务。只标任务, 绝不停服务/守护。"""
    def fn(tasks):
        if message_id:
            task = tasks.get(str(message_id))
        else:
            active = [t for t in tasks.values()
                      if t.get("status") == "active"]
            active.sort(key=lambda t: t.get("started_at", 0))
            task = active[-1] if active else None
        if not task or task.get("status") != "active":
            return None, False
        task["status"] = "cancelled"
        task["progress"] = "已被主人叫停"
        task["finished_at"] = int(time.time())
        task["updated_at"] = task["finished_at"]
        return dict(task), True
    return _tasks_locked(fn)


def task_status(message_id):
    def fn(tasks):
        task = tasks.get(str(message_id))
        return (dict(task) if task else None), False
    return _tasks_locked(fn)


def task_add_supplement(message_id, text, supplement_message_id=None):
    """13: 补充折叠进进行中任务, 不另开任务。隐私内容不调用此函数。"""
    def fn(tasks):
        task = tasks.get(str(message_id))
        if not task or task.get("status") != "active":
            return None, False
        sups = task.setdefault("supplements", [])
        sups.append({"text": str(text)[:1000],
                     "message_id": str(supplement_message_id)
                     if supplement_message_id else None,
                     "at": int(time.time()), "read": False})
        task["updated_at"] = int(time.time())
        return dict(task), True
    return _tasks_locked(fn)


def task_supplements(message_id, peek=False):
    def fn(tasks):
        task = tasks.get(str(message_id))
        if not task:
            return [], False
        unread = [dict(x) for x in task.get("supplements") or []
                  if not x.get("read")]
        changed = False
        if unread and not peek:
            for x in task.get("supplements") or []:
                x["read"] = True
            changed = True
        return unread, changed
    return _tasks_locked(fn)


def execute_task_retry(task_id):
    """确认后重试失败任务: 标 active+retry_count, 写合成未处理
    inbox 记录重新唤醒 worker; 原文含失败原因与防重复副作用提醒。"""
    def fn(tasks):
        task = tasks.get(str(task_id))
        if not task or task.get("status") != "failed":
            return None, False
        task["status"] = "active"
        task["retry_count"] = int(task.get("retry_count") or 0) + 1
        task["progress"] = f"第 {task['retry_count']} 次重试已排队"
        task["updated_at"] = int(time.time())
        return dict(task), True
    task = _tasks_locked(fn)
    if not task:
        return {"ok": False, "error": "失败任务不存在或状态已变"}
    ctx = load_last_context() or {}
    sups = "\n".join(f"- {x.get('text', '')}"
                     for x in task.get("supplements") or [])
    synth_id = f"retry-{task_id}-{int(time.time())}"
    record = {
        "message_id": synth_id,
        "from_user_id": ctx.get("from_user_id") or owner_sender_id(),
        "text": (f"[重试任务] 请重新处理之前失败的任务，不要另开无关任务。\n"
                 f"原任务: {task.get('description', '')}\n"
                 f"上次失败: {task.get('error', '')}\n"
                 + (f"补充要求:\n{sups}\n" if sups else "")
                 + "注意防重复副作用: 先核对上次已完成的部分，"
                   "已发出的消息/已写入的数据不要重复执行。办完用 "
                   f"task-done {task_id} 标记，失败用 task-fail {task_id}。"),
        "context_token": ctx.get("context_token"),
        "received_at": round(time.time(), 3),
        "worker_command": "重试任务",
        "retry_of": str(task_id),
    }
    _append_inbox_record(record)
    return {"ok": True, "task": task, "synthetic_message_id": synth_id}


def _quick_failed_tasks_text():
    rows = failed_task_list()
    if not rows:
        return "主人，没有失败的任务。"
    lines = [f"主人，失败的任务有 {len(rows)} 个："]
    for n, t in enumerate(rows[:10], 1):
        lines.append(f"{n}. {t.get('description') or t.get('message_id')}"
                     f"\n   失败: {(t.get('error') or '')[:80]}")
    lines.append("重试发 `重试 序号`，我会先确认，避免重复执行已做完的部分。")
    return "\n\n".join(lines)


def _quick_retry_ask(index):
    rows = failed_task_list()
    if not (1 <= index <= len(rows)):
        return "主人，这个序号不在失败任务列表里，发 `重试任务` 看列表。"
    t = rows[index - 1]
    _confirm_set("task_retry", str(t.get("message_id")))
    return (f"主人，确认重试这个任务吗？\n\n> {t.get('description', '')}"
            f"\n\n上次失败: {(t.get('error') or '')[:120]}\n\n"
            "回 `确认重试` 我就重新办（5 分钟内有效），"
            "回 `取消` 放弃；会先核对已完成部分防重复副作用。")


def _quick_retry_confirm():
    ref = _confirm_take("task_retry")
    if not ref:
        return "主人，没有待确认的重试（可能已过期），先发 `重试任务`。"
    result = execute_task_retry(ref)
    if result.get("ok"):
        return "主人，已重新排队重试，办完或再失败我都会告诉你。"
    return f"主人，重试没排上：{result.get('error')}。"


def _quick_stop_text():
    task = task_cancel()
    if not task:
        return "主人，现在没有进行中的长任务，不用停。桥接服务照常运行。"
    return (f"主人，已叫停当前任务：{task.get('description', '')}。"
            "桥接服务不受影响，还能继续发消息。")


def task_done(message_id, result_text=""):
    def fn(tasks):
        task = tasks.get(str(message_id))
        if not task:
            return None, False
        task["status"] = "done"
        task["progress"] = result_text or "已完成"
        task["finished_at"] = int(time.time())
        task["updated_at"] = task["finished_at"]
        return task, True
    return _tasks_locked(fn)


def task_list(include_done=False):
    def fn(tasks):
        items = [t for t in tasks.values()
                 if include_done or t.get("status") == "active"]
        items.sort(key=lambda t: t.get("started_at", 0))
        return items, False
    return _tasks_locked(fn)


def active_task_summary(exclude_message_id=None):
    """给即时确认用的一句话进度, 没有进行中任务返回 None。"""
    try:
        items = [t for t in task_list()
                 if str(t.get("message_id")) != str(exclude_message_id)]
    except Exception:
        return None
    if not items:
        return None
    task = items[-1]
    minutes = max(0, int((time.time() - task.get("started_at", time.time())) // 60))
    elapsed = f"已进行约{minutes}分钟" if minutes else "刚开始"
    return (f"上一件事还在处理：{task.get('description', '')}"
            f"（{task.get('progress', '')}，{elapsed}）")


# ---------- 定期清理 (优化 7) + 健康指标 (优化 8) ----------

CLEANUP_INTERVAL_SECONDS = 24 * 3600
INBOX_RETENTION_DAYS = 90
OUTBOX_RETENTION_DAYS = 90
MEDIA_RETENTION_DAYS = 90
JSONL_KEEP_MIN = 200          # inbox/outbox 至少保留最近这么多条供查上下文
CLAIM_PROCESSED_DAYS = 7      # 已处理消息的认领标记保留天数
CLAIM_ANY_DAYS = 30           # 任何认领标记的最长保留天数
BACKUP_KEEP = 3               # bridge.py.bak-* 至少保留最近几份
BACKUP_RETENTION_DAYS = 30
LOG_MAX_BYTES = 5 * 1024 * 1024
LOG_KEEP = 3
TMP_RETENTION_DAYS = 1
DONE_TASK_RETENTION_DAYS = 30


def _file_size(path):
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


def _dir_stats(path):
    count = 0
    total = 0
    try:
        names = os.listdir(path)
    except OSError:
        return {"files": 0, "bytes": 0}
    for name in names:
        full = os.path.join(path, name)
        try:
            if os.path.isfile(full):
                count += 1
                total += os.path.getsize(full)
        except OSError:
            pass
    return {"files": count, "bytes": total}


def _rotate_bridge_log():
    """bridge.log 超过上限时轮转 (.2->.3, .1->.2, 当前->.1)。
    返回是否轮转了。cleanup 与 self-check 共用。"""
    if _file_size(LOG_FILE) <= LOG_MAX_BYTES:
        return False
    for i in range(LOG_KEEP - 1, 0, -1):
        src = f"{LOG_FILE}.{i}"
        if os.path.exists(src):
            os.replace(src, f"{LOG_FILE}.{i + 1}")
    os.replace(LOG_FILE, f"{LOG_FILE}.1")
    return True


def _read_lines(path):
    try:
        with open(path, encoding="utf-8") as f:
            return [line.rstrip("\n") for line in f if line.strip()]
    except OSError:
        return []


def _processed_ids():
    return {line.strip() for line in _read_lines(PROCESSED_FILE)
            if line.strip()}


def _rewrite_lines_locked(path, lines, mode=None):
    """在 <path>.lock 独占锁内原子重写文件 (与追加方的共享锁互斥)。"""
    lock_fd = os.open(path + ".lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX)
        tmp = path + ".cleanup.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            for line in lines:
                f.write(line + "\n")
        if mode is not None:
            os.chmod(tmp, mode)
        os.replace(tmp, path)
    finally:
        os.close(lock_fd)


def _prune_jsonl(path, is_expired, dry_run, mode=None):
    """删掉过期行, 但至少保留最近 JSONL_KEEP_MIN 行; 解析不了的行永不删。
    is_expired(record_dict) -> bool。返回 (删除条数, 删除字节数)。"""
    lines = _read_lines(path)
    if len(lines) <= JSONL_KEEP_MIN:
        return 0, 0
    keep_floor = len(lines) - JSONL_KEEP_MIN  # 这之前的行才允许删
    kept, removed, removed_bytes = [], 0, 0
    for idx, line in enumerate(lines):
        expired = False
        if idx < keep_floor:
            try:
                expired = bool(is_expired(json.loads(line)))
            except ValueError:
                expired = False
        if expired:
            removed += 1
            removed_bytes += len(line.encode()) + 1
        else:
            kept.append(line)
    if removed and not dry_run:
        _rewrite_lines_locked(path, kept, mode=mode)
    return removed, removed_bytes


def _media_max_bytes():
    """media 总量上限: settings.media_max_bytes 可配置 (字节),
    缺省/非法用默认 2 GiB; 设为 0 表示关闭总量清理。"""
    try:
        value = (load_json(SETTINGS_FILE) or {}).get("media_max_bytes")
        value = int(value)
    except (TypeError, ValueError, AttributeError):
        return MEDIA_TOTAL_MAX_BYTES
    return value if value >= 0 else MEDIA_TOTAL_MAX_BYTES


def _cap_jsonl_lines(path, max_lines=AUDIT_LOG_MAX_LINES,
                     dry_run=False, mode=0o600):
    """审计日志行数帽 (小件 5): 超过 max_lines 时只保留最新
    max_lines 行。读+重写全程持独占锁, 与追加方互斥不丢近期记录。
    返回删除行数。"""
    if not os.path.exists(path):
        return 0
    lock_fd = os.open(path + ".lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX)
        lines = _read_lines(path)
        if len(lines) <= max_lines:
            return 0
        removed = len(lines) - max_lines
        if not dry_run:
            tmp = path + ".cleanup.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                for line in lines[-max_lines:]:
                    f.write(line + "\n")
            if mode is not None:
                os.chmod(tmp, mode)
            os.replace(tmp, path)
        return removed
    finally:
        os.close(lock_fd)


def run_cleanup(dry_run=False, now=None):
    """优化 7: 清理过期数据。只动已处理/可再生的数据, 未处理消息、
    credentials、cursor、state、processed.log、语音参考样本永不触碰。
    dry_run=True 时只统计不删除。返回汇总 dict。"""
    now = now or time.time()
    summary = {"dry_run": bool(dry_run), "ran_at": int(now)}
    # 防两个 cleanup 同时跑 (poll 周期清理撞上手动清理)
    lock_fd = None
    if not dry_run:
        lock_fd = os.open(CLEANUP_STATE_FILE + ".lock",
                          os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(lock_fd)
            return {**summary, "skipped": "another cleanup is running"}
    try:
        processed = _processed_ids()
        # 第三轮第三梯队 35: 已处理隐私消息原文暂存随清理一并清除
        summary["privacy_purged"] = 0 if dry_run else \
            privacy_purge_processed(processed)
        inbox_cutoff = now - INBOX_RETENTION_DAYS * 86400
        removed, freed = _prune_jsonl(
            INBOX_FILE,
            lambda r: (str(r.get("message_id")) in processed
                       and (r.get("received_at") or 0) < inbox_cutoff),
            dry_run)
        summary["inbox_removed"] = removed
        summary["inbox_freed_bytes"] = freed

        outbox_cutoff = now - OUTBOX_RETENTION_DAYS * 86400
        removed, freed = _prune_jsonl(
            OUTBOX_FILE,
            lambda r: (r.get("sent_at") or 0) < outbox_cutoff,
            dry_run, mode=0o600)
        summary["outbox_removed"] = removed
        summary["outbox_freed_bytes"] = freed

        # media 附件: 超过保留期的文件 (含提取文本/分析结果)
        media_cutoff = now - MEDIA_RETENTION_DAYS * 86400
        # 引用缓存豁免: 近 30 天被引用/缓存的媒体不删
        exempt_paths = quoted_media_exempt_paths(now)
        summary["media_exempt_quoted"] = 0
        media_removed = media_freed = 0
        try:
            media_names = os.listdir(MEDIA_DIR)
        except OSError:
            media_names = []
        remaining = []  # (mtime, size, full) 年龄清理后仍在的文件
        for name in media_names:
            full = os.path.join(MEDIA_DIR, name)
            try:
                st = os.stat(full)
            except OSError:
                continue
            if not os.path.isfile(full):
                continue
            if full in exempt_paths:
                summary["media_exempt_quoted"] += 1
                remaining.append((st.st_mtime, st.st_size, full))
            elif st.st_mtime < media_cutoff:
                media_removed += 1
                media_freed += st.st_size
                if not dry_run:
                    try:
                        os.remove(full)
                    except OSError:
                        media_removed -= 1
                        media_freed -= st.st_size
                        remaining.append((st.st_mtime, st.st_size, full))
            else:
                remaining.append((st.st_mtime, st.st_size, full))
        summary["media_removed"] = media_removed
        summary["media_freed_bytes"] = media_freed

        # 小件 3: media 总量上限 (settings.media_max_bytes, 默认
        # 2 GiB, 0 关闭)。年龄清理后仍超限时按最旧优先删, 引用
        # 豁免与近 7 天文件豁免; 豁免导致仍超限时如实记 over_cap,
        # 不扩大误删。dry-run 只统计预览。
        media_max = _media_max_bytes()
        media_total = sum(size for _m, size, _f in remaining)
        summary["media_max_bytes"] = media_max
        summary["media_total_bytes"] = media_total
        cap_removed = cap_freed = 0
        summary["media_exempt_recent"] = 0
        if media_max and media_total > media_max:
            recent_cutoff = now - MEDIA_RECENT_EXEMPT_DAYS * 86400
            for mtime, size, full in sorted(remaining):
                if media_total - cap_freed <= media_max:
                    break
                if full in exempt_paths:
                    continue
                if mtime >= recent_cutoff:
                    summary["media_exempt_recent"] += 1
                    continue
                cap_removed += 1
                cap_freed += size
                if not dry_run:
                    try:
                        os.remove(full)
                    except OSError:
                        cap_removed -= 1
                        cap_freed -= size
            if cap_removed:
                log(f"cleanup: media over cap {media_total}B > "
                    f"{media_max}B, removed oldest {cap_removed} "
                    f"files freed {cap_freed}B dry_run={dry_run}")
        summary["media_cap_removed"] = cap_removed
        summary["media_cap_freed_bytes"] = cap_freed
        summary["media_total_after_bytes"] = media_total - cap_freed
        summary["media_over_cap"] = bool(
            media_max and media_total - cap_freed > media_max)

        # 认领标记: 已处理的留 7 天, 任何标记最长留 30 天
        claims_removed = 0
        try:
            claim_names = os.listdir(CLAIMS_DIR)
        except OSError:
            claim_names = []
        for name in claim_names:
            full = os.path.join(CLAIMS_DIR, name)
            try:
                age_days = (now - os.path.getmtime(full)) / 86400
            except OSError:
                continue
            if age_days > CLAIM_ANY_DAYS or (
                    name in processed and age_days > CLAIM_PROCESSED_DAYS):
                claims_removed += 1
                if not dry_run:
                    try:
                        os.rmdir(full)
                    except OSError:
                        try:
                            os.remove(full)
                        except OSError:
                            claims_removed -= 1
        summary["claims_removed"] = claims_removed

        # bridge.py 备份: 保留最近 BACKUP_KEEP 份, 更早且超过保留期的删
        backups = []
        try:
            for name in os.listdir(HERE):
                if name.startswith("bridge.py.bak"):
                    full = os.path.join(HERE, name)
                    try:
                        backups.append((os.path.getmtime(full), full))
                    except OSError:
                        pass
        except OSError:
            pass
        backups.sort(reverse=True)
        backup_cutoff = now - BACKUP_RETENTION_DAYS * 86400
        backups_removed = backups_freed = 0
        for mtime, full in backups[BACKUP_KEEP:]:
            if mtime < backup_cutoff:
                backups_removed += 1
                backups_freed += _file_size(full)
                if not dry_run:
                    try:
                        os.remove(full)
                    except OSError:
                        backups_removed -= 1
        summary["backups_removed"] = backups_removed
        summary["backups_freed_bytes"] = backups_freed

        # bridge.log 轮转: 超过上限时 .2->.3, .1->.2, 当前->.1
        summary["log_rotated"] = False
        if _file_size(LOG_FILE) > LOG_MAX_BYTES:
            summary["log_rotated"] = True
            if not dry_run:
                _rotate_bridge_log()

        # 临时文件: *.tmp 超过保留期删 (含各原子写的残留)
        tmp_cutoff = now - TMP_RETENTION_DAYS * 86400
        tmp_removed = 0
        try:
            here_names = os.listdir(HERE)
        except OSError:
            here_names = []
        for name in here_names:
            if not name.endswith(".tmp"):
                continue
            full = os.path.join(HERE, name)
            try:
                if os.path.isfile(full) and os.path.getmtime(full) < tmp_cutoff:
                    tmp_removed += 1
                    if not dry_run:
                        os.remove(full)
            except OSError:
                pass
        summary["tmp_removed"] = tmp_removed

        # 已完成任务: 超过保留期的删 (进行中的永不删)
        done_cutoff = now - DONE_TASK_RETENTION_DAYS * 86400

        def _prune_tasks(tasks):
            old = [mid for mid, t in tasks.items()
                   if t.get("status") == "done"
                   and (t.get("finished_at") or 0) < done_cutoff]
            if not dry_run:
                for mid in old:
                    tasks.pop(mid, None)
            return len(old), bool(old) and not dry_run
        try:
            summary["done_tasks_removed"] = _tasks_locked(_prune_tasks)
        except Exception:
            summary["done_tasks_removed"] = 0

        # 投递审计/引用缓存过期修剪 (30 天; dry-run 只统计)
        audit_cutoff = now - QUOTE_CACHE_RETENTION_DAYS * 86400
        removed, _freed = _prune_jsonl(
            DELIVERY_AUDIT_FILE,
            lambda r: (r.get("at") or 0) < audit_cutoff,
            dry_run, mode=0o600)
        summary["delivery_audit_removed"] = removed
        # 小件 5: 审计日志行数帽 (保留最新 AUDIT_LOG_MAX_LINES 行)
        summary["delivery_audit_capped_removed"] = _cap_jsonl_lines(
            DELIVERY_AUDIT_FILE, dry_run=dry_run)
        summary["selfheal_log_capped_removed"] = _cap_jsonl_lines(
            SELFHEAL_LOG_FILE, dry_run=dry_run)
        if not dry_run:
            delivery_sweep(now)
            quote_cache_backfill(now)
        summary["freed_bytes"] = (
            summary["inbox_freed_bytes"] + summary["outbox_freed_bytes"]
            + media_freed + cap_freed + backups_freed)
        if not dry_run:
            save_json(CLEANUP_STATE_FILE,
                      {"last_run_at": int(now), "last_summary": summary},
                      mode=0o600)
            log(f"cleanup: inbox-{summary['inbox_removed']} "
                f"outbox-{summary['outbox_removed']} "
                f"media-{media_removed} claims-{claims_removed} "
                f"backups-{backups_removed} tmp-{tmp_removed} "
                f"log_rotated={summary['log_rotated']} "
                f"freed={summary['freed_bytes']}B")
        return summary
    finally:
        if lock_fd is not None:
            os.close(lock_fd)


def maybe_run_periodic_cleanup():
    """poll 调用: 距上次清理超过 24 小时 (或从未清理) 就跑一次。
    清理失败只记日志, 绝不影响收消息。"""
    try:
        state = load_json(CLEANUP_STATE_FILE) or {}
        last = state.get("last_run_at") or 0
        if time.time() - last >= CLEANUP_INTERVAL_SECONDS:
            run_cleanup()
    except Exception as e:
        log(f"cleanup: periodic run failed err={e}")


_health_last_write = 0.0


def update_health_state(force=False, **fields):
    """优化 8: poll 把心跳写到 health-state.json。普通心跳最多 15 秒
    写一次防频繁写盘; 错误/收到消息等重要事件 force=True 立即写。"""
    global _health_last_write
    now = time.time()
    if not force and now - _health_last_write < 15:
        return
    _health_last_write = now
    try:
        state = load_json(HEALTH_FILE) or {}
        state.update(fields)
        state["heartbeat_at"] = int(now)
        save_json(HEALTH_FILE, state, mode=0o600)
    except Exception:
        pass  # 心跳写失败绝不影响收消息


def collect_health(now=None, with_probe=False):
    """优化 8: 汇总桥接健康指标并给出 healthy/degraded/down 总状态。
    不含任何凭据值。"""
    now = now or time.time()
    reasons = []
    level = 0  # 0 healthy, 1 degraded, 2 down

    def flag(new_level, reason):
        nonlocal level
        level = max(level, new_level)
        reasons.append(reason)

    c = creds()
    bound = bool(c and c.get("bot_token"))
    token_stale = bool((load_json(STATE_FILE) or {}).get("token_stale"))
    if not bound:
        flag(2, "未绑定微信账号")
    if token_stale:
        flag(2, "绑定已失效 (-14), 需要重新扫码")
    # 可靠性四项: 活探针 (限频缓存) / 账本 / 损坏文件 / 待提交游标
    probe = probe_token(now) if with_probe else None
    if probe and probe.get("status") == "stale":
        flag(2, "活探针确认绑定失效 (getconfig -14), 需要重新扫码")
    elif probe and probe.get("status") == "error":
        flag(1, "活探针失败 (getconfig 无响应或报错)")
    ledger = ledger_status()
    if not ledger.get("ok"):
        flag(1, "发送账本损坏, 发送已 fail-closed 拒绝, "
                "需人工 send-ledger-repair")
    corrupt_files = check_state_files(isolate=False)
    if corrupt_files:
        flag(1, "状态文件损坏: "
             + ", ".join(p["file"] for p in corrupt_files))
    cursor_pending = os.path.exists(CURSOR_PENDING_FILE)
    if cursor_pending:
        flag(1, "游标待提交账本未补交 (commit 失败待恢复)")
    ctx_info = context_token_age_info(now)
    if bound and ctx_info["saved"] and (
            ctx_info["near_expiry"] or ctx_info["expired_est"]
            or ctx_info["stale"]):
        flag(1, "context_token 临近/已过预计过期 (约 4.5 小时经验值), "
                "主动推送可能失败; 发一句微信即可刷新, 不用重扫")
    bind_welcome_failed_at = (load_json(STATE_FILE) or {}).get(
        "bind_welcome_failed_at")
    if bind_welcome_failed_at:
        flag(1, "绑定欢迎消息发送失败, 新绑定可能未真正通")

    hb = load_json(HEALTH_FILE) or {}

    def age(key):
        ts = hb.get(key)
        return int(now - ts) if ts else None

    heartbeat_age = age("heartbeat_at")
    last_ok_age = age("last_poll_ok_at")
    fail_streak = hb.get("fail_streak") or 0
    if not hb:
        flag(1, "尚无心跳记录 (poll 重启加载新代码后生成)")
    elif heartbeat_age is not None and heartbeat_age > 180:
        flag(2, f"poll 心跳已 {heartbeat_age} 秒未更新, 进程可能已停")
    if fail_streak >= 5:
        flag(1, f"长轮询连续失败 {fail_streak} 次")

    processed = _processed_ids()
    inbox_records = []
    for line in _read_lines(INBOX_FILE):
        try:
            inbox_records.append(json.loads(line))
        except ValueError:
            pass
    unprocessed = [r for r in inbox_records
                   if str(r.get("message_id")) not in processed]
    oldest_wait = None
    if unprocessed:
        oldest = min((r.get("received_at") or now) for r in unprocessed)
        oldest_wait = int(now - oldest)
        if oldest_wait > 600:
            flag(1, f"有未处理消息已等待 {oldest_wait} 秒")

    day_ago = now - 86400
    sent_24h = []
    for line in _read_lines(OUTBOX_FILE):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if (entry.get("sent_at") or 0) >= day_ago:
            sent_24h.append(entry)
    sent_ok = sum(1 for e in sent_24h if e.get("ok"))
    success_rate = (round(sent_ok / len(sent_24h), 3)
                    if sent_24h else None)
    if success_rate is not None and len(sent_24h) >= 5 and success_rate < 0.9:
        flag(1, f"近 24 小时发送成功率 {success_rate:.0%}")
    delivery = delivery_stats(now)
    if delivery["silent_drop_24h"] >= 3:
        flag(1, f"近 24 小时静默丢弃 {delivery['silent_drop_24h']} 次"
                " (服务端假装成功实际吞掉)")
    # 无回声告警校准见 delivery_anomaly: 服务端不回送机器人消息时
    # 无回声不构成漏回证据, 不降级
    no_echo_total = delivery["no_echo_24h"] + delivery["pending_overdue"]
    if no_echo_total >= 5 and delivery["confirmed_24h"] >= 1:
        flag(1, f"近 24 小时投递无回声 {no_echo_total} 次"
                f" (已确认 {delivery['confirmed_24h']} 次), 可能有漏回")
    attempts = [e["attempts"] for e in sent_24h
                if isinstance(e.get("attempts"), (int, float))]

    try:
        active = task_list()
    except Exception:
        active = []
    cleanup_state = load_json(CLEANUP_STATE_FILE) or {}
    last_cleanup = cleanup_state.get("last_run_at")
    cleanup_age = int(now - last_cleanup) if last_cleanup else None
    if cleanup_age is not None and cleanup_age > 48 * 3600:
        flag(1, "定期清理已超过 48 小时未运行")
    try:
        mem = memory_status()
    except Exception:
        mem = {}
    mem_age = (int(now - mem["last_consolidated_at"])
               if mem.get("last_consolidated_at") else None)
    if mem.get("pending_consolidation") and (
            mem_age is None or mem_age > 8 * 86400):
        flag(1, f"记忆整理待办 {mem['pending_consolidation']} 条"
                "且超过 8 天未整理 (见 MEMORY_POLICY.md)")
    _rq = reply_quota_summary(now)
    if _rq.get("blocked_recently") and \
            _rq.get("max_count", 0) >= REPLY_QUOTA_LIMIT:
        flag(1, "iLink 回复配额已到上限 (单条入站最多回 10 条), "
                "已停发等主人新消息刷新")
    media_stats = _dir_stats(MEDIA_DIR)
    media_max = _media_max_bytes()

    return {
        "status": ("healthy", "degraded", "down")[level],
        "reasons": reasons,
        "bound": bound,
        "token_stale": token_stale,
        "poll": {
            "pid": hb.get("poll_pid"),
            "started_at": hb.get("poll_started_at"),
            "heartbeat_age_seconds": heartbeat_age,
            "last_poll_ok_age_seconds": last_ok_age,
            "last_poll_error_at": hb.get("last_poll_error_at"),
            "last_error": hb.get("last_error"),
            "fail_streak": fail_streak,
            "last_message_at": hb.get("last_message_at"),
        },
        "inbox": {
            "total": len(inbox_records),
            "unprocessed": len(unprocessed),
            "oldest_unprocessed_wait_seconds": oldest_wait,
            "bytes": _file_size(INBOX_FILE),
        },
        "outbox": {
            "bytes": _file_size(OUTBOX_FILE),
            "sent_24h": len(sent_24h),
            "sent_ok_24h": sent_ok,
            "success_rate_24h": success_rate,
            "avg_attempts_24h": (round(sum(attempts) / len(attempts), 2)
                                 if attempts else None),
        },
        "delivery": delivery,
        "probe": probe,
        "send_ledger": ledger,
        "corrupt_files": corrupt_files,
        "cursor_pending_commit": cursor_pending,
        "alerts": alert_summary(),
        "active_tasks": len(active),
        "unknown_senders": unknown_senders_summary(),
        "dead_letter": dead_letter_summary(),
        "approval_reminder": approval_reminder_summary(now),
        "confirmations": confirmations_summary(now),
        "reply_quota": reply_quota_summary(now),
        "task_heartbeat": task_heartbeat_summary(now),
        "link_cache": link_cache_summary(now),
        "quota_cache": quota_freshness(now),
        "whitelist_senders": len(allowed_senders()),
        "failed_tasks": len(failed_task_list()),
        "agent_backlog": agent_backlog_info(now),
        "bind_welcome_failed_at": bind_welcome_failed_at,
        "context_token": ctx_info,
        # 小件 3: media 总量与上限一并暴露
        "media": {**media_stats,
                  "max_bytes": media_max,
                  "over_cap": bool(media_max and
                                   media_stats["bytes"] > media_max)},
        # 认领标记是目录不是文件, 单独数条目
        "claims": len(os.listdir(CLAIMS_DIR))
        if os.path.isdir(CLAIMS_DIR) else 0,
        "log_bytes": _file_size(LOG_FILE),
        "selfheal": _selfheal_recent(now),
        "cleanup": {
            "last_run_at": last_cleanup,
            "age_seconds": cleanup_age,
            "last_summary": cleanup_state.get("last_summary"),
        },
        "memory": {
            "pending_consolidation": mem.get("pending_consolidation"),
            "last_consolidated_at": mem.get("last_consolidated_at"),
            "last_consolidated_age_seconds": mem_age,
            "shared_memory_bytes": mem.get("shared_memory_bytes"),
        },
        "checked_at": int(now),
    }


# ---------- 自动发现并修补 bug (优化 48) ----------
# self-check 检测常见异常并默认执行安全修复: 清孤儿认领、已回复
# 消息补标记 processed、日志轮转、过期暂存清理、心跳停滞时重启
# poll 服务。每项修复记入 selfheal-log.jsonl (0600)。代码级修复
# 不在这里自动做, 仍须 worker 备份+测试+失败回滚后汇报。
# --dry-run 只检测不改动、不写日志。

SELFHEAL_UNPROCESSED_WAIT = 300     # 未处理消息等待超 5 分钟报警
SELFHEAL_ORPHAN_CLAIM_SECONDS = 600  # 认领超 10 分钟视为孤儿
SELFHEAL_HEARTBEAT_STALE = 180      # 心跳超 3 分钟未更新视为停滞
SELFHEAL_PENDING_BACKLOG = 5        # 未处理积压达到 5 条报警
SELFHEAL_DISK_FREE_MIN = 1024 ** 3  # 磁盘可用空间低于 1 GiB 报警
SELFHEAL_MEDIA_MAX = 500 * 1024 * 1024  # 附件目录超 500 MiB 报警


def _selfheal_log(entry):
    """把一条自愈记录追加到 selfheal-log.jsonl (0600)。
    记录失败绝不影响自检本身。entry 不含任何凭据/消息原文。"""
    try:
        lock_fd = os.open(SELFHEAL_LOG_FILE + ".lock",
                          os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX)
            fd = os.open(SELFHEAL_LOG_FILE,
                         os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            try:
                os.fchmod(fd, 0o600)
                os.write(fd, (json.dumps(entry, ensure_ascii=False)
                              + "\n").encode())
            finally:
                os.close(fd)
        finally:
            os.close(lock_fd)
    except OSError as e:
        log(f"selfheal: log write failed err={e}")


def _selfheal_entries():
    entries = []
    for line in _read_lines(SELFHEAL_LOG_FILE):
        try:
            entries.append(json.loads(line))
        except ValueError:
            continue
    return entries


def _selfheal_recent(now=None):
    """控制台/health 用的自愈摘要: 最近修复时间与近 24 小时修复数。"""
    now = now or time.time()
    try:
        entries = _selfheal_entries()
    except Exception:
        entries = []
    fixes = [e for e in entries if e.get("result") == "fixed"]
    return {
        "log_bytes": _file_size(SELFHEAL_LOG_FILE),
        "last_fix_at": max((e.get("at") or 0 for e in fixes), default=None),
        "fixes_24h": sum(1 for e in fixes
                         if (e.get("at") or 0) >= now - 86400),
        "recent": fixes[-5:],
    }


def _append_processed_ids(ids):
    """批量补标记 processed.log (已标记的跳过), 返回新标记条数。"""
    done = _processed_ids()
    added = 0
    with open(PROCESSED_FILE, "a", encoding="utf-8") as f:
        for mid in ids:
            mid = str(mid)
            if mid not in done:
                f.write(mid + "\n")
                done.add(mid)
                added += 1
    return added


def self_check(dry_run=False, now=None, restart_service=True):
    """检测常见异常并 (默认) 执行安全修复, 返回报告 dict。

    issues: [{code, detail, severity, fixable, fixed, action?}]
    fixes:  [{code, action, result, detail}]
    summary: {found, fixed, unfixed}
    只做安全动作: 清孤儿认领、补标记、日志轮转、过期暂存清理、
    心跳停滞时重启 poll 服务。不删用户数据、不改代码、不碰凭据。"""
    now = now or time.time()
    issues = []
    fixes = []

    def add_issue(code, detail, fixable=False, severity="warn"):
        issue = {"code": code, "detail": detail, "severity": severity,
                 "fixable": bool(fixable), "fixed": False}
        issues.append(issue)
        return issue

    def record_fix(code, action, detail, issue=None):
        fixes.append({"code": code, "action": action,
                      "result": "fixed", "detail": detail})
        if issue is not None:
            issue["fixed"] = True
            issue["action"] = action
        if not dry_run:
            _selfheal_log({"at": int(now), "code": code,
                           "action": action, "result": "fixed",
                           "detail": detail})

    health_before = collect_health(now)

    # 0) hook 定义合法性: poll_interval_secs 必须在 5..604800,
    #    小于 5 会让整个 hook 定义失效、轮询停止、新消息永不唤醒
    #    (2026-12-12 提速改 1 秒曾导致漏回)。发现即自动改回 5。
    hook_def_file = os.path.expanduser(
        "~/hooks/definitions/wechat-inbox.json")
    try:
        with open(hook_def_file) as f:
            hook_def = json.load(f)
        interval = hook_def.get("poll_interval_secs")
        if not isinstance(interval, (int, float)) \
                or interval < 5 or interval > 604800:
            issue = add_issue(
                "hook_poll_interval_invalid",
                f"hook 轮询间隔 {interval} 不合法 (须 5..604800),"
                "会导致新消息不唤醒漏回",
                fixable=True, severity="error")
            if not dry_run:
                hook_def["poll_interval_secs"] = 5
                with open(hook_def_file, "w") as f:
                    json.dump(hook_def, f, ensure_ascii=False, indent=2)
                record_fix("hook_poll_interval_invalid",
                           "hook 轮询间隔改回 5 秒",
                           f"{interval} -> 5", issue)
    except (OSError, ValueError):
        pass

    processed = _processed_ids()
    inbox_records = []
    for line in _read_lines(INBOX_FILE):
        try:
            inbox_records.append(json.loads(line))
        except ValueError:
            continue

    def unprocessed_records():
        return [r for r in inbox_records
                if str(r.get("message_id")) not in processed]

    # 1) 已回复却没标记 processed: 快捷指令记录 (回复在写 inbox 前
    #    已发出) 或长任务已 done 的消息, 补标记防 degraded/重复处理。
    tasks = load_json(TASKS_FILE) or {}
    if not isinstance(tasks, dict):
        tasks = {}
    replied_unmarked = [
        r for r in unprocessed_records()
        if r.get("quick_command")
        or (tasks.get(str(r.get("message_id"))) or {}).get("status")
        == "done"]
    if replied_unmarked:
        issue = add_issue(
            "replied_not_marked",
            f"{len(replied_unmarked)} 条已回复消息未标记已处理",
            fixable=True)
        if not dry_run:
            added = _append_processed_ids(
                [r.get("message_id") for r in replied_unmarked])
            processed = _processed_ids()
            record_fix("replied_not_marked", "补标记已处理",
                       f"补标记 {added} 条", issue)

    # 2) 孤儿 claim: 认领超 10 分钟 (原 worker 可能已死/卡住),
    #    清掉认领标记让后续 worker 能重新认领处理。
    orphan_claims = []
    try:
        claim_names = os.listdir(CLAIMS_DIR)
    except OSError:
        claim_names = []
    for name in claim_names:
        if name in processed:
            continue  # 已处理消息的认领标记按保留期留存, 不是孤儿
        full = os.path.join(CLAIMS_DIR, name)
        try:
            age = now - os.path.getmtime(full)
        except OSError:
            continue
        if age > SELFHEAL_ORPHAN_CLAIM_SECONDS:
            orphan_claims.append((name, full, int(age)))
    orphan_fixed = False
    if orphan_claims:
        issue = add_issue(
            "orphan_claims",
            f"{len(orphan_claims)} 个孤儿认领 (最久 "
            f"{max(a for _, _, a in orphan_claims)} 秒)",
            fixable=True)
        if not dry_run:
            removed = 0
            for _name, full, _age in orphan_claims:
                try:
                    os.rmdir(full)
                    removed += 1
                except OSError:
                    try:
                        os.remove(full)
                        removed += 1
                    except OSError:
                        pass
            if removed:
                orphan_fixed = True
                record_fix("orphan_claims", "清理孤儿认领",
                           f"清理 {removed} 个, 相关消息可被重新认领",
                           issue)

    # 3) 未处理等待过久 / pending 积压 (补标记与清孤儿后重新算)。
    pending = unprocessed_records()
    if pending:
        oldest_wait = int(now - min(
            (r.get("received_at") or now) for r in pending))
        if oldest_wait > SELFHEAL_UNPROCESSED_WAIT:
            issue = add_issue(
                "unprocessed_stale",
                f"有未处理消息已等待 {oldest_wait} 秒"
                f" (共 {len(pending)} 条)",
                fixable=orphan_fixed)
            if orphan_fixed:
                issue["fixed"] = True
                issue["action"] = "已清孤儿认领, 等待 worker 重新处理"
        if len(pending) >= SELFHEAL_PENDING_BACKLOG:
            issue = add_issue(
                "pending_backlog",
                f"未处理消息积压 {len(pending)} 条",
                fixable=orphan_fixed)
            if orphan_fixed:
                issue["fixed"] = True
                issue["action"] = "已清孤儿认领, 等待 worker 重新处理"

    # 4) outbox 近 1 小时: 重复同文发送 / 发送失败率异常 (只报告,
    #    已发出的消息撤不回; 防重复逻辑见优化 48 前的 bugfix)。
    hour_ago = now - 3600
    recent_out = []
    for line in _read_lines(OUTBOX_FILE):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if (entry.get("sent_at") or 0) >= hour_ago:
            recent_out.append(entry)
    text_counts = {}
    for entry in recent_out:
        text = (entry.get("text") or "").strip()
        # 快捷指令/即时确认是模板回复: 主人连发两次「帮助」就会
        # 收到两份相同菜单, 属正常, 不算重复发送 bug (2026-12-13)
        if entry.get("source") in ("quick", "ack", "save-hint"):
            continue
        if entry.get("ok") and text and text != "[隐私模式回复]":
            text_counts[text] = text_counts.get(text, 0) + 1
    dup_extra = sum(c - 1 for c in text_counts.values() if c > 1)
    if dup_extra:
        add_issue("duplicate_sends",
                  f"近 1 小时有 {dup_extra} 条重复同文发送")
    if len(recent_out) >= 5:
        ok_count = sum(1 for e in recent_out if e.get("ok"))
        rate = ok_count / len(recent_out)
        if rate < 0.9:
            add_issue("send_failure_rate",
                      f"近 1 小时发送成功率 {rate:.0%}"
                      f" ({ok_count}/{len(recent_out)})")

    # 4b) 投递可靠性: 静默丢弃/无回声连续异常只报告不自动重发
    # (重发可能重复); 守护据此在主聊天提醒, worker 如实告知主人。
    delivery_sweep(now)
    dstats = delivery_stats(now)
    if delivery_anomaly(dstats):
        add_issue("delivery_anomaly",
                  f"近 24 小时静默丢弃 {dstats['silent_drop_24h']} 次、"
                  f"投递无回声 {dstats['no_echo_24h']} 次, "
                  "可能有消息没真正送达 (只审计未自动重发)",
                  severity="error" if dstats["silent_drop_24h"] >= 3
                  else "warn")

    # 5) poll 心跳停滞: 重启服务 (在 poll 进程内运行时不重启自己)。
    heartbeat_age = health_before["poll"]["heartbeat_age_seconds"]
    if heartbeat_age is not None and heartbeat_age > SELFHEAL_HEARTBEAT_STALE:
        issue = add_issue(
            "heartbeat_stale",
            f"poll 心跳已 {heartbeat_age} 秒未更新",
            fixable=True, severity="error")
        if not dry_run and restart_service:
            if health_before["poll"].get("pid") == os.getpid():
                issue["detail"] += " (自检在 poll 进程内运行, 跳过重启)"
            else:
                try:
                    proc = subprocess.run(
                        ["systemctl", "restart", "wechat-bridge.service"],
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                        timeout=30)
                    if proc.returncode == 0:
                        record_fix("heartbeat_stale", "重启 poll 服务",
                                   "systemctl restart 成功", issue)
                    else:
                        issue["detail"] += (
                            " (重启失败: "
                            + proc.stderr.decode("utf-8", "replace")
                            .strip()[:200] + ")")
                except Exception as e:
                    issue["detail"] += f" (重启失败: {e})"

    # 6) 绑定失效: 只能主人重新扫码, 自动修不了。
    if health_before["token_stale"]:
        add_issue("token_stale", "微信绑定已失效, 需要重新扫码",
                  severity="error")
    elif not health_before["bound"]:
        add_issue("not_bound", "尚未绑定微信账号", severity="error")

    # 7) 日志过大: 轮转。
    log_bytes = _file_size(LOG_FILE)
    if log_bytes > LOG_MAX_BYTES:
        issue = add_issue("log_too_large",
                          f"bridge.log 已 {log_bytes // 1024} KiB",
                          fixable=True)
        if not dry_run and _rotate_bridge_log():
            record_fix("log_too_large", "日志轮转",
                       "bridge.log 已轮转", issue)

    # 8) 磁盘可用过低 / 附件目录过大: 跑既有安全清理 (只动过期
    #    已处理/可再生数据, 见 run_cleanup)。
    try:
        disk_free = shutil.disk_usage(HERE).free
    except OSError:
        disk_free = None
    media_bytes = _dir_stats(MEDIA_DIR)["bytes"]
    if (disk_free is not None and disk_free < SELFHEAL_DISK_FREE_MIN) \
            or media_bytes > SELFHEAL_MEDIA_MAX:
        detail = []
        if disk_free is not None and disk_free < SELFHEAL_DISK_FREE_MIN:
            detail.append(f"磁盘可用仅 {disk_free // (1024 ** 2)} MiB")
        if media_bytes > SELFHEAL_MEDIA_MAX:
            detail.append(f"附件目录 {media_bytes // (1024 ** 2)} MiB")
        issue = add_issue("disk_pressure", "；".join(detail),
                          fixable=True)
        if not dry_run:
            try:
                summary = run_cleanup()
                record_fix(
                    "disk_pressure", "运行安全清理",
                    f"清理释放 {summary.get('freed_bytes', 0)} 字节",
                    issue)
            except Exception as e:
                issue["detail"] += f" (清理失败: {e})"

    # 9) 过期暂存: 已处理隐私原文暂存、sent-replies 过期去重记录。
    expired_temp = 0
    privacy_data = load_json(PRIVACY_PENDING_FILE) or {}
    if isinstance(privacy_data, dict):
        expired_temp += sum(1 for k in privacy_data
                            if str(k) in processed)
    sent_replies_path = os.path.join(HERE, "sent-replies.json")
    sent_replies = load_json(sent_replies_path) or {}
    stale_dedup = 0
    if isinstance(sent_replies, dict):
        stale_dedup = sum(
            1 for v in sent_replies.values()
            if now - (v if isinstance(v, (int, float)) else 0) >= 3600)
    if expired_temp or stale_dedup:
        issue = add_issue(
            "expired_temp",
            f"过期暂存: 隐私暂存 {expired_temp} 条、"
            f"去重记录 {stale_dedup} 条",
            fixable=True)
        if not dry_run:
            purged = privacy_purge_processed(processed) \
                if expired_temp else 0
            pruned = 0
            if stale_dedup and isinstance(sent_replies, dict):
                kept = {k: v for k, v in sent_replies.items()
                        if now - (v if isinstance(v, (int, float))
                                  else 0) < 3600}
                pruned = len(sent_replies) - len(kept)
                try:
                    save_json(sent_replies_path, kept, mode=0o600)
                except Exception:
                    pruned = 0
            if purged or pruned:
                record_fix("expired_temp", "清理过期暂存",
                           f"隐私暂存 {purged} 条、去重记录 {pruned} 条",
                           issue)

    # 9b) 可靠性四项: 状态文件损坏隔离 + 账本 fail-closed 报告。
    # 可自动隔离的改名保留现场 (.corrupt-时间戳) 后桥接按缺省
    # 重建; 账本/凭据绝不自动隔离 (账本需人工修复防重发)。
    corrupt = check_state_files(isolate=not dry_run)
    if corrupt:
        isolated = [p for p in corrupt if p.get("isolated_to")]
        manual = [p for p in corrupt if not p.get("isolated_to")]
        issue = add_issue(
            "corrupt_state_files",
            "状态文件损坏: " + ", ".join(
                p["file"] + (f" -> {p['isolated_to']}"
                             if p.get("isolated_to") else " (需人工处理)")
                for p in corrupt),
            fixable=bool(isolated),
            severity="error" if manual else "warn")
        if isolated and not manual:
            record_fix("corrupt_state_files", "隔离损坏文件保留现场",
                       f"隔离 {len(isolated)} 个", issue)
        elif isolated:
            issue["action"] = f"已隔离 {len(isolated)} 个, 其余需人工"
    if not ledger_status().get("ok"):
        add_issue("ledger_corrupt", LEDGER_REPAIR_HINT,
                  severity="error")
    if os.path.exists(CURSOR_PENDING_FILE):
        _pc, _pok = (None, True) if dry_run else \
            retry_pending_cursor_commit()
        add_issue("cursor_pending_commit",
                  "游标待提交账本" + ("已补交" if _pc else
                                      "未补交, 等磁盘恢复后自动补交"),
                  fixable=bool(_pc))
        if _pc:
            for issue in issues:
                if issue["code"] == "cursor_pending_commit":
                    record_fix("cursor_pending_commit", "补交游标",
                               "待提交游标已推进", issue)

    # 10) health 总状态异常 (与上面子项重复时只作汇总一条)。
    if health_before["status"] != "healthy" and health_before["reasons"]:
        add_issue("health_" + health_before["status"],
                  "；".join(health_before["reasons"]),
                  severity="error" if health_before["status"] == "down"
                  else "warn")

    health_after = collect_health(now) if not dry_run else health_before
    if health_after["status"] == "healthy":
        for issue in issues:
            if issue["code"].startswith("health_"):
                issue["fixed"] = True
                issue["action"] = "安全修复后健康状态已恢复"

    # 未修复问题记日志 (同 code 1 小时内只记一次, 防守护每 5 分钟刷屏)
    if not dry_run:
        recent_unfixed = {
            e.get("code") for e in _selfheal_entries()
            if e.get("result") == "unfixed"
            and (e.get("at") or 0) >= now - 3600}
        for issue in issues:
            if not issue["fixed"] and issue["code"] not in recent_unfixed:
                _selfheal_log({"at": int(now), "code": issue["code"],
                               "action": "仅检测报告", "result": "unfixed",
                               "detail": issue["detail"]})

    # 告警防抖状态机: 守护每 5 分钟跑 self-check 时在此评估,
    # 到期告警主动推微信, 动作列表供守护在主聊天同步;
    # dry-run 不落状态不发送
    try:
        alert_actions = _evaluate_alerts(
            now=now, health=health_after,
            dispatch=not dry_run, dry_run=dry_run)
    except Exception as e:
        log(f"alert: self-check evaluate failed err={e}")
        alert_actions = []
    fixed_count = sum(1 for i in issues if i["fixed"])
    return {
        # 小件 1: 陌生发送者计数暴露 (只报告不自动批准/回复;
        # 批准只能主聊天确认后改白名单, 见 unknown-senders 命令)
        "unknown_senders": unknown_senders_summary(),
        "alerts": alert_actions,
        "ok": fixed_count == len(issues),
        "dry_run": bool(dry_run),
        "checked_at": int(now),
        "health_before": health_before["status"],
        "health_after": health_after["status"],
        "issues": issues,
        "fixes": fixes,
        "summary": {"found": len(issues), "fixed": fixed_count,
                    "unfixed": len(issues) - fixed_count},
    }


def cmd_self_check(args):
    """优化 48: 自动发现并修补 bug。--dry-run 只检测不改动。
    有未修复问题时退出码 1, 方便守护脚本判断。"""
    report = self_check(dry_run="--dry-run" in args)
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report["ok"] else 1


# ---------- 使用习惯分析 (优化 49) ----------
# 从历史流水识别常用功能与优化机会: 只输出聚合统计, 不输出消息
# 原文全文; 隐私模式占位记录不纳入; 重复请求只给脱敏后的模式
# 片段 (链接/邮箱/长数字打码, 截断 40 字)。

_INSIGHT_INTENTS = {
    "天气": ("天气", "下雨", "温度"),
    "博客": ("博客", "文章", "阅读数", "评论"),
    "邮件": ("邮件", "邮箱", "发邮件"),
    "额度": ("额度", "用量", "词元"),
    "状态任务": ("状态", "任务", "进度", "自检", "控制台"),
    "提醒待办": ("提醒我", "待办", "提醒"),
    "日程": ("日程", "开会", "安排"),
    "打卡习惯": ("打卡", "习惯"),
    "文件床存文件": ("文件床", "直链", "存文件", "云盘"),
    "视频链接": ("抖音", "小红书", "bilibili", "B站", "快手", "视频"),
    "图片处理": ("图片", "照片", "截图", "转文字", "压缩", "表情"),
    "翻译润色": ("翻译", "润色", "改写"),
    "行情汇率": ("股票", "基金", "汇率", "自选"),
    "游戏故事": ("游戏", "成语", "猜数字", "讲故事", "故事"),
    "总结搜索": ("总结", "搜 ", "搜索", "纪要"),
    "语音": ("语音", "说话", "听"),
    "优化修复": ("优化", "bug", "修复", "升级", "功能"),
}
_INSIGHT_FOLLOWUP_RE = re.compile(
    r"还没|怎么还|不回复|没回|好了吗|看完吗|看好吗|进度呢|"
    r"太慢|掉线|重复|炸弹|催")
_INSIGHT_MASK_RE = re.compile(
    r"https?://\S+|[\w.+-]+@[\w-]+\.[\w.]+|\d{6,}")


def _insight_rows(path):
    rows = []
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    continue
    except OSError:
        pass
    return rows


def _insight_mask(text):
    return _INSIGHT_MASK_RE.sub("…", text or "")


def usage_insights(days=30, now=None):
    """聚合分析近 days 天流水, 供「优化建议」与每周分析 cron 用。"""
    from collections import Counter
    now = now or time.time()
    cutoff = now - days * 86400
    tz = timezone(timedelta(hours=8))
    inbox = [r for r in _insight_rows(INBOX_FILE)
             if (r.get("received_at") or 0) >= cutoff]
    outbox = [r for r in _insight_rows(OUTBOX_FILE)
              if (r.get("sent_at") or 0) >= cutoff]

    quick = Counter()
    worker_cmds = Counter()
    msg_types = Counter()
    attach_types = Counter()
    intents = Counter()
    repeated = Counter()
    hours = Counter()
    weekdays = Counter()
    followups = 0
    privacy_skipped = 0
    text_lens = []
    for r in inbox:
        text = (r.get("text") or "").strip()
        if r.get("privacy") or text.startswith("[隐私模式"):
            privacy_skipped += 1
            continue
        if r.get("quick_command"):
            quick[str(r["quick_command"]).split()[0]] += 1
        if r.get("worker_command"):
            worker_cmds[str(r["worker_command"]).split()[0]] += 1
        atts = [a for a in (r.get("attachments") or [])
                if isinstance(a, dict)]
        for a in atts:
            attach_types[a.get("type") or a.get("kind") or "other"] += 1
        if atts:
            msg_types[atts[0].get("type") or "attachment"] += 1
        elif text.startswith("[语音转文字]"):
            msg_types["voice"] += 1
        elif "http://" in text or "https://" in text:
            msg_types["link"] += 1
        elif text:
            msg_types["text"] += 1
        else:
            msg_types["other"] += 1
        if text:
            text_lens.append(len(text))
            for name, words in _INSIGHT_INTENTS.items():
                if any(w in text for w in words):
                    intents[name] += 1
            if _INSIGHT_FOLLOWUP_RE.search(text):
                followups += 1
            norm = re.sub(r"[\s，。！？、,.!?~～]+", "",
                          _insight_mask(text))
            if 2 <= len(norm) <= 60:
                repeated[norm] += 1
        ts = r.get("received_at")
        if ts:
            dt = datetime.fromtimestamp(ts, tz)
            hours[dt.hour] += 1
            weekdays[dt.weekday()] += 1

    sent_ok = sum(1 for r in outbox if r.get("ok"))
    sources = Counter(str(r.get("source") or "?") for r in outbox)
    # 首响时延近似: 每条入站后第一条出站的时间差 (5 分钟内)
    out_times = sorted(r["sent_at"] for r in outbox if r.get("sent_at"))
    latencies = []
    import bisect
    for r in inbox:
        ts = r.get("received_at")
        if not ts:
            continue
        i = bisect.bisect_left(out_times, ts)
        if i < len(out_times) and out_times[i] - ts <= 300:
            latencies.append(out_times[i] - ts)
    latencies.sort()
    median_latency = (latencies[len(latencies) // 2]
                      if latencies else None)

    signals = []
    if followups >= 3:
        signals.append(f"追问/催进度信号 {followups} 次, "
                       "长任务进度反馈仍有优化空间")
    if msg_types.get("link", 0) >= 3:
        signals.append(f"链接类消息 {msg_types['link']} 条, "
                       "链接总结是高频场景")
    if msg_types.get("image", 0) >= 3:
        signals.append(f"图片消息 {msg_types['image']} 条, "
                       "图片处理/存文件床值得强化")
    top_intent = intents.most_common(1)
    if top_intent and top_intent[0][1] >= 5:
        signals.append(f"最高频意图「{top_intent[0][0]}」"
                       f"{top_intent[0][1]} 次, 可考虑快捷化")
    dup = [p for p, c in repeated.items() if c >= 3]
    if dup:
        signals.append(f"有 {len(dup)} 种请求重复出现 3 次以上, "
                       "可考虑做成快捷指令")

    return {
        "window_days": days,
        "generated_at": datetime.fromtimestamp(now, tz).isoformat(),
        "inbox_total": len(inbox),
        "privacy_skipped": privacy_skipped,
        "quick_commands": dict(quick.most_common()),
        "worker_commands": dict(worker_cmds.most_common()),
        "message_types": dict(msg_types.most_common()),
        "attachment_types": dict(attach_types.most_common()),
        "intents": dict(intents.most_common()),
        "repeated_requests": [
            {"pattern": p[:40], "count": c}
            for p, c in repeated.most_common(10) if c >= 2],
        "followup_signals": followups,
        "hour_distribution": {str(h): hours[h]
                              for h in sorted(hours)},
        "weekday_distribution": {str(d): weekdays[d]
                                 for d in sorted(weekdays)},
        "avg_text_len": (round(sum(text_lens) / len(text_lens), 1)
                         if text_lens else None),
        "outbox_total": len(outbox),
        "outbox_ok_rate": (round(sent_ok / len(outbox), 3)
                           if outbox else None),
        "outbox_sources": dict(sources.most_common()),
        "median_first_response_seconds": median_latency,
        "signals": signals,
    }


def cmd_usage_insights(args):
    """优化 49: 输出近 N 天使用习惯聚合统计 JSON (默认 30 天)。"""
    days = 30
    for a in args:
        if a.startswith("--days="):
            try:
                days = max(1, min(365, int(a.split("=", 1)[1])))
            except ValueError:
                pass
    print(json.dumps(usage_insights(days=days), ensure_ascii=False))
    return 0


def base_info():
    return {"channel_version": CHANNEL_VERSION, "bot_agent": BOT_AGENT}


def common_headers():
    return {
        "iLink-App-Id": "bot",
        "iLink-App-ClientVersion": CLIENT_VERSION,
    }


def post_headers(token=None):
    h = common_headers()
    h["Content-Type"] = "application/json"
    h["AuthorizationType"] = "ilink_bot_token"
    uin = str(random.getrandbits(32)).encode()
    h["X-WECHAT-UIN"] = base64.b64encode(uin).decode()
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def http_json(method, url, body=None, headers=None, timeout=40):
    data = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", "replace")
    return json.loads(raw) if raw.strip() else {}


def creds():
    return load_json(CRED_FILE)


def api_base(c):
    return (c or {}).get("baseurl") or FIXED_BASE


# ---------- 绑定 ----------

BIND_WELCOME_TEXT = ("主人，微信绑定成功啦，我是Muse（智能版），"
                     "以后在这里找我就行。发「帮助」看我能做什么。")


def send_bind_welcome(c):
    """小件 4: 绑定/重绑成功后发一条欢迎确认验证新绑定真通。
    只由 cmd_bind_wait 的 confirmed 事件调用, 服务重启/poll 启动
    绝不触发。无 context_token 直接发 (主动推送已实测去 token
    可达)。失败记日志并在 state 标记 bind_welcome_failed_at,
    health 降级+告警状态机通知主聊天; 收到主人消息后 poll 清除
    标记。返回 {ok, error?}。"""
    user_id = (c or {}).get("ilink_user_id")
    if not c or not c.get("bot_token") or not user_id:
        result = {"ok": False,
                  "error": "missing bot_token/ilink_user_id"}
    else:
        try:
            result = send_text_with(
                c["bot_token"], api_base(c), user_id,
                BIND_WELCOME_TEXT, "", source="bind-welcome",
                timeout=15, max_attempts=2, cancel_typing=False)
        except Exception as e:
            result = {"ok": False, "error": str(e)[:300]}
    state = load_json(STATE_FILE) or {}
    if result.get("ok"):
        state.pop("bind_welcome_failed_at", None)
        state["bind_welcome_sent_at"] = int(time.time())
        log("bind-welcome: sent ok")
    else:
        state["bind_welcome_failed_at"] = int(time.time())
        log(f"bind-welcome: send failed err="
            f"{result.get('error') or result.get('errmsg') or result}")
    try:
        save_json(STATE_FILE, state, mode=0o600)
    except Exception as e:
        log(f"bind-welcome: state save failed err={e}")
    return result


def fetch_bind_qr():
    """取绑定二维码并渲染 PNG; 返回 dict (含 qrcode/png/link)。"""
    c = creds()
    local_tokens = [c["bot_token"]] if c and c.get("bot_token") else []
    resp = http_json(
        "POST",
        f"{FIXED_BASE}/ilink/bot/get_bot_qrcode?bot_type=3",
        body={"local_token_list": local_tokens},
        headers=post_headers(),
        timeout=20,
    )
    qrcode = resp.get("qrcode")
    content = resp.get("qrcode_img_content")
    if not qrcode or not content:
        return {"ok": False, "resp_keys": list(resp.keys())}
    import segno

    png_path = os.path.join(HERE, "bind-qr.png")
    segno.make(content, error="m").save(png_path, scale=10, border=2)
    return {"ok": True, "qrcode": qrcode, "png": png_path,
            "link": content}


def cmd_qr():
    result = fetch_bind_qr()
    print(json.dumps(result))
    return 0 if result.get("ok") else 1


def cmd_bind_wait(qrcode):
    """轮询扫码状态直到 confirmed / 过期 / 超时(约8分钟)。"""
    host = FIXED_BASE
    deadline = time.time() + 8 * 60
    verify_code = None
    last_status = None
    qr_refreshes = 0  # 码 1-2 分钟过期, 自动刷新最多 3 次
    while time.time() < deadline:
        qs = {"qrcode": qrcode}
        if verify_code:
            qs["verify_code"] = verify_code
        url = f"{host}/ilink/bot/get_qrcode_status?" + urllib.parse.urlencode(qs)
        try:
            resp = http_json("GET", url, headers=common_headers(), timeout=40)
        except Exception as e:  # 超时/网关错误按 wait 处理
            log(f"bind-wait poll error: {e}")
            time.sleep(2)
            continue
        status = resp.get("status")
        if status != last_status:
            log(f"bind-wait status={status}")
            print(json.dumps({"status": status}), flush=True)
            last_status = status
        if status == "confirmed":
            if not resp.get("ilink_bot_id") or not resp.get("bot_token"):
                print(json.dumps({"ok": False, "error": "confirmed but missing credentials"}))
                return 1
            save_json(
                CRED_FILE,
                {
                    "bot_token": resp["bot_token"],
                    "ilink_bot_id": resp["ilink_bot_id"],
                    "ilink_user_id": resp.get("ilink_user_id"),
                    "baseurl": resp.get("baseurl") or FIXED_BASE,
                    "bound_at": int(time.time()),
                },
                mode=0o600,
            )
            save_json(STATE_FILE, {"token_stale": False, "bound": True})
            # 小件 4: 仅 confirmed 事件发欢迎确认 (binded_redirect
            # 是已绑定不重复发, 重启更不发); 失败不影响绑定结果,
            # 靠 state 标记+告警通知主聊天
            welcome = send_bind_welcome(creds())
            print(json.dumps({"ok": True, "status": "confirmed",
                              "ilink_user_id": resp.get("ilink_user_id"),
                              "welcome_ok": bool(welcome.get("ok"))}))
            return 0
        if status == "binded_redirect":
            # 已绑定本客户端, 旧凭据继续有效
            if creds():
                print(json.dumps({"ok": True, "status": "binded_redirect"}))
                return 0
            print(json.dumps({"ok": False, "error": "binded_redirect but no local credentials"}))
            return 1
        if status == "scaned_but_redirect" and resp.get("redirect_host"):
            host = "https://" + resp["redirect_host"]
            continue
        if status == "need_verifycode":
            print(json.dumps({"ok": False, "status": "need_verifycode",
                              "hint": "手机上显示了配对数字, 需要用户提供后带 verify_code 重试"}))
            return 2
        if status == "expired" and qr_refreshes < 3:
            qr_refreshes += 1
            fresh = fetch_bind_qr()
            if not fresh.get("ok"):
                print(json.dumps({"ok": False, "status": "expired",
                                  "error": "qr refresh failed",
                                  "refreshes": qr_refreshes}))
                return 1
            qrcode = fresh["qrcode"]
            host = FIXED_BASE
            last_status = None
            deadline = time.time() + 8 * 60
            log(f"bind-wait qr expired, auto-refreshed "
                f"({qr_refreshes}/3)")
            print(json.dumps({"status": "qr_refreshed",
                              "refreshes": qr_refreshes,
                              "qrcode": qrcode, "png": fresh["png"],
                              "link": fresh["link"],
                              "hint": "二维码已自动刷新, 请扫新码"}),
                  flush=True)
            continue
        if status in ("expired", "verify_code_blocked"):
            print(json.dumps({"ok": False, "status": status,
                              "refreshes": qr_refreshes,
                              "hint": "二维码刷新已达上限或被拦截, "
                                      "请重新运行 qr"}))
            return 1
        time.sleep(1)
    print(json.dumps({"ok": False, "status": "timeout"}))
    return 1


# ---------- 收消息 ----------

def extract_text(msg):
    parts = []
    for item in msg.get("item_list") or []:
        t = item.get("type")
        if t == 1:
            parts.append((item.get("text_item") or {}).get("text", ""))
        elif t == 3:
            vt = (item.get("voice_item") or {}).get("text")
            # 服务端转文字明确标注, 让处理者知道这是主人说的话而不是打的字;
            # 没有转文字时也明说, 附件路径随后会附在 text 里。
            parts.append(f"[语音转文字] {vt}" if vt else "[语音消息，无转文字]")
        elif t == 2:
            parts.append("[图片]")
        elif t == 4:
            name = (item.get("file_item") or {}).get("file_name", "")
            parts.append(f"[文件 {name}]".strip())
        elif t == 5:
            parts.append("[视频]")
        else:
            # 小件 2: 未知类型显式标注不静默丢弃, worker 如实
            # 回复看不懂请换文字/截图
            parts.append(f"[未知消息类型 {t}]")
    return "\n".join(p for p in parts if p)


def unknown_item_types(msg):
    """入站 item 中不在已知集合 (1文本/2图片/3语音/4文件/5视频)
    的类型列表 (去重保序; type 缺失记 'missing')。"""
    result = []
    for item in msg.get("item_list") or []:
        if not isinstance(item, dict):
            continue
        t = item.get("type")
        if t not in KNOWN_ITEM_TYPES:
            value = t if t is not None else "missing"
            if value not in result:
                result.append(value)
    return result


# ---------- 引用回复识别 (第二梯队 7) ----------
# 查证结论: 历史 inbox 记录与现有解析逻辑里没有任何引用字段, iLink
# 入站是否带引用信息无法从已存数据确认。这里做防御性提取: 若消息顶层
# 或 item 里出现常见引用字段就提取被引用文本进 inbox 的 quoted 字段;
# 同时把未见过的顶层字段名记进日志 (只记字段名), 以便日后实测确认。

KNOWN_MSG_KEYS = {"message_id", "from_user_id", "to_user_id",
                  "message_type", "message_state", "item_list",
                  "context_token", "create_time_ms", "seq_id",
                  "session_id", "group_id"}
QUOTE_KEYS = ("ref_msg", "quoted_msg", "quote_msg", "reply_to_msg",
              "refer_msg", "quote", "quoted")


def extract_quoted(msg):
    """防御性提取被引用内容, 没有引用字段时返回 None。
    兼容 ref_msg 只带 svr_id/message_id 不带原文的形态 (原文靠
    quote_cache 解析, 见 resolve_quoted)。"""
    candidates = [msg] + list(msg.get("item_list") or [])
    for cand in candidates:
        if not isinstance(cand, dict):
            continue
        for key in QUOTE_KEYS:
            ref = cand.get(key)
            if isinstance(ref, dict) and ref:
                text = extract_text(ref) if ref.get("item_list") else \
                    str(ref.get("text") or "")
                quoted = {"text": text}
                for id_key in ("message_id", "svr_id", "server_msg_id",
                               "msg_id", "ref_msg_id", "id"):
                    if ref.get(id_key) is not None:
                        quoted[id_key] = str(ref[id_key])
                return quoted
            if isinstance(ref, (str, int)) and str(ref):
                return {"text": "", "message_id": str(ref)}
    # 顶层 reply_to_id 类字段; parent_id/root_id 实测出现在入站
    # 未知字段里, 非零且不等于自身 id 时视为引用父消息
    for id_key in ("reply_to_id", "ref_msg_id", "quoted_msg_id",
                   "parent_id", "root_id"):
        val = msg.get(id_key)
        if val not in (None, "", 0, "0") \
                and str(val) != str(msg.get("message_id")):
            return {"text": "", "message_id": str(val)}
    return None


def resolve_quoted(msg):
    """引用解析: 先取 ref 字段, 原文缺失/只有 id 时查 quote_cache
    (近 30 天入站+出站)。返回带 quoted_text/media_paths/resolved
    的 dict 或 None; 解析不到 resolved=False, worker 如实说看不到
    被引用内容, 不许猜。"""
    quoted = extract_quoted(msg)
    if not quoted:
        return None
    ids = [quoted.get(k) for k in ("message_id", "svr_id",
                                   "server_msg_id", "msg_id",
                                   "ref_msg_id", "id")]
    entry = quote_cache_lookup(ids, text=quoted.get("text") or None)
    result = dict(quoted)
    if entry:
        result["quoted_text"] = entry.get("text") or quoted.get("text", "")
        result["text"] = result["quoted_text"]
        result["media_paths"] = entry.get("media_paths") or []
        result["direction"] = entry.get("direction")
        result["resolved"] = True
        result["source"] = "quote_cache"
    elif quoted.get("text"):
        result["quoted_text"] = quoted["text"]
        result["media_paths"] = []
        result["resolved"] = True
        result["source"] = "ref_msg"
    else:
        result["quoted_text"] = ""
        result["media_paths"] = []
        result["resolved"] = False
        result["source"] = "unresolved"
    return result


# ---------- 媒体下载 (图片/文件/视频/语音) ----------
# iLink CDN 上的媒体是 AES-128-ECB + PKCS7 加密的, 密钥随消息下发:
# image_item.aeskey 是 32 位 hex; media.aes_key 是 base64(16 字节原文)
# 或 base64(32 位 hex 字符串)。下载地址为 CDN /download?encrypted_query_param=...,
# 服务端给了 full_url 时优先用它 (仅限 qq.com / qpic.cn 域名, 防 SSRF)。

def parse_aes_key(value):
    """把协议里三种形态的 AES 密钥统一成 16 字节, 解析不了返回 None。"""
    if not value or not isinstance(value, str):
        return None
    value = value.strip()
    if re.fullmatch(r"[0-9a-fA-F]{32}", value):
        return bytes.fromhex(value)
    try:
        raw = base64.b64decode(value, validate=False)
    except Exception:
        return None
    if len(raw) == 16:
        return raw
    try:
        text = raw.decode("ascii").strip()
    except Exception:
        return None
    if re.fullmatch(r"[0-9a-fA-F]{32}", text):
        return bytes.fromhex(text)
    return None


def decrypt_aes_ecb(ciphertext, key, auto_padding=True):
    """AES-ECB 解密 (默认 PKCS7 去填充, 密钥 16/24/32 字节对应
    aes-128/192/256-ecb)。本机 Python 无 crypto 库, 借 node 的内置
    crypto; 密钥和密文都走 stdin (首字节为密钥长度), 不出现在进程参数里。"""
    node = shutil.which("node") or "/usr/bin/node"
    algo = {16: "aes-128-ecb", 24: "aes-192-ecb", 32: "aes-256-ecb"}.get(len(key))
    if not algo:
        raise ValueError(f"unsupported aes key length {len(key)}")
    script = (
        "const c=require('crypto');const chunks=[];"
        "process.stdin.on('data',d=>chunks.push(d));"
        "process.stdin.on('end',()=>{const buf=Buffer.concat(chunks);"
        "const klen=buf[0],key=buf.subarray(1,1+klen),data=buf.subarray(1+klen);"
        f"const dec=c.createDecipheriv('{algo}',key,null);"
        f"dec.setAutoPadding({'true' if auto_padding else 'false'});"
        "process.stdout.write(Buffer.concat([dec.update(data),dec.final()]));});"
    )
    proc = subprocess.run([node, "-e", script],
                          input=bytes([len(key)]) + key + ciphertext,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
    if proc.returncode != 0:
        raise ValueError(f"decrypt failed: {proc.stderr.decode('utf-8', 'replace')[:200]}")
    return proc.stdout


def aes_key_variants(value):
    """一个密钥字段的全部可能字节形态 (去重): 16 字节原文、32 位 hex 解码、
    base64 解码原文、以及把 32 位字符串本身当 32 字节密钥 (aes-256) 等。
    只用于解密失败时逐个尝试, 不记录密钥内容。"""
    variants = []
    def add(b):
        if isinstance(b, (bytes, bytearray)) and len(b) in (16, 24, 32) \
                and bytes(b) not in variants:
            variants.append(bytes(b))
    if not value or not isinstance(value, str):
        return variants
    value = value.strip()
    add(parse_aes_key(value))
    if re.fullmatch(r"[0-9a-fA-F]{64}", value):
        add(bytes.fromhex(value))
    add(value.encode("ascii", "ignore"))
    try:
        raw = base64.b64decode(value, validate=False)
    except Exception:
        raw = b""
    add(raw)
    try:
        text = raw.decode("ascii").strip()
    except Exception:
        text = ""
    if re.fullmatch(r"[0-9a-fA-F]{32}|[0-9a-fA-F]{64}", text):
        add(bytes.fromhex(text))
    add(text.encode("ascii", "ignore"))
    return variants


def describe_aes_key(value):
    """密钥字段的形态描述 (只记长度/格式, 绝不记内容), 供排查解密失败。"""
    if not value or not isinstance(value, str):
        return "none"
    v = value.strip()
    if re.fullmatch(r"[0-9a-fA-F]{32}", v):
        return "hex32"
    if re.fullmatch(r"[0-9a-fA-F]{64}", v):
        return "hex64"
    try:
        raw = base64.b64decode(v, validate=False)
        try:
            text = raw.decode("ascii").strip()
        except Exception:
            text = ""
        if re.fullmatch(r"[0-9a-fA-F]{32}", text):
            return "b64(hex32)"
        return f"b64({len(raw)}B)"
    except Exception:
        return f"str{len(v)}"


def encrypt_aes_ecb(plaintext, key):
    """AES-128-ECB 加密 (PKCS7 填充), 与 decrypt_aes_ecb 对称, 借 node 实现。"""
    node = shutil.which("node") or "/usr/bin/node"
    script = (
        "const c=require('crypto');const chunks=[];"
        "process.stdin.on('data',d=>chunks.push(d));"
        "process.stdin.on('end',()=>{const buf=Buffer.concat(chunks);"
        "const key=buf.subarray(0,16),data=buf.subarray(16);"
        "const enc=c.createCipheriv('aes-128-ecb',key,null);"
        "process.stdout.write(Buffer.concat([enc.update(data),enc.final()]));});"
    )
    proc = subprocess.run([node, "-e", script], input=key + plaintext,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
    if proc.returncode != 0:
        raise ValueError(f"encrypt failed: {proc.stderr.decode('utf-8', 'replace')[:200]}")
    return proc.stdout


def sniff_ext(data, fallback):
    if data[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return ".gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    if data[:2] == b"BM":
        return ".bmp"
    if data[:4] in (b"II*\x00", b"MM\x00*"):
        return ".tiff"
    if data[:2] == b"\xff\x0a" or data[:12] == b"\x00\x00\x00\x0cJXL \r\n\x87\n":
        return ".jxl"
    if data[4:8] == b"ftyp":
        return ".mp4"
    if data[:4] == b"\x1aE\xdf\xa3":
        return ".webm"
    if data[:3] == b"ID3" or data[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
        return ".mp3"
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return ".wav"
    if data[:9] == b"#!SILK_V3" or data[:10] == b"\x02#!SILK_V3":
        return ".silk"
    if data[:4] == b"%PDF":
        return ".pdf"
    if data[:2] == b"PK":
        return ".zip"
    return fallback


def _fetch_bytes_whole(url, timeout=60):
    """整包下载 (Range 不支持/续传失败时的回退路径)。"""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    chunks, total = [], 0
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        while True:
            chunk = resp.read(1024 * 256)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_MEDIA_BYTES:
                raise ValueError("media too large")
            chunks.append(chunk)
    return b"".join(chunks)


def fetch_bytes(url, timeout=60, part_path=None, max_attempts=3):
    """7: Range 分段断点续传。数据落 .part 临时文件, offset 记录在
    .part.json; 中断后带 Range: bytes=offset- 续传; 服务端忽略
    Range (200) 则用该响应整包重写; 416/续传多次失败回退整包
    下载。成功后删 .part 并返回 bytes (上限 MAX_MEDIA_BYTES)。"""
    if part_path is None:
        digest = hashlib.sha256(url.encode()).hexdigest()[:24]
        part_dir = os.path.join(MEDIA_DIR, ".parts")
        os.makedirs(part_dir, mode=0o700, exist_ok=True)
        part_path = os.path.join(part_dir, digest + ".part")
    meta_path = part_path + ".json"
    url_hash = hashlib.sha256(url.encode()).hexdigest()
    meta = load_json(meta_path) or {}
    if meta.get("url_hash") != url_hash and os.path.exists(part_path):
        os.remove(part_path)  # 不是同一资源的残片, 不能拼
    offset = os.path.getsize(part_path) if os.path.exists(part_path) else 0
    last_exc = None
    for attempt in range(max_attempts):
        headers = {"User-Agent": "Mozilla/5.0"}
        if offset:
            headers["Range"] = f"bytes={offset}-"
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status = getattr(resp, "status", 200)
                total = None
                content_range = resp.headers.get("Content-Range") or ""
                m = re.search(r"/(\d+)\s*$", content_range)
                if m:
                    total = int(m.group(1))
                elif resp.headers.get("Content-Length"):
                    # 200: 全长; 206 无 Content-Range 时 offset+剩余
                    _cl = int(resp.headers["Content-Length"])
                    total = offset + _cl if status == 206 else _cl
                if offset and status == 200:
                    offset = 0  # 服务端忽略 Range, 整包重写
                mode = "ab" if offset else "wb"
                with open(part_path, mode) as f:
                    os.chmod(part_path, 0o600)
                    while True:
                        chunk = resp.read(1024 * 256)
                        if not chunk:
                            break
                        f.write(chunk)
                        f.flush()
                        offset += len(chunk)
                        if offset > MAX_MEDIA_BYTES:
                            raise ValueError("media too large")
                        save_json(meta_path,
                                  {"url_hash": url_hash, "offset": offset,
                                   "total": total,
                                   "updated_at": int(time.time())},
                                  mode=0o600)
                if total is not None and offset < total:
                    last_exc = IOError(
                        f"short read {offset}/{total}, resume")
                    continue  # 带新 offset 续传
                with open(part_path, "rb") as f:
                    data = f.read()
                for path in (part_path, meta_path):
                    try:
                        os.remove(path)
                    except OSError:
                        pass
                return data
        except urllib.error.HTTPError as e:
            last_exc = e
            if e.code == 416 and offset:
                # offset 已越界 (残片已完整或资源变了): 清残片整包回退
                for path in (part_path, meta_path):
                    try:
                        os.remove(path)
                    except OSError:
                        pass
                break
            if 400 <= e.code < 500:
                break
        except ValueError:
            raise
        except Exception as e:
            last_exc = e
            offset = os.path.getsize(part_path) \
                if os.path.exists(part_path) else 0
            log(f"media: range download interrupted attempt={attempt + 1} "
                f"offset={offset} err={type(e).__name__}, will resume")
    # 回退整包 (残片保留到整包成功才清, 失败下次还能续)
    try:
        data = _fetch_bytes_whole(url, timeout=timeout)
    except Exception:
        if last_exc:
            raise last_exc
        raise
    for path in (part_path, meta_path):
        try:
            os.remove(path)
        except OSError:
            pass
    return data


def media_download_url(media, plain_url=None):
    sources = media_download_sources(media, plain_url)
    return sources[0][1] if sources else None


def media_download_sources(media, plain_url=None):
    """全部可用下载源 [(来源名, url)]: full_url 直链优先, CDN 加密参数次之。
    两者都保留: 直链内容解密失败时还要能换 CDN 源再试 (反之亦然)。"""
    sources = []
    full = (media or {}).get("full_url") or plain_url
    if full:
        host = (urllib.parse.urlparse(full).hostname or "").lower()
        if full.startswith("https://") and (
                host == "qq.com" or host.endswith(".qq.com")
                or host == "qpic.cn" or host.endswith(".qpic.cn")):
            sources.append(("full_url", full))
    param = (media or {}).get("encrypt_query_param")
    if param:
        url = f"{CDN_BASE}/download?encrypted_query_param=" + urllib.parse.quote(param, safe="")
        if all(url != u for _, u in sources):
            sources.append(("cdn_param", url))
    return sources


MEDIA_KINDS = {
    2: ("image", "image_item", ".jpg"),
    3: ("voice", "voice_item", ".silk"),
    4: ("file", "file_item", ".bin"),
    5: ("video", "video_item", ".mp4"),
}


def download_attachments(msg):
    """下载一条消息里的媒体附件到 media/ 目录, 返回附件记录列表。
    单个附件失败只记 error, 不影响消息本身入箱。"""
    attachments = []
    message_id = re.sub(r"[^0-9A-Za-z_-]", "_", str(msg.get("message_id")))
    for idx, item in enumerate(msg.get("item_list") or []):
        kind_info = MEDIA_KINDS.get(item.get("type"))
        if not kind_info:
            continue
        kind, field, fallback_ext = kind_info
        sub = item.get(field) or {}
        media = sub.get("media") or {}
        file_name = sub.get("file_name") or ""
        record = {"type": kind}
        if file_name:
            record["file_name"] = file_name
        if kind == "voice":
            # 保留语音元数据和服务端转文字, 方便理解与排查
            for src_key, dst_key in (("encode_type", "encode_type"),
                                     ("sample_rate", "sample_rate"),
                                     ("playtime", "playtime_ms"),
                                     ("text", "transcript")):
                if sub.get(src_key) not in (None, ""):
                    record[dst_key] = sub[src_key]
        raw_data = None
        diag = {
            "sub_keys": sorted(sub.keys()),
            "media_keys": sorted(media.keys()),
            "aeskey_format": describe_aes_key(sub.get("aeskey")),
            "aes_key_format": describe_aes_key(media.get("aes_key")),
            "sizes": {k: sub[k] for k in sub
                      if isinstance(sub.get(k), (int, float))
                      and "size" in k.lower()},
        }
        try:
            sources = media_download_sources(media, sub.get("url"))
            if not sources:
                raise ValueError("no download url in message")
            # 密钥候选: image_item.aeskey 优先, 其次 media.aes_key,
            # 每个字段展开全部可能字节形态逐个尝试
            keys = []
            for candidate in (sub.get("aeskey"), media.get("aes_key")):
                for key in aes_key_variants(candidate):
                    if key not in keys:
                        keys.append(key)
            diag["key_variant_lengths"] = [len(k) for k in keys]
            data = None
            tentative = None
            last_err = None
            for source_name, url in sources:
                try:
                    fetched = fetch_bytes(url)
                except Exception as e:
                    last_err = e
                    log(f"poll: media fetch failed id={message_id} type={kind} "
                        f"source={source_name} err={e}")
                    continue
                if raw_data is None:
                    raw_data = fetched
                diag.update({
                    "source": source_name,
                    "host": urllib.parse.urlparse(url).hostname,
                    "downloaded_size": len(fetched),
                    "size_mod_16": len(fetched) % 16,
                    "head_hex": fetched[:16].hex(),
                    "sniffed_ext": sniff_ext(fetched, None),
                })
                log(f"poll: media diag id={message_id} type={kind} "
                    f"source={source_name} size={len(fetched)} "
                    f"mod16={len(fetched) % 16} head={fetched[:16].hex()} "
                    f"sniff={sniff_ext(fetched, None)} "
                    f"aeskey={diag['aeskey_format']} aes_key={diag['aes_key_format']} "
                    f"key_lens={diag['key_variant_lengths']} "
                    f"sub_keys={diag['sub_keys']} media_keys={diag['media_keys']} "
                    f"sizes={diag['sizes']}")
                if sniff_ext(fetched, None) is not None or not keys:
                    # 下载内容已是明文媒体 (文件头可识别) 时不解密:
                    # 部分图片 full_url 直链返回明文, 强行解密必然 bad decrypt。
                    data = fetched
                    break
                for key in keys:
                    for auto_padding in (True, False):
                        try:
                            plain = decrypt_aes_ecb(fetched, key, auto_padding)
                        except Exception as e:
                            last_err = e
                            continue
                        if not auto_padding:
                            # 无填充解密只认文件头可识别的结果, 并手动去 PKCS7
                            if sniff_ext(plain, None) is None:
                                continue
                            pad = plain[-1] if plain else 0
                            if 1 <= pad <= 16 and plain[-pad:] == bytes([pad]) * pad:
                                plain = plain[:-pad]
                            data = plain
                            break
                        if sniff_ext(plain, None) is not None or kind == "file":
                            data = plain
                            break
                        if tentative is None:
                            tentative = plain
                    if data is not None:
                        break
                if data is not None:
                    break
                last_err = ValueError(
                    f"decrypt failed for all key variants via {source_name}")
            if data is None:
                data = tentative
            if data is None:
                raise last_err or ValueError("media download failed")
            record["download_diag"] = diag
            os.makedirs(MEDIA_DIR, mode=0o700, exist_ok=True)
            safe_name = re.sub(r"[^\w.\- ]", "_", os.path.basename(file_name)).strip()
            if kind == "file" and safe_name and safe_name not in (".", ".."):
                name = f"{message_id}-{idx}-{safe_name}"
            else:
                name = f"{message_id}-{idx}{sniff_ext(data, fallback_ext)}"
            path = os.path.join(MEDIA_DIR, name)
            tmp = path + ".tmp"
            with open(tmp, "wb") as f:
                f.write(data)
            os.chmod(tmp, 0o600)
            os.replace(tmp, path)
            record.update({"path": path, "size": len(data)})
            log(f"poll: media saved id={message_id} type={kind} size={len(data)} path={path}")
            if kind == "file":
                # 升级5 文件深度处理: 自动提取正文/结构, 失败不影响入箱
                try:
                    record["analysis"] = analyze_file(path)
                    log(f"poll: file analyzed id={message_id} "
                        f"format={record['analysis']['format']} "
                        f"text_chars={record['analysis']['text_chars']}")
                except Exception as e:
                    record["analysis"] = {"error": str(e)[:200]}
                    log(f"poll: file analyze failed id={message_id} err={e}")
        except Exception as e:
            record["error"] = str(e)[:200]
            record["download_diag"] = diag
            # 解密/处理失败也保留原始下载数据, 排查时不用让主人重发
            if raw_data:
                try:
                    os.makedirs(MEDIA_DIR, mode=0o700, exist_ok=True)
                    raw_path = os.path.join(MEDIA_DIR, f"{message_id}-{idx}.raw.bin")
                    with open(raw_path + ".tmp", "wb") as f:
                        f.write(raw_data)
                    os.chmod(raw_path + ".tmp", 0o600)
                    os.replace(raw_path + ".tmp", raw_path)
                    record["raw_path"] = raw_path
                    record["raw_size"] = len(raw_data)
                except Exception as save_err:
                    log(f"poll: media raw save failed id={message_id} err={save_err}")
            log(f"poll: media download failed id={message_id} type={kind} err={e}")
        attachments.append(record)
    return attachments


# ---------- 文件深度处理 (升级5) ----------
# 收到文件附件后自动提取正文与结构信息, 让处理者不用先打开文件就能理解内容,
# 也能直接做总结/改写/转格式/提取表格等后续处理。只读解析, 不执行宏、不解压
# 压缩包 (只列目录), 提取文本有上限, 单个文件失败不影响消息入箱。

MAX_EXTRACT_CHARS = 200000
TEXT_EXTS = {
    ".txt", ".md", ".markdown", ".log", ".rst", ".ini", ".cfg", ".conf",
    ".yaml", ".yml", ".toml", ".py", ".js", ".ts", ".java", ".c", ".cpp",
    ".h", ".go", ".rs", ".sh", ".sql", ".css", ".tex",
}


def _decode_text(data):
    for enc in ("utf-8-sig", "gb18030", "big5"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "replace")


def _xml_paragraphs(zf, names):
    """从 Office Open XML 里按段落提取文字 (命名空间无关)。"""
    out = []
    for name in names:
        try:
            root = ET.fromstring(zf.read(name))
        except Exception:
            continue
        for para in root.iter():
            if para.tag.rsplit("}", 1)[-1] != "p":
                continue
            texts = [n.text for n in para.iter()
                     if n.tag.rsplit("}", 1)[-1] == "t" and n.text]
            if texts:
                out.append("".join(texts))
    return "\n".join(out)


def _xlsx_extract(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    sheets, lines = [], []
    for ws in wb.worksheets:
        sheets.append({"name": ws.title, "max_row": ws.max_row,
                       "max_column": ws.max_column})
        lines.append(f"[工作表 {ws.title} {ws.max_row}行 x {ws.max_column}列]")
        for i, row in enumerate(ws.iter_rows(values_only=True)):
            if i >= 200:
                lines.append("...(更多行省略, 原文件仍在)")
                break
            cells = ["" if c is None else str(c) for c in row]
            if any(cells):
                lines.append("\t".join(cells).rstrip("\t"))
    wb.close()
    return "\n".join(lines), {"sheets": sheets}


def _csv_extract(data, ext):
    text = _decode_text(data)
    sample = text[:8192]
    delim = "\t" if ext == ".tsv" else ","
    try:
        delim = csv.Sniffer().sniff(sample, delimiters=",\t;|").delimiter
    except csv.Error:
        pass
    rows = list(csv.reader(io.StringIO(text), delimiter=delim))
    width = max((len(r) for r in rows), default=0)
    meta = {"rows": len(rows), "columns": width, "delimiter": delim,
            "header": rows[0] if rows else []}
    return text, meta


def _pdf_extract(path):
    meta = {}
    info = shutil.which("pdfinfo")
    if info:
        try:
            proc = subprocess.run([info, path], stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, timeout=30)
            for line in proc.stdout.decode("utf-8", "replace").splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    if k.strip() in ("Title", "Author", "Pages", "Page size"):
                        meta[k.strip().lower().replace(" ", "_")] = v.strip()
        except Exception:
            pass
    tool = shutil.which("pdftotext")
    if not tool:
        return "", {**meta, "note": "pdftotext unavailable"}
    proc = subprocess.run([tool, "-layout", "-enc", "UTF-8", path, "-"],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=90)
    if proc.returncode != 0:
        raise ValueError("pdftotext failed: " +
                         proc.stderr.decode("utf-8", "replace")[:200])
    return proc.stdout.decode("utf-8", "replace"), meta


def _legacy_office_extract(path):
    """旧版 .doc/.xls/.ppt 借 LibreOffice 转纯文本 (无宏执行, 超时即放弃)。"""
    soffice = shutil.which("libreoffice") or shutil.which("soffice")
    if not soffice:
        return "", {"note": "libreoffice unavailable"}
    import tempfile
    with tempfile.TemporaryDirectory(prefix="wechat-analyze-") as tmp:
        proc = subprocess.run(
            [soffice, "--headless", "--norestore", "--convert-to", "txt",
             "--outdir", tmp, path],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=90)
        outs = [os.path.join(tmp, n) for n in os.listdir(tmp)]
        if proc.returncode != 0 or not outs:
            raise ValueError("libreoffice convert failed")
        with open(outs[0], "rb") as f:
            return _decode_text(f.read()), {"converted_via": "libreoffice"}


def _media_probe(path):
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return {}
    proc = subprocess.run(
        [ffprobe, "-v", "quiet", "-print_format", "json",
         "-show_format", "-show_streams", path],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
    data = json.loads(proc.stdout.decode("utf-8", "replace") or "{}")
    fmt = data.get("format") or {}
    meta = {"duration_sec": fmt.get("duration"),
            "format_name": fmt.get("format_name")}
    meta["streams"] = [
        {k: s.get(k) for k in ("codec_type", "codec_name", "width", "height")
         if s.get(k) is not None}
        for s in data.get("streams") or []]
    return meta


def analyze_file(path):
    """深度解析一个本地文件, 写出 .extracted.txt / .analysis.json 边车文件,
    返回摘要 dict (含正文预览)。解析失败抛异常, 由调用方决定是否忽略。"""
    ext = os.path.splitext(path)[1].lower()
    size = os.path.getsize(path)
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 256), b""):
            digest.update(chunk)
    info = {"file_name": os.path.basename(path), "ext": ext, "size": size,
            "sha256": digest.hexdigest(), "format": ext.lstrip(".") or "unknown",
            "metadata": {}, "notes": []}
    text = ""
    if ext in TEXT_EXTS:
        with open(path, "rb") as f:
            text = _decode_text(f.read(MAX_EXTRACT_CHARS * 4))
    elif ext in (".csv", ".tsv"):
        with open(path, "rb") as f:
            text, info["metadata"] = _csv_extract(f.read(), ext)
    elif ext == ".json":
        with open(path, "rb") as f:
            text = _decode_text(f.read(MAX_EXTRACT_CHARS * 4))
        try:
            parsed = json.loads(text)
            info["metadata"] = {
                "top_type": type(parsed).__name__,
                "keys": list(parsed)[:50] if isinstance(parsed, dict) else None,
                "length": len(parsed) if hasattr(parsed, "__len__") else None}
        except ValueError as e:
            info["notes"].append(f"JSON 解析失败: {e}")
    elif ext in (".html", ".htm", ".xml"):
        with open(path, "rb") as f:
            raw = _decode_text(f.read(MAX_EXTRACT_CHARS * 4))
        text = html_lib.unescape(re.sub(r"<[^>]+>", "\n", raw))
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
    elif ext == ".pdf":
        text, info["metadata"] = _pdf_extract(path)
    elif ext == ".docx":
        with zipfile.ZipFile(path) as zf:
            text = _xml_paragraphs(zf, ["word/document.xml"])
    elif ext == ".pptx":
        with zipfile.ZipFile(path) as zf:
            slides = sorted(
                (n for n in zf.namelist()
                 if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)),
                key=lambda n: int(re.search(r"(\d+)", n).group(1)))
            info["metadata"] = {"slides": len(slides)}
            text = _xml_paragraphs(zf, slides)
    elif ext == ".xlsx":
        text, info["metadata"] = _xlsx_extract(path)
    elif ext in (".doc", ".xls", ".ppt"):
        text, info["metadata"] = _legacy_office_extract(path)
    elif ext == ".zip":
        with zipfile.ZipFile(path) as zf:
            entries = zf.infolist()
            info["metadata"] = {
                "entries": len(entries),
                "uncompressed_bytes": sum(e.file_size for e in entries)}
            text = "\n".join(
                f"{e.filename}\t{e.file_size}" for e in entries[:500])
            info["notes"].append("压缩包只列目录未解压, 需要时再让Muse解开处理")
    elif ext in (".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"):
        try:
            from PIL import Image
            with Image.open(path) as im:
                info["metadata"] = {"width": im.width, "height": im.height,
                                    "mode": im.mode, "image_format": im.format}
        except Exception as e:
            info["notes"].append(f"图片信息读取失败: {e}")
        info["notes"].append("图片内容由Muse直接看图理解")
    elif ext in (".mp3", ".wav", ".m4a", ".amr", ".silk", ".mp4", ".mov",
                 ".webm", ".mkv"):
        info["metadata"] = _media_probe(path)
    else:
        # 未知扩展名: 尝试按纯文本读, 读出太多控制字符就放弃
        with open(path, "rb") as f:
            sample = f.read(65536)
        decoded = _decode_text(sample)
        controls = sum(1 for ch in decoded if ord(ch) < 32 and ch not in "\n\r\t")
        if sample and controls / max(len(decoded), 1) < 0.05:
            with open(path, "rb") as f:
                text = _decode_text(f.read(MAX_EXTRACT_CHARS * 4))
            info["notes"].append("未知扩展名, 已按纯文本提取")
        else:
            info["notes"].append("二进制文件, 未提取正文; 原文件已保存可另行处理")
    if len(text) > MAX_EXTRACT_CHARS:
        text = text[:MAX_EXTRACT_CHARS]
        info["notes"].append(f"正文超过 {MAX_EXTRACT_CHARS} 字, 提取文本已截断")
    info["text_chars"] = len(text)
    info["preview"] = re.sub(r"\s+", " ", text).strip()[:1200]
    extracted_path = path + ".extracted.txt"
    analysis_path = path + ".analysis.json"
    with open(extracted_path, "w", encoding="utf-8") as f:
        f.write(text)
    os.chmod(extracted_path, 0o600)
    info["extracted_text_path"] = extracted_path
    info["analysis_path"] = analysis_path
    with open(analysis_path, "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=2)
    os.chmod(analysis_path, 0o600)
    return info


def cmd_analyze(path):
    try:
        info = analyze_file(path)
    except Exception as e:
        print(json.dumps({"ok": False, "error": str(e)[:300]},
                         ensure_ascii=False))
        return 1
    print(json.dumps({"ok": True, **info}, ensure_ascii=False))
    return 0


MINUS14_WINDOW_SECONDS = 600  # -14 退避总窗口 10 分钟


def poll_retry_wait(fail_streak):
    """优化 4: 长轮询断连退避 1/2/5/10/15 秒封顶。
    原来第 3 次失败起直接等 30 秒, 网络恢复了也要多等半分钟才收到消息。"""
    waits = (1, 2, 5, 10, 15)
    return waits[min(max(fail_streak, 1) - 1, len(waits) - 1)]


def cmd_poll():
    c = creds()
    if not c or not c.get("bot_token"):
        log("poll: no credentials, exit")
        return 1
    token = c["bot_token"]
    base = api_base(c)
    allowed_user = c.get("ilink_user_id")
    # 两段式游标: 游标文件损坏隔离保留现场后从空游标重拉
    # (inbox 已落盘消息靠入站去重防重复); 待提交账本先补交
    if _file_json_status(CURSOR_FILE, dict) in ("corrupt", "wrong_type"):
        isolate_corrupt_file(CURSOR_FILE, "cursor corrupt at poll start")
    cursor = (load_json(CURSOR_FILE) or {}).get("get_updates_buf", "")
    _pending_cursor, _pending_ok = retry_pending_cursor_commit()
    if _pending_cursor:
        cursor = _pending_cursor
    seen_ids = _seen_message_ids()
    fail_streak = 0
    minus14_since = None  # -14 退避窗口起点 (可能自愈, 先不判失效)
    minus14_streak = 0
    down_since = None  # 第三梯队 8: 本轮连续失败的开始时间, 恢复时算断线时长
    log("poll: started")
    # 第三梯队 8: 必须在覆盖心跳前检查上次心跳距今多久, 超过阈值
    # 说明桥断过一阵, 登记待提示 (下一条回复开头附一句, 只提示一次)。
    try:
        check_startup_disconnect()
    except Exception as e:
        log(f"poll: disconnect check failed err={e}")
    # 优化 8: 心跳; 优化 7: 启动时若距上次清理超过 24 小时先清理一次
    update_health_state(force=True, poll_pid=os.getpid(),
                        poll_started_at=int(time.time()), fail_streak=0)
    maybe_run_periodic_cleanup()
    last_cleanup_check = time.time()
    last_alert_check = 0.0  # Agent 积压反向告警周期评估
    # 额度缓存: 每个整点自动查最新额度写入 quota-cache.json;
    # 启动时若本整点还没刷新过 (缓存早于本整点) 立刻补刷一次
    quota_hourly_state = {}
    reminder_push_state = {}  # 到期主动提醒的失败重试节流 (id -> 上次尝试)
    try:
        maybe_refresh_quota_hourly(quota_hourly_state)
    except Exception as e:
        log(f"quota: startup refresh failed err={e}")
    # 通道启动通知 (失败忽略)
    try:
        http_json("POST", f"{base}/ilink/bot/msg/notifystart",
                  body={"base_info": base_info()}, headers=post_headers(token), timeout=10)
    except Exception:
        pass
    while True:
        # 待提交游标补交: 补交失败不推进、不拉新批次 (防游标
        # 与 inbox 落盘不一致), 等磁盘恢复; 告警状态机防抖报告
        if os.path.exists(CURSOR_PENDING_FILE):
            _pc, _pok = retry_pending_cursor_commit()
            if _pc:
                cursor = _pc
            elif not _pok:
                try:
                    evaluate_alerts()
                except Exception as e:
                    log(f"alert: evaluate failed err={e}")
                time.sleep(5)
                continue
        # 优化 7: 每小时检查一次是否到了每日清理时间
        if time.time() - last_cleanup_check >= 3600:
            last_cleanup_check = time.time()
            maybe_run_periodic_cleanup()
        # 额度缓存整点刷新 (长轮询每轮约 45 秒, 整点后一分钟内触发)
        try:
            maybe_refresh_quota_hourly(quota_hourly_state)
        except Exception as e:
            log(f"quota: hourly refresh failed err={e}")
        # 待办/日程到期主动推送 (2026-12-13 修: 此前只靠下次回复
        # 顺带提醒, 到点提醒会拖到主人发消息才带出; 长轮询每轮
        # 检查一次, 到点后一分钟内主动发微信)
        try:
            maybe_push_due_reminders(reminder_push_state)
        except Exception as e:
            log(f"reminder: due push failed err={e}")
        # 长任务进度心跳: 超 3 分钟无真实进度自动推一句 (夜间抑制)
        try:
            maybe_task_heartbeats()
        except Exception as e:
            log(f"heartbeat: sweep failed err={e}")
        # 自有确认中转: 超时自动取消并推微信告知未执行 (夜间延后)
        try:
            confirmations_sweep()
        except Exception as e:
            log(f"confirm: sweep failed err={e}")
        update_health_state(fail_streak=fail_streak)
        if time.time() - last_alert_check >= 60:
            last_alert_check = time.time()
            try:
                dead_letter_sweep_backlog()
            except Exception as e:
                log(f"dead-letter: backlog sweep failed err={e}")
            try:
                claim_release_stale()  # 认领超时释放+积压主动说明
            except Exception as e:
                log(f"claim: stale release failed err={e}")
            try:
                evaluate_alerts()  # 积压/防抖告警, 状态机防刷屏
            except Exception as e:
                log(f"alert: periodic evaluate failed err={e}")
        try:
            resp = http_json(
                "POST",
                f"{base}/ilink/bot/getupdates",
                body={"get_updates_buf": cursor, "base_info": base_info()},
                headers=post_headers(token),
                timeout=45,
            )
        except Exception as e:
            fail_streak += 1
            if down_since is None:
                down_since = time.time()
            wait = poll_retry_wait(fail_streak)
            log(f"poll: request error ({e}), retry in {wait}s")
            update_health_state(force=True, fail_streak=fail_streak,
                                down_since=int(down_since),
                                last_poll_error_at=int(time.time()),
                                last_error=str(e)[:200])
            try:
                evaluate_alerts()  # 满 10 分钟才报, 状态机防抖
            except Exception as ae:
                log(f"alert: evaluate failed err={ae}")
            time.sleep(wait)
            continue
        ret = resp.get("ret", 0)
        errcode = resp.get("errcode", 0)
        if ret == -14 or errcode == -14:
            # 借鉴生产经验: -14 可能是退避窗口内暂时状态、可能
            # 自愈, 不要立刻判绑定失效让用户重扫。先指数退避重试
            # 总窗口 10 分钟, 期间不置 token_stale 不告警; 持续
            # 超窗口才判真失效走既有告警。
            now14 = time.time()
            if minus14_since is None:
                minus14_since = now14
                minus14_streak = 0
            minus14_streak += 1
            elapsed14 = now14 - minus14_since
            if elapsed14 < MINUS14_WINDOW_SECONDS:
                wait14 = min(60, 5 * (2 ** min(minus14_streak - 1, 4)))
                wait14 = min(wait14,
                             max(1, int(MINUS14_WINDOW_SECONDS
                                        - elapsed14)))
                log(f"poll: -14 transient? backoff retry in {wait14}s "
                    f"(streak={minus14_streak} "
                    f"elapsed={int(elapsed14)}s/"
                    f"{MINUS14_WINDOW_SECONDS}s, not stale yet)")
                update_health_state(
                    force=True, fail_streak=fail_streak,
                    last_poll_error_at=int(now14),
                    last_error="ret=-14 backoff (可能自愈)")
                time.sleep(wait14)
                continue
            log("poll: token stale (-14 sustained "
                f"{int(elapsed14)}s), stop")
            save_json(STATE_FILE, {"token_stale": True, "bound": True,
                                   "stale_at": int(time.time())})
            try:
                evaluate_alerts()  # token 过期首报 (紧急, 主动推送)
            except Exception as ae:
                log(f"alert: evaluate failed err={ae}")
            return 2
        if ret != 0 or errcode != 0:
            fail_streak += 1
            if down_since is None:
                down_since = time.time()
            wait = poll_retry_wait(fail_streak)
            log(f"poll: ret={ret} errcode={errcode} errmsg={resp.get('errmsg')}, retry in {wait}s")
            update_health_state(
                force=True, fail_streak=fail_streak,
                down_since=int(down_since),
                last_poll_error_at=int(time.time()),
                last_error=f"ret={ret} errcode={errcode}"[:200])
            try:
                evaluate_alerts()
            except Exception as ae:
                log(f"alert: evaluate failed err={ae}")
            time.sleep(wait)
            continue
        was_down = down_since is not None
        if minus14_since is not None:
            log("poll: -14 recovered after "
                f"{int(time.time() - minus14_since)}s backoff, "
                "binding still valid")
            minus14_since = None
            minus14_streak = 0
        fail_streak = 0
        if down_since is not None:
            # 第三梯队 8: 连续失败后恢复, 断得够久才登记待提示
            try:
                note_disconnect(down_since, time.time())
            except Exception as e:
                log(f"poll: disconnect note failed err={e}")
            down_since = None
        update_health_state(force=was_down, fail_streak=0,
                            down_since=None,
                            last_poll_ok_at=int(time.time()))
        if was_down:
            try:
                evaluate_alerts()  # 恢复报平安只一次
            except Exception as ae:
                log(f"alert: evaluate failed err={ae}")
        # 两段式游标第一段: 先逐条落盘 inbox (下面循环),
        # 全部落盘后才 commit 游标; 崩溃重拉靠 seen_ids 去重
        new_cursor = resp.get("get_updates_buf")
        batch_ids = []
        try:
            delivery_sweep()
        except Exception as e:
            log(f"poll: delivery sweep failed err={e}")
        for msg in resp.get("msgs") or []:
            if msg.get("message_type") == 2:
                # 机器人自己消息回声: 确认投递送达, 不进 inbox
                try:
                    if not delivery_confirm_echo(msg):
                        log("poll: bot echo unmatched "
                            f"id={msg.get('message_id')} "
                            f"keys={sorted(msg.keys())}")
                except Exception as e:
                    log(f"poll: echo confirm failed err={e}")
                continue
            if msg.get("message_type") != 1:  # 只收用户消息
                continue
            _mid = str(msg.get("message_id"))
            batch_ids.append(_mid)
            if _mid in seen_ids:
                # 崩溃重拉/游标未提交重放: 已落盘或已处理, 跳过
                # 防重复回复 (quick 指令靠 processed.log 命中)
                log(f"poll: duplicate replay skipped id={_mid}")
                continue
            from_user = msg.get("from_user_id")
            if from_user not in allowed_senders():
                # 小件 1: 陌生人只登记不回复不进 inbox (合并计数,
                # 不存正文); 批准只能主聊天确认后改白名单
                try:
                    rec = record_unknown_sender(msg)
                    log(f"poll: unknown sender registered "
                        f"{rec['sender_masked']} count={rec['count']}, "
                        "ignored without reply")
                except Exception as e:
                    log(f"poll: unknown sender record failed err={e}")
                seen_ids.add(_mid)
                continue
            # 小件 4: 收到主人消息证明绑定真通, 清欢迎失败标记
            try:
                _st = load_json(STATE_FILE) or {}
                if _st.pop("bind_welcome_failed_at", None):
                    save_json(STATE_FILE, _st, mode=0o600)
                    log("poll: bind welcome failure cleared "
                        "(owner message received)")
            except Exception as e:
                log(f"poll: clear welcome flag failed err={e}")
            # 主动推送存档: 最新 context_token 存 0600 文件供 proactive-send
            try:
                save_last_context(from_user, msg.get("context_token"),
                                  msg.get("message_id"))
            except Exception as e:
                log(f"poll: save last-context failed err={e}")
            # 优化 11: 快捷指令秒回, 不进 worker 队列, 也不发即时确认。
            # 积压重放的旧指令 (停机恢复) 不秒回, 免得回一条过期状态;
            # 落到正常流程由 worker 判断。
            command = match_quick_command(msg)
            create_ms = msg.get("create_time_ms")
            is_fresh = not create_ms or \
                time.time() * 1000 - create_ms <= 5 * 60 * 1000
            if command and is_fresh:
                try:
                    handled = handle_quick_command(
                        token, base, from_user, msg, command)
                except Exception as e:
                    log(f"poll: quick command failed id={msg.get('message_id')} err={e}")
                    handled = True
                if handled:
                    seen_ids.add(_mid)
                    continue
                # 新第二梯队 5/6: 「转文字/转 PDF/压缩」有对应附件时
                # 不秒回, 落到下面正常流程由 worker 处理, 消息 text 里
                # 会标注附件路径; 只写一条 inbox 记录, 不重复处理。
            # 第四轮 41: 纪要收集期, 普通文字/语音逐条收集简短确认,
            # 不进 worker; 快捷指令上面已处理, worker 指令不收集。
            if is_fresh and not privacy_mode_on() and minutes_active() \
                    and command is None \
                    and not match_worker_command(extract_text(msg)) \
                    and all(i.get("type") in (1, 3)
                            for i in msg.get("item_list") or []):
                entry_text = extract_text(msg).strip()
                if entry_text:
                    n = minutes_add_entry(entry_text)
                    send_text_with(token, base, from_user,
                                   f"已记第 {n} 条。",
                                   msg.get("context_token"),
                                   source="minutes", timeout=10,
                                   max_attempts=2)
                    mark_processed(str(msg.get("message_id")))
                    _append_inbox_record({
                        "message_id": str(msg.get("message_id")),
                        "from_user_id": from_user,
                        "text": entry_text,
                        "context_token": msg.get("context_token"),
                        "create_time_ms": msg.get("create_time_ms"),
                        "received_at": round(time.time(), 3),
                        "minutes_entry": n,
                    })
                    seen_ids.add(_mid)
                    continue
            # 优化 10: 先显示"正在输入中", 主人知道我已经在处理了;
            # 正式回复发送成功后自动取消。失败只记日志 (send_typing 内部)。
            if is_fresh:
                send_typing(token, base, from_user,
                            msg.get("context_token"), 1)
            # 优化 4: 先发即时确认再下载/解析附件。附件下载加文件深度处理
            # 可能要几十秒, 主人不该等解析完才知道消息收到了。
            # 失败只记日志, 不影响收消息。
            unknown_keys = set(msg.keys()) - KNOWN_MSG_KEYS
            if unknown_keys:
                log(f"poll: msg unknown keys={sorted(unknown_keys)} "
                    f"id={msg.get('message_id')}")
            # ack 优化 (慢才发): 普通聊天不发即时确认, 只靠 typing 状态;
            # 带附件/链接/任务型长请求/有进行中长任务时才发, 文案轮换。
            # 判定与文案池见 ack_category / ACK_VARIANTS。
            item_types = [i.get("type") for i in msg.get("item_list") or []]
            try:
                maybe_send_ack(token, base, from_user, {
                    "message_id": str(msg.get("message_id")),
                    "context_token": msg.get("context_token"),
                    "create_time_ms": msg.get("create_time_ms"),
                    "item_types": item_types,
                    "text": extract_text(msg),
                })
            except Exception as e:
                log(f"poll: ack failed id={msg.get('message_id')} err={e}")
            attachments = download_attachments(msg)
            # 第三轮第三梯队 35: 隐私时段附件不登记相册/pending-save,
            # 也不发存文件床提示 (文件仍下载到 media 供 worker 处理)。
            privacy_on = privacy_mode_on()
            # 第二梯队 4: 登记待存文件床附件并提示回『存』。
            # 登记不受 ack 节流影响; 提示单独节流防刷屏。
            # 第三轮第二梯队 6: 主人发来的图片登记进相册 (按路径去重,
            # 积压重放也不重复); 失败只记日志不影响收消息。
            if not privacy_on:
                try:
                    register_attachments_file_index(attachments)
                except Exception as e:
                    log(f"poll: file-index register failed "
                        f"id={msg.get('message_id')} err={e}")
                try:
                    register_album_images(attachments)
                except Exception as e:
                    log(f"poll: album register failed "
                        f"id={msg.get('message_id')} err={e}")
            if not privacy_on:
                # 登记待存附件供回『存』; 不再单独发「要存文件床吗」
                # 第二条消息——可选操作已合并进附件 ack 一条里
                # (见 maybe_send_ack), 有指令时更不提存文件床。
                register_pending_save(attachments)
            text = extract_text(msg)
            if command in ATTACHMENT_COMMANDS and is_fresh:
                targets = suitable_attachment_files(command)
                if targets:
                    paths = "; ".join(f["path"] for f in targets)
                    text += (f"\n[快捷指令『{command}』: 针对最近一批"
                             f"附件处理: {paths}]")
            for att in attachments:
                if att.get("path"):
                    text += f"\n[附件已保存到本地: {att['path']}]"
                    analysis = att.get("analysis") or {}
                    if analysis.get("text_chars") is not None:
                        text += (f"\n[文件深度处理: 格式={analysis.get('format')} "
                                 f"提取正文{analysis['text_chars']}字 "
                                 f"提取文本={analysis.get('extracted_text_path')} "
                                 f"预览: {analysis.get('preview', '')[:300]}]")
                    elif analysis.get("error"):
                        text += f"\n[文件深度处理失败: {analysis['error']}]"
                else:
                    text += f"\n[附件下载失败: {att.get('error', 'unknown')}]"
                    if att.get("raw_path"):
                        text += (f"\n[原始下载数据已保留: {att['raw_path']} "
                                 f"({att.get('raw_size')} 字节), "
                                 f"诊断: {att.get('download_diag')}]")
            record = {
                "message_id": str(msg.get("message_id")),
                "from_user_id": from_user,
                "text": text,
                "context_token": msg.get("context_token"),
                "create_time_ms": msg.get("create_time_ms"),
                "received_at": round(time.time(), 3),
            }
            if attachments:
                record["attachments"] = attachments
            # 小件 2: 未知 item 类型显式标注 (text 里已有
            # [未知消息类型 X], 字段供 worker 判断如实回复)
            _unknown_types = unknown_item_types(msg)
            if _unknown_types:
                record["unknown_item_types"] = _unknown_types
            quoted = resolve_quoted(msg) if not privacy_on else None
            if quoted:
                record["quoted"] = quoted
                if quoted.get("quoted_text"):
                    record["text"] += (
                        "\n[引用内容: " + quoted["quoted_text"][:500] + "]")
                for _qp in quoted.get("media_paths") or []:
                    record["text"] += f"\n[被引用媒体: {_qp}]"
                if not quoted.get("resolved"):
                    record["text"] += "\n[引用了旧消息但解析不到原文]"
            if not privacy_on:
                # 入站原文入引用缓存 (附件路径一并), 供日后引用解析
                try:
                    quote_cache_put(
                        record["message_id"], extract_text(msg),
                        [a.get("path") for a in attachments
                         if a.get("path")], direction="in")
                except Exception as e:
                    log(f"poll: quote cache put failed err={e}")
            worker_command = match_worker_command(extract_text(msg))
            if worker_command:
                record["worker_command"] = worker_command
            if command == "纪要关" and minutes_active():
                record["worker_command"] = "纪要关"
                entries = load_minutes().get("entries") or []
                record["text"] += "\n[纪要条目共 %d 条:\n%s]" % (
                    len(entries),
                    "\n".join(f"{i}. {e.get('text', '')}"
                              for i, e in enumerate(entries, 1)))
            # 13: 长任务进行中补充消息折叠进该任务, 不另开重复任务
            _supp_prefixes = ("补充", "另外", "还有", "对了", "顺便", "再加")
            if not privacy_on and extract_text(msg).strip().startswith(
                    _supp_prefixes):
                try:
                    _active = task_list()
                    if _active:
                        _target = _active[-1]
                        if task_add_supplement(
                                _target["message_id"], extract_text(msg),
                                record["message_id"]):
                            record["supplement_to"] = str(
                                _target["message_id"])
                            record["text"] += (
                                "\n[补充到进行中任务: "
                                f"{_target.get('description', '')}，"
                                "折叠处理不要另开任务]")
                except Exception as e:
                    log(f"poll: supplement fold failed err={e}")
            if privacy_on:
                # 原文只进 0600 暂存供 worker 认领, inbox 写脱敏占位
                record["privacy"] = True
                try:
                    privacy_store(record)
                except Exception as e:
                    log(f"poll: privacy store failed "
                        f"id={record['message_id']} err={e}")
                record = redact_inbox_record(record)
            # 第一段落盘: 共享锁+fsync 原子追加 (与 cleanup
            # 重写 inbox 的独占锁互斥), 落盘后才算收到
            _append_inbox_record(record)
            seen_ids.add(_mid)
            update_health_state(force=True,
                                last_message_at=int(time.time()))
            log(f"poll: inbox +1 id={record['message_id']} len={len(record['text'])}")
        # 第二段: 整批落盘后才 commit 游标。commit 失败记
        # 待提交账本且不推进内存游标, 下轮补交/重拉去重
        if new_cursor and new_cursor != cursor:
            if commit_cursor(new_cursor, batch_ids):
                cursor = new_cursor


# ---------- 发消息 ----------

SEND_MAX_ATTEMPTS = 3
SEND_RETRY_WAITS = (1, 3)  # 第 1/2 次失败后的等待秒数

# ---------- 回复分段 (优化 12) ----------
# 微信里一大坨长文本很难读, 还容易把链接/代码切碎。长回复按段落切分,
# 每段尽量 ≤1200 字符 (4000 仍是服务端硬上限, 分段后远低于它), 多段带
# (i/n) 序号让主人知道顺序和有没有漏。短文本 (≤1200) 行为与以前完全一致。

CHUNK_SOFT_LIMIT = 1200
CHUNK_HARD_LIMIT = 4000


def _split_blocks(text):
    """把文本切成块: 空行分隔的段落, ``` 代码块整体算一块不拆。"""
    blocks = []
    buf = []
    in_fence = False

    def flush():
        if buf:
            blocks.append("\n".join(buf))
            buf.clear()

    for line in text.split("\n"):
        if line.strip().startswith("```"):
            if in_fence:
                buf.append(line)
                in_fence = False
                flush()
            else:
                flush()
                buf.append(line)
                in_fence = True
            continue
        if in_fence:
            buf.append(line)
        elif line.strip() == "":
            flush()
        else:
            buf.append(line)
    flush()
    return blocks


def _split_long_block(block, limit):
    """单块超过 limit 时按行切; 单行超长 (如超长 URL) 才硬切。
    代码块被切开时每段补齐围栏, 免得主人看到半截 ```。"""
    lines = block.split("\n")
    is_fence = len(lines) >= 2 and lines[0].strip().startswith("```") \
        and lines[-1].strip().startswith("```")
    if is_fence:
        fence_open, body = lines[0], lines[1:-1]
        inner_limit = limit - len(fence_open) - len("```") - 2
    else:
        fence_open, body, inner_limit = None, lines, limit
    pieces = []
    cur = ""
    for line in body:
        # 单行本身超长: 先把攒的发掉, 再把这行硬切成 limit 长的段
        while len(line) > inner_limit:
            if cur:
                pieces.append(cur)
                cur = ""
            pieces.append(line[:inner_limit])
            line = line[inner_limit:]
        if cur and len(cur) + 1 + len(line) > inner_limit:
            pieces.append(cur)
            cur = line
        else:
            cur = f"{cur}\n{line}" if cur else line
    if cur or not pieces:
        pieces.append(cur)
    if is_fence:
        pieces = [f"{fence_open}\n{p}\n```" for p in pieces]
    elif len(lines) >= 3 and lines[0].lstrip().startswith("|") \
            and set(lines[1].replace("|", "").strip()) <= set("-: "):
        # 表格被切开时每段重复表头, 不然下半截看不懂列名
        header = lines[0] + "\n" + lines[1]
        pieces = [p if p.startswith(header) else header + "\n" + p
                  for p in pieces]
    return pieces


def split_text_chunks(text, soft_limit=CHUNK_SOFT_LIMIT):
    """优化 12: 长文本按段落分段, 每段 ≤soft_limit, 多段加 (i/n) 序号。"""
    if len(text) <= soft_limit:
        return [text]
    # 预留序号前缀 "(99/99) " 的位置, 保证加完序号仍 ≤soft_limit
    limit = soft_limit - 10
    chunks = []
    cur = ""
    for block in _split_blocks(text):
        pieces = [block] if len(block) <= limit \
            else _split_long_block(block, limit)
        for piece in pieces:
            if cur and len(cur) + 2 + len(piece) > limit:
                # 分段优先落在分组边界: 末尾若是孤零零的分组标题行,
                # 把它挪到下一段开头, 不让标题和内容分家
                head, sep, tail = cur.rpartition("\n\n")
                if sep and len(tail) <= 24 and \
                        tail.rstrip().endswith(("：", "】")) and \
                        len(tail) + 2 + len(piece) <= limit:
                    chunks.append(head)
                    cur = tail + "\n\n" + piece
                else:
                    chunks.append(cur)
                    cur = piece
            else:
                cur = f"{cur}\n\n{piece}" if cur else piece
    if cur:
        chunks.append(cur)
    if len(chunks) <= 1:
        return chunks or [text]
    total = len(chunks)
    return [f"({i}/{total}) {chunk}" for i, chunk in enumerate(chunks, 1)]


# ---------- "正在输入中"状态 (优化 10) ----------
# iLink sendtyping 需要 typing_ticket, 先调 getconfig 拿并缓存 (按用户)。
# 全部失败只记日志、绝不抛异常: 输入状态是锦上添花, 不能拖垮收发主流程。

TYPING_TICKET_TTL_SECONDS = 10 * 60
_typing_tickets = {}  # to_user -> (ticket, fetched_at)


def _fetch_typing_ticket(token, base, to_user, context_token):
    resp = http_json(
        "POST", f"{base}/ilink/bot/getconfig",
        body={"ilink_user_id": to_user, "context_token": context_token,
              "base_info": base_info()},
        headers=post_headers(token), timeout=10)
    ticket = resp.get("typing_ticket") \
        or (resp.get("data") or {}).get("typing_ticket")
    if ticket:
        _typing_tickets[to_user] = (ticket, time.time())
    return ticket


def send_typing(token, base, to_user, context_token, status):
    """发输入状态: status 1=正在输入, 2=取消。返回是否成功, 永不抛异常。"""
    try:
        cached = _typing_tickets.get(to_user)
        ticket = None
        if cached and time.time() - cached[1] < TYPING_TICKET_TTL_SECONDS:
            ticket = cached[0]
        for attempt in (1, 2):
            if not ticket:
                ticket = _fetch_typing_ticket(token, base, to_user,
                                              context_token)
            if not ticket:
                log("typing: getconfig 未返回 typing_ticket, 跳过")
                return False
            resp = http_json(
                "POST", f"{base}/ilink/bot/sendtyping",
                body={"ilink_user_id": to_user, "typing_ticket": ticket,
                      "status": status, "base_info": base_info()},
                headers=post_headers(token), timeout=10)
            if resp.get("ret", 0) == 0 and resp.get("errcode", 0) == 0:
                return True
            # ticket 可能过期: 清缓存重新拿一次再试
            log(f"typing: status={status} attempt={attempt} "
                f"ret={resp.get('ret')} errcode={resp.get('errcode')} "
                f"errmsg={resp.get('errmsg')}")
            _typing_tickets.pop(to_user, None)
            ticket = None
        return False
    except Exception as e:
        log(f"typing: status={status} failed err={e}")
        return False


def typing_for_context(context_token, status):
    """按当前绑定凭据发输入状态 (供 typing 命令和媒体发送后取消用)。"""
    c = creds()
    if not c or not c.get("bot_token"):
        return False
    return send_typing(c["bot_token"], api_base(c),
                       c.get("ilink_user_id"), context_token, status)


def send_item(token, base, to_user, item, context_token, timeout=20,
              max_attempts=SEND_MAX_ATTEMPTS, kind="text",
              source="send", text=None, batch_ids=None,
              idempotency_key=None):
    """发一条只含单个 item 的消息, 返回服务端响应 dict (含 _attempts)。

    优化 1: 网络异常 (断连/超时/5xx) 或服务端 ret!=0 时自动重试, 最多
    max_attempts 次, 退避等待; 重试复用同一 client_id, 服务端若按
    client_id 去重可避免重复投递。token 失效 (-14) 重试无意义, 直接返回。
    重试耗尽仍异常时抛出最后一次异常, 由调用方记发件记录。"""
    # 可靠性四项之四: 发送账本意图先行。幂等键=调用方 key 或
    # 批次首条 message_id (+kind/source/内容哈希区分同批多段);
    # 无批次的即时发送用一次性 key 只记账不拦截。账本损坏抛
    # LedgerCorruptError fail-closed, 调用方记失败不盲发。
    if idempotency_key:
        ledger_key = str(idempotency_key)
    elif batch_ids:
        ledger_key = (f"batch:{batch_ids[0]}:{kind}:{source}:"
                      f"{_text_hash(text) if text else item.get('type')}")
    else:
        ledger_key = f"once:{int(time.time() * 1000)}-{secrets.token_hex(6)}"
    ledger_entry = ledger_begin(ledger_key, kind=kind, source=source,
                                text=text, batch_ids=batch_ids)
    client_id = ledger_entry["client_id"]
    if ledger_entry.get("_duplicate_sent"):
        # 同 key 已确认发送过: 不再发, 返回账本里的服务端 id
        log(f"send: ledger duplicate skipped source={source} kind={kind}")
        return {"ret": 0, "errcode": 0, "_attempts": 0,
                "_client_id": client_id, "_ledger_duplicate": True,
                "_server_message_id":
                    ledger_entry.get("server_message_id")}
    # iLink 回复配额: 预留一条, 明确失败退还, 结果不明 (ambiguous/
    # silent_drop) 保留计数防超发。到限不发, 返回 _quota_blocked
    # 由调用方如实汇报 (health reply_quota.last_blocked 供主聊天说明)。
    quota_allowed, quota_count, quota_reason = reply_quota_reserve(
        context_token, source)
    if not quota_allowed:
        ledger_finish(ledger_key, "failed",
                      error=f"reply_quota:{quota_reason}")
        log(f"send: reply quota blocked source={source} kind={kind} "
            f"count={quota_count} reason={quota_reason}")
        return {"ret": 0, "errcode": 0, "_attempts": 0,
                "_client_id": client_id, "_quota_blocked": True,
                "_quota_reason": quota_reason,
                "_quota_count": quota_count}
    body = {
        "msg": {
            "from_user_id": "",
            "to_user_id": to_user,
            "client_id": client_id,
            "message_type": 2,
            "message_state": 2,
            "item_list": [item],
            "context_token": context_token,
        },
        "base_info": base_info(),
    }
    last_exc = None
    for attempt in range(1, max_attempts + 1):
        try:
            resp = http_json("POST", f"{base}/ilink/bot/sendmessage",
                             body=body, headers=post_headers(token),
                             timeout=timeout)
        except urllib.error.HTTPError as e:
            if 400 <= e.code < 500:
                reply_quota_refund(context_token, source)
                ledger_finish(ledger_key, "failed",
                              error=f"HTTP {e.code}")
                raise
            last_exc = e
            resp = None
        except Exception as e:
            # 2026-12-12 bugfix: request sent but response lost -> server may
            # have delivered and does not dedup by client_id; retrying sends
            # twice. Do not retry ambiguous errors.
            reason = getattr(e, "reason", e)
            ambiguous = isinstance(e, (ConnectionResetError, TimeoutError)) or "Remote end closed" in str(e) or "timed out" in str(e).lower()
            if ambiguous and not isinstance(reason, ConnectionRefusedError):
                log(f"send: attempt {attempt} ambiguous error ({e}), not retrying to avoid duplicate")
                delivery_register(client_id, None, kind=kind,
                                  source=source, text=text,
                                  batch_ids=batch_ids)
                ledger_finish(ledger_key, "unknown",
                              error=f"ambiguous: {e}")
                return {"ret": 0, "errcode": 0, "_attempts": attempt, "_client_id": client_id, "_delivery_unknown": True}
            last_exc = e
            resp = None
        if resp is not None:
            ret = resp.get("ret", 0)
            errcode = resp.get("errcode", 0)
            if ret == 0 and errcode == 0:
                resp["_attempts"] = attempt
                resp["_client_id"] = client_id
                server_mid = extract_server_message_id(resp)
                resp["_server_message_id"] = server_mid
                if not server_mid:
                    # 静默丢弃: 假装成功实际吞掉 (实测正常响应带
                    # message_id)。判定失败、记审计、不盲重试
                    # (重试同一条可能与迟到投递重复)。
                    resp["_silent_drop"] = True
                    ledger_finish(ledger_key, "failed",
                                  error="silent_drop")
                    delivery_audit("silent_drop", client_id=client_id,
                                   source=source, kind=kind)
                    log(f"send: silent drop detected source={source} "
                        f"kind={kind} (ret=0 but no message_id)")
                    return resp
                delivery_register(client_id, server_mid, kind=kind,
                                  source=source, text=text,
                                  batch_ids=batch_ids)
                ledger_finish(ledger_key, "sent",
                              server_message_id=server_mid)
                return resp
            if ret in (-14, -2) or errcode in (-14, -2) \
                    or attempt == max_attempts:
                # -14 绑定失效 / -2 context_token 失效: 同参数重试
                # 无意义, 直接返回 (proactive 会去 token 重试一次)
                resp["_attempts"] = attempt
                resp["_client_id"] = client_id
                reply_quota_refund(context_token, source)
                ledger_finish(ledger_key, "failed",
                              error=f"ret={ret} errcode={errcode} "
                                    f"errmsg={resp.get('errmsg')}")
                return resp
            log(f"send: attempt {attempt} ret={ret} errcode={errcode} "
                f"errmsg={resp.get('errmsg')}, retrying")
        else:
            if attempt == max_attempts:
                reply_quota_refund(context_token, source)
                ledger_finish(ledger_key, "unknown",
                              error=str(last_exc))
                raise last_exc
            log(f"send: attempt {attempt} error ({last_exc}), retrying")
        time.sleep(SEND_RETRY_WAITS[min(attempt - 1, len(SEND_RETRY_WAITS) - 1)])
    raise last_exc  # 不可达, 满足静态检查


def send_text_with(token, base, to_user, text, context_token, source="send",
                   timeout=20, max_attempts=SEND_MAX_ATTEMPTS,
                   cancel_typing=True, batch_ids=None,
                   idempotency_key=None):
    # 纯文本; 优化 12 按段落分段 (每段 ≤1200, 多段带序号), 每段各自走
    # send_item 的重试; 整体结果记一条发件记录 (优化 3)。
    # 优化 10: 正式回复发完取消"正在输入中"; 即时确认/媒体说明文字后面
    # 还有正文要发, 调用方传 cancel_typing=False 保持输入状态。
    # 第三梯队 8: 断线待提示附在恢复后第一条回复开头 (即时确认/快捷
    # 指令秒回/正式回复 whichever 先发, 避免提示过期); 先认领清除,
    # 发送失败再恢复待提示, 保证只提示一次且不丢。存文件床提示/媒体
    # 说明不算正式回复, 不附带。
    guard_reason = validate_outbound_text(text, source=source)
    if guard_reason:
        record_outbox("text", False, text="[发送守卫拦截]",
                      source=source, context_token=context_token,
                      attempts=0, error=f"send_guard: {guard_reason}",
                      extra={"guard_rejected": True})
        return {"ok": False, "guard_rejected": True,
                "error": f"send_guard: {guard_reason}", "attempts": 0}
    notice = None
    if source in ("ack", "quick", "send"):
        try:
            notice = claim_disconnect_notice()
        except Exception as e:
            log(f"disconnect: claim notice failed err={e}")
        if notice:
            text = disconnect_notice_text(notice) + "\n" + text
    chunks = split_text_chunks(text)
    # 配额接近上限时合并分段: 剩余条数不足以容纳原分段时放大单段
    # 重切, 仍超则尾段合并, 保证正式回复尽量一条不丢地发完。
    _remaining = reply_quota_remaining(context_token, source)
    if _remaining is not None and 0 < _remaining < len(chunks):
        import math as _math
        chunks = split_text_chunks(
            text, soft_limit=max(CHUNK_SOFT_LIMIT,
                                 _math.ceil(len(text) / _remaining) + 20))
        if len(chunks) > _remaining:
            chunks = (chunks[:_remaining - 1]
                      + ["\n\n".join(chunks[_remaining - 1:])])
        log(f"send: reply quota merge source={source} "
            f"remaining={_remaining} chunks={len(chunks)}")
    total_attempts = 0
    server_message_ids = []
    for idx, chunk in enumerate(chunks):
        try:
            resp = send_item(token, base, to_user,
                             {"type": 1, "text_item": {"text": chunk}},
                             context_token, timeout=timeout,
                             max_attempts=max_attempts, kind="text",
                             source=source, text=chunk,
                             batch_ids=batch_ids,
                             idempotency_key=(
                                 f"{idempotency_key}:chunk:{idx}"
                                 if idempotency_key else
                                 f"batch:{batch_ids[0]}:chunk:{idx}:"
                                 f"{_text_hash(chunk)}"
                                 if batch_ids else None))
        except Exception as e:
            record_outbox("text", False, text=text, source=source,
                          context_token=context_token,
                          attempts=total_attempts + max_attempts, error=e,
                          extra={"chunks_sent": idx, "chunks_total": len(chunks)})
            if notice and idx == 0:
                restore_disconnect_notice(notice)
            if source not in ("ack", "quick", "dead-letter-replay"):
                dead_letter_add(kind="text", source=source,
                                reason="send_failed", text=text,
                                batch_ids=batch_ids, error=e)
            return {"ok": False, "error": str(e)[:300],
                    "attempts": total_attempts + max_attempts}
        total_attempts += resp.get("_attempts", 1)
        if resp.get("_server_message_id"):
            server_message_ids.append(resp["_server_message_id"])
        if resp.get("_quota_blocked"):
            error = (f"reply_quota_blocked:{resp.get('_quota_reason')} "
                     f"count={resp.get('_quota_count')}/{REPLY_QUOTA_LIMIT}")
            record_outbox("text", False, text=text, source=source,
                          context_token=context_token,
                          attempts=total_attempts, error=error,
                          extra={"chunks_sent": idx,
                                 "chunks_total": len(chunks),
                                 "quota_blocked": True,
                                 "server_message_ids": server_message_ids})
            if notice and idx == 0:
                restore_disconnect_notice(notice)
            # 到限不入死信自动重放 (等主人新消息刷新配额后再发);
            # health reply_quota 暴露 last_blocked 供主聊天说明
            return {"ok": False, "quota_blocked": True,
                    "quota_reason": resp.get("_quota_reason"),
                    "quota_count": resp.get("_quota_count"),
                    "error": error, "attempts": total_attempts,
                    "chunks_sent": idx,
                    "server_message_ids": server_message_ids}
        if resp.get("_silent_drop"):
            error = "silent_drop: ret=0 but no message_id (服务端静默丢弃)"
            record_outbox("text", False, text=text, source=source,
                          context_token=context_token,
                          attempts=total_attempts, error=error,
                          extra={"chunks_sent": idx,
                                 "chunks_total": len(chunks),
                                 "silent_drop": True,
                                 "server_message_ids": server_message_ids})
            if notice and idx == 0:
                restore_disconnect_notice(notice)
            if source not in ("ack", "quick", "dead-letter-replay"):
                dead_letter_add(kind="text", source=source,
                                reason="silent_drop", text=text,
                                batch_ids=batch_ids, error=error)
            return {"ok": False, "silent_drop": True, "error": error,
                    "attempts": total_attempts,
                    "server_message_ids": server_message_ids}
        if resp.get("ret", 0) != 0 or resp.get("errcode", 0) != 0:
            error = (f"ret={resp.get('ret')} errcode={resp.get('errcode')} "
                     f"errmsg={resp.get('errmsg')}")
            record_outbox("text", False, text=text, source=source,
                          context_token=context_token,
                          attempts=total_attempts, error=error,
                          extra={"chunks_sent": idx, "chunks_total": len(chunks),
                                 "server_message_ids": server_message_ids})
            if notice and idx == 0:
                restore_disconnect_notice(notice)
            if source not in ("ack", "quick", "dead-letter-replay"):
                dead_letter_add(kind="text", source=source,
                                reason="send_failed", text=text,
                                batch_ids=batch_ids, error=error)
            return {"ok": False, "ret": resp.get("ret"),
                    "errcode": resp.get("errcode"),
                    "errmsg": resp.get("errmsg"), "attempts": total_attempts,
                    "server_message_ids": server_message_ids}
    record_outbox("text", True, text=text, source=source,
                  context_token=context_token, attempts=total_attempts,
                  extra={"chunks": len(chunks),
                         "server_message_ids": server_message_ids})
    if cancel_typing:
        send_typing(token, base, to_user, context_token, 2)
    return {"ok": True, "chunks": len(chunks), "attempts": total_attempts,
            "server_message_ids": server_message_ids}


def send_text(text, context_token, batch_ids=None):
    c = creds()
    if not c or not c.get("bot_token"):
        record_outbox("text", False, text=text, context_token=context_token,
                      error="no credentials")
        return {"ok": False, "error": "no credentials"}
    return send_text_with(c["bot_token"], api_base(c),
                          resolve_to_user(context_token,
                                          c.get("ilink_user_id")),
                          text, context_token, batch_ids=batch_ids)


# ---------- 设置与待存文件床登记 (第二梯队 4/5, 新第二梯队 4) ----------

REPLY_STYLES = ("normal", "concise", "detailed")

# 新第三梯队 10: 夜间安静模式。默认 23:00-07:00 (Asia/Shanghai) 开启:
# 安静时段内 worker 暂停语音回复、回复更简短, 时段外自动恢复,
# 不改主人原来的 voice_reply/reply_style 设置。
DEFAULT_QUIET_HOURS = {"start": "23:00", "end": "07:00", "enabled": True}


def _parse_hhmm(value, fallback):
    try:
        hh, mm = str(value).split(":")
        hh, mm = int(hh), int(mm)
        if 0 <= hh <= 23 and 0 <= mm <= 59:
            return f"{hh:02d}:{mm:02d}", hh * 60 + mm
    except (ValueError, AttributeError):
        pass
    hh, mm = fallback.split(":")
    return fallback, int(hh) * 60 + int(mm)


def normalize_quiet_hours(raw):
    if not isinstance(raw, dict):
        raw = {}
    start, _ = _parse_hhmm(raw.get("start"), DEFAULT_QUIET_HOURS["start"])
    end, _ = _parse_hhmm(raw.get("end"), DEFAULT_QUIET_HOURS["end"])
    enabled = raw.get("enabled", True)
    return {"start": start, "end": end, "enabled": bool(enabled)}


def is_quiet_now(now=None, quiet_hours=None):
    """当前 (Asia/Shanghai) 是否处于安静时段。跨午夜 (start>end) 正确;
    start==end 视为全天安静。enabled 为 false 时恒为 False。"""
    qh = normalize_quiet_hours(quiet_hours if quiet_hours is not None
                               else load_settings().get("quiet_hours"))
    if not qh["enabled"]:
        return False
    _, start_min = _parse_hhmm(qh["start"], DEFAULT_QUIET_HOURS["start"])
    _, end_min = _parse_hhmm(qh["end"], DEFAULT_QUIET_HOURS["end"])
    dt = datetime.fromtimestamp(now or time.time(), SHANGHAI_TZ)
    cur = dt.hour * 60 + dt.minute
    if start_min == end_min:
        return True
    if start_min < end_min:
        return start_min <= cur < end_min
    return cur >= start_min or cur < end_min


def load_settings():
    data = load_json(SETTINGS_FILE) or {}
    if not isinstance(data, dict):
        data = {}
    settings = dict(data)  # 保留 last_daily_summary_date 等其它键不被清掉
    settings["voice_reply"] = bool(data.get("voice_reply", False))
    style = data.get("reply_style")
    settings["reply_style"] = style if style in REPLY_STYLES else "normal"
    settings["quiet_hours"] = normalize_quiet_hours(data.get("quiet_hours"))
    settings["privacy_mode"] = bool(data.get("privacy_mode", False))
    # 小件 3: media 总量上限 (字节, 默认 2 GiB, 0 关闭总量清理)
    try:
        media_max = int(data.get("media_max_bytes"))
        settings["media_max_bytes"] = media_max if media_max >= 0 \
            else MEDIA_TOTAL_MAX_BYTES
    except (TypeError, ValueError):
        settings["media_max_bytes"] = MEDIA_TOTAL_MAX_BYTES
    return settings


def save_settings(settings):
    save_json(SETTINGS_FILE, settings, mode=0o600)


def cmd_settings():
    settings = load_settings()
    # quiet_now 只出现在输出里供 worker 判断, 不落盘
    settings["quiet_now"] = is_quiet_now(quiet_hours=settings["quiet_hours"])
    print(json.dumps(settings, ensure_ascii=False))
    return 0


# ---------- 隐私模式 (第三轮第三梯队 35) ----------
# 主人发「隐私开」后, 这段对话不进消息流水和记忆: inbox 只写脱敏
# 占位 (message_id/时间/privacy 标记, 不含原文/附件/引用), 原文
# 暂存 privacy-pending.json (0600) 供 worker 认领时取回处理,
# 消息标记已处理后自动清除暂存; outbox 只记占位 (见 record_outbox);
# 附件不登记相册/pending-save。隐私开/关指令本身可记流水。

PRIVACY_PLACEHOLDER = "[隐私模式消息]"
PRIVACY_TOGGLE_COMMANDS = ("隐私开", "隐私关")


def privacy_mode_on():
    try:
        return bool(load_settings().get("privacy_mode"))
    except Exception:
        return False


def _privacy_pending_locked(fn):
    fd = os.open(PRIVACY_PENDING_FILE + ".lock",
                 os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        data = load_json(PRIVACY_PENDING_FILE) or {}
        if not isinstance(data, dict):
            data = {}
        result, changed = fn(data)
        if changed:
            save_json(PRIVACY_PENDING_FILE, data, mode=0o600)
        return result
    finally:
        os.close(fd)


def privacy_store(record):
    """暂存隐私消息原文 (0600), worker 认领时取回, 处理完清除。"""
    def fn(data):
        data[str(record.get("message_id"))] = record
        return True, True
    return _privacy_pending_locked(fn)


def privacy_load():
    data = load_json(PRIVACY_PENDING_FILE) or {}
    return data if isinstance(data, dict) else {}


def privacy_purge_processed(done_ids):
    """清掉已处理隐私消息的原文暂存, 返回清除条数。"""
    done = {str(i) for i in done_ids}
    def fn(data):
        gone = [k for k in data if k in done]
        for k in gone:
            data.pop(k, None)
        return len(gone), bool(gone)
    try:
        return _privacy_pending_locked(fn)
    except Exception as e:
        log(f"privacy: purge failed err={e}")
        return 0


def redact_inbox_record(record):
    """隐私消息的 inbox 流水版: 只留 id/时间/标记, 不含任何内容。"""
    return {
        "message_id": str(record.get("message_id")),
        "from_user_id": record.get("from_user_id"),
        "text": PRIVACY_PLACEHOLDER,
        "context_token": record.get("context_token"),
        "create_time_ms": record.get("create_time_ms"),
        "received_at": record.get("received_at") or int(time.time()),
        "privacy": True,
    }


def match_worker_command(text):
    """走 worker 的指令格式识别 (第三轮第三梯队 33/36、第四轮第一
    梯队 37/38)。完全匹配防误伤: 「玩游戏去」「讲故事书」
    「博客写得不错」是正常聊天, 不触发; 「讲故事 <主题>」带空格
    带主题。命中返回指令字符串, 否则 None。"""
    t = (text or "").strip()
    if t in ("玩游戏", "不玩了", "讲故事", "博客", "博客详情",
             "评论", "邮件", "邮件详情",
             "云盘", "总结", "运行", "截图", "优化建议", "天气"):
        return t
    if t.startswith("讲故事 ") and t[len("讲故事 "):].strip():
        return "讲故事 " + t[len("讲故事 "):].strip()
    # 第四轮 43/45/46: 带参数走 worker。防误伤: 「运行一下」
    # 「截图了」「股票涨了」无空格不触发; 「运行 <代码>」要求带
    # 代码特征, 避免「运行 正常」这类聊天误触发。
    m = re.match(r"^截图\s+(https?://\S+)$", t)
    if m:
        return "截图 " + m.group(1)
    m = re.match(r"^股票\s+(\S.{0,30})$", t, re.S)
    if m:
        return "股票 " + m.group(1).strip()
    if t.startswith("运行\n") and t[len("运行\n"):].strip():
        return "运行代码"
    m = re.match(r"^运行\s+(.+)$", t, re.S)
    if m and re.search(r"(print\s*\(|console\.log|def |function |"
                       r"[A-Za-z_]\w*\s*=|;|=>)", m.group(1)):
        return "运行代码"
    return None


# ---------- 小游戏状态 (第三轮第三梯队 33) ----------
# 游戏由 worker 主持 (成语接龙/猜数字/脑筋急转弯), 进度存
# games.json (0600) 跨消息不丢失 (如猜数字的目标数/已猜次数)。

def cmd_game_state(args):
    if "--clear" in args:
        save_json(GAMES_FILE, {}, mode=0o600)
        print(json.dumps({"ok": True, "cleared": True},
                         ensure_ascii=False))
        return 0
    state = load_json(GAMES_FILE) or {}
    print(json.dumps(state if isinstance(state, dict) else {},
                     ensure_ascii=False))
    return 0


def cmd_game_state_set():
    """从 stdin 读 JSON 对象写入 games.json (0600)。"""
    try:
        state = json.loads(sys.stdin.read())
    except ValueError:
        print(json.dumps({"ok": False, "error": "invalid json"},
                         ensure_ascii=False))
        return 1
    if not isinstance(state, dict):
        print(json.dumps({"ok": False, "error": "state must be object"},
                         ensure_ascii=False))
        return 1
    save_json(GAMES_FILE, state, mode=0o600)
    print(json.dumps({"ok": True}, ensure_ascii=False))
    return 0


# ---------- 会议纪要 / 云盘删除确认 / 自选股 / 代码运行 (第四轮 41-46) ----------

def load_minutes():
    data = load_json(MINUTES_FILE) or {}
    return data if isinstance(data, dict) else {}


def minutes_active():
    return bool(load_minutes().get("active"))


def minutes_start():
    save_json(MINUTES_FILE, {"active": True,
                             "started_at": int(time.time()),
                             "entries": []}, mode=0o600)


def minutes_add_entry(text):
    data = load_minutes()
    entries = data.get("entries") if isinstance(
        data.get("entries"), list) else []
    entries.append({"text": text, "at": int(time.time())})
    data["entries"] = entries
    data["active"] = True
    save_json(MINUTES_FILE, data, mode=0o600)
    return len(entries)


def minutes_clear():
    save_json(MINUTES_FILE, {"active": False, "entries": []},
              mode=0o600)


def cmd_minutes_state(args):
    if "--clear" in args:
        minutes_clear()
        print(json.dumps({"ok": True, "cleared": True},
                         ensure_ascii=False))
        return 0
    print(json.dumps(load_minutes(), ensure_ascii=False))
    return 0


def cmd_minutes_pending_save(args):
    """worker 整理完纪要后登记待存草稿: minutes-pending-save <路径>。
    主人回「存」时桥接把该文件复制到 notes/minutes-*.md。"""
    if not args or not os.path.isfile(args[0]):
        print(json.dumps({"ok": False, "error": "file not found"},
                         ensure_ascii=False))
        return 1
    save_json(MINUTES_PENDING_FILE,
              {"path": os.path.abspath(args[0]),
               "created_at": int(time.time())}, mode=0o600)
    print(json.dumps({"ok": True}, ensure_ascii=False))
    return 0


def _quick_minutes_open_text():
    if privacy_mode_on():
        return "主人，隐私模式开着，不开纪要。发『隐私关』恢复后再开吧。"
    if minutes_active():
        n = len(load_minutes().get("entries") or [])
        return (f"主人，纪要已经在记了（已记 {n} 条）。"
                "继续发内容，发『纪要关』我整理，发『纪要取消』放弃。")
    minutes_start()
    return ("好嘞主人，纪要开始记了。你逐条发文字或语音，"
            "我简短确认条数；发『纪要关』我整理成纪要，"
            "发『纪要取消』放弃。快捷指令照常能用。")


def _quick_minutes_cancel_text():
    if not minutes_active():
        return "主人，现在没有进行中的纪要。"
    n = len(load_minutes().get("entries") or [])
    minutes_clear()
    return f"好嘞主人，纪要已取消，刚才记的 {n} 条不整理了。"


def _minutes_pending_draft():
    data = load_json(MINUTES_PENDING_FILE) or {}
    path = data.get("path")
    if path and os.path.isfile(path) and \
            time.time() - (data.get("created_at") or 0) <= 86400:
        return path
    return None


def _quick_save_minutes_text():
    """「存」优先处理待存纪要: 复制到 notes/minutes-*.md。"""
    src = _minutes_pending_draft()
    if not src:
        return None
    drafts = os.path.expanduser(os.environ.get("BRIDGE_NOTES_DIR", "~/workspace/notes"))
    os.makedirs(drafts, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    dst = os.path.join(drafts, f"minutes-{stamp}.md")
    shutil.copyfile(src, dst)
    save_json(MINUTES_PENDING_FILE, {}, mode=0o600)
    extra = ""
    if load_pending_save():
        extra = "\n另外还有待存文件床的文件，再回一次『存』就传文件床。"
    return f"主人，纪要已存到草稿箱：{os.path.basename(dst)}。{extra}"


def known_cloud_files():
    """本地已知文件床直链汇总 (album)。Filebed 连接器只有上传、
    无列目录接口, 云盘列表只能汇总本地记录, 不编造。"""
    files = {}
    for item in load_album():
        if item.get("url"):
            name = item.get("name") or os.path.basename(
                item.get("path") or item["url"])
            files[name] = item["url"]
    return files


def _quick_delete_file_text(name):
    name = name.strip()
    files = known_cloud_files()
    url = files.get(name)
    if not url:
        for known_name, known_url in files.items():
            if known_url.rstrip("/").endswith("/" + name):
                name, url = known_name, known_url
                break
    if not url:
        return (f"主人，我本地记录里没找到『{name}』的文件床直链，"
                "没法确认要删哪个。发『云盘』看已知文件列表，"
                "或把直链发我。")
    save_json(DELETE_PENDING_FILE,
              {"name": name, "url": url,
               "created_at": int(time.time())}, mode=0o600)
    return (f"主人，确认要删这个文件吗？\n\n{name}\n{url}\n\n"
            "回『确认删』我再处理，回『取消』放弃。")


def _quick_confirm_delete_text():
    data = load_json(DELETE_PENDING_FILE) or {}
    if not data.get("name") or \
            time.time() - (data.get("created_at") or 0) > 600:
        save_json(DELETE_PENDING_FILE, {}, mode=0o600)
        return "主人，现在没有待确认删除的文件。先发『删文件 文件名』。"
    name, url = data["name"], data.get("url", "")
    save_json(DELETE_PENDING_FILE, {}, mode=0o600)
    # Filebed 连接器只有上传接口, 无删除接口 (CONNECTOR.md 已确认),
    # 不能假装删掉; 如实说明直链仍有效。
    return (f"主人，文件床接口只支持上传、没有删除功能，"
            f"『{name}』我删不掉，直链目前仍有效：\n{url}\n\n"
            "要彻底删得去文件床后台手动处理。")


def load_watchlist():
    data = load_json(WATCHLIST_FILE) or {}
    items = data.get("items") if isinstance(data, dict) else None
    return items if isinstance(items, list) else []


def _save_watchlist(items):
    save_json(WATCHLIST_FILE, {"items": items}, mode=0o600)


def _quick_watchlist_text():
    items = load_watchlist()
    if not items:
        return ("主人，自选股还是空的。发『加自选 代码』添加，"
                "如『加自选 600519』；发『股票 代码』查行情。")
    lines = [f"主人，自选股共 {len(items)} 只："]
    for i, code in enumerate(items, 1):
        lines.append(f"{i}. `{code}`")
    lines.append("发 `股票 代码` 查某只行情，晨报会带自选涨跌。")
    return "\n\n".join(lines)


def _quick_watchlist_change_text(action, code):
    code = code.strip()
    items = load_watchlist()
    if action == "加自选":
        if code in items:
            return f"主人，『{code}』已经在自选股里了。"
        items.append(code)
        _save_watchlist(items)
        return f"好嘞主人，『{code}』已加自选（共 {len(items)} 只）。"
    if code not in items:
        return f"主人，自选股里没有『{code}』。"
    items.remove(code)
    _save_watchlist(items)
    return f"好嘞主人，『{code}』已删自选（剩 {len(items)} 只）。"


# 代码运行安全边界: 只跑纯计算/文本处理。危险模式命中直接拒绝,
# 不执行。限时 10 秒, 输出截断, 最小环境, 工作目录 /tmp。
_CODE_DANGER_RE = re.compile(
    r"(\bimport\s+(os|sys|subprocess|socket|urllib|requests|shutil|"
    r"pathlib|io)\b|\bfrom\s+(os|sys|subprocess|socket|urllib|"
    r"requests|shutil|pathlib)\b|\bopen\s*\(|\beval\s*\(|"
    r"\bexec\s*\(|\bcompile\s*\(|__\w+__|\binput\s*\(|"
    r"\brequire\s*\(|\bprocess\b|\bfetch\s*\(|"
    r"\bchild_process\b|\bfs\b|credentials|bot_token|"
    r"rm\s+-rf|os\.system|subprocess)", re.I)


def run_code_snippet(lang, code, timeout=10):
    """限时执行 Python/JS 小片段, 返回 dict。危险模式拒绝不执行。"""
    if _CODE_DANGER_RE.search(code or ""):
        return {"ok": False, "rejected": True,
                "error": "代码含危险操作（文件/网络/系统调用等），"
                         "已拒绝运行。只跑纯计算和文本处理。"}
    if len(code or "") > 8000:
        return {"ok": False, "rejected": True,
                "error": "代码太长（超过 8000 字），已拒绝运行。"}
    cmd = ["python3", "-I", "-c", code] if lang == "python" \
        else ["node", "-e", code]
    try:
        proc = subprocess.run(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=timeout, cwd="/tmp",
            env={"PATH": "/usr/bin:/bin", "HOME": "/tmp",
                 "LANG": "C.UTF-8"})
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"运行超时（{timeout} 秒）已终止。"}
    out = proc.stdout.decode("utf-8", "replace")[:2000]
    err = proc.stderr.decode("utf-8", "replace")[:1000]
    return {"ok": proc.returncode == 0, "stdout": out,
            "stderr": err, "returncode": proc.returncode}


def cmd_run_code(args):
    """run-code <python|js> - : 代码走 stdin, 输出 JSON。"""
    lang = args[0] if args else ""
    if lang not in ("python", "js"):
        print(json.dumps({"ok": False,
                          "error": "usage: run-code python|js -"},
                         ensure_ascii=False))
        return 1
    code = sys.stdin.read()
    result = run_code_snippet(lang, code)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result.get("ok") else 1


# ---------- 断线自愈提示 (第三梯队 8) ----------
# 桥断过一阵 (机器替换/服务停/网络连不上) 主人在微信里只看到没反应,
# 恢复后第一条回复开头附一句说明, 不用他猜。阈值 3 分钟: 正常重启
# 几十秒不提示, 免得每次维护刷屏。待提示存 disconnect-state.json,
# 认领即清除, 只提示一次。

DISCONNECT_THRESHOLD_SECONDS = 180


def _disconnect_locked(fn):
    """在文件锁内读-改-写 disconnect-state.json, 防 poll 与发送进程
    同时登记/认领互相覆盖。"""
    fd = os.open(DISCONNECT_FILE + ".lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        state = load_json(DISCONNECT_FILE) or {}
        if not isinstance(state, dict):
            state = {}
        result, changed = fn(state)
        if changed:
            save_json(DISCONNECT_FILE, state, mode=0o600)
        return result
    finally:
        os.close(fd)


def note_disconnect(down_since, recovered_at):
    """登记一次断线待提示。时长不超过阈值 (正常重启) 不登记返回
    False; 已有未提示的旧事件时合并 (时长累加), 仍只提示一次。"""
    duration = int(recovered_at - down_since)
    if duration <= DISCONNECT_THRESHOLD_SECONDS:
        return False

    def fn(state):
        pending = state.get("pending_notice")
        if isinstance(pending, dict) and pending.get("duration_seconds"):
            pending["duration_seconds"] += duration
            pending["recovered_at"] = int(recovered_at)
        else:
            state["pending_notice"] = {
                "down_since": int(down_since),
                "recovered_at": int(recovered_at),
                "duration_seconds": duration,
            }
        return True, True

    recorded = _disconnect_locked(fn)
    if recorded:
        log(f"disconnect: noted outage duration={duration}s, "
            "will prepend to next reply")
    return recorded


def check_startup_disconnect(now=None):
    """poll 启动时调用 (覆盖心跳之前): 上次心跳距今超过阈值说明桥
    停过一阵, 登记待提示。无心跳记录 (首次启动) 不提示。"""
    now = now or time.time()
    last_heartbeat = (load_json(HEALTH_FILE) or {}).get("heartbeat_at")
    if not last_heartbeat:
        return False
    return note_disconnect(last_heartbeat, now)


def claim_disconnect_notice():
    """原子认领待提示 (读出并清除), 没有返回 None。发送失败时由
    restore_disconnect_notice 放回去。"""
    def fn(state):
        pending = state.pop("pending_notice", None)
        return pending, pending is not None

    return _disconnect_locked(fn)


def restore_disconnect_notice(notice):
    """提示没发出去时放回待提示 (已有更新的待提示则不覆盖)。"""
    def fn(state):
        if state.get("pending_notice"):
            return False, False
        state["pending_notice"] = notice
        return True, True

    try:
        return _disconnect_locked(fn)
    except Exception as e:
        log(f"disconnect: restore notice failed err={e}")
        return False


def disconnect_notice_text(notice):
    minutes = max(1, round((notice.get("duration_seconds") or 0) / 60))
    if minutes < 60:
        span = f"约 {minutes} 分钟"
    else:
        hours, rest = divmod(minutes, 60)
        span = f"约 {hours} 小时" + (f" {rest} 分钟" if rest else "")
    return f"主人，刚才桥断了{span}，已经恢复啦。"


# ---------- 每日小结统计 (第三梯队 9) ----------
# 主人每天第一条普通消息的回复末尾附一段昨日小结 (worker 执行, 见
# hook 指令)。这里只提供可核实数据: 昨日 (Asia/Shanghai) inbox 收
# 条数、outbox 成功发出条数、tasks 完成数、桥接当前状态。博客动态
# 无可靠本地数据源, 不在这里编造。last_daily_summary_date 存在
# settings.json, --mark-sent 标记后当天不再附, 保证一天一次。
# 快捷指令由 poll 秒回、不进 worker, 天然顺延到第一条普通消息。

SHANGHAI_TZ = ZoneInfo("Asia/Shanghai") if ZoneInfo else \
    timezone(timedelta(hours=8))


def _shanghai_date(now=None):
    return datetime.fromtimestamp(now or time.time(), SHANGHAI_TZ).date()


def daily_stats(now=None):
    now = now or time.time()
    today = _shanghai_date(now)
    yesterday = today - timedelta(days=1)
    start = datetime(yesterday.year, yesterday.month, yesterday.day,
                     tzinfo=SHANGHAI_TZ).timestamp()
    end = datetime(today.year, today.month, today.day,
                   tzinfo=SHANGHAI_TZ).timestamp()

    received = 0
    for record in _inbox_records():
        ts = record.get("received_at")
        if not ts and record.get("create_time_ms"):
            ts = record["create_time_ms"] / 1000
        if ts and start <= ts < end:
            received += 1

    sent = sent_total = 0
    for line in _read_lines(OUTBOX_FILE):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        ts = entry.get("sent_at") or 0
        if start <= ts < end:
            sent_total += 1
            if entry.get("ok"):
                sent += 1

    tasks_done = 0
    tasks = load_json(TASKS_FILE) or {}
    if isinstance(tasks, dict):
        for task in tasks.values():
            if not isinstance(task, dict):
                continue
            finished = task.get("finished_at") or 0
            if task.get("status") == "done" and start <= finished < end:
                tasks_done += 1

    try:
        bridge_status = collect_health(now)["status"]
    except Exception:
        bridge_status = "unknown"

    last_sent_date = load_settings().get("last_daily_summary_date")
    return {
        "yesterday": yesterday.isoformat(),
        "today": today.isoformat(),
        "yesterday_received": received,
        "yesterday_sent": sent,
        "yesterday_sent_total": sent_total,
        "yesterday_tasks_done": tasks_done,
        "bridge_status": bridge_status,
        "pending_reminders": _pending_reminder_count(),
        # 第三轮第二梯队 5: 习惯打卡摘要供晨报带一句 (昨日是否打卡/
        # 连续天数), 断签温柔提醒不说教。
        "habits": habits_summary(today),
        # 新第三梯队 9 晨报占位: 天气/博客动态由 worker 附小结时
        # 核实后填充 (查不到就不写), 桥接侧不抓取免得拖慢。
        "weather": None,
        "blog": None,
        # 第四轮 46: 自选股列表供晨报带涨跌 (worker 查真实行情)
        "watchlist": load_watchlist(),
        # 第三轮第三梯队 34 每日一学占位: worker 附晨报时在小结
        # 末尾加一条小知识/好文/实用技巧 (内容须准确), 桥接不生成。
        "daily_learn": None,
        "last_daily_summary_date": last_sent_date,
        "summary_due": last_sent_date != today.isoformat(),
    }


def mark_daily_summary_sent(now=None):
    settings = load_settings()
    settings["last_daily_summary_date"] = _shanghai_date(now).isoformat()
    save_settings(settings)
    return daily_stats(now)


def cmd_daily_stats(args):
    """昨日统计 JSON (不含凭据)。--mark-sent: 标记今日小结已发送。"""
    stats = mark_daily_summary_sent() if "--mark-sent" in args \
        else daily_stats()
    print(json.dumps(stats, ensure_ascii=False))
    return 0


SAVEABLE_TYPES = ("image", "file", "video")
SAVE_HINT_TEXT = "回『存』存文件床拿直链，或直接说要我怎么处理（如转 Word/PDF、总结、提取文字）。"
# 图片动作合并一行 (2026-12-14 使用分析建议 3): 可做动作只占
# ack 的第二行, 与附件合并确认同一条消息, 不另发第二条。
ATTACHMENT_ACTION_HINTS = {
    "image": "可回：`存` 存文件床 · `转文字` 提取文字 · 说『描述一下』看图，或直接说要我怎么处理。",
    "file": "可回：`存` 存文件床 · `转 PDF` · `压缩`，或直接说要我怎么处理（如总结、提取文字）。",
    "video": "可回：`存` 存文件床，或直接说要我怎么处理（如总结内容）。",
}
SAVE_HINT_COOLDOWN_SECONDS = 45
_last_save_hint_at = {}


def register_pending_save(attachments):
    """登记最近一批可存附件 (图片/文件/视频), 只保留最近一批。
    返回登记的文件列表; 没有可存附件时返回 [] 且不动旧登记。"""
    files = []
    for att in attachments or []:
        if att.get("type") in SAVEABLE_TYPES and att.get("path"):
            files.append({
                "path": att["path"],
                "name": att.get("file_name")
                        or os.path.basename(att["path"]),
                "type": att["type"],
                "size": att.get("size"),
            })
    if not files:
        return []
    save_json(PENDING_SAVE_FILE,
              {"saved_at": int(time.time()), "files": files}, mode=0o600)
    return files


def load_pending_save():
    data = load_json(PENDING_SAVE_FILE) or {}
    files = data.get("files")
    return files if isinstance(files, list) else []


def maybe_send_save_hint(token, base, to_user, context_token):
    """已合并进附件 ack (一条消息带可选操作), 不再单独发送,
    避免「文件来啦」+「要存文件床吗」连发两条。保留空实现兼容旧调用。"""
    return None


# ---------- 即时确认 ack (慢才发 + 文案轮换, 2026-12-12) ----------
# 主人反馈每条都先回一句"收到啦处理中"太人机。改后: 普通纯文本
# 聊天不发 ack, 只靠"正在输入中"状态; 以下情况才发, 且文案带具体
# 内容、多句口语化变体随机轮换 (不与上一次相同):
#   - 带附件 (图片/文件/视频/语音)
#   - 含链接
#   - 有进行中长任务 (带真实进度, 沿用优化 2)
#   - 任务型长请求: 文本 >80 字, 或含明确任务词 (见 ACK_TASK_PHRASES,
#     保守判定宁可少发: 裸"写/做"不算, 要"写一篇/做个"这类搭配)
# 45 秒节流保留 (连发只 ack 一次); 快捷指令不走这里, 不受影响。

ACK_COOLDOWN_SECONDS = 45  # 连发多条时只确认一次, 避免刷屏
_last_ack_at = {}
_last_ack_text = {}

ACK_VARIANTS = {
    "image": ["收到图片啦主人，正在看…", "图收到啦，我瞅瞅",
              "来啦主人，图片我看看", "好嘞，正在看这张图"],
    "file": ["收到文件啦主人，正在打开看…", "文件来啦，我看看里面写了啥",
             "好嘞主人，文件交给我", "收到收到，正在读文件"],
    "video": ["收到视频啦主人，正在看…", "视频来啦，我瞅瞅",
              "好嘞，正在看这个视频"],
    "voice": ["听到啦主人，我想想怎么回", "语音收到，我听听",
              "来啦主人，刚听完"],
    "link": ["收到链接啦主人，正在看…", "链接来啦，我打开瞅瞅",
             "好嘞主人，正在看这个链接"],
    "task": ["收到主人，马上去{matter}…", "好嘞主人，这就去{matter}",
             "来啦，马上{matter}，稍等一下", "收到收到，正在{matter}…"],
    # 转格式/导出等明确指令: {target} 填目标格式, 立即确认再干活
    "convert": ["收到主人，正在转 {target}，稍等一下",
                "好嘞，马上转 {target}，转好就发你",
                "来啦主人，{target} 转换中，稍等"],
    "extract": ["收到主人，正在提取，稍等一下",
                "好嘞，马上提取，弄好就发你"],
    # 进行中长任务: {summary} 填真实进度
    "progress": ["来啦主人。{summary}，这条我也记下了。",
                 "收到。{summary}，你这条我一并处理。",
                 "好嘞。{summary}，稍等我一下。"],
}

# 任务词: 保守清单, 都是明确的"请办事"搭配; 裸"写/做/查"不触发
ACK_TASK_PHRASES = (
    "帮我", "查一下", "查查", "整理一下", "整理成", "写一篇", "写个",
    "写一下", "做个", "做一下", "做一份", "生成", "翻译一下",
    "总结一下", "分析一下", "对比一下", "搜一下", "搜索一下",
    "处理一下", "弄一下", "搞一下", "改一下", "修一下", "检查一下",
    "看看能不能", "分析", "总结", "翻译", "润色", "导出", "做成",
    "改成", "换成", "压缩", "截图", "查资料", "研究一下",
    # 2026-12-13 首响优化扩围: 需思考/查证的问题也先确认再答
    "有什么区别", "哪个更好", "哪款好", "值不值得", "怎么选",
    "有什么推荐", "推荐几个", "推荐一下", "对比", "比较一下",
    "了解一下", "查一查", "找一找", "搜一搜", "给我查", "给我找",
    "给我推荐", "给我整理", "给我写", "给我做", "安排一下",
    "统计一下", "盘点一下", "起草", "拟一份", "拟个",
)
# 动词开头的任务指令 (查天气/找文件/推荐手机…): 动词后须带宾语,
# 排除「写得不错/做人」等非指令搭配; 简单问答/闲聊不命中。
ACK_TASK_START_RE = re.compile(
    r"^(?:请|麻烦你?|帮我|给我|帮忙)?\s*"
    r"(查|找|搜|做|写|整理|对比|比较|推荐|分析|总结|翻译|润色|生成|"
    r"画|改|修|检查|处理|安排|订|看看|看一下|研究|计算|算一下|统计|"
    r"列一下|盘点|准备|起草|拟|导出|压缩|截图|下载|安装|配置|部署)"
    r"(?!得|人|事|梦|错|完|好|过|了|的|吗|呢|吧|啊|呀)"
    r"\s*(.{2,})", re.S)
# 快捷指令/闲聊短句: 永不发 ack (桥接秒回或直接答)
ACK_NEVER_EXACT = {
    "状态", "任务", "额度", "帮助", "菜单", "自检", "存",
    "待办", "日程", "打卡", "习惯", "相册", "表情", "控制台", "死信",
    "重试任务", "队列", "/queue", "/stop", "停下当前任务",
    "在吗", "在不在", "你好", "hi",
    "hello", "谢谢", "好的", "好", "嗯", "嗯嗯", "哦", "知道了",
    "晚安", "早安", "早上好", "晚上好", "哈哈", "哈哈哈",
}
# 转格式指令 (短指令也确认, 如「转 word」): 目标格式映射
ACK_CONVERT_RE = re.compile(
    r"(?:转|转换成|转成|导出成?|换成|改成)\s*"
    r"(word|docx|excel|xlsx|pdf|ppt|pptx|图片|文字|文本|markdown|md|csv|zip)",
    re.I)
ACK_CONVERT_TARGETS = {"word": "Word", "docx": "Word", "excel": "Excel",
                       "xlsx": "Excel", "pdf": "PDF", "ppt": "PPT",
                       "pptx": "PPT", "图片": "图片", "文字": "文字",
                       "文本": "文本", "markdown": "Markdown",
                       "md": "Markdown", "csv": "CSV", "zip": "压缩包"}
ACK_EXTRACT_PHRASES = ("转文字", "提取文字", "提取一下", "ocr", "识别文字",
                       "识别一下")
_ATTACHMENT_PLACEHOLDERS = {"[图片]", "[文件]", "[视频]",
                            "[语音消息，无转文字]", ""}


def _ack_instruction_text(record):
    """附件消息里主人真正打的指令文字 (占位符不算指令)。"""
    text = (record.get("text") or "").strip()
    lines = [ln.strip() for ln in text.splitlines()
             if ln.strip() and ln.strip() not in _ATTACHMENT_PLACEHOLDERS
             and not ln.strip().startswith("[附件")]
    return "\n".join(lines).strip()
ACK_LONG_TEXT_CHARS = 80


def ack_category(record):
    """判定 ack 类别。优先级: 明确指令 (转格式/提取/任务词) >
    附件 > 链接 > 长文本。附件带指令时按指令确认、不提存文件床;
    纯附件一条合并确认 (收到+可选操作一行)。普通聊天不发。"""
    text = _ack_instruction_text(record)
    low = text.lower()
    if text.strip().lower() in ACK_NEVER_EXACT:
        return None
    if ACK_CONVERT_RE.search(text):
        return "convert"
    if any(p in low for p in ACK_EXTRACT_PHRASES):
        return "extract"
    if text and any(p in text for p in ACK_TASK_PHRASES):
        return "task"
    if text.strip() in ("博客", "博客详情", "评论", "邮件",
                        "邮件详情", "总结", "云盘",
                        "优化建议", "最新额度"):
        return "task"
    if text and ACK_TASK_START_RE.match(text.strip()):
        return "task"
    item_types = record.get("item_types") or []
    for type_id, category in ((2, "image"), (4, "file"),
                              (5, "video"), (3, "voice")):
        if type_id in item_types:
            return category
    if re.search(r"https?://", text):
        return "link"
    if len(text) > ACK_LONG_TEXT_CHARS:
        return "task"
    return None


def ack_matter(text):
    """从任务指令提取事项摘要填进确认文案 (如「查天气」)。
    去掉请/帮我等前缀与句末语气词, 截断防过长; 提取不到回退「办」。"""
    t = (text or "").strip().splitlines()[0].strip() if text else ""
    t = re.sub(r"^(?:请|麻烦你?|帮我|给我|帮忙|能不能|可以)\s*", "", t)
    t = re.sub(r"[。！？!?~～…]+$", "", t).strip()
    if not t or len(t) > 24:
        t = t[:24].rstrip() if t else "办"
    return t or "办"


def pick_ack_text(category, to_user, summary=None, target=None, matter=None):
    """从类别文案池随机选一句, 保证不与上一次发给该用户的相同。"""
    pool = ACK_VARIANTS[category]
    choices = [t for t in pool if t != _last_ack_text.get(to_user)] or pool
    text = random.choice(choices)
    _last_ack_text[to_user] = text
    return text.format(summary=summary or "", target=target or "",
                       matter=matter or "办")


def maybe_send_ack(token, base, to_user, record):
    now = time.time()
    # 积压重放的旧消息 (停机恢复等) 不再确认, 免得半夜冒出一句"收到"
    create_ms = record.get("create_time_ms")
    if create_ms and now * 1000 - create_ms > 5 * 60 * 1000:
        return
    category = ack_category(record)
    # 明确指令 (转格式/提取/任务) 立即确认, 不被附件 ack 的
    # 45 秒节流吞掉 (发文件后紧跟「转 word」必须马上回确认);
    # 纯附件/链接/闲聊类仍节流防连发刷屏。
    if category not in ("convert", "extract", "task") and \
            now - _last_ack_at.get(to_user, 0) < ACK_COOLDOWN_SECONDS:
        return
    # 优化 2: 有登记中的长任务时带真实进度 (普通聊天也发, 让主人
    # 知道任务还在跑); 没有长任务且非慢类消息则不发 ack。
    summary = active_task_summary(exclude_message_id=record.get("message_id"))
    if category in ("convert", "extract", "task"):
        # 指令优先: 直接确认正在执行, 不叠加进度/存文件床话术
        m = ACK_CONVERT_RE.search(_ack_instruction_text(record))
        target = ACK_CONVERT_TARGETS.get(m.group(1).lower()) if m else None
        ack_text = pick_ack_text(
            category, to_user, target=target,
            matter=ack_matter(_ack_instruction_text(record)))
    elif summary:
        ack_text = pick_ack_text("progress", to_user, summary=summary)
    elif category:
        ack_text = pick_ack_text(category, to_user)
        if category in ("image", "file", "video"):
            # 无指令附件: 一条合并确认, 可选操作只占一行,
            # 不再另发「要存文件床吗」第二条
            ack_text = ack_text + "\n" + ATTACHMENT_ACTION_HINTS.get(
                category, SAVE_HINT_TEXT)
    else:
        return
    result = send_text_with(token, base, to_user, ack_text,
                            record.get("context_token"), source="ack",
                            timeout=10, max_attempts=2,
                            cancel_typing=False)
    if result.get("ok"):
        _last_ack_at[to_user] = now
        log(f"poll: ack sent id={record['message_id']} "
            f"category={'progress' if summary else category}")
    else:
        log(f"poll: ack rejected id={record['message_id']} result={result}")


# ---------- 待办提醒 (新第一梯队 3) ----------
# 「提醒我…」由 worker 理解时间后 remind-add 登记; 「待办/完成 序号/
# 删提醒 序号」是 poll 秒回的快捷指令。桥接不能主动推送, 到期提醒
# 靠 worker 下一次正式回复开头带出: remind-due 查已到期未提醒的,
# 提醒后 remind-notified 标记 (不自动完成, 主人说完成再删)。

def _reminders_locked(fn):
    fd = os.open(REMINDERS_FILE + ".lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        data = load_json(REMINDERS_FILE)
        items = data if isinstance(data, list) else []
        result, changed = fn(items)
        if changed:
            save_json(REMINDERS_FILE, items, mode=0o600)
        return result
    finally:
        os.close(fd)


def _parse_due(value):
    """解析 ISO 时间; 无时区按 Asia/Shanghai 理解。失败返回 None。"""
    try:
        dt = datetime.fromisoformat(str(value).strip())
    except (ValueError, TypeError):
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=SHANGHAI_TZ)
    return dt


def _fmt_due(value):
    dt = _parse_due(value)
    if dt is None:
        return str(value)
    dt = dt.astimezone(SHANGHAI_TZ)
    return f"{dt.month}月{dt.day}日 {dt:%H:%M}"


def load_reminders():
    data = load_json(REMINDERS_FILE)
    return data if isinstance(data, list) else []


def _item_type(item):
    """条目类型: reminder 待办 / schedule 日程; 旧数据无 type 默认待办。"""
    return item.get("type") if item.get("type") in ("reminder", "schedule") \
        else "reminder"


def pending_reminders(items=None, item_type=None):
    """未完成提醒, 按到期时间升序 (解析不了时间的排最后)。
    item_type 给定时只返回该类型 (reminder/schedule)。"""
    items = load_reminders() if items is None else items
    pending = [i for i in items
               if isinstance(i, dict) and not i.get("done")
               and (item_type is None or _item_type(i) == item_type)]
    return sorted(pending,
                  key=lambda i: (_parse_due(i.get("due_at")) is None,
                                 _parse_due(i.get("due_at"))
                                 or datetime.max.replace(tzinfo=SHANGHAI_TZ)))


def _pending_reminder_count():
    """未完成待办数 (不含日程, 日程在「日程」列表里单独看)。"""
    try:
        return len(pending_reminders(item_type="reminder"))
    except Exception:
        return 0


def remind_add(text, due_at, item_type="reminder"):
    """登记一条待办/日程, 返回登记后的条目; 时间解析不了抛 ValueError。"""
    dt = _parse_due(due_at)
    if dt is None:
        raise ValueError(f"bad due_at: {due_at}")
    if item_type not in ("reminder", "schedule"):
        raise ValueError(f"bad type: {item_type}")
    item = {
        "id": secrets.token_hex(4),
        "type": item_type,
        "text": str(text).strip(),
        "due_at": dt.astimezone(SHANGHAI_TZ).isoformat(),
        "created_at": datetime.now(SHANGHAI_TZ).isoformat(),
        "done": False,
        "notified": False,
    }

    def fn(items):
        items.append(item)
        return item, True

    return _reminders_locked(fn)


def remind_due_list(now=None):
    now_dt = datetime.fromtimestamp(now or time.time(), SHANGHAI_TZ)
    due = []
    for item in pending_reminders():
        dt = _parse_due(item.get("due_at"))
        if dt and dt <= now_dt and not item.get("notified"):
            due.append(item)
    return due


def remind_mark_notified(reminder_id):
    def fn(items):
        for item in items:
            if isinstance(item, dict) and item.get("id") == reminder_id:
                item["notified"] = True
                return True, True
        return False, False

    return _reminders_locked(fn)


def maybe_push_due_reminders(state, now=None, send_fn=None):
    """到期未提醒的待办/日程主动推送到微信 (poll 每轮调用)。

    成功才标记 notified (与 worker 回复前 precheck 共用同一标记,
    推过的不再在回复里重复带); 失败不标记, 同一条 5 分钟内
    不重试防刷屏, 下轮再试。主人自己定的提醒时间, 夜间安静
    时段也照推 (force 越过安静检查)。返回本次推送结果列表。
    """
    now_ts = now or time.time()
    send = send_fn or (lambda text: _proactive_send_core(text, force=True, source="reminder"))
    results = []
    for item in remind_due_list(now=now_ts):
        rid = item.get("id")
        if now_ts - state.get(rid, 0) < 300:
            continue
        state[rid] = now_ts
        due_text = _fmt_due(item.get("due_at"))
        if _item_type(item) == "schedule":
            text = f"主人，日程到点了：{item.get('text', '')}（原定 {due_text}）"
        else:
            text = f"主人，提醒一下：{item.get('text', '')}（原定 {due_text}）"
        result = send(text) or {}
        ok = bool(result.get("ok")) and not result.get("silent_drop")
        if ok:
            remind_mark_notified(rid)
            state.pop(rid, None)
            log(f"reminder: pushed due id={rid} type={_item_type(item)}")
        else:
            log(f"reminder: push failed id={rid} "
                f"err={result.get('error') or result.get('errmsg')}")
        results.append({"id": rid, "ok": ok})
    return results


def _reminder_public(item, index=None):
    out = {"id": item.get("id"), "type": _item_type(item),
           "text": item.get("text", ""),
           "due_at": item.get("due_at"),
           "due_text": _fmt_due(item.get("due_at")),
           "done": bool(item.get("done")),
           "notified": bool(item.get("notified"))}
    if index is not None:
        out["index"] = index
    return out


def cmd_remind_add(args):
    # --type schedule 登记日程 (第三轮第二梯队 4), 默认 reminder 待办
    item_type = "reminder"
    if "--type" in args:
        i = args.index("--type")
        if i + 1 >= len(args):
            print(json.dumps({"ok": False, "error": "usage: remind-add "
                              "<due_at_iso> - [--type reminder|schedule]"},
                             ensure_ascii=False))
            return 1
        item_type = args[i + 1]
        args = args[:i] + args[i + 2:]
    if len(args) < 2:
        print(json.dumps({"ok": False, "error": "usage: remind-add "
                          "<due_at_iso> - [--type reminder|schedule]"},
                         ensure_ascii=False))
        return 1
    text = sys.stdin.read() if args[1] == "-" else " ".join(args[1:])
    try:
        item = remind_add(text.strip(), args[0], item_type=item_type)
    except ValueError as e:
        print(json.dumps({"ok": False, "error": str(e)},
                         ensure_ascii=False))
        return 1
    print(json.dumps({"ok": True, "reminder": _reminder_public(item)},
                     ensure_ascii=False))
    return 0


def cmd_remind_list(args=None):
    item_type = None
    args = args or []
    if "--type" in args:
        i = args.index("--type")
        if i + 1 < len(args) and args[i + 1] in ("reminder", "schedule"):
            item_type = args[i + 1]
    items = [_reminder_public(i, n + 1)
             for n, i in enumerate(pending_reminders(item_type=item_type))]
    print(json.dumps({"pending": items, "count": len(items)},
                     ensure_ascii=False))
    return 0


def cmd_remind_due():
    items = [_reminder_public(i) for i in remind_due_list()]
    print(json.dumps({"due": items, "count": len(items)},
                     ensure_ascii=False))
    return 0


def cmd_remind_notified(args):
    if not args:
        print(json.dumps({"ok": False, "error": "usage: "
                          "remind-notified <id>"}, ensure_ascii=False))
        return 1
    ok = remind_mark_notified(args[0])
    print(json.dumps({"ok": ok}, ensure_ascii=False))
    return 0 if ok else 1


def _quick_reminders_text():
    items = pending_reminders(item_type="reminder")
    if not items:
        return "主人，目前没有待办提醒。"
    lines = [f"主人，未完成待办 {len(items)} 条：", "",
             "| # | 时间 | 内容 |", "| --- | --- | --- |"]
    for n, item in enumerate(items, 1):
        text = str(item.get("text", "")).replace("|", "｜")
        lines.append(f"| {n} | {_fmt_due(item.get('due_at'))} | {text} |")
    lines += ["", "办完了发 `完成 序号`，不要了发 `删提醒 序号`。"]
    return "\n".join(lines)


def _quick_reminder_done_text(index, delete=False):
    """按「待办」列表序号标记完成/删除。序号以未完成列表为准。"""
    def fn(items):
        pending = pending_reminders(items, item_type="reminder")
        if index < 1 or index > len(pending):
            return None, False
        target = pending[index - 1]
        if delete:
            items.remove(target)
        else:
            target["done"] = True
            target["done_at"] = datetime.now(SHANGHAI_TZ).isoformat()
        return target, True

    target = _reminders_locked(fn)
    if target is None:
        count = _pending_reminder_count()
        if count == 0:
            return "主人，目前没有待办提醒，没有可处理的序号。"
        return (f"主人，序号 {index} 不对，现在未完成待办共 {count} 条，"
                "发『待办』看列表再选序号。")
    verb = "删掉" if delete else "标记完成"
    return (f"好嘞主人，已{verb}：{_fmt_due(target.get('due_at'))} "
            f"{target.get('text', '')}")


# ---------- 日程管理 (第三轮第二梯队 4) ----------
# 与待办共用 reminders.json, type=schedule。「日程 <内容>」带空格走
# worker 解析时间后 remind-add --type schedule 登记; 「日程」秒回未来
# 日程列表; 「取消日程 序号」秒回删除。到期日程同样进 remind-due,
# worker 下次回复开头提醒 (措辞「到点了」)。

def pending_schedules(items=None, now=None):
    """未来日程 (未完成且到期时间不早于现在), 按时间升序。
    已过期的日程不再出现在列表里, 但仍会经 remind-due 提醒一次。"""
    now_dt = datetime.fromtimestamp(now or time.time(), SHANGHAI_TZ)
    out = []
    for item in pending_reminders(items, item_type="schedule"):
        dt = _parse_due(item.get("due_at"))
        if dt and dt >= now_dt:
            out.append(item)
    return out


def _quick_schedules_text():
    items = pending_schedules()
    if not items:
        return "主人，目前没有日程安排。"
    lines = [f"主人，接下来 {len(items)} 个日程：", "",
             "| # | 时间 | 内容 |", "| --- | --- | --- |"]
    for n, item in enumerate(items, 1):
        text = str(item.get("text", "")).replace("|", "｜")
        lines.append(f"| {n} | {_fmt_due(item.get('due_at'))} | {text} |")
    lines += ["", "取消发 `取消日程 序号`；新加发 `日程 明天下午3点开会`。"]
    return "\n".join(lines)


def _quick_schedule_cancel_text(index):
    """按「日程」未来列表序号删除日程。"""
    def fn(items):
        pending = pending_schedules(items)
        if index < 1 or index > len(pending):
            return None, False
        target = pending[index - 1]
        items.remove(target)
        return target, True

    target = _reminders_locked(fn)
    if target is None:
        count = len(pending_schedules())
        if count == 0:
            return "主人，目前没有日程安排，没有可取消的序号。"
        return (f"主人，序号 {index} 不对，现在未来日程共 {count} 个，"
                "发『日程』看列表再选序号。")
    return (f"好嘞主人，已取消日程：{_fmt_due(target.get('due_at'))} "
            f"{target.get('text', '')}")


# ---------- 习惯打卡 (第三轮第二梯队 5) ----------
# habits.json (0600): {习惯名: {dates: [YYYY-MM-DD...], created_at}}。
# 「打卡 <习惯>」带空格桥接直接登记今日并秒回; 只发「打卡」秒回
# 用法+当前习惯列表; 「习惯」秒回各习惯连续/累计/今日状态。

def _habits_locked(fn):
    fd = os.open(HABITS_FILE + ".lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        data = load_json(HABITS_FILE)
        habits = data if isinstance(data, dict) else {}
        result, changed = fn(habits)
        if changed:
            save_json(HABITS_FILE, habits, mode=0o600)
        return result
    finally:
        os.close(fd)


def load_habits():
    data = load_json(HABITS_FILE)
    return data if isinstance(data, dict) else {}


def _habit_dates(entry):
    dates = entry.get("dates") if isinstance(entry, dict) else None
    out = set()
    for d in dates or []:
        try:
            out.add(datetime.strptime(str(d), "%Y-%m-%d").date())
        except ValueError:
            continue
    return out


def habit_streak(dates, today):
    """连续打卡天数: 今天已打卡从今天往前数; 今天没打但昨天打了,
    连续还没断, 从昨天往前数; 昨天也没打则为 0 (断签)。"""
    if today in dates:
        cursor = today
    elif today - timedelta(days=1) in dates:
        cursor = today - timedelta(days=1)
    else:
        return 0
    streak = 0
    while cursor in dates:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


def habit_checkin(name, today=None):
    """登记今日打卡。返回 dict: name/streak/total/already(今日已打)。"""
    name = str(name).strip()
    today = today or _shanghai_date()

    def fn(habits):
        entry = habits.get(name)
        if not isinstance(entry, dict):
            entry = {"dates": [],
                     "created_at": datetime.now(SHANGHAI_TZ).isoformat()}
            habits[name] = entry
        dates = _habit_dates(entry)
        already = today in dates
        if not already:
            dates.add(today)
            entry["dates"] = sorted(d.isoformat() for d in dates)
        return {"name": name, "streak": habit_streak(dates, today),
                "total": len(dates), "already": already}, not already

    return _habits_locked(fn)


def habits_summary(today=None):
    """daily-stats 晨报用: 各习惯连续/累计/昨日与今日打卡情况。"""
    today = today or _shanghai_date()
    yesterday = today - timedelta(days=1)
    out = []
    try:
        habits = load_habits()
    except Exception:
        return out
    for name in sorted(habits):
        dates = _habit_dates(habits[name])
        out.append({"name": name,
                    "streak": habit_streak(dates, today),
                    "total": len(dates),
                    "checked_yesterday": yesterday in dates,
                    "checked_today": today in dates})
    return out


def _quick_habit_checkin_text(name):
    name = name.strip()
    if not name:
        return _quick_habit_usage_text()
    result = habit_checkin(name)
    if result["already"]:
        return (f"主人，『{name}』今天已经打过啦，"
                f"连续 {result['streak']} 天，累计 {result['total']} 天。")
    return (f"好嘞主人，『{name}』打卡成功，"
            f"连续 {result['streak']} 天，累计 {result['total']} 天，"
            "继续保持。")


def _quick_habits_text():
    summary = habits_summary()
    if not summary:
        return ("主人，还没有记录习惯。发『打卡 跑步』这样的"
                "就能开始打卡。")
    lines = ["主人，你的习惯打卡：", "",
             "| 习惯 | 连续 | 累计 | 今天 |",
             "| --- | --- | --- | --- |"]
    for h in summary:
        today_text = "已打卡" if h["checked_today"] else "还没打"
        name = str(h["name"]).replace("|", "｜")
        lines.append(f"| {name} | {h['streak']} 天 | "
                     f"{h['total']} 天 | {today_text} |")
    return "\n".join(lines)


def _quick_habit_usage_text():
    """只发「打卡」: 秒回用法 + 当前习惯列表。"""
    return ("主人，格式是『打卡 习惯』，比如『打卡 跑步』，"
            "我登记今天打卡并报连续天数。\n\n"
            + _quick_habits_text())


# ---------- 图片相册 (第三轮第二梯队 6) ----------
# album.json (0600): [{path, name, received_at, url}]。收到图片附件
# 时登记; 「存」上传文件床成功后回填直链。直链只用真实上传结果,
# 没上传的标注未存, 绝不编造链接。「相册」秒回最近 10 张; 历史
# 图片从 media 目录扫描补登记 (时间用文件 mtime)。

ALBUM_IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".gif", ".webp",
                    ".bmp", ".heic", ".heif")


def _album_locked(fn):
    fd = os.open(ALBUM_FILE + ".lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        data = load_json(ALBUM_FILE)
        items = data if isinstance(data, list) else []
        result, changed = fn(items)
        if changed:
            save_json(ALBUM_FILE, items, mode=0o600)
        return result
    finally:
        os.close(fd)


def load_album():
    data = load_json(ALBUM_FILE)
    return data if isinstance(data, list) else []


def register_album_images(attachments, now=None):
    """登记主人发来的图片 (type=image 且有本地路径), 按路径去重。
    返回新登记条数。"""
    now = int(now or time.time())

    def fn(items):
        known = {i.get("path") for i in items if isinstance(i, dict)}
        added = 0
        for att in attachments or []:
            if att.get("type") != "image" or not att.get("path"):
                continue
            if att["path"] in known:
                continue
            items.append({
                "path": att["path"],
                "name": att.get("file_name")
                        or os.path.basename(att["path"]),
                "received_at": now,
                "url": None,
            })
            known.add(att["path"])
            added += 1
        return added, added > 0

    return _album_locked(fn)


def album_set_url(path, url):
    """「存」上传文件床成功后回填直链; 相册里没有该图则补登记一条。"""
    def fn(items):
        for item in items:
            if isinstance(item, dict) and item.get("path") == path:
                if item.get("url") != url:
                    item["url"] = url
                    return True, True
                return True, False
        items.append({"path": path, "name": os.path.basename(path),
                      "received_at": int(time.time()), "url": url})
        return True, True

    return _album_locked(fn)


def album_scan_media():
    """历史图片补登记: media 目录里存在且为图片的文件, 时间用 mtime。
    已登记的跳过; 返回新登记条数。"""
    try:
        names = os.listdir(MEDIA_DIR)
    except OSError:
        return 0
    found = []
    for name in names:
        if not name.lower().endswith(ALBUM_IMAGE_EXTS):
            continue
        path = os.path.join(MEDIA_DIR, name)
        if os.path.isfile(path):
            found.append((path, name, int(os.path.getmtime(path))))

    def fn(items):
        known = {i.get("path") for i in items if isinstance(i, dict)}
        added = 0
        for path, name, mtime in found:
            if path in known:
                continue
            items.append({"path": path, "name": name,
                          "received_at": mtime, "url": None})
            known.add(path)
            added += 1
        return added, added > 0

    return _album_locked(fn)


def _quick_album_text(limit=10):
    try:
        album_scan_media()
    except Exception as e:
        log(f"album: scan media failed err={e}")
    items = [i for i in load_album()
             if isinstance(i, dict) and i.get("path")
             and os.path.isfile(i["path"])]
    if not items:
        return ("主人，相册里还没有图片。发张图片给我，"
                "之后发『相册』就能回看。")
    items.sort(key=lambda i: i.get("received_at") or 0, reverse=True)
    recent = items[:limit]
    lines = [f"主人，相册最近 {len(recent)} 张图片（共 {len(items)} 张，"
             "最近在前）："]
    for n, item in enumerate(recent, 1):
        ts = item.get("received_at")
        if ts:
            dt = datetime.fromtimestamp(ts, SHANGHAI_TZ)
            stamp = f"{dt.month}月{dt.day}日 {dt:%H:%M}"
        else:
            stamp = "时间不明"
        if item.get("url"):
            lines.append(f"{n}. {stamp}\n{item['url']}")
        else:
            lines.append(f"{n}. {stamp}（未存文件床，发图后回『存』"
                         "可拿直链）")
    return "\n\n".join(lines)


# ---------- 消息搜索 (新第一梯队 2) ----------
# 「搜 关键词」在 inbox (主人发的) 与 outbox (我回的) 流水里匹配。
# 只取 text 字段, 不回显 context_token 等任何其它字段。

_URL_RE = re.compile(r"https?://\S+")


def _search_snippet(text, limit=80):
    """摘要截断约 80 字; 文中链接完整保留 (截断后补上未完整出现的)。"""
    flat = re.sub(r"\s+", " ", str(text)).strip()
    if len(flat) <= limit:
        return flat
    snippet = flat[:limit].rstrip() + "…"
    for url in _URL_RE.findall(flat):
        if url not in snippet:
            snippet += f" {url}"
    return snippet


def search_messages(keyword, limit=5):
    """不区分大小写匹配, 最近优先, 最多 limit 条。
    返回 [{ts, direction(你/我), text}]。"""
    needle = keyword.casefold()
    hits = []
    for record in _inbox_records():
        text = record.get("text") or ""
        if needle not in text.casefold():
            continue
        ts = record.get("received_at")
        if not ts and record.get("create_time_ms"):
            ts = record["create_time_ms"] / 1000
        hits.append({"ts": ts or 0, "direction": "你", "text": text})
    for line in _read_lines(OUTBOX_FILE):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        text = entry.get("text") or ""
        if not text or needle not in text.casefold():
            continue
        hits.append({"ts": entry.get("sent_at") or 0,
                     "direction": "我", "text": text})
    hits.sort(key=lambda h: h["ts"], reverse=True)
    return hits[:limit]


def _quick_search_text(keyword):
    keyword = keyword.strip()
    if not keyword:
        return "主人，格式是『搜 关键词』，比如『搜 文件床』。"
    hits = search_messages(keyword)
    if not hits:
        return f"主人，没搜到『{keyword}』相关记录。"
    lines = [f"主人，搜到 {len(hits)} 条『{keyword}』相关记录"
             "（最近在前）："]
    for n, hit in enumerate(hits, 1):
        if hit["ts"]:
            dt = datetime.fromtimestamp(hit["ts"], SHANGHAI_TZ)
            stamp = f"{dt.month}月{dt.day}日 {dt:%H:%M}"
        else:
            stamp = "时间不明"
        lines.append(f"{n}. {stamp} · {hit['direction']}发的\n"
                     f"> {_search_snippet(hit['text'])}")
    return "\n\n".join(lines)


# ---------- 快捷指令秒回 (优化 11) ----------
# 主人发纯文本指令时 poll 直接回复, 不等 hook 唤醒 worker (省一两分钟)。
# 命中后仍写 inbox 留流水 (记忆整理要看), 但先写 processed.log 再写
# inbox: hook 和 claim-pending 都以 processed.log 为准, 这样 worker
# 永远不会把指令再认领一遍重复回复。非指令消息流程完全不变。

# 帮助分类子菜单: 「帮助 文件」只看一类, 总览只放常用精选+分类入口,
# 不再一口气发 50 条。只认已知分类名, 「帮助 我写…」是正常聊天不触发。
HELP_CATEGORY_ALIASES = {
    "常用": "常用", "文件": "文件", "提醒": "提醒与记录",
    "记录": "提醒与记录", "提醒与记录": "提醒与记录",
    "小工具": "小工具", "工具": "小工具", "设置": "设置",
    "娱乐": "娱乐", "博客": "博客与邮件", "邮件": "博客与邮件",
    "博客与邮件": "博客与邮件", "纪要": "纪要与云盘",
    "云盘": "纪要与云盘", "纪要与云盘": "纪要与云盘",
    "代码": "代码与行情", "行情": "代码与行情",
    "代码与行情": "代码与行情", "识别": "识别与总结",
    "总结": "识别与总结", "识别与总结": "识别与总结",
    "系统": "系统",
}
_HELP_CATEGORY_RE = re.compile(r"^(?:帮助|菜单)\s+(\S+)$")

QUICK_COMMANDS = ("状态", "任务", "额度", "帮助", "菜单", "自检",
                  "存", "语音开", "语音关", "控制台", "待办",
                  "简洁模式", "详细模式", "正常模式",
                  "转文字", "转 PDF", "转PDF", "压缩", "存草稿",
                  "表情", "安静模式开", "安静模式关",
                  "润色", "翻译", "汇率",
                  "日程", "打卡", "习惯", "相册",
                  "隐私开", "隐私关",
                  "纪要开", "纪要关", "纪要取消", "确认删", "自选股",
                  "找文件", "再发文件",
                  "死信", "确认重放", "重试任务", "确认重试", "待确认",
                  "/stop", "停下当前任务", "/queue", "队列")

# 新第二梯队 5/6: 针对最近一批附件 (pending-save 登记) 的指令。
# 有对应附件时不秒回、转 worker 处理 (见 handle_quick_command 与
# poll 落正常流程的路径标注); 无对应附件时秒回提示先发文件。
# 值是可处理的附件 type; 「转PDF」是「转 PDF」的无空格别名, 仍是
# 完全匹配, 不误伤正常聊天。
ATTACHMENT_COMMANDS = {
    "转文字": ("image",),
    "转 PDF": ("file", "image"),
    "转PDF": ("file", "image"),
    "压缩": ("image", "file", "video"),
}

ATTACHMENT_COMMAND_PROMPTS = {
    "转文字": "主人，先发张图片给我，再回『转文字』。",
    "转 PDF": "主人，先发个文件给我，再回『转 PDF』。",
    "转PDF": "主人，先发个文件给我，再回『转 PDF』。",
    "压缩": "主人，先发个图片或文件给我，再回『压缩』。",
}


def suitable_attachment_files(command):
    """最近一批附件里能被该指令处理的文件 (路径须仍存在)。"""
    types = ATTACHMENT_COMMANDS.get(command)
    if not types:
        return []
    return [f for f in load_pending_save()
            if f.get("type") in types and f.get("path")
            and os.path.isfile(f["path"])]

# 带参数的快捷指令 (新第一梯队 2/3)。防误伤: 「搜」必须带空格
# (「搜一下天气」是正常聊天, 不触发); 「完成/删提醒」必须带空格加
# 纯数字序号。命中的指令统一返回字符串形式, 如 "搜 文件床"/"完成 2"。
_SEARCH_RE = re.compile(r"^(?:搜|搜索)\s+(.+)$", re.S)
_REMINDER_DONE_RE = re.compile(r"^(完成|删提醒)\s+(\d+)$")
# 第三轮第二梯队 4/5: 「取消日程 序号」带空格+纯数字; 「打卡 习惯」
# 必须带空格 (「打卡下班了」是正常聊天, 不触发)。「日程 <内容>」
# 不在这里匹配, 走 worker 解析时间登记。
_SCHEDULE_CANCEL_RE = re.compile(r"^取消日程\s+(\d+)$")
_HABIT_CHECKIN_RE = re.compile(r"^打卡\s+(.+)$", re.S)
# 第四轮 42/46: 「删文件 文件名」「加自选/删自选 代码」带空格才触发
_DELETE_FILE_RE = re.compile(r"^删文件\s+(\S.+)$", re.S)
_WATCHLIST_RE = re.compile(r"^(加自选|删自选)\s+(\S.{0,30})$", re.S)
_FIND_FILE_RE = re.compile(r"^找文件\s+(.+)$", re.S)
_RESEND_FILE_RE = re.compile(r"^再发文件\s+(\d+)$")
_DEAD_LETTER_REPLAY_RE = re.compile(r"^重放死信\s+(\d+)$")
_TASK_RETRY_RE = re.compile(r"^重试\s+(\d+)$")
# 自有确认中转口令: 「确认 1234」/「取消 1234」完全匹配才触发
_CONFIRM_CODE_RE = re.compile(r"^(确认|取消)\s+(\d{4})$")

# 第三轮第一梯队 29: 单位换算确定性计算, 桥接秒回。防误伤: 必须是
# 「数字+单位」完全匹配 (如「10公里」), 「走了10公里」不触发。
_UNIT_RE = re.compile(
    r"^(\d+(?:\.\d+)?)\s*"
    r"(公里|千米|km|英里|米|m|英尺|英寸|厘米|cm|公斤|千克|kg|斤|磅|"
    r"华氏度|°f|摄氏度|°c|平方米|亩|毫升|ml)$", re.I)


def _fmt_num(x):
    return f"{x:.4f}".rstrip("0").rstrip(".") or "0"


def _quick_unit_text(text):
    """单位换算秒回; 不匹配返回 None。"""
    m = _UNIT_RE.match(text.strip())
    if not m:
        return None
    value = float(m.group(1))
    unit = m.group(2).lower()
    v = _fmt_num(value)
    conv = {
        "公里": f"{v} 公里 = {_fmt_num(value * 1000)} 米"
                f" = {_fmt_num(value / 1.609344)} 英里",
        "千米": None, "km": None,
        "英里": f"{v} 英里 = {_fmt_num(value * 1.609344)} 公里",
        "米": f"{v} 米 = {_fmt_num(value / 1000)} 公里"
              f" = {_fmt_num(value / 0.3048)} 英尺",
        "m": None,
        "英尺": f"{v} 英尺 = {_fmt_num(value * 0.3048)} 米",
        "英寸": f"{v} 英寸 = {_fmt_num(value * 2.54)} 厘米",
        "厘米": f"{v} 厘米 = {_fmt_num(value / 2.54)} 英寸",
        "cm": None,
        "公斤": f"{v} 公斤 = {_fmt_num(value * 2)} 斤"
                f" = {_fmt_num(value / 0.45359237)} 磅",
        "千克": None, "kg": None,
        "斤": f"{v} 斤 = {_fmt_num(value / 2)} 公斤",
        "磅": f"{v} 磅 = {_fmt_num(value * 0.45359237)} 公斤",
        "华氏度": f"{v} 华氏度 = {_fmt_num((value - 32) * 5 / 9)} 摄氏度",
        "°f": None,
        "摄氏度": f"{v} 摄氏度 = {_fmt_num(value * 9 / 5 + 32)} 华氏度",
        "°c": None,
        "平方米": f"{v} 平方米 = {_fmt_num(value / 666.6667)} 亩",
        "亩": f"{v} 亩 = {_fmt_num(value * 666.6667)} 平方米",
        "毫升": f"{v} 毫升 = {_fmt_num(value / 1000)} 升",
        "ml": None,
    }
    alias = {"千米": "公里", "km": "公里", "m": "米", "cm": "厘米",
             "千克": "公斤", "kg": "公斤", "°f": "华氏度",
             "°c": "摄氏度", "ml": "毫升"}
    result = conv.get(alias.get(unit, unit))
    return f"主人，{result}。" if result else None


# ---------- 天气/汇率秒回 (2026-12-13 并行优化) ----------
# 天气/汇率是确定性查询, 不进 worker 慢链路 (冷启动+确认+联网核对
# 叠加体感更慢): 桥接直接查免 key 公开 API + 本地缓存秒回, 不发
# 即时确认; API 失败返回 None, handle_quick_command 转 worker 并先
# 确认。数据源: Open-Meteo (地理编码+预报), ExchangeRate-API 开放
# 接口。只发公开查询参数 (城市名/币种), 不带任何凭证或聊天内容。
WEATHER_CACHE_FILE = os.path.join(HERE, "weather-cache.json")
WEATHER_CACHE_TTL = 20 * 60      # 预报缓存 20 分钟
EXCHANGE_CACHE_TTL = 60 * 60     # 汇率缓存 1 小时
_WMO_CODES = {
    0: "晴", 1: "晴间多云", 2: "多云", 3: "阴", 45: "雾", 48: "雾凇",
    51: "毛毛雨", 53: "毛毛雨", 55: "毛毛雨", 56: "冻毛毛雨",
    57: "冻毛毛雨", 61: "小雨", 63: "中雨", 65: "大雨",
    66: "冻雨", 67: "冻雨", 71: "小雪", 73: "中雪", 75: "大雪",
    77: "雪粒", 80: "阵雨", 81: "阵雨", 82: "暴雨", 85: "阵雪",
    86: "阵雪", 95: "雷阵雨", 96: "雷阵雨伴冰雹", 99: "雷阵雨伴冰雹",
}
_DAY_WORDS = {"今天": 0, "今日": 0, "明天": 1, "明日": 1,
              "后天": 2, "大后天": 3}
# 「天气」「天气 北京」「天气 明天」「天气 北京 明天」
_WEATHER_CMD_RE = re.compile(r"^天气(?:\s+(\S+))?(?:\s+(\S+))?$")
# 「今天天气怎么样」「北京天气」「明天北京天气如何」「查一下天气」
_WEATHER_ASK_RE = re.compile(
    r"^(?:查一下|查查|看看)?\s*"
    r"(今天|今日|明天|明日|后天|大后天)?\s*"
    r"([\u4e00-\u9fa5]{0,6}?)\s*"
    r"(今天|今日|明天|明日|后天|大后天)?\s*"
    r"天气(?:怎么样|如何|咋样|呢)?[?？!！。~～]*$")
_CURRENCY_WORDS = {
    "美元": "USD", "美金": "USD", "欧元": "EUR", "英镑": "GBP",
    "日元": "JPY", "日币": "JPY", "港币": "HKD", "港元": "HKD",
    "韩元": "KRW", "澳元": "AUD", "加元": "CAD", "人民币": "CNY",
    "台币": "TWD", "新台币": "TWD", "瑞士法郎": "CHF", "卢布": "RUB",
    "泰铢": "THB", "新加坡元": "SGD", "新币": "SGD",
}
_CURRENCY_NAMES = {v: k for k, v in _CURRENCY_WORDS.items()
                   if k not in ("美金", "日币", "港元", "新币")}
_EXCHANGE_CMD_RE = re.compile(
    r"^汇率\s*([\u4e00-\u9fa5]{2,4}|[A-Za-z]{3})$")
_EXCHANGE_AMOUNT_RE = re.compile(
    r"^(\d+(?:\.\d+)?)\s*"
    r"([\u4e00-\u9fa5]{2,4}|USD|EUR|GBP|JPY|HKD|KRW|AUD|CAD|CNY|TWD|CHF|RUB|THB|SGD)"
    r"(?:等于多少(?:人民币|钱)?|换(?:成)?人民币|是多少人民币)?[?？]?$",
    re.I)


def _default_city():
    city = os.environ.get("BRIDGE_DEFAULT_CITY", "").strip()
    if city:
        return city
    try:
        city = str((load_json(SETTINGS_FILE) or {})
                   .get("default_city") or "").strip()
    except Exception:
        city = ""
    return city or "北京"


def _http_get_json(url, timeout=6):
    req = urllib.request.Request(
        url, headers={"User-Agent": "muse-wechat-bridge/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def _weather_cache():
    data = load_json(WEATHER_CACHE_FILE)
    return data if isinstance(data, dict) else {}


def _geocode_city(city, cache):
    """城市名 -> (显示名, lat, lon); 坐标永久缓存, 失败返回 None。"""
    geo = cache.setdefault("geo", {})
    if city in geo:
        return geo[city]
    url = ("https://geocoding-api.open-meteo.com/v1/search?name="
           + urllib.parse.quote(city)
           + "&count=5&language=zh&format=json")
    results = (_http_get_json(url) or {}).get("results") or []
    if not results:
        return None
    # 同名城市优先: 名字完全一致 > 中国境内 > 人口多 (同名小镇不抢大城市)
    results.sort(key=lambda r: (r.get("name") != city,
                                r.get("country_code") != "CN",
                                -(r.get("population") or 0)))
    top = results[0]
    entry = [top.get("name") or city, top["latitude"], top["longitude"],
             top.get("admin1") or ""]
    geo[city] = entry
    return entry


def _quick_weather_text(city, day_offset):
    """天气秒回; 查不到/接口失败返回 None 转 worker。"""
    city = (city or "").strip() or _default_city()
    cache = _weather_cache()
    try:
        geo = _geocode_city(city, cache)
        if not geo:
            return None
        name, lat, lon, admin1 = geo
        key = f"{lat:.3f},{lon:.3f}"
        forecasts = cache.setdefault("forecast", {})
        entry = forecasts.get(key) or {}
        if time.time() - entry.get("at", 0) > WEATHER_CACHE_TTL:
            url = ("https://api.open-meteo.com/v1/forecast?latitude="
                   f"{lat}&longitude={lon}"
                   "&current=temperature_2m,apparent_temperature,"
                   "weather_code,wind_speed_10m"
                   "&daily=weather_code,temperature_2m_max,"
                   "temperature_2m_min,precipitation_probability_max"
                   "&timezone=Asia%2FShanghai&forecast_days=4")
            entry = {"at": time.time(), "data": _http_get_json(url)}
            forecasts[key] = entry
            save_json(WEATHER_CACHE_FILE, cache, mode=0o600)
        data = entry["data"]
        daily = data.get("daily") or {}
        idx = min(max(day_offset, 0), len(daily.get("time") or [1]) - 1)
        day_label = ("今天", "明天", "后天", "大后天")[idx] \
            if idx < 4 else daily["time"][idx]
        code = (daily.get("weather_code") or [None])[idx]
        cond = _WMO_CODES.get(code, "天气状况未知")
        tmax = (daily.get("temperature_2m_max") or [None])[idx]
        tmin = (daily.get("temperature_2m_min") or [None])[idx]
        rain = (daily.get("precipitation_probability_max") or [None])[idx]
        place = admin1 if admin1 and name in admin1 else \
            name if not admin1 else f"{admin1}{name}"
        lines = [f"{'主人'}，{place}{day_label}{cond}。", ""]
        if idx == 0:
            cur = data.get("current") or {}
            if cur.get("temperature_2m") is not None:
                feel = cur.get("apparent_temperature")
                lines.append(
                    f"- 现在 {round(cur['temperature_2m']):.0f}°C"
                    + (f"（体感 {round(feel):.0f}°C）" if feel is not None
                       else ""))
            if cur.get("wind_speed_10m") is not None:
                lines.append(f"- 风速 {cur['wind_speed_10m']:.0f} km/h")
        if tmin is not None and tmax is not None:
            lines.append(f"- 气温 {round(tmin):.0f}°C ~ {round(tmax):.0f}°C")
        if rain is not None:
            lines.append(f"- 降水概率最高 {rain:.0f}%")
        if tmax is not None and tmax <= 5:
            lines += ["", "挺冷的，出门穿厚点、注意保暖。"]
        elif rain is not None and rain >= 50:
            lines += ["", "大概率有降水，出门记得带伞。"]
        elif tmax is not None and tmax >= 32:
            lines += ["", "挺热的，注意防暑补水。"]
        return "\n".join(lines)
    except Exception as e:
        log(f"quick weather failed city={city} err={e}")
        return None


def _quick_exchange_text(code, amount=None):
    """汇率秒回 (兑人民币); 接口失败返回 None 转 worker。"""
    code = code.upper()
    cache = _weather_cache()
    try:
        rates = cache.setdefault("rates", {})
        entry = rates.get(code) or {}
        if time.time() - entry.get("at", 0) > EXCHANGE_CACHE_TTL:
            data = _http_get_json(
                f"https://open.er-api.com/v6/latest/{code}")
            cny = (data.get("rates") or {}).get("CNY")
            if not cny:
                return None
            entry = {"at": time.time(), "cny": cny,
                     "updated": data.get("time_last_update_unix")}
            rates[code] = entry
            save_json(WEATHER_CACHE_FILE, cache, mode=0o600)
        rate = entry["cny"]
        name = _CURRENCY_NAMES.get(code, code)
        when = ""
        if entry.get("updated"):
            dt = datetime.fromtimestamp(entry["updated"], SHANGHAI_TZ)
            when = f"（{dt.month}月{dt.day}日汇率）"
        if amount is not None:
            return (f"{'主人'}，{_fmt_num(amount)} {name} ≈ "
                    f"{_fmt_num(amount * rate)} 元人民币{when}，"
                    f"按 1 {name} = {_fmt_num(rate)} 元算的。")
        return (f"{'主人'}，1 {name} = {_fmt_num(rate)} 元人民币{when}；"
                f"100 {name} ≈ {_fmt_num(100 * rate)} 元。")
    except Exception as e:
        log(f"quick exchange failed code={code} err={e}")
        return None


def _match_weather_command(text):
    """天气问法 -> '天气查询 城市|偏移' 或 None。防误伤: 「天气真好」
    「聊聊天气」不命中 (城市段限 6 字内且整句须以天气问法收尾)。"""
    m = _WEATHER_CMD_RE.match(text)
    if m:
        city, day = "", 0
        for part in (m.group(1), m.group(2)):
            if not part:
                continue
            if part in _DAY_WORDS:
                day = _DAY_WORDS[part]
            elif len(part) <= 8:
                city = part
            else:
                return None
        return f"天气查询 {city}|{day}"
    m = _WEATHER_ASK_RE.match(text)
    if m and (m.group(1) or m.group(2) or m.group(3)
              or text.startswith(("查", "看看"))):
        day = _DAY_WORDS.get(m.group(1) or m.group(3) or "", 0)
        city = (m.group(2) or "").strip()
        if city in ("的", "了"):
            city = ""
        if city in ("聊聊", "说说", "谈谈", "看看", "问问", "想想"):
            return None
        return f"天气查询 {city}|{day}"
    if text in ("天气怎么样", "天气如何"):
        return "天气查询 |0"
    return None


def _match_exchange_command(text):
    m = _EXCHANGE_CMD_RE.match(text)
    if m:
        word = m.group(1)
        code = _CURRENCY_WORDS.get(word) or \
            (word.upper() if len(word) == 3 and word.isalpha() else None)
        return f"汇率查询 {code}|" if code else None
    m = _EXCHANGE_AMOUNT_RE.match(text)
    if m:
        word = m.group(2)
        code = _CURRENCY_WORDS.get(word) or word.upper()
        if code == "CNY":
            return None
        return f"汇率查询 {code}|{m.group(1)}"
    return None


def match_quick_command(msg):
    """纯文本消息去空格后与指令完全匹配才命中, 返回指令名或 None。
    带图片/文件/语音的消息不算 (语音转文字说"状态"也不触发)。"""
    items = msg.get("item_list") or []
    if not items or any(item.get("type") != 1 for item in items):
        return None
    text = extract_text(msg).strip()
    if text in QUICK_COMMANDS:
        return text
    # 异步快捷查询 (省额度): 配了 BRIDGE_RSS_URL 才启用「博客」
    # 脚本秒回; 未配落 worker 按 blog-mail.md 处理
    if text == "博客" and BRIDGE_RSS_URL:
        return "博客"
    m = _HELP_CATEGORY_RE.match(text)
    if m and m.group(1) in HELP_CATEGORY_ALIASES:
        return "帮助 " + HELP_CATEGORY_ALIASES[m.group(1)]
    if text in ("搜", "搜索"):
        return "搜"
    m = _SEARCH_RE.match(text)
    if m:
        return "搜 " + m.group(1).strip()
    m = _REMINDER_DONE_RE.match(text)
    if m:
        return f"{m.group(1)} {m.group(2)}"
    m = _SCHEDULE_CANCEL_RE.match(text)
    if m:
        return f"取消日程 {m.group(1)}"
    m = _HABIT_CHECKIN_RE.match(text)
    if m:
        return "打卡 " + m.group(1).strip()
    m = _DELETE_FILE_RE.match(text)
    if m:
        return "删文件 " + m.group(1).strip()
    m = _WATCHLIST_RE.match(text)
    if m:
        return f"{m.group(1)} {m.group(2).strip()}"
    m = _FIND_FILE_RE.match(text)
    if m:
        return "找文件 " + m.group(1).strip()
    m = _RESEND_FILE_RE.match(text)
    if m:
        return f"再发文件 {m.group(1)}"
    m = _DEAD_LETTER_REPLAY_RE.match(text)
    if m:
        return f"重放死信 {m.group(1)}"
    m = _TASK_RETRY_RE.match(text)
    if m:
        return f"重试 {m.group(1)}"
    m = _CONFIRM_CODE_RE.match(text)
    if m:
        return f"{m.group(1)}确认 {m.group(2)}"
    if text == "取消":
        # 裸取消只在真有待确认时秒回, 否则落 worker 按普通聊天/
        # 邮件草稿取消等既有流程处理, 不误伤
        try:
            if _any_pending_confirm():
                return "取消确认"
        except Exception:
            pass
    if _UNIT_RE.match(text):
        return "单位换算 " + text
    weather = _match_weather_command(text)
    if weather:
        return weather
    exchange = _match_exchange_command(text)
    if exchange:
        return exchange
    return None


def _quick_status_text():
    health = collect_health()
    status_cn = {"healthy": "正常", "degraded": "有点小问题",
                 "down": "异常"}.get(health["status"], health["status"])
    rows = [("桥接", status_cn),
            ("绑定", "已失效，需重新扫码" if health["token_stale"]
             else "正常" if health["bound"] else "未绑定")]
    heartbeat_age = health["poll"]["heartbeat_age_seconds"]
    if heartbeat_age is not None:
        rows.append(("心跳", f"{heartbeat_age} 秒前"))
    rows.append(("待处理消息", f"{health['inbox']['unprocessed']} 条"))
    rows.append(("进行中任务", f"{health['active_tasks']} 个"))
    rate = health["outbox"]["success_rate_24h"]
    if rate is not None:
        rows.append(("近24h发送成功率",
                     f"{rate:.0%}（{health['outbox']['sent_ok_24h']}/"
                     f"{health['outbox']['sent_24h']}）"))
    media_bytes = (health.get("media") or {}).get("bytes")
    if media_bytes:
        rows.append(("附件占用", f"{media_bytes / 1024 / 1024:.1f} MB"))
    lines = ["主人，桥接状态：", "",
             "| 项目 | 状态 |", "| --- | --- |"]
    lines += [f"| {k} | {v} |" for k, v in rows]
    for reason in health["reasons"]:
        lines += ["", f"> 注意：{reason}"]
    return "\n".join(lines)


def _quick_self_check_text():
    """优化 48: 「自检」秒回——跑 self-check 安全修复并摘要结果。"""
    report = self_check()
    summary = report["summary"]
    if summary["found"] == 0:
        return "主人，自检完成，一切正常，没发现问题。"
    lines = [f"主人，自检完成：发现 {summary['found']} 项问题，"
             f"已自动修好 {summary['fixed']} 项"
             + (f"，还有 {summary['unfixed']} 项需要处理。"
                if summary["unfixed"] else "。")]
    for n, issue in enumerate(report["issues"], 1):
        mark = "已修复" if issue["fixed"] else "待处理"
        lines.append(f"{n}. [{mark}] {issue['detail']}"
                     + (f"（{issue['action']}）"
                        if issue.get("action") else ""))
    return "\n\n".join(lines)


def _quick_tasks_text():
    items = task_list()
    if not items:
        return "主人，现在没有进行中的任务，都办完了。"
    lines = [f"主人，进行中的任务有 {len(items)} 个："]
    for task in items:
        minutes = max(0, int((time.time()
                              - task.get("started_at", time.time())) // 60))
        elapsed = f"已进行约{minutes}分钟" if minutes else "刚开始"
        lines.append(f"{len(lines)}. {task.get('description', '')}\n"
                     f"   {task.get('progress', '')} · {elapsed}")
    return "\n\n".join(lines)


QUOTA_LATEST_HINT = ("缓存每个整点自动刷新；想立刻看最新数字，"
                     "发 `最新额度`，我查完回你（约一两分钟）。")


def _parse_subscription_status(output):
    """把 subscription-status status 的英文简报解析成中文缓存摘要。
    解析不出核心数字返回 None (调用方保留旧缓存, 不写坏数据)。"""
    text = str(output or "")
    usage = re.search(r"Usage:\s*([\d.]+)%", text)
    if not usage:
        return None
    plan = "免费版" if "does not have a subscription" in text else "订阅版"
    def _num(v):
        return v.rstrip("0").rstrip(".") if "." in v else v
    parts = [f"{plan}，本周额度已用 {_num(usage.group(1))}%"]
    reset = re.search(
        r"resets\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"
        r"\s+(\d{1,2})\s+at\s+(\d{1,2}):(\d{2})\s*(AM|PM)?", text)
    if reset:
        month = ("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec"
                 .split().index(reset.group(1)) + 1)
        hour = int(reset.group(3))
        ampm = reset.group(5)
        if ampm == "AM":
            period = "上午"
        elif ampm == "PM":
            period = "下午"
        else:
            period = ""
        parts.append(f"{month} 月 {int(reset.group(2))} 日"
                     f"{period} {hour}:{reset.group(4)} 重置")
    extra = re.search(
        r"Additional tokens:\s*([\d.]+)%\s*used\s*"
        r"\(([\d.]+)\s*([BMK])?\s*tokens left\)", text)
    if extra:
        amount = float(extra.group(2))
        unit = extra.group(3)
        if unit == "B":
            amount_text = f"{amount * 10:g} 亿"
        elif unit == "M":
            amount_text = f"{amount * 100:g} 万"
        elif unit == "K":
            amount_text = f"{amount:g} 千"
        else:
            amount_text = f"{amount:g}"
        used = _num(extra.group(1))
        parts.append(f"额外词元 {amount_text}，{used}% 已用")
    return "；".join([parts[0] + ("，" + parts[1] if len(parts) > 1 else "")]
                      + parts[2:]) + "。"


def refresh_quota_cache():
    """查真实额度并原子写入 quota-cache.json。成功返回缓存 dict,
    失败返回 None 且不覆盖旧缓存。"""
    exe = os.environ.get("BRIDGE_SUBSCRIPTION_BIN", "/opt/hatch/bin/subscription-status")
    if not os.path.exists(exe):
        exe = shutil.which("subscription-status")
    if not exe:
        log("quota: subscription-status not found")
        return None
    try:
        proc = subprocess.run([exe, "status"], capture_output=True,
                              text=True, timeout=30)
    except Exception as e:
        log(f"quota: refresh run failed err={e}")
        return None
    summary = _parse_subscription_status(proc.stdout) \
        if proc.returncode == 0 else None
    if not summary:
        log(f"quota: refresh unparsable rc={proc.returncode}")
        return None
    cache = {"text": summary,
             "updated_at": datetime.now(SHANGHAI_TZ).isoformat(
                 timespec="seconds")}
    save_json(QUOTA_CACHE_FILE, cache)
    log(f"quota: cache refreshed {summary}")
    return cache


def maybe_refresh_quota_hourly(state, now=None):
    """每个整点刷新一次额度缓存。state 为 poll 进程内的状态 dict:
    本整点已刷新 (或缓存本身就是本整点后写的) 就跳过; 刷新失败
    5 分钟后在本整点内重试, 旧缓存保留不动。"""
    now = time.time() if now is None else now
    hour_key = int(now // 3600)
    if state.get("done_hour") == hour_key:
        return False
    cache = load_json(QUOTA_CACHE_FILE) or {}
    try:
        updated = datetime.fromisoformat(str(cache.get("updated_at")))
        if updated.timestamp() >= hour_key * 3600:
            state["done_hour"] = hour_key
            return False
    except (ValueError, OverflowError, OSError):
        pass
    if state.get("attempt_hour") == hour_key and \
            now - state.get("last_attempt", 0) < 300:
        return False
    state["attempt_hour"] = hour_key
    state["last_attempt"] = now
    if refresh_quota_cache():
        state["done_hour"] = hour_key
        return True
    return False


def cmd_quota_refresh():
    cache = refresh_quota_cache()
    print(json.dumps({"ok": bool(cache), "cache": cache},
                     ensure_ascii=False))
    return 0 if cache else 1


# 额度新鲜度分级 (2026-12-14 主人批准, 使用分析建议 4):
# fresh <=70 分钟 (整点刷新+宽限) 正常秒回; stale 70 分钟-3 小时
# 标注有点旧并后台刷新; very_stale >3 小时/无缓存 强标注。
# 秒回不阻塞: 刷新走后台线程, 失败保留旧缓存并如实标注截至时间,
# 同进程 5 分钟内只触发一次防重复刷新。
QUOTA_FRESH_SECONDS = 70 * 60
QUOTA_STALE_SECONDS = 3 * 3600
_quota_bg_state = {"last_trigger": 0.0, "running": False}


def quota_freshness(now=None):
    now = time.time() if now is None else now
    cache = load_json(QUOTA_CACHE_FILE) or {}
    try:
        updated = datetime.fromisoformat(str(cache.get("updated_at")))
        age = int(now - updated.timestamp())
        if not str(cache.get("text") or "").strip():
            raise ValueError("empty")
    except Exception:
        return {"level": "missing", "age_seconds": None,
                "updated_at": None}
    level = ("fresh" if age <= QUOTA_FRESH_SECONDS else
             "stale" if age <= QUOTA_STALE_SECONDS else "very_stale")
    return {"level": level, "age_seconds": age,
            "updated_at": cache.get("updated_at")}


def _trigger_quota_bg_refresh(now=None, refresh_fn=None):
    """后台刷新额度缓存 (不阻塞秒回)。返回是否已触发。"""
    now = time.time() if now is None else now
    if _quota_bg_state["running"] or \
            now - _quota_bg_state["last_trigger"] < 300:
        return False
    _quota_bg_state["last_trigger"] = now
    fn = refresh_fn or refresh_quota_cache
    if refresh_fn is not None:  # 测试注入: 同步执行便于断言
        try:
            fn()
        except Exception as e:
            log(f"quota: bg refresh failed err={e}")
        return True
    import threading
    def run():
        _quota_bg_state["running"] = True
        try:
            fn()
        except Exception as e:
            log(f"quota: bg refresh failed err={e}")
        finally:
            _quota_bg_state["running"] = False
    threading.Thread(target=run, daemon=True,
                     name="quota-bg-refresh").start()
    return True


def _quota_age_text(age):
    if age is None:
        return "未知"
    if age < 3600:
        return f"约{max(1, age // 60)}分钟前"
    return f"约{age / 3600:.1f}小时前"


def _quick_quota_text(now=None, refresh_fn=None):
    """「额度」秒回缓存并按新鲜度分级标注; 旧了后台自动刷新,
    不阻塞回复; 刷新失败保留旧数并如实标注截至时间。"""
    now = time.time() if now is None else now
    fresh = quota_freshness(now)
    try:
        with open(QUOTA_CACHE_FILE, encoding="utf-8") as f:
            cache = json.load(f)
        text = str(cache["text"]).strip()
        updated = datetime.fromisoformat(str(cache["updated_at"]))
        if not text:
            raise ValueError("empty quota cache text")
        stamp = f"{updated.month}月{updated.day}日 {updated:%H:%M}"
        level = fresh["level"]
        if level == "fresh":
            note = ""
        elif level == "stale":
            _trigger_quota_bg_refresh(now, refresh_fn)
            note = (f"\n\n（这份数据有点旧，{_quota_age_text(fresh['age_seconds'])}"
                    "的；我已在后台刷新，稍后再发 `额度` 看新数，"
                    "刷新失败会保留上面的截至时间。）")
        else:
            _trigger_quota_bg_refresh(now, refresh_fn)
            note = (f"\n\n（这份数据已经很旧了，{_quota_age_text(fresh['age_seconds'])}"
                    "的，可能不准；我已在后台刷新，稍后再发 `额度` "
                    "看新数，或发 `最新额度` 立刻查。）")
        return (f"主人，额度（截至 {stamp}）：\n\n> {text}{note}\n\n"
                f"{QUOTA_LATEST_HINT}")
    except Exception:
        _trigger_quota_bg_refresh(now, refresh_fn)
        return ("主人，微信这边暂时没有可用的额度缓存，我已在后台"
                "刷新，稍后再发 `额度` 试试；也可以在主聊天里问我，"
                "或者打开 App 的订阅/用量页面看本周用了多少、"
                "什么时候重置。\n"
                f"{QUOTA_LATEST_HINT}")


def _quick_save_text():
    """「存」: 把最近一批附件传文件床 public 并回直链。
    全部成功清空待办; 失败项保留在待办里, 回『存』可重试。"""
    if privacy_mode_on():
        # 第三轮第三梯队 35: 隐私时段附件不登记也不传文件床
        return ("主人，隐私模式开着，我不把文件传到文件床。"
                "发『隐私关』恢复后再存吧。")
    # 第四轮 41: 有待存纪要时「存」先存纪要草稿
    minutes_reply = _quick_save_minutes_text()
    if minutes_reply:
        return minutes_reply
    files = load_pending_save()
    if not files:
        return "主人，最近没有待存的文件，先发个文件/图片给我吧。"
    done, failed = [], []
    for f in files:
        try:
            url = upload_to_filebed(f["path"])
            done.append((f.get("name") or os.path.basename(f["path"]), url))
            # 第三轮第二梯队 6: 图片存文件床成功后回填相册直链
            if f.get("type") == "image":
                try:
                    album_set_url(f["path"], url)
                except Exception as e:
                    log(f"album: backfill url failed err={e}")
        except Exception as e:
            failed.append((f, str(e)[:120]))
    if failed:
        save_json(PENDING_SAVE_FILE,
                  {"saved_at": int(time.time()),
                   "files": [f for f, _ in failed]}, mode=0o600)
    else:
        save_json(PENDING_SAVE_FILE,
                  {"saved_at": int(time.time()), "files": []}, mode=0o600)
    lines = []
    if done:
        lines.append("主人，存好啦，直链在这：")
        for n, (name, url) in enumerate(done, 1):
            lines.append(f"{n}. {name}\n{url}")
    if failed:
        lines.append("这几个没存成，回 `存` 可以重试：")
        for n, (f, err) in enumerate(failed, 1):
            lines.append(f"{n}. {f.get('name', '')}（{err}）")
    return "\n\n".join(lines)


def _quick_voice_text(command):
    settings = load_settings()
    settings["voice_reply"] = command == "语音开"
    save_settings(settings)
    if settings["voice_reply"]:
        return ("好嘞主人，语音回复已开，之后每条回复都会附带"
                "温柔女声语音文件。发『语音关』可关。")
    return "好嘞主人，语音回复已关，之后只回文字。发『语音开』可再开。"


def _quick_console_text():
    """「控制台」: 微信里发不了 Muse App 内空间的入口链接, 不编造
    URL, 只说明去 App 里打开「微信桥接控制台（可选自建空间）」空间。"""
    return ("主人，打开 Muse App 里的「微信桥接控制台（可选自建空间）」空间，"
            "就能看桥接在线状态、心跳、消息流水、进行中任务和附件占用，"
            "每 10 分钟自动刷新。\n"
            "想在微信里秒看健不健康，发『状态』就行。")


STYLE_COMMANDS = {"简洁模式": "concise", "详细模式": "detailed",
                  "正常模式": "normal"}


def _quick_style_text(command):
    """新第二梯队 4: 切换回复风格, 保留 settings 其它键。"""
    settings = load_settings()
    settings["reply_style"] = STYLE_COMMANDS[command]
    save_settings(settings)
    return {
        "concise": ("好嘞主人，已切简洁模式，之后回复只说结论和要点。"
                    "发『正常模式』或『详细模式』可换。"),
        "detailed": ("好嘞主人，已切详细模式，之后回复会展开说清背景"
                     "和步骤。发『正常模式』或『简洁模式』可换。"),
        "normal": ("好嘞主人，已切正常模式，回复详略适中。"
                   "发『简洁模式』或『详细模式』可换。"),
    }[settings["reply_style"]]


def _quick_quiet_text(command):
    """新第三梯队 10: 开关夜间安静模式, 保留时段与 settings 其它键。"""
    settings = load_settings()
    qh = settings["quiet_hours"]
    qh["enabled"] = command == "安静模式开"
    settings["quiet_hours"] = qh
    save_settings(settings)
    span = f"{qh['start']} 到次日 {qh['end']}"
    if qh["enabled"]:
        return (f"好嘞主人，夜间安静模式已开：每天 {span} 我暂停语音"
                "回复、回复更简短，早上自动恢复。发『安静模式关』可关。")
    return ("好嘞主人，夜间安静模式已关，夜里也照常回复。"
            "发『安静模式开』可再开。")


def _quick_draft_usage_text():
    """新第二梯队 7: 只发「存草稿」无内容时秒回用法; 带内容走 worker
    存本地草稿文件, 不登录博客、不发布。"""
    return ("主人，格式是『存草稿 内容』，比如『存草稿 今天想到一个"
            "选题…』，我会把灵感存进本地笔记目录（本地草稿文件），"
            "周二发文时能参考。只存草稿，不会直接发布。")


def _quick_privacy_text(command):
    """第三轮第三梯队 35: 开关隐私模式, 保留 settings 其它键。"""
    settings = load_settings()
    settings["privacy_mode"] = command == "隐私开"
    save_settings(settings)
    if settings["privacy_mode"]:
        return ("隐私模式已开，这段对话不进消息流水和记忆。"
                "发『隐私关』恢复。")
    return ("隐私模式已关，恢复正常记录。"
            "刚才隐私时段的对话没有进流水和记忆。")



# 帮助菜单数据: (分类, 一句话说明, [(指令, 作用), ...])。
# 总览只放常用精选 + 分类入口; 「帮助 <分类>」看该类全部。
HELP_CATEGORIES = [
    ("常用", "日常最常发的", [
        ("状态", "看桥接健不健康"),
        ("任务", "看进行中的长任务进度"),
        ("额度", "秒回缓存的额度数字"),
        ("最新额度", "查最新额度（约一两分钟）"),
        ("控制台", "去 Muse App 空间看状态和流水"),
        ("表情", "发张表情图"),
        ("自检", "检查健康并自动修复小问题"),
        ("优化建议", "按使用习惯推荐新功能（约一分钟）"),
        ("帮助", "显示这个菜单"),
    ]),
    ("文件", "存文件床、转格式、找旧文件", [
        ("存", "把刚发的文件/图片存文件床拿直链"),
        ("转文字", "提取刚发图片里的文字"),
        ("转 PDF", "把刚发的文件转成 PDF"),
        ("压缩", "压缩刚发的图片/文件"),
        ("存草稿 内容", "把灵感存进草稿箱"),
        ("相册", "看最近发过的图片"),
        ("找文件 关键词", "找发过的文件，如 `找文件 报告`"),
        ("再发文件 序号", "重发找到的文件，如 `再发文件 1`"),
    ]),
    ("提醒与记录", "待办、日程、打卡、搜记录", [
        ("搜 关键词", "搜聊天记录，如 `搜 文件床`"),
        ("提醒我…", "记待办，如 `提醒我 明天交报告`"),
        ("待办", "看未完成提醒"),
        ("完成 序号", "标记完成（删用 `删提醒 序号`）"),
        ("日程 内容", "加日程，如 `日程 明天下午3点开会`"),
        ("日程", "看未来日程"),
        ("取消日程 序号", "取消日程"),
        ("打卡 习惯", "今日打卡，如 `打卡 跑步`"),
        ("习惯", "看连续/累计天数"),
    ]),
    ("小工具", "润色、翻译、天气、换算", [
        ("润色 内容", "把一句话改得更得体"),
        ("翻译 内容", "中英互译"),
        ("天气 城市", "查天气秒回，不带城市查默认城市"),
        ("汇率 币种", "查汇率秒回，如 `汇率 美元`、`100美元`"),
        ("10公里", "单位换算秒回，如 `100华氏度`"),
    ]),
    ("设置", "语音、风格、安静、隐私", [
        ("语音开 / 语音关", "开关语音回复"),
        ("简洁模式", "只回结论要点（另有详细/正常模式）"),
        ("安静模式开 / 关", "夜间暂停语音、回复更简短"),
        ("隐私开 / 隐私关", "开启后对话不进流水和记忆"),
    ]),
    ("娱乐", "游戏和故事", [
        ("玩游戏", "成语接龙/猜数字/脑筋急转弯"),
        ("讲故事", "睡前短故事，可加主题"),
    ]),
    ("博客与邮件", "只读查看、发邮件先确认", [
        ("博客", "看最新文章（配 RSS 秒回，未配约一分钟）"),
        ("博客详情", "看最新文章作者/阅读数（约一分钟）"),
        ("评论", "看最新文章评论情况（约一分钟）"),
        ("邮件", "看未读邮件摘要（约一分钟）"),
        ("发邮件 …", "我写草稿，你确认后发送"),
    ]),
    ("纪要与云盘", "会议纪要、文件床文件", [
        ("纪要开 / 关 / 取消", "会议纪要模式，逐条记、关时整理"),
        ("云盘", "看文件床已知文件和直链（约一分钟）"),
        ("删文件 文件名", "删文件床文件（先确认再处理）"),
    ]),
    ("代码与行情", "跑代码、查股票", [
        ("运行 代码", "跑 Python/JS 小片段，限时 10 秒"),
        ("股票 代码或名称", "查行情（约一分钟）"),
        ("加自选 代码", "管理自选股（删用 `删自选 代码`）"),
        ("自选股", "看自选列表"),
    ]),
    ("识别与总结", "截图、总结、二维码", [
        ("截图 链接", "打开网页截图发回"),
        ("总结", "提炼最近一小时对话要点"),
        ("发二维码/名片图", "自动解码或整理联系人信息"),
    ]),
    ("系统", "桥接本身", [
        ("状态", "看桥接健不健康"),
        ("队列", "看排队/未处理/进行中（也可发 `/queue`）"),
        ("/stop", "叫停当前长任务（不停桥接）"),
        ("死信", "看发送失败积压，重放先确认"),
        ("重试任务", "看失败任务，确认后重试"),
        ("待确认", "看等你确认的事项"),
        ("确认 口令", "确认执行待确认事项（取消用 `取消 口令`）"),
        ("自检", "检查并自动修复小问题"),
        ("控制台", "去 Muse App 空间看状态和流水"),
        ("帮助 分类", "只看一类指令，如 `帮助 文件`"),
    ]),
]

HELP_FEATURED = [
    ("状态", "桥接健不健康"),
    ("额度", "本周额度用了多少"),
    ("待办", "未完成提醒"),
    ("日程", "接下来的安排"),
    ("天气", "今日天气"),
    ("找文件 关键词", "找回发过的文件"),
    ("搜 关键词", "搜聊天记录"),
    ("提醒我…", "记一条待办"),
    ("表情", "发张表情图"),
    ("帮助 分类", "看某一类全部指令"),
]


def _help_table(rows):
    lines = ["| 指令 | 作用 |", "| --- | --- |"]
    for cmd, desc in rows:
        lines.append(f"| `{cmd}` | {desc} |")
    return lines


def _quick_help_text(category=None):
    """帮助总览: 常用精选一屏看完 + 分类入口; 带分类只看一类。"""
    if category:
        for name, blurb, rows in HELP_CATEGORIES:
            if name == category:
                lines = [f"主人，【{name}】{blurb}：", ""]
                lines += _help_table(rows)
                lines += ["", "看其他分类发 `帮助 分类名`，"
                          "回总览发 `帮助`。"]
                return "\n".join(lines)
    lines = ["主人，常用指令先看这些，够日常用了：", ""]
    lines += _help_table(HELP_FEATURED)
    lines += ["", "> 其他事情直接正常发消息就行，不用记指令。",
              "", "想看全部，按分类发："]
    for name, blurb, _rows in HELP_CATEGORIES:
        if name == "常用":
            continue
        lines.append(f"- `帮助 {name}` — {blurb}")
    lines += ["", "重要事项我会直接发微信提醒你，"
              "不用等你先发消息。"]
    return "\n".join(lines)


def quick_command_reply(command, from_user=None):
    if command == "死信":
        return _quick_dead_letter_text()
    m = _DEAD_LETTER_REPLAY_RE.match(command)
    if m:
        return _quick_dead_letter_replay_ask(int(m.group(1)))
    if command == "确认重放":
        return _quick_dead_letter_replay_confirm()
    if command == "重试任务":
        return _quick_failed_tasks_text()
    m = _TASK_RETRY_RE.match(command)
    if m:
        return _quick_retry_ask(int(m.group(1)))
    if command == "确认重试":
        return _quick_retry_confirm()
    if command == "待确认":
        return _quick_pending_confirm_text()
    if command == "取消确认":
        return _quick_cancel_confirm_text(from_user)
    m = re.match(r"^(确认|取消)确认 (\d{4})$", command)
    if m:
        return _quick_confirm_resolve_text(
            "confirm" if m.group(1) == "确认" else "cancel",
            m.group(2), from_user)
    if command in ("/stop", "停下当前任务"):
        return _quick_stop_text()
    if command in ("/queue", "队列"):
        return _quick_queue_text()
    if command == "状态":
        return _quick_status_text()
    if command == "自检":
        return _quick_self_check_text()
    if command == "任务":
        return _quick_tasks_text()
    if command == "额度":
        return _quick_quota_text()
    if command == "存":
        return _quick_save_text()
    if command in ("语音开", "语音关"):
        return _quick_voice_text(command)
    if command == "控制台":
        return _quick_console_text()
    if command == "待办":
        return _quick_reminders_text()
    if command == "日程":
        return _quick_schedules_text()
    m = _SCHEDULE_CANCEL_RE.match(command)
    if m:
        return _quick_schedule_cancel_text(int(m.group(1)))
    if command == "打卡":
        return _quick_habit_usage_text()
    if command.startswith("打卡 "):
        return _quick_habit_checkin_text(command[len("打卡 "):])
    if command == "习惯":
        return _quick_habits_text()
    if command == "相册":
        return _quick_album_text()
    if command == "找文件" or command.startswith("找文件 "):
        return _quick_find_file_text(command[len("找文件"):])
    if command == "再发文件" or command.startswith("再发文件 "):
        return ("主人，先发『找文件 关键词』看列表，再回"
                "『再发文件 序号』重发。")
    if command in STYLE_COMMANDS:
        return _quick_style_text(command)
    if command in ("安静模式开", "安静模式关"):
        return _quick_quiet_text(command)
    if command in PRIVACY_TOGGLE_COMMANDS:
        return _quick_privacy_text(command)
    if command == "表情":
        # 正常情况 handle_quick_command 直接发图, 走到这里说明
        # 表情图缺失或发送失败, 回文字兜底。
        return "主人，表情图刚没发出去，稍后再发『表情』试试。"
    if command in ATTACHMENT_COMMANDS:
        # 有对应附件时 handle_quick_command 已转 worker, 走到这里
        # 说明无附件, 秒回提示先发文件。
        return ATTACHMENT_COMMAND_PROMPTS[command]
    if command == "存草稿":
        return _quick_draft_usage_text()
    if command == "润色":
        return ("主人，格式是『润色 内容』，比如『润色 明天开会记得带"
                "资料』，我回你更得体的版本。")
    if command == "翻译":
        return ("主人，格式是『翻译 内容』，中英自动判断方向，"
                "比如『翻译 你好世界』或『翻译 hello world』。")
    if command.startswith("天气查询 "):
        city, _, day = command[len("天气查询 "):].partition("|")
        return _quick_weather_text(city, int(day or 0))
    if command.startswith("汇率查询 "):
        code, _, amount = command[len("汇率查询 "):].partition("|")
        return _quick_exchange_text(
            code, float(amount) if amount else None)
    if command == "天气":
        return _quick_weather_text("", 0)
    if command == "汇率":
        return _quick_exchange_text("USD")
    if command.startswith("单位换算 "):
        return _quick_unit_text(command[len("单位换算 "):])
    if command == "搜" or command.startswith("搜 "):
        return _quick_search_text(command[1:])
    m = _REMINDER_DONE_RE.match(command)
    if m:
        return _quick_reminder_done_text(int(m.group(2)),
                                         delete=m.group(1) == "删提醒")
    if command == "纪要开":
        return _quick_minutes_open_text()
    if command == "纪要取消":
        return _quick_minutes_cancel_text()
    if command == "纪要关":
        # 有进行中纪要时 handle_quick_command 已转 worker 整理,
        # 走到这里说明没在记。
        return "主人，现在没有进行中的纪要。发『纪要开』开始记。"
    if command.startswith("删文件 "):
        return _quick_delete_file_text(command[len("删文件 "):])
    if command == "确认删":
        return _quick_confirm_delete_text()
    if command == "自选股":
        return _quick_watchlist_text()
    m = _WATCHLIST_RE.match(command)
    if m:
        return _quick_watchlist_change_text(m.group(1), m.group(2))
    if command in ("帮助", "菜单"):
        return _quick_help_text()
    if command.startswith("帮助 "):
        return _quick_help_text(command[len("帮助 "):].strip())
    return _quick_help_text()


def mark_processed(message_id):
    with open(PROCESSED_FILE, "a", encoding="utf-8") as f:
        f.write(str(message_id) + "\n")



# ---------- 异步快捷查询框架 (省额度, 可选, 默认关) ----------
# 完全匹配的只读查询指令由 poll 后台线程异步执行 + 模板回复,
# 不唤醒 worker、不阻塞收消息; 失败如实兜底并引导 worker 详情
# 入口; 隐私模式回退 worker (见 handle_quick_command)。
# 示例实现: BRIDGE_RSS_URL 配了才启用「博客」RSS 最新文章指令,
# 未配置时「博客」仍走 worker。框架可按同样模式扩展其他只读
# 数据源 (查什么由部署者自定, 桥本体不写死任何个人服务)。
BRIDGE_RSS_URL = os.environ.get("BRIDGE_RSS_URL", "").strip()


def _rss_latest_text(url, limit=5):
    """拉 RSS/Atom 并拼最新文章模板。失败抛异常由调用方兜底,
    字段缺失就不写, 不编造作者/阅读数等 feed 里没有的数据。"""
    req = urllib.request.Request(
        url, headers={"User-Agent": "muse-wechat-bridge"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        raw = resp.read(2 * 1024 * 1024)
    root = ET.fromstring(raw)
    items = []
    for item in root.iter():
        if item.tag.rsplit("}", 1)[-1] not in ("item", "entry"):
            continue
        fields = {}
        for child in item:
            name = child.tag.rsplit("}", 1)[-1]
            if name == "link" and child.get("href"):
                fields.setdefault("link", child.get("href"))
            elif child.text and child.text.strip():
                fields.setdefault(name, child.text.strip())
        title = fields.get("title")
        if not title:
            continue
        date = (fields.get("pubDate") or fields.get("published")
                or fields.get("updated") or "")
        items.append((title, date[:16], fields.get("link") or ""))
        if len(items) >= limit:
            break
    if not items:
        raise ValueError("feed has no items")
    lines = ["主人，博客最新文章：", ""]
    for i, (title, date, link) in enumerate(items, 1):
        lines.append(f"{i}. {title}" + (f"（{date}）" if date else ""))
        if link:
            lines.append(f"   {link}")
        lines.append("")
    lines.append("想看作者/阅读数回『博客详情』，看评论回『评论』。")
    return "\n".join(lines).rstrip()


def _async_quick_reply(token, base, from_user, context_token, command):
    """后台线程执行异步快捷查询并模板回复 (source=quick, 配额/
    outbox/分段照常)。只回只读查询结果, 失败如实说明不编造。"""
    try:
        if command == "博客":
            reply = _rss_latest_text(BRIDGE_RSS_URL)
        else:
            return
    except Exception as e:
        log(f"quick async: '{command}' failed err={type(e).__name__}")
        reply = (f"主人，『{command}』我刚没查成，稍后再发一次试试；"
                 f"也可以回『{command}详情』让我详细查。")
    try:
        send_text_with(token, base, from_user, reply, context_token,
                       source="quick", timeout=10, max_attempts=2)
    except Exception as e:
        log(f"quick async: send failed err={type(e).__name__}")


def _start_async_quick(token, base, from_user, context_token, command):
    import threading
    threading.Thread(
        target=_async_quick_reply,
        args=(token, base, from_user, context_token, command),
        daemon=True, name=f"quick-{command}").start()


def handle_quick_command(token, base, from_user, msg, command):
    """秒回快捷指令并落流水。返回 True 表示已处理 (poll 不再走正常流程)。
    回复失败也标记已处理: 指令是即时查询, 失败了主人重发即可, 不让
    worker 事后补回一条过期的状态。
    例外 (新第二梯队 5/6): 「转文字/转 PDF/压缩」有对应附件时返回
    False, 不回复、不标记、不写 inbox, 由 poll 落正常流程让 worker
    处理 (消息里标注附件路径), 保证只处理一次。"""
    if command == "纪要关" and minutes_active() and not privacy_mode_on():
        log(f"poll: minutes close id={msg.get('message_id')} -> worker")
        return False
    if command in ATTACHMENT_COMMANDS and suitable_attachment_files(command):
        log(f"poll: attachment command '{command}' "
            f"id={msg.get('message_id')} -> worker")
        return False
    message_id = str(msg.get("message_id"))
    # 第三轮第三梯队 35: 隐私时段的快捷指令同样不进流水原文
    # (如「搜 关键词」的关键词、「打卡 习惯」的习惯名), 只留占位和
    # 指令首词; 隐私开/关指令本身可记流水, 其确认回复豁免脱敏。
    privacy_on = privacy_mode_on() and \
        command not in PRIVACY_TOGGLE_COMMANDS
    if command == "博客" and BRIDGE_RSS_URL:
        if privacy_on:
            # 隐私模式不走脚本查询, 回退 worker (结果不落流水)
            log(f"poll: quick '博客' privacy -> worker")
            return False
        send_typing(token, base, from_user, msg.get("context_token"), 1)
        _start_async_quick(token, base, from_user,
                           msg.get("context_token"), command)
        mark_processed(message_id)
        record = {
            "message_id": message_id,
            "from_user_id": from_user,
            "text": extract_text(msg),
            "context_token": msg.get("context_token"),
            "create_time_ms": msg.get("create_time_ms"),
            "received_at": round(time.time(), 3),
            "quick_command": command,
        }
        lock_fd = os.open(INBOX_FILE + ".lock",
                          os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_SH)
            with open(INBOX_FILE, "a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
        finally:
            os.close(lock_fd)
        try:
            quote_cache_put(message_id, extract_text(msg),
                            direction="in")
        except Exception:
            pass
        update_health_state(force=True,
                            last_message_at=int(time.time()))
        log(f"poll: quick command '博客' id={message_id} async rss")
        return True
    if command in ("存", "自检"):  # 可能要几秒, 先显示输入中免得像没反应
        send_typing(token, base, from_user, msg.get("context_token"), 1)
    context_token = msg.get("context_token")
    result = None
    _resend_m = _RESEND_FILE_RE.match(command)
    if _resend_m:
        _path = _resend_file_path(int(_resend_m.group(1)))
        if _path and os.path.isfile(_path):
            try:
                result = send_media(
                    context_token, _path, source="quick-resend",
                    caption=f"主人，这是你要重发的文件："
                            f"{os.path.basename(_path)}")
            except Exception as e:
                log(f"quick: resend file failed err={e}")
                result = None
            if result and not result.get("ok"):
                result = None
    if command == "表情":
        # 新第三梯队 8: 桥接直接发表情图 (context_token 在手,
        # 不用等 worker); 素材缺失/发送失败则落到文字兜底。
        if os.path.isfile(STICKER_FILE):
            try:
                result = send_media(context_token, STICKER_FILE,
                                    kind="image", source="quick-sticker",
                                    record_text="[表情]")
            except Exception as e:
                log(f"quick: sticker send failed err={e}")
                result = None
            if result and not result.get("ok"):
                result = None
    if result is None:
        try:
            reply = quick_command_reply(command, from_user)
        except Exception as e:
            log(f"quick: build reply failed cmd={command} err={e}")
            reply = "主人，这个指令我刚没查成，稍后再发一次试试。"
        if reply is None:
            # 天气/汇率接口失败: 不秒回, 转 worker 查 (poll 落正常
            # 流程会先发即时确认), 不标记已处理防漏回
            log(f"quick: '{command}' api failed -> worker")
            return False
        global _outbox_privacy_exempt
        if command in PRIVACY_TOGGLE_COMMANDS:
            _outbox_privacy_exempt = True
        try:
            result = send_text_with(token, base, from_user, reply,
                                    context_token, source="quick",
                                    timeout=10, max_attempts=2)
        finally:
            _outbox_privacy_exempt = False
    # 先标记已处理再写 inbox, 杜绝 hook/worker 抢先认领重复回复
    mark_processed(message_id)
    if privacy_on:
        record = redact_inbox_record({
            "message_id": message_id, "from_user_id": from_user,
            "context_token": context_token,
            "create_time_ms": msg.get("create_time_ms"),
            "received_at": round(time.time(), 3)})
        record["quick_command"] = command.split(" ")[0]
    else:
        record = {
            "message_id": message_id,
            "from_user_id": from_user,
            "text": extract_text(msg),
            "context_token": context_token,
            "create_time_ms": msg.get("create_time_ms"),
            "received_at": round(time.time(), 3),
            "quick_command": command,
        }
    lock_fd = os.open(INBOX_FILE + ".lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_SH)
        with open(INBOX_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    finally:
        os.close(lock_fd)
    if not privacy_on:
        try:
            quote_cache_put(message_id, extract_text(msg),
                            direction="in")
        except Exception:
            pass
    update_health_state(force=True, last_message_at=int(time.time()))
    log(f"poll: quick command '{command}' id={message_id} "
        f"reply_ok={result.get('ok')}")
    return True


# ---------- 发媒体 (图片/文件/视频/语音) ----------
# 流程: getuploadurl 申请上传 -> AES-128-ECB 加密 -> POST 到 iLink CDN ->
# 取响应头 x-encrypted-param -> sendmessage 带媒体 item。
# 注意枚举不一致: 上传 media_type 图片=1/视频=2/文件=3/语音=4,
# 消息 item type 图片=2/语音=3/文件=4/视频=5。
# 语音气泡只认 SILK: 入站语音实测 encode_type=4/sample_rate=16000,
# mp3(encode_type=7)服务端收了但微信端不显示气泡, 发送前统一转 SILK。
VOICE_ENCODE_TYPES = {".silk": 4}
VOICE_CONVERT_EXTS = {".mp3", ".amr", ".wav", ".m4a", ".ogg", ".opus"}
# 另一个坑: sendmessage 里 media.aes_key 要填 base64(32 位 hex 字符串的 ASCII),
# 不是 base64(16 字节原文), 填错接收端只看到灰块。

UPLOAD_MEDIA_TYPES = {"image": 1, "video": 2, "file": 3, "voice": 4}
TTS_BIN = os.environ.get("BRIDGE_TTS_BIN", "/opt/hatch/bin/tts")  # Muse 环境自带; 无则 speak 报错, 不影响文字回复
TTS_VOICE = os.environ.get("BRIDGE_TTS_VOICE", "")  # 留空用 TTS 默认音色; 可填平台音色 id
TTS_SPEED = os.environ.get("BRIDGE_TTS_SPEED", "100")

# 优化 6: 大文件自动降级文件床。2026-12-14 实测 iLink CDN 上传上限
# 约 1.15-1.27 MB: 1.15 MB 图片上传成功 (61 秒), 1.27/1.43/1.86 MB
# 图片与 1.46/2.99 MB 视频均 CDN HTTP 500 (换 media_type=file、
# no_need_thumb=False 同样 500, mid_size/video_size 已带密文大小)。
# 教程称能发 >1 MB 图/视频不成立 (或其文件实际压缩后未超限)。
# 阈值放宽到 1.1 MiB; 超阈值图片先自动压缩到阈值内直发, 短视频
# 尝试转码压缩直发, 压不下再传文件床 public 发直链; 小文件直发
# 上传失败也自动降级。语音不降级。
LARGE_FILE_BYTES = 1100 * 1024
# helper 约定: <helper> <文件> --folder public --expire <1d|forever>,
# 输出 JSON 含 src/url。可选配置 (环境变量, 默认关):
# BRIDGE_FILEBED_HELPER 上传 helper 路径 (未配则文件床降级不可用);
# BRIDGE_FILEBED_BASE_URL 直链域名前缀。
FILEBED_HELPER = os.path.expanduser(os.environ.get("BRIDGE_FILEBED_HELPER", ""))
FILEBED_BASE_URL = os.environ.get("BRIDGE_FILEBED_BASE_URL", "").rstrip("/")


def detect_media_kind(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in VOICE_ENCODE_TYPES or ext in VOICE_CONVERT_EXTS:
        return "voice"
    mime = mimetypes.guess_type(path)[0] or ""
    if mime.startswith("image/"):
        return "image"
    if mime.startswith("video/"):
        return "video"
    return "file"


def convert_to_silk(path):
    """任意音频转微信语音气泡用的 SILK (16kHz 单声道)。返回 (silk路径, 时长毫秒)。"""
    import pilk

    os.makedirs(MEDIA_DIR, mode=0o700, exist_ok=True)
    stamp = f"{int(time.time() * 1000)}-{secrets.token_hex(3)}"
    pcm_path = os.path.join(MEDIA_DIR, f"voice-{stamp}.pcm")
    silk_path = os.path.join(MEDIA_DIR, f"voice-{stamp}.silk")
    proc = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", path,
         "-ar", "16000", "-ac", "1", "-f", "s16le", pcm_path],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
    if proc.returncode != 0 or not os.path.isfile(pcm_path):
        raise ValueError("ffmpeg convert to pcm failed: "
                         + proc.stderr.decode("utf-8", "replace")[:200])
    pilk.encode(pcm_path, silk_path, pcm_rate=16000, tencent=True)
    duration_ms = int(round(pilk.get_duration(silk_path) * 1000))
    return silk_path, duration_ms


def probe_audio(path):
    """用 ffprobe 读时长(秒)和采样率, 读不到返回 (None, None)。"""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return None, None
    try:
        proc = subprocess.run(
            [ffprobe, "-v", "quiet", "-print_format", "json",
             "-show_format", "-show_streams", path],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
        info = json.loads(proc.stdout.decode("utf-8", "replace"))
        duration = float((info.get("format") or {}).get("duration"))
        sample_rate = None
        for stream in info.get("streams") or []:
            if stream.get("codec_type") == "audio" and stream.get("sample_rate"):
                sample_rate = int(stream["sample_rate"])
                break
        return duration, sample_rate
    except Exception:
        return None, None


def upload_media(token, base, to_user, path, kind):
    """把本地文件加密上传到 iLink CDN, 返回 (encrypt_query_param, aeskey_hex,
    rawsize, ciphertext_size)。"""
    with open(path, "rb") as f:
        data = f.read()
    if not data:
        raise ValueError("file is empty")
    if len(data) > MAX_MEDIA_BYTES:
        raise ValueError("file too large")
    rawsize = len(data)
    padded_size = ((rawsize + 1 + 15) // 16) * 16
    filekey = secrets.token_hex(16)
    aeskey_hex = secrets.token_hex(16)
    # 优化 1: 申请上传地址也自动重试 (CDN 上传本身原本就有重试)
    resp = None
    last_exc = None
    for attempt in range(1, SEND_MAX_ATTEMPTS + 1):
        try:
            resp = http_json(
                "POST",
                f"{base}/ilink/bot/getuploadurl",
                body={
                    "filekey": filekey,
                    "media_type": UPLOAD_MEDIA_TYPES[kind],
                    "to_user_id": to_user,
                    "rawsize": rawsize,
                    "rawfilemd5": hashlib.md5(data).hexdigest(),
                    "filesize": padded_size,
                    "no_need_thumb": True,
                    "aeskey": aeskey_hex,
                    "base_info": base_info(),
                },
                headers=post_headers(token),
                timeout=20,
            )
        except urllib.error.HTTPError as e:
            if 400 <= e.code < 500:
                raise
            last_exc, resp = e, None
        except Exception as e:
            last_exc, resp = e, None
        if resp is not None and resp.get("ret", 0) == 0:
            break
        if resp is not None and (resp.get("ret") == -14
                                 or resp.get("errcode") == -14):
            break
        if attempt == SEND_MAX_ATTEMPTS:
            if resp is None:
                raise ValueError(f"getuploadurl failed after retries: {last_exc}")
            break
        log(f"upload: getuploadurl attempt {attempt} failed "
            f"({last_exc or resp.get('errmsg')}), retrying")
        time.sleep(SEND_RETRY_WAITS[min(attempt - 1, len(SEND_RETRY_WAITS) - 1)])
    if resp.get("ret", 0) != 0:
        raise ValueError(f"getuploadurl ret={resp.get('ret')} errmsg={resp.get('errmsg')}")
    upload_url = resp.get("upload_full_url")
    if upload_url:
        host = (urllib.parse.urlparse(upload_url).hostname or "").lower()
        if not upload_url.startswith("https://") or not (
                host == "weixin.qq.com" or host.endswith(".weixin.qq.com")
                or host == "qq.com" or host.endswith(".qq.com")):
            raise ValueError(f"refusing unexpected upload host: {host}")
    elif resp.get("upload_param"):
        upload_url = (f"{CDN_BASE}/upload?encrypted_query_param="
                      + urllib.parse.quote(resp["upload_param"], safe="")
                      + f"&filekey={filekey}")
    else:
        raise ValueError(f"getuploadurl response missing upload url, keys={list(resp.keys())}")
    ciphertext = encrypt_aes_ecb(data, bytes.fromhex(aeskey_hex))
    last_err = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(
                upload_url, data=ciphertext, method="POST",
                headers={"Content-Type": "application/octet-stream"})
            with urllib.request.urlopen(req, timeout=120) as cdn_resp:
                cdn_resp.read()
                encrypted_param = cdn_resp.headers.get("x-encrypted-param")
            if not encrypted_param:
                raise ValueError("CDN upload response missing x-encrypted-param header")
            return encrypted_param, aeskey_hex, rawsize, len(ciphertext)
        except urllib.error.HTTPError as e:
            if 400 <= e.code < 500:
                raise ValueError(f"CDN upload HTTP {e.code}") from e
            last_err = e
        except Exception as e:
            last_err = e
        if attempt < 2:
            time.sleep(2 * (attempt + 1))
    raise ValueError(f"CDN upload failed after retries: {last_err}")


def compress_image_for_wechat(path, max_bytes=None):
    """大图压缩到 CDN 上限内 (JPEG, 逐步降质量/尺寸)。成功返回临时
    路径, 失败/压不下返回 None。GIF 动图不压 (会丢动画) 走文件床。"""
    # CDN 上传越接近 1 MB 越易 500/超时 (实测不稳定), 压缩目标
    # 压到 600 KiB 提高直发成功率
    max_bytes = max_bytes or min(LARGE_FILE_BYTES, 600 * 1024)
    if os.path.splitext(path)[1].lower() == ".gif":
        return None
    try:
        from PIL import Image
        img = Image.open(path)
        img.load()
        if getattr(img, "is_animated", False):
            return None
        img = img.convert("RGB")
    except Exception as e:
        log(f"send-media: compress image open failed err={e}")
        return None
    os.makedirs(MEDIA_DIR, mode=0o700, exist_ok=True)
    out = os.path.join(
        MEDIA_DIR,
        f"compressed-{int(time.time() * 1000)}-{secrets.token_hex(3)}.jpg")
    cur = img
    for _round in range(6):
        for quality in (88, 80, 72, 64, 55):
            try:
                cur.save(out, "JPEG", quality=quality, optimize=True)
            except Exception as e:
                log(f"send-media: compress image save failed err={e}")
                return None
            if os.path.getsize(out) <= max_bytes:
                log(f"send-media: image compressed {os.path.getsize(path)}"
                    f"->{os.path.getsize(out)} quality={quality} "
                    f"size={cur.size}")
                return out
        w, h = cur.size
        if max(w, h) <= 800:
            break
        cur = cur.resize((int(w * 0.8), int(h * 0.8)))
    return None


def compress_video_for_wechat(path, max_bytes=None):
    """短视频转码压缩到 CDN 上限内。时长 >60 秒或压不下返回 None
    走文件床 (长视频压到 1.1 MiB 画质不可用)。"""
    max_bytes = max_bytes or min(LARGE_FILE_BYTES, 600 * 1024)
    duration, _sr = probe_audio(path)
    if not duration or duration > 60:
        return None
    if not shutil.which("ffmpeg"):
        return None
    os.makedirs(MEDIA_DIR, mode=0o700, exist_ok=True)
    out = os.path.join(
        MEDIA_DIR,
        f"compressed-{int(time.time() * 1000)}-{secrets.token_hex(3)}.mp4")
    # 按目标大小反推码率 (留 10% 余量, 音频 64k)
    target_kbps = max(120, int(max_bytes * 8 * 0.9 / duration / 1000))
    for scale, kbps in (("1280:-2", target_kbps),
                        ("960:-2", int(target_kbps * 0.85)),
                        ("640:-2", int(target_kbps * 0.7))):
        proc = subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", path,
             "-vf", f"scale='min({scale.split(':')[0]},iw)':-2",
             "-c:v", "libx264", "-pix_fmt", "yuv420p",
             "-b:v", f"{max(80, kbps - 64)}k",
             "-maxrate", f"{max(80, kbps - 64)}k",
             "-bufsize", f"{max(160, (kbps - 64) * 2)}k",
             "-c:a", "aac", "-b:a", "64k",
             "-movflags", "+faststart", out],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300)
        if proc.returncode == 0 and os.path.isfile(out) \
                and 0 < os.path.getsize(out) <= max_bytes:
            log(f"send-media: video compressed {os.path.getsize(path)}"
                f"->{os.path.getsize(out)} duration={duration:.1f}s")
            return out
    return None



def upload_to_filebed(path, temporary=False):
    """把文件传到文件床默认目录, 返回直链 URL。失败抛 ValueError。
    temporary=True (测试/临时文件) expire=1d 默认一天过期自动失效;
    正式文件 forever。"""
    if not FILEBED_HELPER or not os.path.isfile(FILEBED_HELPER):
        raise ValueError("filebed not configured (optional: set BRIDGE_FILEBED_HELPER)")
    proc = subprocess.run(
        [sys.executable, FILEBED_HELPER, path,
         "--folder", "public",
         "--expire", "1d" if temporary else "forever"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300)
    out = proc.stdout.decode("utf-8", "replace").strip()
    if proc.returncode != 0:
        detail = (proc.stderr.decode("utf-8", "replace").strip() or out)[:300]
        raise ValueError(f"filebed upload failed: {detail}")
    try:
        result = json.loads(out)
    except ValueError:
        raise ValueError(f"filebed upload returned non-JSON: {out[:200]}")
    # 成功响应里 src 即公开链接; 兼容 list / data 包裹等形状
    src = None
    candidates = [result]
    if isinstance(result, list):
        candidates = result
    for cand in candidates:
        if isinstance(cand, dict):
            src = cand.get("src") or cand.get("url")
            if not src and isinstance(cand.get("data"), dict):
                src = cand["data"].get("src") or cand["data"].get("url")
            if src:
                break
    if not src:
        raise ValueError(f"filebed upload response missing src: {out[:200]}")
    if src.startswith("/"):
        if not FILEBED_BASE_URL:
            raise ValueError("filebed returned relative src but BRIDGE_FILEBED_BASE_URL unset")
        src = FILEBED_BASE_URL + src
    if not src.startswith("https://"):
        raise ValueError("refusing non-https filebed url")
    if FILEBED_BASE_URL:
        want = (urllib.parse.urlparse(FILEBED_BASE_URL).hostname or "").lower()
        host = (urllib.parse.urlparse(src).hostname or "").lower()
        if want and not (host == want or host.endswith("." + want)):
            raise ValueError(f"refusing unexpected filebed url host: {host}")
    return src


def send_via_filebed(token, base, to_user, context_token, path, kind,
                    caption=None, source="send-media", record_text=None):
    """优化 6: 文件传文件床, 把直链以文本发到微信。

    返回 dict 带 stage: upload 失败时调用方还可改走微信直发;
    text 失败说明直链已生成但没发出去, 调用方不要再直发文件防重复。"""
    size = os.path.getsize(path)
    try:
        url = upload_to_filebed(path)
    except Exception as e:
        return {"ok": False, "via": "filebed", "stage": "upload",
                "error": str(e)[:300]}
    size_mb = size / 1024 / 1024
    lines = []
    if caption:
        lines.append(caption)
    lines.append(f"文件有点大 ({size_mb:.1f} MB), 微信直发容易失败, "
                 f"我放文件床了, 点链接下载:")
    lines.append(url)
    text = "\n".join(lines)
    result = send_text_with(token, base, to_user, text, context_token,
                            source=source + "-filebed")
    if not result.get("ok"):
        return {"ok": False, "via": "filebed", "stage": "text", "url": url,
                "error": result.get("error") or result.get("errmsg")
                or "send link text failed"}
    record_outbox(kind, True, text=record_text, path=path, size=size,
                  source=source, context_token=context_token,
                  extra={"via": "filebed", "url": url})
    log(f"send-media: ok via filebed kind={kind} path={path} size={size}")
    return {"ok": True, "kind": kind, "size": size,
            "via": "filebed", "url": url}


def send_media(context_token, path, kind=None, caption=None, transcript=None,
               source="send-media", record_text=None):
    c = creds()
    if not c or not c.get("bot_token"):
        record_outbox(kind or "media", False, text=record_text, path=path,
                      source=source, context_token=context_token,
                      error="no credentials")
        return {"ok": False, "error": "no credentials"}
    if not os.path.isfile(path):
        record_outbox(kind or "media", False, text=record_text, path=path,
                      source=source, context_token=context_token,
                      error="file not found")
        return {"ok": False, "error": f"file not found: {path}"}
    token = c["bot_token"]
    base = api_base(c)
    to_user = resolve_to_user(context_token, c.get("ilink_user_id"))
    kind = kind or detect_media_kind(path)
    filebed_error = None
    if kind in ("image", "video") \
            and os.path.getsize(path) > 600 * 1024:
        # 超 CDN 上限先压缩直发 (图片/短视频), 压不下再降级文件床
        compressed = (compress_image_for_wechat(path) if kind == "image"
                      else compress_video_for_wechat(path))
        if compressed:
            path = compressed
    if kind != "voice" and os.path.getsize(path) > LARGE_FILE_BYTES:
        # 优化 6: 大文件直接降级文件床发直链, 不先撞微信 CDN 的 500。
        # 文件床上传本身失败时再回退微信直发, 两条路都试过才算失败。
        result = send_via_filebed(token, base, to_user, context_token, path,
                                 kind, caption=caption, source=source,
                                 record_text=record_text)
        if result.get("ok") or result.get("stage") == "text":
            return result
        filebed_error = result.get("error")
        log(f"send-media: filebed failed ({filebed_error}), "
            f"falling back to wechat direct path={path}")
    voice_duration_ms = None
    if kind == "voice" and os.path.splitext(path)[1].lower() != ".silk":
        try:
            path, voice_duration_ms = convert_to_silk(path)
        except Exception as e:
            record_outbox(kind, False, text=record_text, path=path,
                          source=source, context_token=context_token,
                          error=f"convert to silk failed: {e}")
            return {"ok": False, "error": f"convert to silk failed: {e}"[:300]}
    try:
        encrypted_param, aeskey_hex, rawsize, ciphertext_size = upload_media(
            token, base, to_user, path, kind)
    except Exception as e:
        # 优化 6: 微信 CDN 上传失败 (含小文件偶发 500) 自动降级文件床直链;
        # 此时文件还没发出去, 不会和直发重复。说明文字还没发, 会并进直链消息。
        if kind != "voice" and filebed_error is None:
            result = send_via_filebed(token, base, to_user, context_token,
                                     path, kind, caption=caption,
                                     source=source, record_text=record_text)
            if result.get("ok") or result.get("stage") == "text":
                return result
            filebed_error = result.get("error")
        error = str(e)[:200]
        if filebed_error:
            error += f"; filebed fallback also failed: {filebed_error}"[:200]
        record_outbox(kind, False, text=record_text, path=path,
                      size=os.path.getsize(path) if os.path.isfile(path) else None,
                      source=source, context_token=context_token, error=error)
        return {"ok": False, "error": error[:300]}
    if caption:
        # 说明文字单独一条先发, 媒体随后 (协议要求一个 item 一条消息)。
        # 放在上传成功之后发: 上传失败降级文件床时说明并进直链消息, 不重复。
        result = send_text_with(token, base, to_user, caption, context_token,
                                source=source + "-caption",
                                cancel_typing=False)
        if not result.get("ok"):
            return result
    media = {
        "encrypt_query_param": encrypted_param,
        "aes_key": base64.b64encode(aeskey_hex.encode("ascii")).decode(),
        "encrypt_type": 1,
    }
    if kind == "image":
        item = {"type": 2, "image_item": {"media": media, "mid_size": ciphertext_size}}
    elif kind == "voice":
        if voice_duration_ms is None:
            import pilk
            try:
                voice_duration_ms = int(round(pilk.get_duration(path) * 1000))
            except Exception:
                voice_duration_ms = None
        voice_item = {
            "media": media,
            "encode_type": 4,
            "bits_per_sample": 16,
            "sample_rate": 16000,
        }
        if voice_duration_ms:
            voice_item["playtime"] = voice_duration_ms
        if transcript:
            voice_item["text"] = transcript
        item = {"type": 3, "voice_item": voice_item}
    elif kind == "video":
        item = {"type": 5, "video_item": {"media": media, "video_size": ciphertext_size}}
    else:
        item = {"type": 4, "file_item": {
            "media": media,
            "file_name": os.path.basename(path),
            "len": str(rawsize),
        }}
    try:
        resp = send_item(token, base, to_user, item, context_token,
                         kind=kind, source=source, text=record_text)
    except Exception as e:
        record_outbox(kind, False, text=record_text, path=path, size=rawsize,
                      source=source, context_token=context_token,
                      attempts=SEND_MAX_ATTEMPTS, error=e)
        return {"ok": False, "error": str(e)[:300],
                "attempts": SEND_MAX_ATTEMPTS}
    attempts = resp.get("_attempts", 1)
    if resp.get("_quota_blocked"):
        error = (f"reply_quota_blocked:{resp.get('_quota_reason')} "
                 f"count={resp.get('_quota_count')}/{REPLY_QUOTA_LIMIT}")
        record_outbox(kind, False, text=record_text, path=path,
                      size=rawsize, source=source,
                      context_token=context_token, attempts=attempts,
                      error=error, extra={"quota_blocked": True})
        return {"ok": False, "quota_blocked": True,
                "quota_reason": resp.get("_quota_reason"),
                "error": error, "attempts": attempts}
    if resp.get("_silent_drop"):
        error = "silent_drop: ret=0 but no message_id (服务端静默丢弃)"
        dead_letter_add(kind=kind, source=source, reason="silent_drop",
                        text=record_text, path=path, error=error,
                        replayable=False)
        record_outbox(kind, False, text=record_text, path=path,
                      size=rawsize, source=source,
                      context_token=context_token, attempts=attempts,
                      error=error, extra={"silent_drop": True})
        return {"ok": False, "silent_drop": True, "error": error,
                "attempts": attempts}
    if resp.get("ret", 0) != 0 or resp.get("errcode", 0) != 0:
        record_outbox(kind, False, text=record_text, path=path, size=rawsize,
                      source=source, context_token=context_token,
                      attempts=attempts,
                      error=(f"ret={resp.get('ret')} "
                             f"errcode={resp.get('errcode')} "
                             f"errmsg={resp.get('errmsg')}"))
        return {"ok": False, "ret": resp.get("ret"),
                "errcode": resp.get("errcode"), "errmsg": resp.get("errmsg"),
                "attempts": attempts}
    server_ids = [resp["_server_message_id"]] \
        if resp.get("_server_message_id") else []
    record_outbox(kind, True, text=record_text, path=path, size=rawsize,
                  source=source, context_token=context_token,
                  attempts=attempts,
                  extra={"server_message_ids": server_ids})
    log(f"send-media: ok kind={kind} path={path} size={rawsize} attempts={attempts}")
    return {"ok": True, "kind": kind, "size": rawsize, "attempts": attempts,
            "server_message_ids": server_ids}


def _extract_message_ids(argv):
    rest, ids, i = [], [], 0
    while i < len(argv):
        a = argv[i]
        if a == "--message-id" and i + 1 < len(argv):
            ids += [x for x in argv[i + 1].split(",") if x]; i += 2
        elif a.startswith("--message-id="):
            ids += [x for x in a.split("=", 1)[1].split(",") if x]; i += 1
        else:
            rest.append(a); i += 1
    return rest, ids


def _reply_dedup_key(message_ids, text):
    return hashlib.sha256(
        (",".join(sorted(message_ids)) + "\n" + text).encode()
    ).hexdigest()


def _reply_dedup_hit(message_ids, text):
    """同批同文 1 小时内已成功发送过才拦截 (与发送账本合并:
    账本按 chunk 幂等防跨进程重复, 这里整批快速拦截; 同文不同
    批次 key 不同可正常发)。只查不写: 发送失败不预标记,
    避免失败后同文被误拦 1 小时。"""
    if not message_ids:
        return False
    path = os.path.join(HERE, "sent-replies.json")
    data = load_json(path, {}) or {}
    if not isinstance(data, dict):
        return False
    now = int(time.time())
    ts = data.get(_reply_dedup_key(message_ids, text))
    return bool(ts) and now - int(ts) < 3600


def _reply_dedup_record(message_ids, text):
    if not message_ids:
        return
    path = os.path.join(HERE, "sent-replies.json")
    data = load_json(path, {}) or {}
    if not isinstance(data, dict):
        data = {}
    now = int(time.time())
    data = {k: v for k, v in data.items()
            if now - int(v if isinstance(v, (int, float)) else 0) < 3600}
    data[_reply_dedup_key(message_ids, text)] = now
    try:
        save_json(path, data, mode=0o600)
    except Exception:
        pass


def cmd_send(context_token, text, message_ids=None):
    if text == "-":
        text = sys.stdin.read()
    text = text.strip()
    if _reply_dedup_hit(message_ids, text):
        _active_batch_release(message_ids)
        print(json.dumps({"ok": True, "duplicate_skipped": True}, ensure_ascii=False))
        return 0
    result = send_text(text, context_token, batch_ids=message_ids)
    if result.get("ok"):
        _reply_dedup_record(message_ids, text)
    if result.get("ok") and message_ids:
        proc = _processed_ids()
        for mid in message_ids:
            if str(mid) not in proc:
                mark_processed(str(mid))
        # 提速第一档单线排队: 最终回复发完释放本批, 放行排队的新消息
        _active_batch_release(message_ids)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result.get("ok") else 1


def cmd_typing(context_token, state):
    """优化 10: worker 长任务期间刷新"正在输入中" (on) 或取消 (off)。"""
    if state not in ("on", "off"):
        print(json.dumps({"ok": False, "error": "usage: typing <context_token> on|off"},
                         ensure_ascii=False))
        return 1
    ok = typing_for_context(context_token, 1 if state == "on" else 2)
    print(json.dumps({"ok": ok, "typing": state}, ensure_ascii=False))
    return 0 if ok else 1


def cmd_send_media(context_token, path, caption, kind=None):
    result = send_media(context_token, path, kind=kind, caption=caption or None)
    if result.get("ok"):
        # 优化 10: 媒体发完取消"正在输入中" (文件床直链走文本发送已自动取消,
        # 这里再取消一次无害)
        typing_for_context(context_token, 2)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result.get("ok") else 1


def cmd_speak(context_token, text):
    """文字转语音 (中文) 后以语音气泡发回微信。"""
    if text == "-":
        text = sys.stdin.read()
    text = text.strip()
    if not text:
        print(json.dumps({"ok": False, "error": "empty text"}, ensure_ascii=False))
        return 1
    if not os.path.isfile(TTS_BIN):
        print(json.dumps({"ok": False, "error": f"tts not found: {TTS_BIN}"},
                         ensure_ascii=False))
        return 1
    os.makedirs(MEDIA_DIR, mode=0o700, exist_ok=True)
    out_path = os.path.join(
        MEDIA_DIR, f"tts-{int(time.time() * 1000)}-{secrets.token_hex(3)}.mp3")
    try:
        # 豆包/ClawBot 式: 音色库无原版, 选最接近的自然亲切年轻女声, 中音不拖 (2026-12-12 主人要求)
        tts_args = [TTS_BIN, "speak", "--language", "zh",
                    "--speed", TTS_SPEED]
        if TTS_VOICE:
            tts_args += ["--voice", TTS_VOICE]
        proc = subprocess.run(
            tts_args + [
             "--output", out_path, "--text-stdin"],
            input=text.encode("utf-8"),
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180)
    except Exception as e:
        print(json.dumps({"ok": False, "error": f"tts failed: {e}"},
                         ensure_ascii=False))
        return 1
    if proc.returncode != 0 or not os.path.isfile(out_path) \
            or os.path.getsize(out_path) == 0:
        detail = (proc.stdout + proc.stderr).decode("utf-8", "replace")[:300]
        print(json.dumps({"ok": False, "error": f"tts failed: {detail}"},
                         ensure_ascii=False))
        return 1
    # 实测 iLink 服务端接受 voice_item(ret=0)却不投递, 语音气泡会被静默吞掉
    # (第三方插件 2026-06/2026-10 两次实测一致), 所以语音回复改发 mp3 文件, 稳定送达。
    result = send_media(context_token, out_path, kind="file",
                        source="speak", record_text=text)
    if result.get("ok"):
        typing_for_context(context_token, 2)
    result["path"] = out_path
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result.get("ok") else 1


def _proactive_send_core(text, force=False, to_sender=None, source="proactive"):
    """主动推送: 用存下的最新 context_token 发文本, 无需主人先发。
    仅重要事项克制使用 (绑定失效/长任务完成/任务失败等);
    夜间安静时段非紧急不推由调用方判断, --force 可越过安静检查。
    发送走 send_text_with 的重试/去重外逻辑, source=proactive 记 outbox
    (不存 context_token 原文)。失败明确报错, 不盲目反复重试。"""
    text = (text or "").strip()
    guard_reason = validate_outbound_text(text, source="proactive")
    if guard_reason:
        return {"ok": False, "guard_rejected": True,
                "error": f"send_guard: {guard_reason}"}
    if not force and is_quiet_now():
        return {"ok": False, "error": "quiet hours",
                "hint": "夜间安静时段非紧急不推; 紧急加 --force"}
    if to_sender and str(to_sender) not in allowed_senders():
        return {"ok": False, "error": "目标不在白名单, 拒绝主动推送"}
    ctx = load_last_context(to_sender)
    if not ctx:
        return {"ok": False,
                "error": "no saved context_token; "
                         "等主人先发一条微信消息后再推",
                "hint": "发一句微信即可刷新, 不用重扫",
                "context_token": context_token_age_info(
                    sender_id=to_sender)}
    c = creds()
    if not c or not c.get("bot_token"):
        return {"ok": False, "error": "no credentials"}
    age = int(time.time()) - int(ctx.get("saved_at") or 0)
    result = send_text_with(c["bot_token"], api_base(c),
                            ctx["from_user_id"], text,
                            ctx["context_token"], source=source,
                            cancel_typing=False)
    if is_context_token_failure(result):
        # 借鉴 muse-vx-ilink: context_token 失效明确签名时去掉
        # token 重试一次续命; 只认明确签名防重复, 其他失败不重试
        log("proactive: context_token failure signature, "
            "retrying once without context_token")
        retry = send_text_with(c["bot_token"], api_base(c),
                               ctx["from_user_id"], text, "",
                               source=("proactive-notoken"
                                       if source == "proactive" else source),
                               cancel_typing=False)
        retry["retried_without_context_token"] = True
        retry["first_attempt_error"] = (
            result.get("errmsg") or result.get("error")
            or f"ret={result.get('ret')}")
        result = retry
        if result.get("ok"):
            # 标记存档已失效待刷新 (不删 from_user, 下条用户消息
            # 会 save_last_context 覆盖); 状态说明供 health/排查
            try:
                ctx2 = load_json(LAST_CONTEXT_FILE) or {}
                ctx2["context_token_stale"] = True
                ctx2["stale_detected_at"] = int(time.time())
                ctx2["note"] = ("context_token 已失效, 主动推送靠去 "
                                "token 重试成功; 等主人发一条消息刷新")
                save_json(LAST_CONTEXT_FILE, ctx2, mode=0o600)
            except Exception as e:
                log(f"proactive: mark stale failed err={e}")
    result["context_age_seconds"] = age
    result["token_age_seconds"] = age
    result["context_token"] = context_token_age_info(sender_id=to_sender)
    result["to_sender_masked"] = _mask_sender_id(ctx["from_user_id"])
    if not result.get("ok"):
        result.setdefault(
            "hint", f"主动推送失败; 主人发一句微信即可刷新 "
                    "context_token, 不用重扫 (约 4.5 小时过期经验值)")
    return result


def cmd_proactive_send(text):
    force = False
    to_sender = None
    if isinstance(text, list):
        force = "--force" in text
        rest = []
        i = 0
        while i < len(text):
            if text[i] == "--to" and i + 1 < len(text):
                to_sender = text[i + 1]; i += 2
            elif text[i].startswith("--to="):
                to_sender = text[i].split("=", 1)[1]; i += 1
            elif text[i] == "--force":
                i += 1
            else:
                rest.append(text[i]); i += 1
        text = " ".join(rest) or "-"
    if text == "-":
        text = sys.stdin.read()
    result = _proactive_send_core(text, force=force, to_sender=to_sender)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result.get("ok") else 1


def _unprocessed_ids():
    done = _processed_ids()
    ids = []
    try:
        with open(INBOX_FILE, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                mid = str(rec.get("message_id"))
                if mid not in done:
                    ids.append(mid)
    except OSError:
        pass
    return ids


# ---------- 待审批微信提醒 (2026-12-13) ----------
# 审批卡只能在 Muse App 点允许, 微信回「允许」无效。微信任务卡在
# 审批/权限等待时 worker 调 approval-remind 主动推微信提醒, 避免
# 干等; 同事项 30 分钟内只推一次; 夜间也推 (正在等, 紧急例外)。

APPROVAL_REMIND_DEDUPE_SECONDS = 1800


def _approval_reminders():
    data = load_json(APPROVAL_REMINDERS_FILE) or {}
    items = data.get("reminders") if isinstance(data, dict) else None
    return items if isinstance(items, list) else []


def approval_reminder_summary(now=None):
    now = now or time.time()
    items = [r for r in _approval_reminders() if r.get("sent_at")]
    if not items:
        return {"last_reminded_at": None, "age_seconds": None,
                "count_24h": 0, "last_summary": None}
    last = max(items, key=lambda r: r["sent_at"])
    return {
        "last_reminded_at": int(last["sent_at"]),
        "age_seconds": int(now - last["sent_at"]),
        "count_24h": sum(1 for r in items
                         if r["sent_at"] >= now - 86400),
        "last_summary": last.get("summary"),
    }


def approval_remind(summary, send_fn=None, now=None):
    now = now or time.time()
    summary = " ".join((summary or "").split())[:200]
    if not summary:
        return {"ok": False, "error": "事项摘要为空"}
    key = hashlib.sha256(summary.encode("utf-8")).hexdigest()[:16]
    items = _approval_reminders()
    for r in items:
        if r.get("key") == key and r.get("sent_at") and \
                now - r["sent_at"] < APPROVAL_REMIND_DEDUPE_SECONDS:
            return {"ok": True, "deduped": True, "summary": summary,
                    "last_reminded_at": int(r["sent_at"]),
                    "note": "同事项 30 分钟内已提醒过, 不重复推"}
    # 同一事项刚在确认回复里说过审批/定时安排, 不再单独提醒一遍
    # (2026-12-14 主人投诉: 一件事审批提醒+确认+心跳三条)。真卡住
    # 时的补发摘要通常与确认回复不同事项表述, 不受影响; 定时登记
    # 本身不弹卡, 到点真弹卡再提醒不迟。
    if _recent_same_matter(summary, now, 600,
                           must_contain=("审批", "点允许", "App",
                                         "定时", "守到", "到点")):
        return {"ok": True, "deduped": True, "summary": summary,
                "reason": "recent_same_matter",
                "note": "同一事项近期已在回复里说明过, 不重复提醒"}
    quiet = is_quiet_now(now)
    text = (f"主人，这件事需要你在 Muse App 点一下允许，"
            f"我这边等你点完继续：{summary}\n"
            "微信里回「允许」不算数哦，审批只能在 App 里点；"
            "点完不用告诉我，我会自动继续。")
    if quiet:
        text += "\n（夜间也提醒，是因为你正在等这件事。）"
    send = send_fn or (lambda s: _proactive_send_core(
        s, force=True, source="approval-remind"))
    result = dict(send(text) or {})
    if result.get("ok"):
        items = [r for r in items
                 if now - (r.get("sent_at") or 0) < 7 * 86400]
        items.append({"key": key, "summary": summary,
                      "sent_at": int(now), "quiet": quiet})
        save_json(APPROVAL_REMINDERS_FILE,
                  {"reminders": items[-100:]}, mode=0o600)
    result.update({"summary": summary, "deduped": False,
                   "quiet_hours_exception": quiet})
    return result


def cmd_approval_remind(args):
    summary = sys.stdin.read() if (not args or "-" in args) \
        else " ".join(args)
    result = approval_remind(summary)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result.get("ok") else 1


# ---------- 自有确认中转 (2026-12-14 手机审批中转第 2 层) ----------
# Muse 原生审批卡只能 App 点 (approval-remind 提醒); 助手自己发起
# 的确认 (发邮件/删文件/重放/重试/其他敏感动作) 统一走这里:
# confirm-request 登记+主动推微信一条 (事项+随机口令), 主人回
# 「确认 <口令>」桥接秒回并合成唤醒 worker 执行一次, 回「取消
# <口令>」或裸「取消」(仅一条待确认时) 放弃, 默认 30 分钟超时
# 自动取消不执行。只认白名单主人回复 (poll 已过滤陌生人, resolve
# 再校验一遍); 口令 4 位随机防误触; 同事项只执行一次 (状态机
# pending->confirmed/cancelled/expired 原子迁移, 重复确认幂等);
# 审计存 confirmations.json (0600); 隐私模式不登记摘要/细节原文。

CONFIRM_DEFAULT_TTL_SECONDS = 1800
CONFIRM_MAX_ITEMS = 200


def _confirmations_locked(fn):
    return _locked_json(CONFIRMATIONS_FILE, {"items": []}, fn)


def _confirm_expire_locked(items, now):
    """把过期 pending 标 expired, 返回新过期条目列表 (调用方在锁内)。"""
    newly = []
    for e in items:
        if e.get("status") == "pending" and \
                now > (e.get("expires_at") or 0):
            e["status"] = "expired"
            e["resolved_at"] = int(now)
            e["notice_pending"] = True
            newly.append(e)
    return newly


def confirmations_sweep(now=None, notify_fn=None):
    """过期清扫: 标 expired 并推微信告知超时未执行 (夜间延到白天)。
    poll 每轮调用; 返回新过期条目。通知失败保留 notice_pending
    下轮重试, 成功后清除, 只通知一次。"""
    now = now or time.time()
    def fn(data):
        items = data.setdefault("items", [])
        newly = _confirm_expire_locked(items, now)
        pending_notice = [e for e in items
                          if e.get("status") == "expired"
                          and e.get("notice_pending")]
        return (newly, pending_notice), bool(newly)
    newly, pending_notice = _confirmations_locked(fn)
    if pending_notice and not is_quiet_now(now):
        send = notify_fn or (lambda s: _proactive_send_core(s, force=True))
        for e in pending_notice:
            text = (f"主人，这件确认已超时、没有执行："
                    f"{e.get('summary') or '（隐私事项）'}\n"
                    "还需要办的话再跟我说一声，我重新登记。")
            try:
                result = send(text) or {}
            except Exception as ex:
                log(f"confirm: expire notice failed id={e.get('id')} "
                    f"err={ex}")
                result = {}
            if result.get("ok"):
                def clear(data, cid=e.get("id")):
                    for x in data.get("items") or []:
                        if x.get("id") == cid:
                            x["notice_pending"] = False
                    return None, True
                _confirmations_locked(clear)
    return newly


def confirmations_summary(now=None):
    now = now or time.time()
    data = load_json(CONFIRMATIONS_FILE) or {}
    items = [e for e in (data.get("items") or [])
             if isinstance(e, dict)]
    pending = [e for e in items if e.get("status") == "pending"
               and now <= (e.get("expires_at") or 0)]
    return {
        "pending": len(pending),
        "next_expires_at": min((e["expires_at"] for e in pending),
                               default=None),
        "confirmed_24h": sum(
            1 for e in items if e.get("status") in ("confirmed",
                                                    "executed")
            and (e.get("resolved_at") or 0) >= now - 86400),
        "cancelled_24h": sum(
            1 for e in items if e.get("status") == "cancelled"
            and (e.get("resolved_at") or 0) >= now - 86400),
        "expired_24h": sum(
            1 for e in items if e.get("status") == "expired"
            and (e.get("resolved_at") or 0) >= now - 86400),
    }


def confirm_request(kind, summary, detail=None, ttl=None,
                    send_fn=None, now=None):
    """登记一条待确认并主动推微信。返回 dict (含 id/code)。
    同 kind+summary 已有 pending 时幂等返回既有条目不重复推。"""
    now = now or time.time()
    kind = (kind or "generic").strip()[:40] or "generic"
    summary = " ".join((summary or "").split())[:300]
    if not summary:
        return {"ok": False, "error": "确认事项摘要为空"}
    if summary.startswith("--"):
        return {"ok": False,
                "error": "确认事项摘要不能以 -- 开头(疑似误传参数)"}
    ttl = int(ttl or CONFIRM_DEFAULT_TTL_SECONDS)
    ttl = max(60, min(ttl, 86400))
    privacy = privacy_mode_on()
    stored_summary = "（隐私事项）" if privacy else summary
    stored_detail = None if privacy else (
        str(detail)[:2000] if detail else None)

    def fn(data):
        items = data.setdefault("items", [])
        _confirm_expire_locked(items, now)
        for e in items:
            if e.get("status") == "pending" and \
                    e.get("kind") == kind and \
                    e.get("summary") == stored_summary:
                return (dict(e), True), True
        used = {e.get("code") for e in items
                if e.get("status") == "pending"}
        code = None
        for _ in range(50):
            cand = f"{secrets.randbelow(10000):04d}"
            if cand not in used:
                code = cand
                break
        entry = {
            "id": f"cf-{int(now)}-{secrets.token_hex(3)}",
            "kind": kind,
            "summary": stored_summary,
            "detail": stored_detail,
            "code": code,
            "status": "pending",
            "privacy": privacy,
            "created_at": int(now),
            "expires_at": int(now) + ttl,
            "resolved_at": None,
            "resolved_by": None,
            "notice_pending": False,
        }
        items.append(entry)
        del items[:-CONFIRM_MAX_ITEMS]
        return (dict(entry), False), True
    entry, deduped = _confirmations_locked(fn)
    if deduped:
        return {"ok": True, "deduped": True, "id": entry["id"],
                "code": entry["code"],
                "expires_at": entry["expires_at"],
                "note": "同事项已有待确认, 不重复推送"}
    minutes = max(1, round(ttl / 60))
    text = (f"主人，需要你确认一件事：\n\n> {stored_summary}\n\n"
            f"回 `确认 {entry['code']}` 我就执行，"
            f"回 `取消 {entry['code']}` 放弃"
            f"（{minutes} 分钟内有效，超时自动取消、不执行）。\n"
            "发 `待确认` 可看全部待确认事项。")
    if is_quiet_now(now):
        text += "\n（夜间也提醒，是因为这件事在等你确认。）"
    send = send_fn or (lambda s: _proactive_send_core(s, force=True))
    try:
        result = dict(send(text) or {})
    except Exception as e:
        result = {"ok": False, "error": str(e)}
    log(f"confirm: requested id={entry['id']} kind={kind} "
        f"notify_ok={bool(result.get('ok'))} privacy={privacy}")
    return {"ok": bool(result.get("ok")), "id": entry["id"],
            "code": entry["code"], "kind": kind,
            "expires_at": entry["expires_at"], "notify": result,
            "note": ("已推微信等主人回口令" if result.get("ok") else
                     "已登记但微信推送失败, 主人发『待确认』可看到")}


def confirm_list(now=None):
    now = now or time.time()
    confirmations_sweep(now=now, notify_fn=lambda s: {"ok": False})
    data = load_json(CONFIRMATIONS_FILE) or {}
    items = [e for e in (data.get("items") or [])
             if isinstance(e, dict) and e.get("status") == "pending"]
    return sorted(items, key=lambda e: e.get("created_at") or 0)


def _confirm_wake_worker(entry, sender_id=None):
    """确认后合成未处理 inbox 记录唤醒 worker 执行一次。"""
    ctx = load_last_context(sender_id) or load_last_context() or {}
    synth_id = f"confirm-{entry['id']}-{int(time.time())}"
    detail = entry.get("detail")
    record = {
        "message_id": synth_id,
        "from_user_id": ctx.get("from_user_id") or owner_sender_id(),
        "text": (f"[确认中转] 主人已在微信确认执行这件事"
                 f"（确认 id={entry['id']}，类型={entry.get('kind')}）。\n"
                 f"事项: {entry.get('summary')}\n"
                 + (f"细节: {detail}\n" if detail else "")
                 + "处理说明: 只执行一次 (先核对是否已办过防重复); "
                   "办完微信汇报并标记 confirm-done "
                   f"{entry['id']}; 失败如实汇报不自行重试敏感动作。"),
        "context_token": ctx.get("context_token"),
        "received_at": round(time.time(), 3),
        "worker_command": "确认中转",
        "source": "bridge_synthetic",
        "confirm_id": entry["id"],
    }
    if entry.get("privacy"):
        record["privacy"] = True
    _append_inbox_record(record)
    return synth_id


def confirm_resolve(code, action, sender_id=None, now=None,
                    wake=True):
    """按口令确认/取消。action=confirm|cancel。
    返回 dict 含 reply_text (供快捷秒回)。重复确认幂等:
    已解决的口令只回状态不重复执行。"""
    now = now or time.time()
    code = str(code or "").strip()
    if sender_id and str(sender_id) not in allowed_senders():
        return {"ok": False, "error": "not_whitelisted",
                "reply_text": "主人，这个口令我不认。"}
    outcome = {}

    def fn(data):
        items = data.setdefault("items", [])
        _confirm_expire_locked(items, now)
        target = None
        resolved = None
        for e in items:
            if e.get("code") != code:
                continue
            if e.get("status") == "pending":
                target = e
            elif resolved is None or \
                    (e.get("resolved_at") or 0) > \
                    (resolved.get("resolved_at") or 0):
                resolved = e
        if target is None:
            outcome["resolved"] = dict(resolved) if resolved else None
            return None, True
        target["status"] = ("confirmed" if action == "confirm"
                            else "cancelled")
        target["resolved_at"] = int(now)
        target["resolved_by"] = _mask_sender_id(sender_id) \
            if sender_id else "local-cli"
        outcome["entry"] = dict(target)
        return dict(target), True
    entry = _confirmations_locked(fn)
    if entry is None:
        resolved = outcome.get("resolved")
        if resolved:
            def _clear_notice(data, cid=resolved.get("id")):
                for x in data.get("items") or []:
                    if x.get("id") == cid:
                        x["notice_pending"] = False
                return None, True
            _confirmations_locked(_clear_notice)
            status_cn = {"confirmed": "已确认、正在执行",
                         "executed": "已确认并执行完",
                         "cancelled": "已取消",
                         "expired": "已超时取消、没有执行"}.get(
                             resolved.get("status"),
                             resolved.get("status"))
            return {"ok": True, "already_resolved": True,
                    "id": resolved.get("id"),
                    "status": resolved.get("status"),
                    "reply_text": (f"主人，这件确认{status_cn}："
                                   f"{resolved.get('summary')}\n"
                                   "不会重复执行。")}
        return {"ok": False, "error": "code_not_found",
                "reply_text": ("主人，这个口令对不上待确认事项"
                               "（可能已超时或口令有误）。"
                               "发 `待确认` 看当前待确认清单。")}
    if action == "cancel":
        log(f"confirm: cancelled id={entry['id']}")
        return {"ok": True, "id": entry["id"], "status": "cancelled",
                "reply_text": (f"主人，已取消、不会执行："
                               f"{entry.get('summary')}")}
    synth_id = None
    if wake:
        try:
            synth_id = _confirm_wake_worker(entry, sender_id)
        except Exception as e:
            log(f"confirm: wake worker failed id={entry['id']} err={e}")
    log(f"confirm: confirmed id={entry['id']} synth={synth_id}")
    return {"ok": True, "id": entry["id"], "status": "confirmed",
            "synthetic_message_id": synth_id,
            "reply_text": (f"主人，已确认，马上执行："
                           f"{entry.get('summary')}\n"
                           "办完我再告诉你结果。")}


def confirm_done(confirm_id, now=None):
    now = now or time.time()

    def fn(data):
        for e in data.get("items") or []:
            if e.get("id") == confirm_id:
                if e.get("status") == "confirmed":
                    e["status"] = "executed"
                    e["executed_at"] = int(now)
                    return dict(e), True
                return dict(e), False
        return None, False
    entry = _confirmations_locked(fn)
    if entry is None:
        return {"ok": False, "error": "确认 id 不存在"}
    return {"ok": True, "id": entry["id"], "status": entry["status"]}


def _any_pending_confirm(now=None):
    """裸「取消」是否命中: 统一待确认或旧确认流 (死信/重试/删文件)。"""
    now = now or time.time()
    if confirm_list(now=now):
        return True
    legacy = load_json(PENDING_CONFIRM_FILE) or {}
    if any(isinstance(v, dict) and now <= (v.get("expires_at") or 0)
           for v in legacy.values()):
        return True
    delete = load_json(DELETE_PENDING_FILE) or {}
    return bool(delete.get("name") and
                now - (delete.get("created_at") or 0) <= 600)


def _quick_pending_confirm_text(now=None):
    now = now or time.time()
    rows = confirm_list(now=now)
    if not rows:
        return "主人，现在没有待确认事项。"
    lines = [f"主人，待确认事项有 {len(rows)} 件："]
    for n, e in enumerate(rows, 1):
        left = max(0, int((e.get("expires_at") or now) - now))
        lines.append(
            f"{n}. {e.get('summary')}\n"
            f"   回 `确认 {e.get('code')}` 执行 / "
            f"`取消 {e.get('code')}` 放弃（剩约 {left // 60} 分钟）")
    return "\n\n".join(lines)


def _quick_confirm_resolve_text(action, code, from_user=None):
    return confirm_resolve(code, action,
                           sender_id=from_user)["reply_text"]


def _quick_cancel_confirm_text(from_user=None, now=None):
    """裸「取消」: 统一待确认优先 (一条直接取消, 多条要口令),
    否则清旧确认流 (死信重放/任务重试/删文件)。"""
    now = now or time.time()
    rows = confirm_list(now=now)
    if len(rows) == 1:
        return confirm_resolve(rows[0]["code"], "cancel",
                               sender_id=from_user,
                               now=now)["reply_text"]
    if len(rows) > 1:
        return ("主人，待确认有多件，怕取消错，"
                "请带口令回『取消 口令』：\n\n"
                + _quick_pending_confirm_text(now=now))
    legacy = load_json(PENDING_CONFIRM_FILE) or {}
    live = {k: v for k, v in legacy.items()
            if isinstance(v, dict)
            and now <= (v.get("expires_at") or 0)}
    if live:
        save_json(PENDING_CONFIRM_FILE, {}, mode=0o600)
        names = {"dead_letter_replay": "死信重放",
                 "task_retry": "任务重试"}
        what = "、".join(names.get(k, k) for k in live)
        return f"主人，已取消待确认的{what}，不会执行。"
    delete = load_json(DELETE_PENDING_FILE) or {}
    if delete.get("name"):
        save_json(DELETE_PENDING_FILE, {}, mode=0o600)
        return (f"主人，已取消删除『{delete.get('name')}』，"
                "文件不会动。")
    return "主人，现在没有待确认事项，不用取消。"


def cmd_confirm(action, args):
    if any(a in ("--help", "-h", "help") for a in args):
        print("用法:\n"
              "  confirm-request [--kind 类型] [--ttl 秒] -"
              "  (摘要走 stdin, 细节可选第二段以 --- 分隔)\n"
              "  confirm-list\n"
              "  confirm-resolve <口令> confirm|cancel\n"
              "  confirm-done <确认id>")
        return 0
    if action == "request":
        kind, ttl, rest = "generic", None, []
        i = 0
        while i < len(args):
            if args[i] == "--kind" and i + 1 < len(args):
                kind = args[i + 1]; i += 2
            elif args[i].startswith("--kind="):
                kind = args[i].split("=", 1)[1]; i += 1
            elif args[i] == "--ttl" and i + 1 < len(args):
                ttl = int(args[i + 1]); i += 2
            elif args[i].startswith("--ttl="):
                ttl = int(args[i].split("=", 1)[1]); i += 1
            else:
                rest.append(args[i]); i += 1
        raw = sys.stdin.read() if (not rest or "-" in rest) \
            else " ".join(rest)
        summary, sep, detail = raw.partition("\n---\n")
        result = confirm_request(kind, summary.strip(),
                                 detail=detail.strip() or None,
                                 ttl=ttl)
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result.get("ok") else 1
    if action == "list":
        rows = confirm_list()
        print(json.dumps({
            "ok": True, "summary": confirmations_summary(),
            "pending": [{k: e.get(k) for k in
                         ("id", "kind", "summary", "code", "status",
                          "created_at", "expires_at")}
                        for e in rows]}, ensure_ascii=False))
        return 0
    if action == "resolve":
        if len(args) < 2 or args[1] not in ("confirm", "cancel"):
            print(json.dumps({"ok": False,
                              "error": "用法: confirm-resolve "
                                       "<口令> confirm|cancel"},
                             ensure_ascii=False))
            return 1
        result = confirm_resolve(args[0], args[1])
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result.get("ok") else 1
    if action == "done":
        if not args:
            print(json.dumps({"ok": False,
                              "error": "用法: confirm-done <确认id>"},
                             ensure_ascii=False))
            return 1
        result = confirm_done(args[0])
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result.get("ok") else 1
    print(json.dumps({"ok": False, "error": f"unknown: {action}"},
                     ensure_ascii=False))
    return 1


def cmd_wait_next(args):
    """守候机制 (warm-wait): 回复完一批后轮询 inbox 等下一批。
    有未处理新消息输出 NEW_MESSAGES (worker 立即 claim-pending 继续,
    原子认领/单线排队/发送去重照常, 不重复回复); 空闲满 --idle 秒
    输出 IDLE_TIMEOUT; 总时长达 --cap 秒输出 TOTAL_CAP。安静结束
    均退出码 0。普通聊天启用, 长任务/夜间可跳过 (hook 指令约定)。"""
    idle = 90.0
    cap = 600.0
    for arg in args:
        if arg.startswith("--idle="):
            idle = max(0.0, float(arg.split("=", 1)[1]))
        elif arg.startswith("--idle"):
            pass
        elif arg.startswith("--cap="):
            cap = max(0.0, float(arg.split("=", 1)[1]))
    # 兼容 "--idle 90" 空格写法
    for i, arg in enumerate(args[:-1]):
        if arg == "--idle":
            idle = max(0.0, float(args[i + 1]))
        elif arg == "--cap":
            cap = max(0.0, float(args[i + 1]))
    started = time.time()
    deadline = started + min(idle, cap) if cap else started + idle
    hard_deadline = started + cap if cap else deadline
    while True:
        ids = _unprocessed_ids()
        if ids:
            print(json.dumps({"status": "NEW_MESSAGES",
                              "unprocessed": len(ids),
                              "waited_seconds": round(time.time() - started, 1)},
                             ensure_ascii=False))
            return 0
        now = time.time()
        if now >= hard_deadline and cap and cap <= idle:
            print(json.dumps({"status": "TOTAL_CAP",
                              "waited_seconds": round(now - started, 1)},
                             ensure_ascii=False))
            return 0
        if now >= deadline:
            status = "TOTAL_CAP" if cap and now >= hard_deadline \
                else "IDLE_TIMEOUT"
            print(json.dumps({"status": status,
                              "waited_seconds": round(now - started, 1)},
                             ensure_ascii=False))
            return 0
        time.sleep(min(1.0, max(0.05, deadline - now)))


def cmd_status():
    c = creds()
    state = load_json(STATE_FILE) or {}
    inbox_count = 0
    if os.path.exists(INBOX_FILE):
        with open(INBOX_FILE, encoding="utf-8") as f:
            inbox_count = sum(1 for line in f if line.strip())
    outbox_count = 0
    if os.path.exists(OUTBOX_FILE):
        with open(OUTBOX_FILE, encoding="utf-8") as f:
            outbox_count = sum(1 for line in f if line.strip())
    try:
        active = task_list()
    except Exception:
        active = []
    print(json.dumps({
        "bound": bool(c and c.get("bot_token")),
        "ilink_user_id": (c or {}).get("ilink_user_id"),
        "token_stale": state.get("token_stale", False),
        "inbox_messages": inbox_count,
        "outbox_messages": outbox_count,
        "active_tasks": active,
        "health": collect_health(with_probe=True),
    }, ensure_ascii=False))
    return 0


def cmd_cleanup(args):
    """优化 7: 手动清理 (--dry-run 只预览)。poll 也会每 24 小时自动跑。"""
    summary = run_cleanup(dry_run="--dry-run" in args)
    print(json.dumps({"ok": True, **summary}, ensure_ascii=False))
    return 0


def cmd_health():
    """优化 8: 健康指标 (含 getconfig 活探针, 5 分钟缓存限频)。
    down 时退出码 1, 方便守护脚本判断。"""
    health = collect_health(with_probe=True)
    print(json.dumps(health, ensure_ascii=False))
    return 1 if health["status"] == "down" else 0


def _parse_waiting_until(value):
    """--waiting-until 值: epoch 秒或 HH:MM (Asia/Shanghai, 已过则
    视为明天同一时刻)。解析不了返回 None (退化为普通任务)。"""
    value = str(value or "").strip()
    if value.isdigit():
        return int(value)
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", value)
    if not m:
        return None
    now = time.time()
    dt = datetime.fromtimestamp(now, SHANGHAI_TZ).replace(
        hour=int(m.group(1)), minute=int(m.group(2)),
        second=0, microsecond=0)
    ts = dt.timestamp()
    return int(ts if ts > now else ts + 86400)


def cmd_task(action, args):
    """长任务登记 (优化 2): start/update/done/list。"""
    if action == "list":
        print(json.dumps({"tasks": task_list(include_done="--all" in args),
                          "failed": failed_task_list()},
                         ensure_ascii=False))
        return 0
    if action == "cancel" and not args:
        task = task_cancel()
        print(json.dumps({"ok": bool(task), "task": task,
                          "note": "只取消任务, 不停服务"},
                         ensure_ascii=False))
        return 0 if task else 1
    if not args:
        print(json.dumps({"ok": False, "error": "missing message_id"},
                         ensure_ascii=False))
        return 1
    message_id = args[0]
    # task-update 可带 --percent N --stage S --notify
    percent = stage = None
    notify = "--notify" in args
    waiting_until = None
    no_heartbeat = False
    rest_parts = []
    i = 1
    while i < len(args):
        a = args[i]
        if a == "--percent" and i + 1 < len(args):
            percent = int(args[i + 1]); i += 2
        elif a.startswith("--percent="):
            percent = int(a.split("=", 1)[1]); i += 1
        elif a == "--stage" and i + 1 < len(args):
            stage = args[i + 1]; i += 2
        elif a.startswith("--stage="):
            stage = a.split("=", 1)[1]; i += 1
        elif a == "--notify":
            i += 1
        elif a == "--no-heartbeat" or a == "--waiting":
            no_heartbeat = True; i += 1
        elif a == "--waiting-until" and i + 1 < len(args):
            waiting_until = _parse_waiting_until(args[i + 1]); i += 2
        elif a.startswith("--waiting-until="):
            waiting_until = _parse_waiting_until(
                a.split("=", 1)[1]); i += 1
        else:
            rest_parts.append(a); i += 1
    rest = " ".join(rest_parts).strip()
    if action == "status" or action == "check-cancel":
        task = task_status(message_id)
        cancelled = bool(task and task.get("status") == "cancelled")
        print(json.dumps({"ok": bool(task), "task": task,
                          "cancelled": cancelled}, ensure_ascii=False))
        if not task:
            return 1
        return 3 if (action == "check-cancel" and cancelled) else 0
    if action == "supplements":
        rows = task_supplements(message_id, peek="--peek" in args)
        print(json.dumps({"ok": True, "supplements": rows},
                         ensure_ascii=False))
        return 0
    if action == "supplement":
        task = task_add_supplement(message_id, rest)
        print(json.dumps({"ok": bool(task), "task": task},
                         ensure_ascii=False))
        return 0 if task else 1
    if action == "retry":
        result = execute_task_retry(message_id)
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result.get("ok") else 1
    if action == "start":
        if not rest:
            print(json.dumps({"ok": False, "error": "missing description"},
                             ensure_ascii=False))
            return 1
        task = task_start(message_id, rest,
                          waiting_until=waiting_until,
                          no_heartbeat=no_heartbeat)
    elif action == "update":
        task = task_update(message_id, rest or "处理中",
                           percent=percent, stage=stage, notify=notify)
    elif action == "fail":
        task = task_fail(message_id, rest or "未知失败")
    elif action == "cancel":
        task = task_cancel(message_id)
    elif action == "done":
        task = task_done(message_id, rest)
    else:
        print(json.dumps({"ok": False, "error": f"unknown task action {action}"},
                         ensure_ascii=False))
        return 1
    if task is None:
        print(json.dumps({"ok": False, "error": "task not found",
                          "message_id": message_id}, ensure_ascii=False))
        return 1
    print(json.dumps({"ok": True, "task": task}, ensure_ascii=False))
    return 0


CLAIM_STALE_SECONDS = 300  # 认领超过 5 分钟视为失效可接管 (2026-12-14: 安全拦截后 worker 静默退出, 600s 占批次太久)
QUEUE_WAIT_SECONDS = 240   # 单线排队最长等待 (2026-12-14: 900s 会让重唤醒 worker 一起堵死)


def claim_ids(ids):
    """原子认领消息, 防多个 worker 重复处理同一条。返回成功认领的 id 列表。"""
    os.makedirs(CLAIMS_DIR, mode=0o700, exist_ok=True)
    claimed = []
    for mid in ids:
        path = os.path.join(CLAIMS_DIR, str(mid))
        try:
            os.mkdir(path)
            claimed.append(str(mid))
        except FileExistsError:
            try:
                if time.time() - os.path.getmtime(path) > CLAIM_STALE_SECONDS:
                    os.utime(path, None)
                    claimed.append(str(mid))
            except OSError:
                pass
    return claimed


def cmd_claim(ids):
    print(json.dumps({"claimed": claim_ids(ids)}, ensure_ascii=False))
    return 0


# ---------- 单线排队 (2026-12-12 提速第一档) ----------
# 上一批普通回复还没发完时, 新唤醒的 worker 在 claim-pending 里排队等它
# 发完, 再把排队期间到的消息整批认领, 避免两个回复并发交错、顺序错乱。
# 例外: 上一批已登记长任务 (task-start) 时不挡路——主人追问进度要能及时
# 回, 不能等长任务做完。每条消息只处理一次仍靠原子认领 (claim_ids 的
# mkdir) + processed.log + 发送去重三重保证, 本节只管先后顺序。
# 批次在最终回复发送成功 (send 带 --message-id) 时释放; worker 中途死掉
# 的批次超过 CLAIM_STALE_SECONDS 自动失效, 排队者超时也会放行, 不滞留。

def _active_batches_locked(fn):
    """在文件锁内读-改-写 active-batches.json。fn(entries) 返回
    (result, changed), entries 是 list, 原地修改。"""
    lock_path = ACTIVE_BATCHES_FILE + ".lock"
    fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        entries = load_json(ACTIVE_BATCHES_FILE) or []
        if not isinstance(entries, list):
            entries = []
        result, changed = fn(entries)
        if changed:
            save_json(ACTIVE_BATCHES_FILE, entries, mode=0o600)
        return result
    finally:
        os.close(fd)


def _has_active_task(message_ids):
    if not message_ids:
        return False
    try:
        active = {str(t.get("message_id")) for t in task_list()}
    except Exception:
        return False
    return any(str(mid) in active for mid in message_ids)


def _prune_active_batches(entries, now=None):
    """原地清掉已完成 (消息都已 processed) 或失效的批次, 返回是否有删。"""
    now = time.time() if now is None else now
    processed = _processed_ids()
    kept = []
    for e in entries:
        ids = [str(x) for x in (e.get("message_ids") or [])]
        age = now - float(e.get("claimed_at") or 0)
        if ids and all(mid in processed for mid in ids):
            continue
        if age > CLAIM_STALE_SECONDS and not _has_active_task(ids):
            continue
        kept.append(e)
    changed = len(kept) != len(entries)
    entries[:] = kept
    return changed


def _wait_and_reserve_active_batch(queue_wait=QUEUE_WAIT_SECONDS):
    """等上一批普通回复完成, 然后登记本批占位。返回
    (token, waited_seconds, bypassed_long_task, queue_timeout)。"""
    token = f"{os.getpid()}-{time.time_ns()}"
    started = time.time()
    deadline = started + max(0.0, queue_wait)
    while True:
        def fn(entries):
            changed = _prune_active_batches(entries)
            blocking = [e for e in entries
                        if not _has_active_task(e.get("message_ids") or [])]
            if blocking and time.time() < deadline:
                return ("wait", bool(entries)), changed
            bypassed = bool(entries) and not blocking
            entries.append({"token": token, "message_ids": [],
                            "claimed_at": time.time()})
            return ("reserved", bypassed), True
        state, bypassed = _active_batches_locked(fn)
        if state == "reserved":
            return token, round(time.time() - started, 1), bypassed, \
                time.time() >= deadline and queue_wait > 0
        time.sleep(0.5)


def _active_batch_set_ids(token, message_ids):
    """认领完成后把消息 id 写进本批占位; 没认领到就直接释放占位。"""
    def fn(entries):
        if not message_ids:
            kept = [e for e in entries if e.get("token") != token]
            changed = len(kept) != len(entries)
            entries[:] = kept
            return None, changed
        for e in entries:
            if e.get("token") == token:
                e["message_ids"] = [str(x) for x in message_ids]
                e["claimed_at"] = time.time()
                return None, True
        entries.append({"token": token,
                        "message_ids": [str(x) for x in message_ids],
                        "claimed_at": time.time()})
        return None, True
    try:
        _active_batches_locked(fn)
    except Exception as e:
        log(f"active-batch set-ids failed err={e}")


def _active_batch_release(message_ids):
    """最终回复发送成功后释放包含这些消息的批次, 放行排队者。"""
    if not message_ids:
        return
    ids = {str(x) for x in message_ids}

    def fn(entries):
        kept = [e for e in entries
                if not ids.intersection(
                    str(x) for x in (e.get("message_ids") or []))]
        changed = len(kept) != len(entries)
        entries[:] = kept
        return None, changed
    try:
        _active_batches_locked(fn)
    except Exception as e:
        log(f"active-batch release failed err={e}")


# ---------- 连发合并 (优化 5) + 一步认领 (优化 4) ----------

SETTLE_SECONDS = 0.2           # 单条完整的话 / 已连发续等: 等最新一条满这么久 (2026-12-12 提速第一档: 1->0.2 秒)
SETTLE_UNFINISHED_SECONDS = 2.5  # 明显没说完时: 等满这么久给主人补完 (第一档: 6->2.5 秒)
SETTLE_MAX_WAIT = 4            # 已连发两条以上时总等待封顶, 不能让主人干等 (第一档: 8->4 秒)

# 短但本身就是完整回复的词, 不按「短碎片没说完」处理, 免得白等。
_COMPLETE_SHORT = {
    "改", "好", "嗯", "哦", "对", "行", "是", "停", "早", "不要", "不用",
    "可以", "继续", "好了", "好啦", "谢谢", "收到", "明白", "知道了",
    "为什么", "怎么了", "真的吗", "哈哈", "哈哈哈", "在吗", "你好",
    "晚安", "拜拜", "做吧", "开始", "取消", "算了", "没事", "好的",
    "做", "修", "发送", "就这样", "可以了",
}
_UNFINISHED_ENDINGS = (
    "，", ",", "、", "：", ":", "；", ";", "…", "...", "（", "(", "【",
    "《", "“", "‘", "/", "\\", "-", "—",
    "等下", "等一下", "等会儿", "还有", "然后", "另外", "就是", "那个",
    "怎么说", "我想想", "先别", "别急", "听我说", "比如", "因为", "所以",
    "但是", "不过", "而且", "或者", "还是", "如果",
)


def _looks_unfinished(record):
    """最新一条是否明显没说完 (自适应等待: 没说完才等满 2.5 秒)。

    只发附件没配文字、空文本、结尾是逗号/连接词、或短碎片都算没说完;
    短但完整的回复 (「改」「好」「继续」等) 和正常完整句不算。"""
    text = str(record.get("text") or "").strip()
    if text.startswith("[语音转文字]"):
        text = text[len("[语音转文字]"):].strip()
    # 去掉桥接加的附件标注行, 只看主人真正打的字。
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line in ("[图片]", "[文件]", "[视频]", "[语音消息，无转文字]"):
            continue
        if line.startswith(("[附件已保存到本地:", "[附件下载失败:",
                             "[快捷指令")):
            continue
        lines.append(line)
    clean = "\n".join(lines).strip()
    if not clean:
        return True  # 只发了附件/空消息, 多半还有下一句要补
    if clean in _COMPLETE_SHORT:
        return False
    if clean.endswith(_UNFINISHED_ENDINGS):
        return True
    if len(clean) <= 3 and not clean.endswith(("？", "?", "。", "！", "!")):
        return True  # 短碎片, 可能还没打完
    return False


def _settle_plan(records, settle_seconds, unfinished_seconds, max_wait):
    """按当前批次算 (等最新一条满几秒, 总等待封顶, 原因)。"""
    if len(records) >= 2:
        return settle_seconds, max_wait, "multi"
    if records and _looks_unfinished(records[-1]):
        return unfinished_seconds, max(max_wait, unfinished_seconds), "unfinished"
    return settle_seconds, max_wait, "complete"


def _is_claimable(message_id):
    path = os.path.join(CLAIMS_DIR, str(message_id))
    try:
        return time.time() - os.path.getmtime(path) > CLAIM_STALE_SECONDS
    except OSError:
        return True  # 没人认领


def pending_records():
    """未处理且没被别的 worker 认领的消息记录, 按发送时间排序。"""
    done = set()
    try:
        with open(PROCESSED_FILE, encoding="utf-8") as f:
            done = {line.strip() for line in f if line.strip()}
    except OSError:
        pass
    # 第三轮第三梯队 35: 已处理隐私消息的原文暂存立即清除
    privacy_purge_processed(done)
    privacy_full = privacy_load()
    records = []
    try:
        with open(INBOX_FILE, encoding="utf-8") as f:
            lines = f.readlines()
    except OSError:
        return records
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            record = json.loads(line)
        except ValueError:
            continue
        mid = str(record.get("message_id"))
        if mid in done or not _is_claimable(mid):
            continue
        if record.get("privacy") and mid in privacy_full:
            # 认领时把暂存原文合并回来给 worker 处理, 流水仍是占位
            merged = dict(record)
            merged.update(privacy_full[mid])
            merged["privacy"] = True
            record = merged
        records.append(record)
    records.sort(key=lambda r: (r.get("create_time_ms") or 0,
                                r.get("received_at") or 0))
    return records



def _claim_precheck():
    """提速优化 2 (2026-12-12): 回复前检查合并进 claim-pending 一次返回,
    worker 不再分别跑 settings/remind-due/daily-stats 三轮工具调用。
    隐私模式下不带到期提醒与晨报 (顺延到隐私关后, 见 hook 隐私段);
    晨报只在 summary_due 当天第一条普通消息才算全量统计, 平时只回
    summary_due=false 免得白读流水。出错时回 error, worker 回退逐项查。"""
    try:
        settings = load_settings()
        privacy = bool(settings.get("privacy_mode"))
        out_settings = {
            "voice_reply": bool(settings.get("voice_reply")),
            "reply_style": settings.get("reply_style", "normal"),
            "quiet_now": is_quiet_now(quiet_hours=settings["quiet_hours"]),
            "privacy_mode": privacy,
        }
        if privacy:
            return {"settings": out_settings, "due": [],
                    "daily": {"summary_due": False,
                              "suppressed": "privacy"}}
        due = [_reminder_public(i) for i in remind_due_list()]
        if settings.get("last_daily_summary_date") != \
                _shanghai_date().isoformat():
            daily = daily_stats()
        else:
            daily = {"summary_due": False}
        return {"settings": out_settings, "due": due, "daily": daily}
    except Exception as e:  # 预检失败不能挡认领, worker 回退逐项查
        return {"error": str(e)}


# ---------- claim 输出脱敏 (2026-12-14 可靠性升级) ----------
# 根因: claim-pending 原样输出 inbox 记录, 含 context_token (长 base64
# 凭证形态) 与 from_user_id, 多次触发系统安全检查, worker 静默退出、
# 认领占批次、消息积压漏回。修复: 输出只给脱敏结构, 回复用
# reply:<message_id> 引用, bridge 内部解析 token, 永不进 worker 上下文。

def _public_message(rec):
    """inbox 记录 -> worker 可见脱敏版 (去 context_token/from_user_id)。"""
    out = {k: v for k, v in rec.items()
           if k not in ("context_token", "from_user_id")}
    mid = str(rec.get("message_id") or "")
    out["reply_ref"] = f"reply:{mid}" if mid else "reply:latest"
    out["source"] = ("bridge_synthetic" if rec.get("worker_command")
                     or mid.startswith(("confirm-", "retry-"))
                     else "wechat_user")
    return out


def resolve_reply_ref(arg):
    """send/typing/媒体的第一个参数解析: reply:<message_id> 从 inbox
    内部查 context_token; reply:latest/空 用最近存档; 旧式原始 token
    仍兼容 (存量调用)。查不到回退最近存档, 再不行返回原样。"""
    if not arg or arg == "reply:latest":
        ctx = load_last_context() or {}
        return ctx.get("context_token") or arg
    if isinstance(arg, str) and arg.startswith("reply:"):
        mid = arg[len("reply:"):]
        for rec in reversed(_inbox_records()):
            if str(rec.get("message_id")) == mid and rec.get("context_token"):
                return rec["context_token"]
        ctx = load_last_context() or {}
        return ctx.get("context_token") or arg
    return arg


def claim_release_stale(now=None):
    """poll 自愈清扫: 认领超 CLAIM_STALE_SECONDS 且未 processed 的,
    释放认领目录+活跃批次, 让 hook 重唤醒 (180s) 的新 worker 能接管;
    积压超 5 分钟主动推微信一句说明 (同批只推一次, 状态存 alert-state
    旁的 backlog-notice.json)。返回释放条数。"""
    now = now or time.time()
    processed = _processed_ids()
    released = []
    unprocessed = []
    for rec in _inbox_records():
        mid = str(rec.get("message_id") or "")
        if not mid or mid in processed:
            continue
        unprocessed.append(rec)
        claim = os.path.join(CLAIMS_DIR, mid)
        try:
            if now - os.path.getmtime(claim) > CLAIM_STALE_SECONDS:
                os.rmdir(claim)
                released.append(mid)
        except OSError:
            pass
    if released:
        try:
            _active_batch_release(released)
        except Exception:
            pass
        log(f"claim: released {len(released)} stale claims for rewake")
    # 积压超 5 分钟主动说明 (夜间抑制, 同批指纹只推一次)
    if unprocessed:
        oldest = min((r.get("received_at") or now) for r in unprocessed)
        if now - oldest > BACKLOG_ALERT_SECONDS and not is_quiet_now():
            import hashlib as _hl
            fp = _hl.sha256(",".join(sorted(
                str(r.get("message_id")) for r in unprocessed)
            ).encode()).hexdigest()[:16]
            notice_file = os.path.join(HERE, "backlog-notice.json")
            state = load_json(notice_file) or {}
            if state.get("fingerprint") != fp:
                try:
                    r = proactive_send(
                        f"主人，微信有 {len(unprocessed)} 条消息处理卡住了，"
                        "我正在自动恢复重试，不用你提醒；恢复后马上回复。",
                        source="backlog-notice")
                    if r.get("ok"):
                        save_json(notice_file,
                                  {"fingerprint": fp, "at": int(now)},
                                  mode=0o600)
                except Exception as e:
                    log(f"backlog notice failed err={e}")
    return len(released)



def claim_pending(settle_seconds=SETTLE_SECONDS, max_wait=SETTLE_MAX_WAIT,
                  unfinished_seconds=SETTLE_UNFINISHED_SECONDS,
                  queue_wait=QUEUE_WAIT_SECONDS):
    """整批认领当前未处理消息 (优化 5 连发合并, 自适应等待)。

    先单线排队 (提速第一档): 上一批普通回复没发完就等它发完, 排队期间
    到的消息随后整批认领; 上一批是已登记长任务则不挡路。主人连发几条时
    (比如先发视频再补一句要求), 整批认领、连起来理解、只回一次。等待按
    批次自适应 (见 _settle_plan): 单条完整只等最新一条满 settle_seconds
    (0.2 秒), 明显没说完等满 unfinished_seconds (2.5 秒), 已连发两条
    以上每来一条只续等 settle_seconds 且总等待封顶 max_wait (4 秒)。
    每轮重算计划: 单条没说完等的过程中来了第二条, 立刻转入连发规则封顶。
    消息已经等了一阵 (hook 轮询+worker 启动) 的不额外等待。认领仍是
    原子的, 别的 worker 同时跑也只会有一批拿到同一条。"""
    token, queued_wait, bypassed, queue_timeout = \
        _wait_and_reserve_active_batch(queue_wait)
    try:
        started = time.time()
        records = pending_records()
        settle_applied, reason = settle_seconds, "complete"
        while records:
            settle_applied, cap, reason = _settle_plan(
                records, settle_seconds, unfinished_seconds, max_wait)
            newest = max((r.get("received_at") or 0) for r in records)
            age = time.time() - newest if newest else settle_applied
            waited = time.time() - started
            if age >= settle_applied or waited >= cap:
                break
            time.sleep(min(settle_applied - age, cap - waited, 0.1))
            records = pending_records()
        claimed = claim_ids([r.get("message_id") for r in records])
        claimed_set = set(claimed)
        messages = [r for r in records
                    if str(r.get("message_id")) in claimed_set]
        # 首响优化: 认领成功立即刷新「正在输入中」, worker 冷启动+
        # 思考期间主人能看到在处理; 失败只记日志不影响认领。
        if messages:
            try:
                _c = creds()
                _last = messages[-1]
                if _c and _c.get("bot_token"):
                    send_typing(_c["bot_token"], api_base(_c),
                                _last.get("from_user_id")
                                or _c.get("ilink_user_id"),
                                _last.get("context_token"), 1)
            except Exception as e:
                log(f"claim: typing refresh failed err={e}")
        _active_batch_set_ids(token, claimed)
        try:
            _active = task_list()
        except Exception:
            _active = []
        return {"claimed": claimed,
                "messages": [_public_message(m) for m in messages],
                "reply_hint": "回复用 bridge.py send reply:<最新message_id> - "
                              "(--message-id 带全部认领id); 不要读 inbox 原文",
                "active_tasks": _active,
                "supplements_unread": [
                    {"task_message_id": t.get("message_id"),
                     "text": x.get("text")}
                    for t in _active for x in t.get("supplements") or []
                    if not x.get("read")],
                "waited_seconds": round(time.time() - started, 1),
                "queued_wait_seconds": queued_wait,
                "queue_bypass_long_task": bypassed,
                "queue_timeout": queue_timeout,
                "settle_seconds_applied": settle_applied,
                "settle_reason": reason if records else "empty",
                "precheck": _claim_precheck() if claimed else None}
    except Exception:
        _active_batch_set_ids(token, [])
        raise


def cmd_claim_pending(args):
    settle = SETTLE_SECONDS
    unfinished = SETTLE_UNFINISHED_SECONDS
    max_wait = SETTLE_MAX_WAIT
    queue_wait = QUEUE_WAIT_SECONDS
    for arg in args:
        if arg.startswith("--settle="):
            settle = max(0.0, float(arg.split("=", 1)[1]))
        elif arg.startswith("--unfinished-settle="):
            unfinished = max(0.0, float(arg.split("=", 1)[1]))
        elif arg.startswith("--max-wait="):
            max_wait = max(0.0, float(arg.split("=", 1)[1]))
        elif arg.startswith("--queue-wait="):
            queue_wait = max(0.0, float(arg.split("=", 1)[1]))
    print(json.dumps(claim_pending(settle, max_wait, unfinished,
                                   queue_wait=queue_wait),
                     ensure_ascii=False))
    return 0


# ---------- 记忆相通 (优化 9) ----------

def _inbox_records():
    records = []
    try:
        with open(INBOX_FILE, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    records.append(json.loads(line))
                except ValueError:
                    continue
    except OSError:
        pass
    records.sort(key=lambda r: (r.get("create_time_ms") or 0,
                                r.get("received_at") or 0))
    return records


def memory_status():
    """整理水位之后还有多少已处理微信消息没被蒸馏进账号记忆。"""
    state = load_json(MEMORY_STATE_FILE) or {}
    watermark_id = state.get("last_consolidated_message_id")
    watermark_at = state.get("last_consolidated_received_at") or 0
    # 第三轮第三梯队 35: 隐私占位记录不进记忆整理 (内容本就不在流水)
    records = [r for r in _inbox_records() if not r.get("privacy")]
    done = _processed_ids()
    processed = [r for r in records
                 if str(r.get("message_id")) in done]
    if watermark_id:
        ids = [str(r.get("message_id")) for r in processed]
        if str(watermark_id) in ids:
            pending = processed[ids.index(str(watermark_id)) + 1:]
        else:  # 水位那条已被 cleanup 清掉, 退回按时间比
            pending = [r for r in processed
                       if (r.get("received_at") or 0) > watermark_at]
    else:
        pending = processed

    def _size(path):
        try:
            return os.path.getsize(path)
        except OSError:
            return None

    daily = []
    try:
        daily = sorted(f for f in os.listdir(DAILY_MEMORY_DIR)
                       if f.endswith(".md") and f[:4].isdigit())
    except OSError:
        pass
    return {
        "policy": MEMORY_POLICY_FILE,
        "policy_exists": os.path.exists(MEMORY_POLICY_FILE),
        "shared_memory": ACCOUNT_MEMORY_FILE,
        "shared_memory_bytes": _size(ACCOUNT_MEMORY_FILE),
        "daily_notes": len(daily),
        "latest_daily_note": daily[-1] if daily else None,
        "inbox_total": len(records),
        "processed_total": len(processed),
        "unprocessed": len(records) - len(processed),
        "last_consolidated_message_id": watermark_id,
        "last_consolidated_at": state.get("last_consolidated_at"),
        "last_consolidation_note": state.get("note"),
        "pending_consolidation": len(pending),
        "pending_message_ids": [str(r.get("message_id")) for r in pending],
    }


def cmd_memory_status():
    print(json.dumps(memory_status(), ensure_ascii=False))
    return 0


def cmd_memory_consolidated(args):
    """真整理完才调用: 把水位推进到指定消息 (含), 之后只看新增的。"""
    if not args:
        print(json.dumps({"ok": False, "error": "missing message_id"},
                         ensure_ascii=False))
        return 1
    message_id = str(args[0])
    note = " ".join(args[1:]).strip()
    record = next((r for r in _inbox_records()
                   if str(r.get("message_id")) == message_id), None)
    if record is None:
        print(json.dumps({"ok": False, "error": "message not in inbox",
                          "message_id": message_id}, ensure_ascii=False))
        return 1
    if message_id not in _processed_ids():
        print(json.dumps({"ok": False, "error": "message not processed yet",
                          "message_id": message_id}, ensure_ascii=False))
        return 1
    state = {
        "last_consolidated_message_id": message_id,
        "last_consolidated_received_at": record.get("received_at"),
        "last_consolidated_at": int(time.time()),
        "note": note or None,
    }
    tmp = MEMORY_STATE_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False)
    os.chmod(tmp, 0o600)
    os.replace(tmp, MEMORY_STATE_FILE)
    print(json.dumps({"ok": True, **memory_status()}, ensure_ascii=False))
    return 0



def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    cmd = sys.argv[1]
    if cmd == "claim":
        return cmd_claim(sys.argv[2:])
    if cmd == "claim-pending":
        return cmd_claim_pending(sys.argv[2:])
    if cmd == "mark-processed":
        # 主聊天补办微信事项后回写标记, 防积压/重复回复 (2026-12-14)
        ids = [a for a in sys.argv[2:] if a.strip()]
        for mid in ids:
            mark_processed(mid)
        try:
            _active_batch_release(ids)
        except Exception:
            pass
        print(json.dumps({"ok": True, "marked": ids}, ensure_ascii=False))
        return 0
    if cmd in ("task-start", "task-update", "task-done", "task-list",
               "task-fail", "task-cancel", "task-status",
               "task-check-cancel", "task-supplements",
               "task-supplement", "task-retry"):
        return cmd_task(cmd[len("task-"):], sys.argv[2:])
    if cmd == "qr":
        return cmd_qr()
    if cmd == "bind-wait":
        return cmd_bind_wait(sys.argv[2])
    if cmd == "poll":
        return cmd_poll()
    if cmd == "send":
        args, mids = _extract_message_ids(sys.argv[2:])
        return cmd_send(resolve_reply_ref(args[0]), " ".join(args[1:]) if len(args) > 1 else "-", message_ids=mids)
    if cmd == "typing":
        return cmd_typing(resolve_reply_ref(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else "")
    if cmd in ("send-image", "send-file", "send-video", "send-voice", "send-media"):
        kind = {"send-image": "image", "send-file": "file",
                "send-video": "video", "send-voice": "voice"}.get(cmd)
        caption = " ".join(sys.argv[4:]) if len(sys.argv) > 4 else ""
        return cmd_send_media(resolve_reply_ref(sys.argv[2]), sys.argv[3], caption, kind=kind)
    if cmd == "speak":
        return cmd_speak(resolve_reply_ref(sys.argv[2]),
                         " ".join(sys.argv[3:]) if len(sys.argv) > 3 else "-")
    if cmd == "analyze":
        return cmd_analyze(sys.argv[2])
    if cmd == "settings":
        return cmd_settings()
    if cmd == "game-state":
        return cmd_game_state(sys.argv[2:])
    if cmd == "game-state-set":
        return cmd_game_state_set()
    if cmd == "minutes-state":
        return cmd_minutes_state(sys.argv[2:])
    if cmd == "minutes-pending-save":
        return cmd_minutes_pending_save(sys.argv[2:])
    if cmd == "run-code":
        return cmd_run_code(sys.argv[2:])
    if cmd == "daily-stats":
        return cmd_daily_stats(sys.argv[2:])
    if cmd == "remind-add":
        return cmd_remind_add(sys.argv[2:])
    if cmd == "remind-list":
        return cmd_remind_list(sys.argv[2:])
    if cmd == "remind-due":
        return cmd_remind_due()
    if cmd == "remind-notified":
        return cmd_remind_notified(sys.argv[2:])
    if cmd == "status":
        return cmd_status()
    if cmd == "cleanup":
        return cmd_cleanup(sys.argv[2:])
    if cmd == "health":
        return cmd_health()
    if cmd == "self-check":
        return cmd_self_check(sys.argv[2:])
    if cmd == "usage-insights":
        return cmd_usage_insights(sys.argv[2:])
    if cmd == "memory-status":
        return cmd_memory_status()
    if cmd == "memory-consolidated":
        return cmd_memory_consolidated(sys.argv[2:])
    if cmd == "quota-refresh":
        return cmd_quota_refresh()
    if cmd in ("link-cache-get", "link-cache-put"):
        return cmd_link_cache(cmd[len("link-cache-"):], sys.argv[2:])
    if cmd == "proactive-send":
        return cmd_proactive_send(sys.argv[2:] or ["-"])
    if cmd == "approval-remind":
        return cmd_approval_remind(sys.argv[2:])
    if cmd in ("confirm-request", "confirm-list",
               "confirm-resolve", "confirm-done"):
        return cmd_confirm(cmd[len("confirm-"):], sys.argv[2:])
    if cmd == "wait-next":
        return cmd_wait_next(sys.argv[2:])
    if cmd == "smoke-test":
        return cmd_smoke_test(sys.argv[2:])
    if cmd == "preflight":
        return cmd_preflight(sys.argv[2:])
    if cmd == "alert-check":
        return cmd_alert_check(sys.argv[2:])
    if cmd == "send-ledger-repair":
        return cmd_send_ledger_repair(sys.argv[2:])
    if cmd == "unknown-senders":
        return cmd_unknown_senders(sys.argv[2:])
    if cmd == "doctor":
        return cmd_doctor(sys.argv[2:])
    if cmd == "file-index":
        return cmd_file_index(sys.argv[2:])
    if cmd == "dead-letter":
        print(json.dumps({"ok": True, "summary": dead_letter_summary(),
                          "entries": [
                              {k: e.get(k) for k in
                               ("id", "kind", "source", "reason", "status",
                                "created_at", "summary", "replayable",
                                "error")}
                              for e in dead_letter_list(status=None)]},
                         ensure_ascii=False))
        return 0
    if cmd == "dead-letter-replay":
        if "--confirmed" not in sys.argv[2:]:
            print(json.dumps({"ok": False, "error":
                              "重放须先经用户确认并带 --confirmed"},
                             ensure_ascii=False))
            return 1
        idx = [a for a in sys.argv[2:] if a.isdigit()]
        result = dead_letter_replay(index=int(idx[0]) if idx else None)
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result.get("ok") else 1
    if cmd in ("whitelist-add", "whitelist-remove", "whitelist-list"):
        return cmd_whitelist(cmd[len("whitelist-"):], sys.argv[2:])
    if cmd == "queue-status":
        print(json.dumps(queue_status(), ensure_ascii=False))
        return 0
    print(f"unknown command: {cmd}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
