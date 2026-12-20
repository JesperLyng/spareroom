#!/usr/bin/env bash
# Spareroom node bootstrap: one script from blank Debian/Ubuntu to a vault.
# Run with sudo on the spare-room machine.
set -euo pipefail

SPAREROOM_DIR=/srv/spareroom

echo "==> Preparing storage at $SPAREROOM_DIR"
mkdir -p "$SPAREROOM_DIR"
# Vault data dir: owned by the rest-server container (root in this setup).
chmod 700 "$SPAREROOM_DIR"

if ! command -v docker >/dev/null 2>&1; then
  echo "==> Installing Docker Engine"
  apt-get update
  apt-get install -y ca-certificates curl
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] \
https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
    > /etc/apt/sources.list.d/docker.list
  apt-get update
  apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
fi

echo "==> Sanity check"
docker run --rm hello-world >/dev/null && echo "    docker OK"

echo "==> Starting Spareroom vault"
docker compose up -d

echo
echo "Spareroom node is up. Vault: http://$(hostname -I | awk '{print $1}'):8000/"
echo "Next: enable per-member auth and bind to your WireGuard interface"
echo "(see node/README.md) before accepting real backups."
