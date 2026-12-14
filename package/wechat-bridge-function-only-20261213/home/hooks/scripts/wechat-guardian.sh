#!/usr/bin/env bash
# 微信桥接守护 (脚本版, 2026-12-14 主人批准替代每 5 分钟唤醒模型的
# guardian cron): 本脚本由 hook 每 60 秒轮询, 内部节流为约每 5 分钟
# 真正检查一次。检查全部是本地脚本动作, 不唤醒模型、不耗额度:
#   1. bridge.py self-check (含安全自动修复与告警防抖推送)
#   2. systemd 服务 wechat-bridge.service 是否 active / unit 是否存在
#   3. state.json 的 token_stale (微信绑定失效)
# 全部正常 -> silent 安静结束。只有发现异常才 wake 唤醒模型处理;
# 同一异常指纹 1 小时内不重复唤醒 (防刷屏烧额度), 异常消失后指纹
# 清零, 再次出现会立即唤醒。
set -euo pipefail
source "$HATCH_HOOK_RUNTIME"

STATE="$HOME/hooks/state/wechat-guardian.state.json"

IFS=$'\t' read -r ACTION REASON PAYLOAD <<<"$(python3 - "$STATE" <<'PY'
import hashlib, json, os, subprocess, sys, time

state_path = sys.argv[1]
now = int(time.time())
CHECK_INTERVAL = 300          # 真正检查的最小间隔 (秒)
REWAKE_AFTER = 3600           # 同一异常重复唤醒的最小间隔 (秒)
force = os.environ.get("WECHAT_GUARDIAN_FORCE") == "1"
dry_run = os.environ.get("HATCH_HOOK_DRY_RUN") == "1"

state = {}
try:
    with open(state_path) as f:
        state = json.load(f)
except (OSError, ValueError):
    state = {}

def emit(action, reason, payload):
    print(action + "\t" + reason + "\t"
          + json.dumps(payload, ensure_ascii=False))

def save_state():
    if dry_run:
        return
    try:
        os.makedirs(os.path.dirname(state_path), exist_ok=True)
        tmp = state_path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(state, f, ensure_ascii=False)
        os.replace(tmp, state_path)
    except OSError:
        pass

# 节流: 距上次检查不足 5 分钟就安静跳过 (hook 每 60 秒轮询一次)
if not force and now - int(state.get("last_check_at") or 0) < CHECK_INTERVAL:
    emit("silent", "guardian-throttled", {"checked": False})
    sys.exit(0)

anomalies = []

# 1. self-check: 安全修复 + 告警防抖都在里面, 只收集修不好的
bridge = os.path.expanduser("~/workspace/muse-wechat-bridge/bridge.py")
try:
    proc = subprocess.run(
        ["python3", bridge, "self-check"],
        capture_output=True, text=True, timeout=120)
    report = json.loads(proc.stdout.strip().splitlines()[-1])
    for issue in report.get("issues", []):
        if not issue.get("fixed"):
            anomalies.append({
                "code": "unfixed:" + str(issue.get("code")),
                "detail": str(issue.get("detail") or "")[:200]})
    for alert in report.get("alerts", []):
        if alert.get("kind") in ("alert", "recovered"):
            anomalies.append({
                "code": "alert:%s:%s" % (alert.get("code"),
                                         alert.get("kind")),
                "detail": str(alert.get("detail") or "")[:200]})
    health_after = report.get("health_after")
except Exception as e:  # 自检本身跑不起来也是异常, 要唤醒
    anomalies.append({"code": "self_check_failed",
                      "detail": type(e).__name__})
    health_after = None

# 2. systemd 服务状态 (self-check 可能已重启恢复, 所以在它之后查)
def systemctl(*args):
    try:
        p = subprocess.run(["systemctl", *args],
                           capture_output=True, text=True, timeout=15)
        return p.returncode, (p.stdout or "").strip()
    except Exception:
        return 1, ""

unit_rc, _ = systemctl("cat", "wechat-bridge.service")
_, service_status = systemctl("is-active", "wechat-bridge.service")
if unit_rc != 0:
    anomalies.append({"code": "unit_missing",
                      "detail": "wechat-bridge.service unit 不存在"})
elif service_status != "active":
    anomalies.append({"code": "service_not_active",
                      "detail": "wechat-bridge.service 状态: "
                                + (service_status or "unknown")})

# 3. 微信绑定失效
try:
    with open(os.path.expanduser(
            "~/workspace/muse-wechat-bridge/state.json")) as f:
        bridge_state = json.load(f)
    if bridge_state.get("token_stale") is True:
        anomalies.append({"code": "token_stale",
                          "detail": "微信绑定已失效, 需要重新扫码"})
except (OSError, ValueError):
    anomalies.append({"code": "state_unreadable",
                      "detail": "state.json 读取失败"})

state["last_check_at"] = now
payload = {
    "checked": True,
    "service_status": service_status,
    "health_after": health_after,
    "anomalies": anomalies,
}

if not anomalies:
    state["fingerprint"] = "none"
    state["last_wake_at"] = 0
    save_state()
    emit("silent", "guardian-healthy", payload)
    sys.exit(0)

fingerprint = hashlib.sha256(
    ",".join(sorted(a["code"] for a in anomalies)).encode()
).hexdigest()[:16]
same = fingerprint == state.get("fingerprint")
recent = now - int(state.get("last_wake_at") or 0) < REWAKE_AFTER
if same and recent:
    save_state()
    emit("silent", "guardian-anomaly-suppressed", payload)
    sys.exit(0)

state["fingerprint"] = fingerprint
state["last_wake_at"] = now
save_state()
codes = ",".join(a["code"] for a in anomalies)
emit("wake", "微信桥接守护发现异常: " + codes, payload)
PY
)"

if [[ "$ACTION" == "wake" ]]; then
  wake "$REASON" "$PAYLOAD"
else
  silent "$REASON" "$PAYLOAD"
fi
