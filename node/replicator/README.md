# Replicator (keyless): this node → friends' nodes

Laptops back up to their **local** node over the LAN (fast, reliable,
client-side encrypted). The node then mirrors each member's repo to the
other members' nodes with **rsync over SSH**, shipping ciphertext as-is.
No data keys ever leave the members' laptops: the replicated repo is a
byte-identical copy, still openable only with the member's key. The
locked-box property is preserved — friend node operators still cannot
read member data.

## Setup on the node

1. **SSH identity for the destinations.** On this node:
   ```bash
   sudo install -m 700 -o root -g root -d /srv/spareroom/replicator-ssh
   ssh-keygen -t ed25519 -f /tmp/replicator -N ''   # no passphrase
   sudo mv /tmp/replicator /srv/spareroom/replicator-ssh/id_ed25519
   sudo mv /tmp/replicator.pub /srv/spareroom/replicator-ssh/id_ed25519.pub
   ```
   Then add the public key to the authorized_keys of the destination
   node's root (or a restricted sync user).

2. **Targets**, `/srv/spareroom/replication.conf` (one line per member
   destination; the destination directory is that member's repo dir on
   the friend's node):
   ```
   # member  user@host:dir
   jesper    root@100.2.3.4:/srv/spareroom/jesper
   ```

3. `docker compose up -d`. The replicator runs every 6h (tune the
   `sleep` in docker-compose.yml).

## Consistency model

- A repo with active restic locks (backup in progress) is skipped this
  cycle and retried next; snapshots are written atomically by restic,
  and unreferenced partial chunks are harmless garbage.
- `--delete` keeps the mirror exact: what's gone from the source is
  gone from the replica. (The source is append-only anyway, so in
  practice deletion only prunes garbage.)
- Because replica == source byte-for-byte, a member can restore
  directly from a friend node by pointing restic at the friend's vault
  URL with their own data key.

## Notes

- First mirror of a big repo is bounded by upload bandwidth; afterwards
  rsync ships only changed files (and restic chunks rarely change).
- If a friend node is offline, that destination fails fast
  (`BatchMode`, 300s timeout) and retries next cycle.
- Watch progress: `docker compose logs -f replicator`.
- Traffic between nodes should ride the group VPN (Tailscale/WireGuard):
  SSH on the tailnet, no port forwarding, no public exposure.
