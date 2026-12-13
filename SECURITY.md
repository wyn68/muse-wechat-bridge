# 安全说明与安装前审查清单

这套桥会长期运行并在本机保存微信登录凭证。安装前请让你的 Muse 按本清单逐项审查，审查通过、主人点头后再部署。

## 审查清单

1. 通读 `bridge/bridge.py` 与 `bridge/video_parse.py`、`bridge/examples/wechat-inbox.sh`：纯 Python/shell，无混淆、无二进制、无远程下载执行、无自更新（更新靠手动拉新版重新审查）。
2. 核对核心外联域名只有腾讯官方两个：
   `grep -rn "https://" bridge/ --include=*.py`
   应只有 `ilinkai.weixin.qq.com`（iLink API）与 `novac2c.cdn.weixin.qq.com`（媒体 CDN）。
   例外（均默认关闭/需主人配置）：`video_parse.py` 的第三方解析兜底（`BRIDGE_VIDEO_FALLBACK=1` 才开，会把公开分享链接发给第三方）；文件床直链（`BRIDGE_FILEBED_HELPER` 配置后才用，域名由主人自己的文件床决定）。
3. 依赖只有 `segno`（二维码渲染）与 `pilk`（语音 SILK 编解码），见 `bridge/requirements.txt`；其余全是 Python 标准库。`ffmpeg` 为可选系统工具（音频转码/视频抽帧），无则相关功能降级报错。
4. 向主人说明：凭证只存本机 `bridge/credentials.json`（0600），绝不外传、不进 git、不发聊天；停用 hook+服务即停收发，删目录即完全卸载。主人点头后再部署。

## 凭证与数据

- `credentials.json`（bot_token 等）、`last-context.json`（最近 context_token）：0600，只在本机。
- 消息流水 `inbox.jsonl`/`outbox.jsonl`、附件 `media/`、引用缓存、发送账本等都在桥目录内；审计日志只记元信息不记正文/token；outbox 不存 context_token 原文（只存哈希前缀）。
- 隐私模式开启时：对话不进流水和记忆、不落盘、附件不登记。
- `.gitignore` 已排除全部运行时数据与凭据；提交前仍应 `git status` 复核。

## 权限与红线

- 只回白名单主人；陌生人消息只登记（`unknown-senders`，不存正文）不回复，绝不在微信里批准新发信人，只能在主聊天经主人确认后改白名单。
- 一个微信号同时只能绑一个 ClawBot 智能体，新绑定会顶掉旧绑定；只绑主人本人账号、一对一自用，不做客服/营销/群发。
- 主动推送克制：仅重要事项，夜间安静时段非紧急不推。
- 发邮件等写操作（可选集成）必须先草稿确认、主人明确同意才执行。

## 卸载

1. 停用 hook `wechat-inbox`（或删除 hook 定义与脚本）。
2. 停 systemd 服务：`systemctl --user disable --now wechat-bridge`（或按部署方式停 poll 进程）。
3. 删除守护/整理等相关定时任务。
4. 删除桥目录（默认 `~/workspace/muse-wechat-bridge/`）即完全卸载，含全部凭证与流水。
   微信侧无服务端解绑接口，停本地程序即停响应；绑定会在服务端自然过期或被新绑定顶掉。
