# Spareroom

Friends keep a spare copy of each other's data on a small always-on machine
at each home. "I keep your boxes in my spare room, you keep mine."

- **Client**: restic — encrypted, deduplicating, versioned backups that
  never leave your machine unencrypted. Wrapped two ways: a CLI
  (`client/spareroom.sh` / `spareroom.ps1`) and a friendly local web app
  (`client/app/`) for people who want a "Back up now" button.
- **Node** ("spare room"): a Debian mini PC running rest-server in Docker.
  It stores ciphertext blobs it cannot read.
- **Replication**: each node mirrors member repos to the other members'
  nodes with keyless rsync over SSH — no data keys ever leave laptops.
- **Network**: WireGuard/Tailscale mesh; rest-server is never exposed to
  the public internet.

## Layout

```
node/      software for a spare-room machine (vault, heartbeat, replicator)
client/    software for your own machines (CLI wrapper + web app)
docs/      the node setup guide (hand this to a techy friend)
```

## Architecture (as built and tested)

Two-tier, so laptops never wait on slow WAN links:

```
laptop ──restic over LAN──► its local node ──rsync (raw ciphertext)──► friends' nodes
  🔑 data key stays on the laptop              🔒 replicas stay locked
```

1. **Laptop → local node**: restic over the LAN (or tailnet). Fast,
   incremental, client-side encrypted.
2. **Node → friends' nodes**: the node's `replicator` container rsyncs
   each member's repo directory byte-for-byte to the other nodes every
   6h. Repos are already ciphertext on disk, so no key is needed and the
   friend node operator still cannot read the data. A member can restore
   directly from any friend's node with their own key.

**Decision record** (things we tried or considered):

- `restic copy` (logical repo-to-repo copy) was rejected for replication:
  it must decrypt and re-encrypt, which would put member data keys on the
  nodes and break the locked-box property. rsync of the repo directory
  achieves replication with zero keys.
- The node binds to the VPN interface in production; per-member auth
  (htpasswd) is on even for LAN testing — the official rest-server image
  enables it by default.
- rest-server runs `--append-only`: members can add backups but never
  delete history.
- Node heartbeat writes per-member status files so the group can see
  stale replicas (rule 3).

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

For the friendly UI instead of the CLI:

```bash
cd client/app
python spareroom_app.py        # then open http://localhost:8420
```

In production: run both machines on Tailscale, point the repository at the
tailnet IP, bind the vault's `ports:` entry to the VPN address only, and
configure replication (`node/replicator/README.md`).

## Rules of the house

1. Client-side encryption, always. No keys on nodes, ever — including
   for replication (rsync ships ciphertext as-is).
2. Two replicas minimum, at two different homes (the replicator does
   this automatically once configured).
3. A replica with no fresh backup for 7 days triggers a group alert.
4. Quarterly restore drills.
5. Everyone hosts roughly what they consume (TB-for-TB).
