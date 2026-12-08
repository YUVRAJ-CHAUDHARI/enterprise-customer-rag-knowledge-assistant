#!/usr/bin/env bash
set -euo pipefail

# Encrypted logical backup of the local Compose PostgreSQL database.
# Requires gpg and a running docker compose stack.
BACKUP_DIR="${BACKUP_DIR:-./backups}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"
TMP="$(mktemp)"
trap 'rm -f "$TMP"' EXIT

docker compose exec -T db pg_dump -U postgres -d support_assistant --format=custom > "$TMP"
if [[ ! -s "$TMP" ]]; then
  echo "Backup failed: pg_dump produced an empty file." >&2
  exit 1
fi

DEST="$BACKUP_DIR/support_assistant-$STAMP.dump.gpg"
if [[ -n "${BACKUP_PASSPHRASE:-}" ]]; then
  PASSFILE="$(mktemp)"
  chmod 600 "$PASSFILE"
  trap 'rm -f "$TMP" "$PASSFILE"' EXIT
  printf '%s' "$BACKUP_PASSPHRASE" > "$PASSFILE"
  gpg --batch --yes --pinentry-mode loopback --passphrase-file "$PASSFILE" --symmetric --cipher-algo AES256 --output "$DEST" "$TMP"
else
  gpg --symmetric --cipher-algo AES256 --output "$DEST" "$TMP"
fi
chmod 600 "$DEST"
echo "Encrypted backup created: $DEST"
