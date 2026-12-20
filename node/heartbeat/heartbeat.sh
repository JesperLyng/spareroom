#!/bin/sh
# Spareroom heartbeat: every INTERVAL_SECONDS, write a status file per
# member repo describing the most recent change. The design doc's "stale
# replica" alert reads these.
set -eu

INTERVAL="${INTERVAL_SECONDS:-300}"
DATA=/data
OUT=/data/.spareroom-status

mkdir -p "$OUT"

while :; do
  for repo in "$DATA"/*/; do
    [ -d "$repo" ] || continue
    name=$(basename "$repo")
    newest=$(find "$repo" -type f -newer "$OUT/.stamp" 2>/dev/null | head -n 1)
    now=$(date -u +%Y-%m-%dT%H:%M:%SZ)
    if [ -n "$newest" ]; then
      echo "$now changed" > "$OUT/$name.status"
    else
      [ -f "$OUT/$name.status" ] || echo "$now empty" > "$OUT/$name.status"
    fi
  done
  touch "$OUT/.stamp"
  sleep "$INTERVAL"
done
