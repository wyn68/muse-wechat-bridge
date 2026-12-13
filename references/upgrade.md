# 升级 runbook（只换知识层，保登录态）

原则：升级只替换代码与文档（知识层），**绝不覆盖运行时数据**，
这样微信绑定登录态、流水、索引、设置全部保留，不用重新扫码。

## 保留不动（运行时数据，升级时不要删/不要覆盖）

安装目录 `bridge/` 下的这些文件/目录是本机状态，不在仓库里：

- `credentials.json`（登录凭证，0600）——删了就要重新扫码
- `last-context.json`、`cursor.json`、`state.json`、`settings.json`
- `inbox.jsonl`、`outbox.jsonl`、`processed.log`、`claims/`
- `file-index.json`、`quote-cache.json`、`send-ledger.json`、
  `alert-state.json`、`reminders.json`、`habits.json`、`album.json`
  等全部 `*.json` / `*.jsonl` / `*.log` 状态文件
- `media/`、`stickers/`（主人自备素材）、`vendor/`（已装依赖）

仓库 `.gitignore` 已排除以上全部，正常 `git pull` 不会碰它们；
手动拷贝升级时只拷贝下面「替换」清单，不要整目录覆盖。

## 替换（知识层）

- `SKILL.md`、`README.md`、`SECURITY.md`、`skill.yaml`
- `references/`（troubleshooting / upgrade）
- `bridge/bridge.py`、`bridge/video_parse.py`、`bridge/MEMORY_POLICY.md`
- `bridge/hook-features/`、`bridge/examples/`（模板；已部署的
  hook 定义/prompt 若有本地改动，先 diff 再合并，不要盲覆盖）

## 升级步骤

1. 备份：`cp bridge/bridge.py bridge/bridge.py.bak-$(date +%Y%m%d)`
   （以及 hook 定义文件）。
2. 拉新版知识层：`git pull`，或按上面清单拷贝新文件。
3. 依赖有变化时重装：`pip install --target bridge/vendor -r bridge/requirements.txt`
   （requirements 没变可跳过）。
4. 重启 poll 服务使新代码生效（systemd：`systemctl restart wechat-bridge.service`；
   hook 驱动则下一次唤醒自动用新代码）。
5. 验收：`python3 bridge/bridge.py doctor` 必须**零 FAIL**；
   再在微信发一条「状态」确认秒回、发「找文件 测试」确认索引可用。
6. doctor 有 FAIL 或微信没回复：看 `references/troubleshooting.md`，
   或回滚——把备份的 `bridge.py.bak-*` 拷回并重启服务，
   登录态不受影响。

## 注意

- 升级后第一次 `health` 若提示 context_token 临近过期，
  主人在微信发一句任意消息即可刷新，不用重扫。
- 不要从聊天里贴的任意链接下载升级包；只从本仓库正规渠道更新，
  更新前照 SKILL.md「安装前安全审查」快速复核 diff。
