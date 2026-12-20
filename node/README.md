# Spareroom node

The spare-room machine: one Docker service (rest-server) plus a heartbeat
sidecar. It stores only encrypted restic blobs and can't read them.

## Test setup (LAN)

```bash
sudo bash ./bootstrap.sh
# create your user (the vault stores repos per authenticated user):
sudo apt install -y apache2-utils
sudo htpasswd -B -c /srv/spareroom/.htpasswd jesper
docker compose up -d   # picks up the new htpasswd
```

Clients point restic at `rest:http://jesper@<node-ip>:8000/` (restic will
prompt for the password).

## Replication

Laptops back up here over the LAN; this node then mirrors member repos
to friends' nodes every 6h with keyless rsync (`replicator/` service).
Ciphertext is shipped as-is - no data keys on the node, locked-box
preserved. See `replicator/README.md`.

## Production hardening

1. **Auth is on by default** — the official image enables basic auth and
   loads `/data/.htpasswd`. Add each member with
   `sudo htpasswd -B /srv/spareroom/.htpasswd <name>` and restart
   (`docker compose up -d`). Each member's repo lives at
   `rest:http://<name>@<node>:8000/<name>/`.
2. **Network binding** — replace `ports: - "8000:8000"` with
   `- "<wireguard-ip>:8000:8000"` so the vault is only reachable over the
   mesh VPN. Never port-forward it to the internet.
3. **Append-only stays on** — members prune their own repos from a client
   that authenticates as themselves; ransomware on a client cannot wipe
   history on your node.
4. **Backups of the vault are unnecessary** — it holds ciphertext with no
   unique data; owners keep two replicas on two different nodes.

## What the heartbeat sidecar does

Every 5 minutes it writes `/srv/spareroom/.spareroom-status/<member>.status`
with the time of the last change per repo. A stale-replica alert (cron,
Prometheus, or the future Spareroom CLI) reads these to warn the group when
someone's spare copy hasn't been refreshed within the agreed window.

## Hardware (fleet standard)

Intel N100/N150 mini PC, NVMe boot, Debian 12. See the project design doc
for rationale (why not Raspberry Pi 5 in 2026, why not N95, why one SKU).
