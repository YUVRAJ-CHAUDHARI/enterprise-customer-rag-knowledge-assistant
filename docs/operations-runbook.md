# Operations runbook — local portfolio environment

## Start and verify

Development:
```bash
docker compose up --build -d
docker compose ps
curl --fail http://localhost:8000/health
curl --fail http://localhost:5173/
```

Hardened local mode requires strong secrets and complete OIDC settings in `.env`. Start Keycloak with the identity profile:
```bash
docker compose --profile identity -f docker-compose.yml -f docker-compose.hardened.yml up --build -d
docker compose -f docker-compose.yml -f docker-compose.hardened.yml ps
```
Open `https://localhost:8443`. Trust the Caddy local CA only on a device you administer.

Optional monitoring:
```bash
docker compose --profile identity --profile monitoring -f docker-compose.yml -f docker-compose.hardened.yml up --build -d
```
Grafana is at `http://localhost:3000`, bound to loopback. Set a unique `GRAFANA_ADMIN_PASSWORD` before enabling it.

## Health and logs

- Inspect services: `docker compose ps`.
- Logs: `docker compose logs --tail=200 api web db worker retention`.
- Metrics are process-local; restarts reset counters. No alert notification receiver is configured.
- Caddy blocks the public `/api/metrics` path; Prometheus scrapes the internal API network endpoint.

## Backup and recovery

1. Create an encrypted logical backup: `scripts/backup-postgres.sh`.
2. Keep the GPG passphrase separate from the backup.
3. Copy encrypted backup files to a separate device/location; the local backups folder is not disaster recovery.
4. Restore is destructive: `CONFIRM_RESTORE=YES scripts/restore-postgres.sh <backup-file>`.
5. Prefer a disposable database/instance first, then run migration, backend, RLS, identity and application smoke tests.

Never run a destructive restore against data you need to preserve.

## Rollback

- Stop ingress if a deployment is misbehaving.
- Preserve logs and create a backup before changing versions.
- Revert application code to the previous reviewed feature-branch commit and rebuild.
- Do not assume schema rollback is safe. Review migration compatibility or restore a known-good backup in a disposable environment.
- Re-run health, authentication, tenant isolation, retrieval and UI checks before reopening access.

## Incident response

1. Isolate the host/network and never expose the Docker daemon or database ports.
2. Preserve logs, configuration metadata and encrypted backups.
3. Rotate exposed API keys, JWT signing values, database passwords, Keycloak admin password and backup passphrase.
4. Assess data/credential exposure; this portfolio must use synthetic data only.
5. Restore only from a known-good backup and rerun security regression tests.
6. Record cause, impact, remediation and follow-up tests.

This is a single-host portfolio runbook, not a managed on-call, HA, multi-region DR or production incident-response service.
