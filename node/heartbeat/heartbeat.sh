#!/bin/sh
# Spareroom heartbeat: every INTERVAL_SECONDS, write a status file per
# member repo describing the most recent change. The design doc's "stale
# replica" alert reads these.
set -u

INTERVAL="${INTERVAL_SECONDS:-300}"
DATA=/data
OUT=/data/.spareroom-status

mkdir -p "$OUT"
touch "$OUT/.stamp"   # exists from the first cycle so `find -newer` works

while :; do
  for repo in "$DATA"/*/; do
    [ -d "$repo" ] || continue
    name=$(basename "$repo")
    now=$(date -u +%Y-%m-%dT%H:%M:%SZ)
    if find "$repo" -type f -newer "$OUT/.stamp" 2>/dev/null | grep -q .; then
      echo "$now changed" > "$OUT/$name.status"
    elif [ ! -f "$OUT/$name.status" ]; then
      echo "$now empty" > "$OUT/$name.status"
    fi
  done
  touch "$OUT/.stamp"
  sleep "$INTERVAL"
done
