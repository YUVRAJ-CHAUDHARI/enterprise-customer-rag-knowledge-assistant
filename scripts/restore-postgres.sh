#!/usr/bin/env bash
set -euo pipefail

# Destructive restore into the configured support_assistant database.
# Always restore into a disposable database first when validating a backup.
BACKUP="${1:?Usage: scripts/restore-postgres.sh <backup.dump.gpg> (requires CONFIRM_RESTORE=YES)}"
if [[ "${CONFIRM_RESTORE:-}" != "YES" ]]; then
  echo "Refusing destructive restore. Set CONFIRM_RESTORE=YES after confirming the target database." >&2
  exit 2
fi
if [[ ! -f "$BACKUP" ]]; then
  echo "Backup file not found: $BACKUP" >&2
  exit 2
fi
if [[ -n "${BACKUP_PASSPHRASE:-}" ]]; then
  PASSFILE="$(mktemp)"
  chmod 600 "$PASSFILE"
  trap 'rm -f "$PASSFILE"' EXIT
  printf '%s' "$BACKUP_PASSPHRASE" > "$PASSFILE"
  gpg --batch --pinentry-mode loopback --passphrase-file "$PASSFILE" --decrypt "$BACKUP" \
    | docker compose exec -T db pg_restore -U postgres -d support_assistant --clean --if-exists --no-owner
else
  gpg --decrypt "$BACKUP" \
    | docker compose exec -T db pg_restore -U postgres -d support_assistant --clean --if-exists --no-owner
fi
echo "Restore command completed. Run database and application smoke tests before reopening traffic."
