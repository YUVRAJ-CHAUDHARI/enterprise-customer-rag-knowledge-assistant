# Phase 9.10 — Production-like acceptance record

**Scope:** Cloud-free local Docker Compose deployment.  
**Status:** In progress — this repository is not production-ready.

| Gate | Implementation | Evidence / remaining work |
|---|---|---|
| 9.1 Audit | Repository and infrastructure audit recorded | Complete; see phase-9-audit.md |
| 9.2 Container hardening | Non-root backend, production frontend, health checks, restrictions and hardened Compose overlay | Compose and production image checks are in CI; full-stack runtime acceptance pending |
| 9.3 Secrets/configuration | Hardened profile requires DB, JWT, OIDC and Keycloak values; demo login disabled in production mode | Compose validation passed with CI-only dummy secrets; operator must provide real local secrets |
| 9.4 Backup/recovery | GPG-encrypted pg_dump and guarded restore scripts | Automated CI backup-delete-restore-verify smoke passed in Phase 9 operations workflow |
| 9.5 Ingress/TLS | Caddy internal TLS, reverse proxy and metrics route restriction | Compose config validated; actual browser trust and local workstation test pending |
| 9.6 Identity | Authorization Code + PKCE S256, callback, server-resolved profile and session storage | Browser Playwright test added to Keycloak workflow; latest result pending; production IdP lifecycle review remains |
| 9.7 CI/CD | Compose validation, production frontend build, backend/database/OIDC and operations workflows | CI checks exist; image publishing/signing intentionally omitted; cloud deploy not used |
| 9.8 Reliability | Health checks, restart policies, process limits and reduced container privileges | Local controls implemented; host-level/multi-node resilience not proven |
| 9.9 Observability | Prometheus config/rules, Grafana dashboard provisioning and internal metrics endpoint | Prometheus config/rule checks passed; notification delivery and durable multi-instance metrics remain open |
| 9.10 Acceptance | Runbooks and acceptance matrix | Pending current-head green CI, PKCE browser result, Caddy runtime test, manual accessibility/security review and load/recovery validation |

## Remaining acceptance blockers

1. Current-head full-stack Chromium smoke must pass, including mobile navigation, logout cleanup and cross-tenant denial.
2. Current-head browser PKCE login/logout workflow must pass against local Keycloak.
3. Caddy HTTPS ingress and internal-only metrics exposure must be verified in a running hardened stack.
4. Manual keyboard, screen-reader, focus and contrast review is still required.
5. Dependency/container vulnerability review and host resource/recovery tests remain outstanding.
6. No load test establishes production throughput, latency SLOs, HA or multi-host recovery.

**Completion rule:** Phase 9 can be called implemented for a cloud-free portfolio environment only after applicable automated workflows pass. It must not be called production-ready until all blockers are independently evidenced. No paid cloud, public hosting or production customer data is included.
