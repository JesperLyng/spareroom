# Spareroom node

The spare-room machine: one Docker service (rest-server) plus a heartbeat
sidecar. It stores only encrypted restic blobs and can't read them.

## Test setup (LAN)

```bash
sudo ./bootstrap.sh
docker compose logs -f rest-server
```

Clients point restic at `rest:http://<node-ip>:8000/`.

## Production hardening

1. **Per-member auth** — drop `--no-auth` from `OPTS` and create users:
   ```bash
   docker exec -it spareroom-vault sh -c "htpasswd -B /data/.htpasswd <name>"
   ```
   Each member's repo then lives at `rest:http://<name>@<node>:8000/<name>/`.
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
