# Spareroom

Friends keep a spare copy of each other's data on a small always-on machine
at each home. "I keep your boxes in my spare room, you keep mine."

- **Client**: restic — encrypted, deduplicating, versioned backups that
  never leave your machine unencrypted.
- **Node** ("spare room"): a Debian mini PC running rest-server in Docker.
  It stores ciphertext blobs it cannot read.
- **Network**: WireGuard/Tailscale mesh; rest-server is never exposed to
  the public internet.

## Layout

```
node/     software for a spare-room machine (the vault)
client/   software for your own machines (the backup client)
```

## Quickstart (LAN test)

On the **node** (Ubuntu box):

```bash
cd node
sudo ./bootstrap.sh          # installs docker if needed, sets up /srv/spareroom
docker compose up -d
```

On the **client** (laptop), with restic installed:

```bash
cp client/spareroom.env.example client/spareroom.env   # edit REPOSITORY URL
export SPAREROOM_ENV=client/spareroom.env
client/spareroom.sh init
client/spareroom.sh backup ~/Documents
client/spareroom.sh snapshots
client/spareroom.sh restore latest /tmp/restore-test
```

In production: enable auth (see `node/README.md`), run both machines on
Tailscale, and point the repository at the tailnet IP.

## Rules of the house

1. Client-side encryption, always. The node never sees plaintext or keys.
2. Two replicas minimum, at two different homes.
3. A replica with no fresh backup for 7 days triggers a group alert.
4. Quarterly restore drills.
5. Everyone hosts roughly what they consume (TB-for-TB).
