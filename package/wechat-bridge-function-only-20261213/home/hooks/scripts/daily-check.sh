#!/usr/bin/env bash
# 每日脚本检查 (通用模板, 省额度): 替代每天唤醒模型的定时检查任务。
# hook 每 30 分钟轮询本脚本, 内部按日期节流为每天只真正检查一次
# (午夜后首轮)。检查命令由环境变量 BRIDGE_DAILY_CHECK_CMD 配置
# (如某个只读状态检查脚本), 未配置时默认关、直接 silent。
# 约定: 检查命令输出一行 JSON; 含 "ok": false 或退出码非 0 视为
# 异常 -> wake 唤醒模型处理; 正常 -> silent 不唤醒、不耗额度。
# 检查对象/报警方式由部署者自定, 模板不写死任何个人服务。
set -euo pipefail
source "$HATCH_HOOK_RUNTIME"

STATE="$HOME/hooks/state/daily-check.state.json"

IFS=$'\t' read -r ACTION REASON PAYLOAD <<<"$(python3 - "$STATE" <<'PY'
import json, os, subprocess, sys
from datetime import datetime

state_path = sys.argv[1]
dry_run = os.environ.get("HATCH_HOOK_DRY_RUN") == "1"
today = datetime.now().strftime("%Y-%m-%d")
cmd = os.environ.get("BRIDGE_DAILY_CHECK_CMD", "").strip()

def emit(action, reason, payload):
    print(action + "\t" + reason + "\t"
          + json.dumps(payload, ensure_ascii=False))

if not cmd:
    emit("silent", "daily-check-disabled", {"configured": False})
    sys.exit(0)

state = {}
try:
    with open(state_path) as f:
        state = json.load(f)
except (OSError, ValueError):
    state = {}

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

if not dry_run and state.get("last_done_date") == today:
    emit("silent", "daily-check-done-today", {"date": today})
    sys.exit(0)

try:
    proc = subprocess.run(cmd, shell=True, capture_output=True,
                          text=True, timeout=300)
    report = {}
    lines = [ln for ln in proc.stdout.strip().splitlines() if ln.strip()]
    if lines:
        try:
            report = json.loads(lines[-1])
        except ValueError:
            report = {"raw": lines[-1][:200]}
    ok = proc.returncode == 0 and report.get("ok") is not False
except Exception as e:
    ok = False
    report = {"error": type(e).__name__}

if not dry_run:
    state["last_done_date"] = today
    save_state()

payload = {"date": today, "ok": ok, "report": report}
if ok:
    emit("silent", "daily-check-healthy", payload)
else:
    emit("wake", "每日脚本检查发现异常", payload)
PY
)"

if [[ "$ACTION" == "wake" ]]; then
  wake "$REASON" "$PAYLOAD"
else
  silent "$REASON" "$PAYLOAD"
fi
