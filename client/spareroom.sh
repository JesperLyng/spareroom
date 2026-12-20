#!/usr/bin/env bash
# Spareroom client wrapper: thin restic wrapper reading spareroom.env.
# Usage:
#   spareroom.sh init
#   spareroom.sh backup <path> [path...]
#   spareroom.sh snapshots | check | prune
#   spareroom.sh restore <id|latest> <target-dir> [--include <path>]
set -euo pipefail

if [ -z "${SPAREROOM_ENV:-}" ]; then
  echo "Set SPAREROOM_ENV to your spareroom.env file." >&2
  exit 1
fi
# shellcheck source=/dev/null
. "$SPAREROOM_ENV"

: "${RESTIC_REPOSITORY:?RESTIC_REPOSITORY missing in $SPAREROOM_ENV}"

cmd="${1:-}"; shift || true
case "$cmd" in
  init)       restic init ;;
  backup)     [ $# -ge 1 ] || { echo "usage: spareroom.sh backup <path>" >&2; exit 1; }
              restic backup "$@" --tag "spareroom:$(hostname)"; ;;
  snapshots)  restic snapshots ;;
  check)      restic check --read-data-subset=10% ;;
  prune)      restic forget --keep-daily 7 --keep-weekly 5 --keep-monthly 12 --prune; ;;
  restore)    restic restore "${1:?snapshot id}" --target "${2:?target dir}" "${@:3}"; ;;
  *) echo "Unknown command: $cmd" >&2
     echo "commands: init backup snapshots check prune restore" >&2
     exit 1 ;;
esac
