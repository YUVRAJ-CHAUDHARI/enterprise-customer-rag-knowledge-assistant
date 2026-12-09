# Phase 9.1 — Repository and Infrastructure Audit

**Audit date:** 2026-12-09  
**Audited branch:** feat/complete-mvp-foundation  
**Audited commit:** e2cbaec7d0e8a1c199c18fb15ee5e00f49ce3ff0  
**Deployment constraint:** No Azure/AWS/GCP account; use local Docker Compose and free/open-source tooling.  
**Scope:** Repository configuration and CI evidence only. No host, cloud, production environment, or live external service was accessed.

## Executive result

The repository has a useful local development stack and substantial application-level security work, but it is **not production-ready**. Phase 9 should first establish a hardened local deployment profile, repeatable backups/restores, TLS termination, health checks, and documented operational controls. The existing Compose file is a development stack, not a secure internet-facing deployment.

## Existing assets

- Docker Compose services for PostgreSQL/pgvector, migration, API, ClamAV, ingestion worker, retention worker, frontend, and optional Keycloak.
- PostgreSQL migrations and separate runtime/worker roles; tenant RLS integration tests are present.
- Backend OIDC/JWT validation and Keycloak integration workflow.
- Frontend production build workflow, although the Compose image currently runs Vite's development server.
- Backend, PostgreSQL/RLS, OIDC, frontend and full-stack GitHub Actions workflows.
- Observability instrumentation and process-local metrics; durable multi-instance metrics and alert delivery are explicitly outstanding.
- .env.example documents local secrets and optional providers.

## Findings and required actions

| ID | Finding | Risk / impact | Phase 9 action |
|---|---|---|---|
| P9-01 | Compose publishes PostgreSQL on 5432:5432 without a loopback bind | Database can be reachable on host network interfaces | Remove host exposure from hardened profile; use internal Compose networking |
| P9-02 | API, frontend and Keycloak publish ports directly; no reverse proxy/TLS profile exists | No single controlled ingress or TLS boundary | Add Nginx/Caddy reverse proxy profile; bind ingress to loopback for local-only use |
| P9-03 | Compose contains fallback demo passwords/JWT secret | Unsafe defaults if copied into a shared environment | Hardened profile must fail closed when required secrets are missing; document generated local secrets |
| P9-04 | Secrets are passed as environment variables | May be exposed through process/container inspection and operational tooling | Prefer Compose secrets mounted as files where application support permits; document residual limitations |
| P9-05 | Frontend Dockerfile runs npm run dev on port 5173 | Development server is not an appropriate deployment runtime | Multi-stage build with static production assets served by Nginx |
| P9-06 | Keycloak profile uses start-dev | Development mode is not production identity configuration | Keep for local testing only; document non-production status and production-mode configuration boundary |
| P9-07 | Backend and dependency image versions are partly floating; frontend uses npm install and latest package ranges | Rebuilds may not be reproducible | Pin base image versions/digests where practical; use lockfile-driven npm ci; add image/dependency scanning |
| P9-08 | No backup/restore automation or tested recovery procedure is present in audited docs | Data loss recovery is unproven | Add encrypted local backup scripts, retention guidance and automated restore smoke test |
| P9-09 | No container resource limits, read-only filesystem policy, or documented capability restrictions are defined in current Compose | Larger blast radius if a service is compromised or misbehaves | Add least-privilege runtime settings incrementally and test compatibility |
| P9-10 | No deployment runbook, rollback runbook or incident response procedure is present | Operators lack repeatable recovery steps | Publish deployment, rollback, backup/restore and incident runbooks |
| P9-11 | Metrics are process-local; durable aggregation and alert delivery are not implemented | Restart loses metrics; no durable alerting | Add optional local Prometheus/Grafana/Alertmanager profile and document single-host limits |
| P9-12 | Frontend still uses synthetic demo login; browser OIDC Authorization Code + PKCE is not implemented | Production browser identity flow is incomplete | Keep production acceptance blocked until PKCE callback/session lifecycle is implemented and tested |
| P9-13 | S3-compatible storage, KMS/IAM, and real external customer/ticketing providers are not validated | External integration and retention guarantees remain unproven | Keep synthetic/local mode as default; document optional external validation separately |

## CI evidence at audit time

Latest workflow runs on the audited commit e2cbaec7d0e8a1c199c18fb15ee5e00f49ce3ff0:

| Workflow | Result |
|---|---|
| Backend API tests | Passed |
| PostgreSQL schema and RLS integration | Passed |
| OIDC identity provider integration | Passed |
| Frontend build | Passed |
| Full-stack demo integration | Failed in Chromium UI smoke test |

The full-stack run reached API health, web response, demo login and tenant-scoped chat successfully. The browser test then timed out clicking the Conversations navigation item because a content section intercepted pointer events. This is an existing UI/E2E regression to fix and re-run; it is not evidence of a Phase 9 deployment failure.

Run: https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48142669367

## Phase 9 execution plan

1. **9.1 Audit (this document):** record existing assets, risks, constraints and CI baseline.
2. **9.2 Harden local containers:** production frontend build, pinned dependencies/images, non-root users, health checks, read-only/capability restrictions where compatible, and no public database port.
3. **9.3 Configuration and secrets:** separate local/demo and hardened profiles; fail closed on missing secrets; provide safe local secret generation and .gitignore checks.
4. **9.4 Database recovery:** versioned migrations, encrypted local backups, retention policy, restore automation and a tested restore smoke workflow.
5. **9.5 Local ingress and network:** reverse proxy, TLS for local testing, internal service network, minimal published ports.
6. **9.6 Identity and application security:** browser OIDC PKCE, secure session handling, headers, dependency/container scanning and security regression.
7. **9.7 CI/CD:** build immutable images, scan, validate Compose/config, and publish artifacts only within free GitHub allowances. No cloud deployment.
8. **9.8 Reliability:** health/readiness checks, graceful shutdown, restart policy, resource bounds, failure/recovery tests.
9. **9.9 Observability:** optional local Prometheus/Grafana/Alertmanager, dashboards and alert rules; explicitly document single-host limitations.
10. **9.10 Acceptance:** clean local install, migrations, tenant isolation, restore test, security checks, load/resilience smoke tests, runbooks and CI evidence.

## Constraints and acceptance boundaries

- No cloud account, paid hosting, paid domain, or public deployment is assumed.
- The local stack is for a portfolio demonstration and production-like engineering validation, not proof of production-scale availability.
- Local TLS may use a locally trusted/self-signed certificate; public browser trust requires a domain and certificate authority and is outside the zero-cost guarantee.
- GitHub Actions and GHCR use is subject to the account's free-tier quotas and storage limits.
- No real customer data, production credentials, or employer systems may be used.
- Do not merge this feature branch into main without explicit user approval.

## Audit conclusion

**Phase 9.1 is complete as a repository/configuration audit.** No application or infrastructure code has been changed by this audit. Phase 9.2 is the next implementation gate.
