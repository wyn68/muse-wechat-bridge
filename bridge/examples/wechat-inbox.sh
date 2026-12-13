#!/usr/bin/env bash
set -euo pipefail
source "$HATCH_HOOK_RUNTIME"

INBOX="$HOME/workspace/muse-wechat-bridge/inbox.jsonl"
PROCESSED="$HOME/workspace/muse-wechat-bridge/processed.log"
STATE="$HOME/hooks/state/wechat-inbox.state"
# 未处理消息超过此秒数仍未被认领时重新唤醒，防止 worker 崩溃/未认领导致永久漏回
REWAKE_AFTER_SECS=180

if [[ ! -f "$INBOX" ]]; then
  silent "no inbox yet" '{}'
  exit 0
fi

read -r TOTAL UNPROCESSED OLDEST_WAIT <<<"$(python3 - "$INBOX" "$PROCESSED" <<'PY'
import json, sys, time
inbox, processed = sys.argv[1], sys.argv[2]
done = set()
try:
    with open(processed) as f:
        done = {line.strip() for line in f if line.strip()}
except OSError:
    pass
total = 0
unprocessed = 0
oldest_wait = 0
now = time.time()
with open(inbox) as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        total += 1
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        if str(msg.get("message_id")) not in done:
            unprocessed += 1
            received = msg.get("received_at") or 0
            if received:
                oldest_wait = max(oldest_wait, int(now - received))
print(total, unprocessed, oldest_wait)
PY
)"

# state 格式: "<total> <last_wake_epoch>"（兼容旧格式纯 total）
LAST_WOKEN=0
LAST_WAKE_AT=0
if [[ -f "$STATE" ]]; then
  read -r LAST_WOKEN LAST_WAKE_AT <<<"$(cat "$STATE" 2>/dev/null || echo '0 0')"
  LAST_WOKEN="${LAST_WOKEN:-0}"
  LAST_WAKE_AT="${LAST_WAKE_AT:-0}"
fi

NOW="$(date +%s)"
SHOULD_WAKE=0
if [[ "$UNPROCESSED" -gt 0 ]]; then
  if [[ "$TOTAL" -gt "$LAST_WOKEN" ]]; then
    SHOULD_WAKE=1
  elif [[ "$OLDEST_WAIT" -gt "$REWAKE_AFTER_SECS" && $((NOW - LAST_WAKE_AT)) -gt "$REWAKE_AFTER_SECS" ]]; then
    # 已唤醒过但消息仍未处理（worker 崩溃/卡住/未认领）：超时重新唤醒
    SHOULD_WAKE=1
  fi
fi

if [[ "$SHOULD_WAKE" -eq 1 ]]; then
  if [[ "${HATCH_HOOK_DRY_RUN:-0}" != "1" ]]; then
    echo "$TOTAL $NOW" > "$STATE"
  fi
  wake "微信 ClawBot 有 $UNPROCESSED 条未处理消息" "{\"unprocessed\": $UNPROCESSED, \"total\": $TOTAL, \"oldest_wait_secs\": $OLDEST_WAIT}"
else
  silent "no new wechat messages" "{\"unprocessed\": $UNPROCESSED, \"total\": $TOTAL, \"oldest_wait_secs\": $OLDEST_WAIT}"
fi
