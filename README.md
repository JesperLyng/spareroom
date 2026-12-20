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
sudo bash ./bootstrap.sh          # installs docker if needed, sets up /srv/spareroom

# create member accounts (auth is on by default in the rest-server image):
sudo apt install -y apache2-utils
sudo htpasswd -B -c /srv/spareroom/.htpasswd jesper
docker compose up -d
```

On the **client** (laptop), with restic installed:

```bash
cp client/spareroom.env.example client/spareroom.env   # or spareroom.env.ps1 on Windows
# edit it: URL must be rest:http://<name>:PASSWORD@<node-ip>:8000/<name>/
openssl rand -base64 32 > ~/.spareroom.key            # the data key; back it up offline!

client/spareroom.sh init
client/spareroom.sh backup ~/Documents
client/spareroom.sh snapshots
client/spareroom.sh restore latest /tmp/restore-test
```

On Windows use `client/spareroom.ps1` the same way
(see `docs/node-install.html` for the full walkthrough).

In production: run both machines on Tailscale, point the repository at the
tailnet IP, and bind the vault's `ports:` entry to the VPN address only.

## Rules of the house

1. Client-side encryption, always. The node never sees plaintext or keys.
2. Two replicas minimum, at two different homes.
3. A replica with no fresh backup for 7 days triggers a group alert.
4. Quarterly restore drills.
5. Everyone hosts roughly what they consume (TB-for-TB).
