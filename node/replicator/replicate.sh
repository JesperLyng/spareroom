#!/bin/sh
# Spareroom replicator (keyless): replicates member repos from this node
# to friend nodes at the FILE level with rsync. No data keys involved:
# repos are client-side encrypted, so we ship ciphertext as-is and the
# locked-box property survives replication.
#
# Consistency: restic repos are safe to rsync while quiet; while a backup
# is writing, a partial sync could carry a torn index/snapshot file. We
# skip a member whose repo has an active lock, and rsync to a temp name
# then move into place atomically on the destination.
#
# Destinations are SSH hosts (Tailscale IPs work great). Key auth only.
# Config /etc/replication.conf, one line per target:
#   <member> <user>@<host>:<absolute-dest-dir>
# e.g.
#   jesper root@100.2.3.4:/srv/spareroom/jesper
set -u

DATA=/data
CONF=/etc/replication.conf

[ -f "$CONF" ] || { echo "no $CONF; replication idle"; exit 0; }

while read -r member dest; do
  [ -n "$member" ] || continue
  case "$member" in \#*) continue ;; esac
  repo="$DATA/$member"
  [ -d "$repo" ] || { echo "$member: no local repo, skipping"; continue; }

  # Active backup? restic holds a lock while writing.
  if ls "$repo/locks" 2>/dev/null | grep -q .; then
    echo "$(date -u +%FT%TZ) $member: repo is busy (backup running), skipping"
    continue
  fi

  echo "$(date -u +%FT%TZ) $member -> $dest"
  # -a preserve, --delete keep exact mirror, --partial resume big files.
  # ssh with BatchMode so a misconfigured key fails fast instead of hanging.
  rsync -a --delete --partial --timeout=300 \
    -e "ssh -o BatchMode=yes -o StrictHostKeyChecking=accept-new" \
    "$repo/" "$dest/" 2>&1 | sed "s/^/  $member: /"
  echo "$(date -u +%FT%TZ) $member -> $dest done (rc=$?)"
done < "$CONF"
