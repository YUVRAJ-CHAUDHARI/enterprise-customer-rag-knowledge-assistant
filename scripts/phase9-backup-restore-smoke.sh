#!/usr/bin/env bash
set -euo pipefail

export BACKUP_PASSPHRASE="phase9-ci-smoke-passphrase"
export BACKUP_DIR="./backups"
docker compose up -d db
docker compose run --rm migrate

docker compose exec -T db psql -U postgres -d support_assistant -v ON_ERROR_STOP=1 \
  -c "CREATE TABLE IF NOT EXISTS phase9_backup_probe (id integer PRIMARY KEY, marker text NOT NULL);" \
  -c "INSERT INTO phase9_backup_probe(id, marker) VALUES (1, 'restore-verified') ON CONFLICT (id) DO UPDATE SET marker=EXCLUDED.marker;"

scripts/backup-postgres.sh
BACKUP="$(ls -1t "$BACKUP_DIR"/*.dump.gpg | head -n 1)"
docker compose exec -T db psql -U postgres -d support_assistant -v ON_ERROR_STOP=1 \
  -c "DROP TABLE phase9_backup_probe;"
CONFIRM_RESTORE=YES scripts/restore-postgres.sh "$BACKUP"
RESULT="$(docker compose exec -T db psql -U postgres -d support_assistant -Atc "SELECT marker FROM phase9_backup_probe WHERE id=1;")"
test "$RESULT" = "restore-verified"
echo "Encrypted PostgreSQL backup/restore smoke test passed."
