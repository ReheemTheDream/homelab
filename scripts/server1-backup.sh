#!/usr/bin/env bash
# server1 nightly backup to Backblaze B2 with restic.
# Runs as root from systemd (server1-backup.service / .timer).
# Keys and the repository password live in /etc/restic (root-only, never in Git).

set -euo pipefail

source /etc/restic/env

HOME_DIR=/home/server1

# 1. Fresh, consistent dump of the Mail-Archiver database.
#    Immich makes its own nightly dumps in library/backups.
DUMP_DIR="$HOME_DIR/homelab/mail-archiver/db-dumps"
mkdir -p "$DUMP_DIR"
echo "Dumping Mail-Archiver database..."
docker exec mail-archiver-postgres-1 sh -c 'pg_dumpall -U "${POSTGRES_USER:-postgres}"' \
  | gzip > "$DUMP_DIR/mailarchiver.sql.gz.tmp"
mv "$DUMP_DIR/mailarchiver.sql.gz.tmp" "$DUMP_DIR/mailarchiver.sql.gz"

# 2. Back up app folders. Skip what can be rebuilt and raw database folders
#    (the dumps above cover the databases safely).
echo "Running restic backup..."
restic backup --tag nightly \
  "$HOME_DIR/immich-app" \
  "$HOME_DIR/homelab/mail-archiver" \
  "$HOME_DIR/jellyfin" \
  --exclude "$HOME_DIR/immich-app/library/thumbs" \
  --exclude "$HOME_DIR/immich-app/library/encoded-video" \
  --exclude "$HOME_DIR/immich-app/postgres" \
  --exclude "$HOME_DIR/homelab/mail-archiver/postgres-data" \
  --exclude "$HOME_DIR/jellyfin/cache"

# 3. Keep 7 daily, 4 weekly and 6 monthly snapshots; delete the rest.
echo "Cleaning up old snapshots..."
restic forget --tag nightly --keep-daily 7 --keep-weekly 4 --keep-monthly 6 --prune

echo "Backup finished."
