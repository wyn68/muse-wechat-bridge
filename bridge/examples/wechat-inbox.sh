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

read -r TOTAL UNPROCESSED OLDEST_WAIT FINGERPRINT <<<"$(python3 - "$INBOX" "$PROCESSED" <<'PY'
import hashlib, json, sys, time
inbox, processed = sys.argv[1], sys.argv[2]
done = set()
try:
    with open(processed) as f:
        done = {line.strip() for line in f if line.strip()}
except OSError:
    pass
total = 0
unprocessed = 0
unprocessed_ids = []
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
            unprocessed_ids.append(str(msg.get("message_id")))
            received = msg.get("received_at") or 0
            if received:
                oldest_wait = max(oldest_wait, int(now - received))
# 批次指纹: 未处理 id 集合哈希, 同批未认领只唤醒一次
fingerprint = hashlib.sha256(
    ",".join(sorted(unprocessed_ids)).encode()).hexdigest()[:16] \
    if unprocessed_ids else "none"
print(total, unprocessed, oldest_wait, fingerprint)
PY
)"

# state 格式 v2: "<fingerprint> <total> <last_wake_epoch>"
# 唤醒去重退避: 同一批未认领消息 (指纹不变) 首次唤醒后抑制
# 重复唤醒, 直到认领 (指纹变/清零) 或超时重唤醒; 新消息到达
# 指纹必变, 立即唤醒不漏。兼容旧格式 "<total> <epoch>":
# 首字段纯数字时视为无指纹, 本轮按新批次唤醒一次后写 v2。
LAST_FINGERPRINT="none"
LAST_WOKEN=0
LAST_WAKE_AT=0
if [[ -f "$STATE" ]]; then
  read -r F1 F2 F3 <<<"$(cat "$STATE" 2>/dev/null || echo 'none 0 0')"
  if [[ "${F1:-}" =~ ^[0-9]+$ ]]; then
    LAST_WOKEN="${F1:-0}"; LAST_WAKE_AT="${F2:-0}"
  else
    LAST_FINGERPRINT="${F1:-none}"; LAST_WOKEN="${F2:-0}"
    LAST_WAKE_AT="${F3:-0}"
  fi
fi

NOW="$(date +%s)"
SHOULD_WAKE=0
if [[ "$UNPROCESSED" -gt 0 ]]; then
  if [[ "$FINGERPRINT" != "$LAST_FINGERPRINT" ]]; then
    SHOULD_WAKE=1
  elif [[ "$OLDEST_WAIT" -gt "$REWAKE_AFTER_SECS" && $((NOW - LAST_WAKE_AT)) -gt "$REWAKE_AFTER_SECS" ]]; then
    # 已唤醒过但消息仍未处理（worker 崩溃/卡住/未认领）：超时重新唤醒
    SHOULD_WAKE=1
  fi
fi

if [[ "$SHOULD_WAKE" -eq 1 ]]; then
  if [[ "${HATCH_HOOK_DRY_RUN:-0}" != "1" ]]; then
    echo "$FINGERPRINT $TOTAL $NOW" > "$STATE"
  fi
  wake "微信 ClawBot 有 $UNPROCESSED 条未处理消息" "{\"unprocessed\": $UNPROCESSED, \"total\": $TOTAL, \"oldest_wait_secs\": $OLDEST_WAIT}"
else
  silent "no new wechat messages" "{\"unprocessed\": $UNPROCESSED, \"total\": $TOTAL, \"oldest_wait_secs\": $OLDEST_WAIT}"
fi
