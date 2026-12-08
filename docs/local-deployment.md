# Cloud-free local deployment and operations

## Scope and security boundary

This repository supports two local modes:

- **Development:** `docker compose up --build`; exposes the API and Vite development server for local iteration.
- **Hardened local profile:** `docker compose --profile identity -f docker-compose.yml -f docker-compose.hardened.yml up --build -d`; serves a production frontend build through Caddy on `https://localhost:8443`, removes direct host-published database/API/frontend ports, and applies additional container restrictions.

The hardened profile is still a single-host demonstration. It does not provide high availability, durable multi-host metrics, managed secrets/KMS, public DNS, trusted public TLS, tested production identity lifecycle, or production-grade backup storage.

## First run

1. Install Docker Engine/Desktop with Compose v2 and Git.
2. Copy `.env.example` to `.env`; replace every password/secret with unique random values. Never commit `.env`.
3. Start the local stack:
   ```bash
   docker compose up --build -d
   docker compose ps
   ```
4. For the hardened local transport profile, configure the required OIDC and strong secret values in .env first (see Optional local browser SSO), then start Keycloak with the identity profile:
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.hardened.yml config -q
   docker compose -f docker-compose.yml -f docker-compose.hardened.yml up --build -d
   ```
5. Open `https://localhost:8443`. Caddy creates a local internal CA certificate. Browsers may show a trust warning until the local Caddy root CA is explicitly trusted on the workstation. Do not install a root certificate on a managed/work device without authorization.
6. The UI still uses synthetic demo login. Do not expose this profile to an untrusted network or use real customer data.

## Secrets

- Generate distinct high-entropy values; for example `openssl rand -hex 32`.
- Keep secrets in an ignored local `.env` file with restrictive filesystem permissions.
- Never reuse demo values or commit tokens, API keys, private keys, backup passphrases or certificates.
- Compose environment variables can be inspected by users with Docker daemon access. This is not a managed secret store. For a real production deployment, use an external secret manager and application support for mounted secret files.
- The hardened profile intentionally does not claim to solve every fallback secret in the development Compose file. Use a dedicated reviewed production configuration before any real deployment.

## Backup and restore

Install GnuPG on the host. Create an encrypted logical backup:

```bash
scripts/backup-postgres.sh
```

GPG prompts for a passphrase unless `BACKUP_PASSPHRASE` is set. Store the passphrase separately from the backup. Restrict backup directory permissions and copy encrypted backups to a separate device/location. The local `backups/` directory is not a disaster-recovery location.

Restore is destructive to the target database. Confirm the target, then:

```bash
CONFIRM_RESTORE=YES scripts/restore-postgres.sh ./backups/<backup>.dump.gpg
```

For a safe recovery drill, restore into a disposable PostgreSQL instance/database first, then run migrations/status checks and the backend/RLS tests. A successful backup command alone does not prove recoverability. Keep multiple dated backups and periodically perform an isolated restore drill.

## Operations

- Inspect service state: `docker compose ps`
- Inspect logs: `docker compose logs --tail=200 api worker retention db`
- Stop services: `docker compose down` (does not delete named volumes)
- Destructive reset for disposable demo data only: `docker compose down -v`
- Roll back application code by checking out the previous reviewed commit and rebuilding images. Database migrations may not be backward-compatible; take a backup and verify migration rollback compatibility before changing schema.
- Incident response: isolate the local host/network, preserve logs and encrypted backups, rotate exposed credentials, assess data exposure, restore only from a verified clean backup, then rerun authorization and security tests.

## Known production blockers

- Frontend OIDC Authorization Code + PKCE is not implemented; browser login remains synthetic.
- Keycloak uses `start-dev` and is only a local identity test fixture.
- External S3/KMS, ticketing/customer providers and real provider lifecycle are not configured.
- Metrics remain process-local; no durable multi-instance storage or alert delivery.
- Local TLS uses Caddy's internal CA; public trusted TLS and DNS are not configured.
- Backup/restore scripts are supplied, but a restore drill against the user's actual workstation stack has not been run from this repository automation.
- Resource quotas and host-level OS hardening depend on the local Docker host and are not equivalent to orchestrator-enforced production controls.

This setup is suitable for a reproducible portfolio demonstration and security engineering practice, not a claim of production readiness.


## Optional local browser SSO

Follow [the Keycloak setup](../identity/keycloak/README.md). For the hardened profile, set the issuer to `http://localhost:8080/realms/customer-rag`, the API JWKS URL to `http://keycloak:8080/realms/customer-rag/protocol/openid-connect/certs`, and frontend authority/redirect URLs to `https://localhost:8443`. Start Compose with the `identity` profile. Keycloak is loopback-published on port 8080; Caddy serves the app over HTTPS. Local CA trust warnings still apply.


## Optional local monitoring profile

Set a unique `GRAFANA_ADMIN_PASSWORD` in `.env`, then start the monitoring profile:

```bash
docker compose -f docker-compose.yml -f docker-compose.hardened.yml --profile monitoring up --build -d
```

- Grafana: `http://localhost:3000` (bound to loopback only).
- Prometheus: internal to the Compose network; it is not host-published.
- The API's `/metrics` endpoint is intended for internal scraping only. Caddy returns 404 for the public `/api/metrics` path.
- The dashboard includes HTTP request rate, 5xx ratio, p95 latency and RAG workflow outcomes.
- Prometheus evaluates API-down, elevated 5xx and high-p95-latency alert rules. No email/chat/webhook notification receiver is configured.
- The application registry is process-local. Restarting the API resets counters, and multiple API replicas do not aggregate metrics. This is a local visibility aid, not durable observability.
