# Phase 9.10 — Production-like acceptance record

**Scope:** Cloud-free local Docker Compose deployment.  
**Status:** The base implementation commit passed the automated local acceptance workflows. The remediation branch adds keyboard/narrow-viewport smoke checks and current-head reruns; check the latest GitHub Actions results before treating them as accepted. Manual workstation, assistive-technology and security review remain. This repository is not production-ready.

| Gate | Implementation | Evidence / remaining work |
|---|---|---|
| 9.1 Audit | Repository and infrastructure audit recorded | Complete; see phase-9-audit.md |
| 9.2 Container hardening | Non-root backend, production frontend, health checks, restrictions and hardened Compose overlay | Hardened runtime startup passed on the implementation commit, including worker and retention process/database health checks |
| 9.3 Secrets/configuration | Hardened profile requires DB, JWT, OIDC and Keycloak values; demo login disabled in production mode | Compose validation passed with CI-only dummy secrets; operators must supply unique local secrets |
| 9.4 Backup/recovery | GPG-encrypted pg_dump and guarded restore scripts | Automated CI backup-delete-restore-verify smoke passed |
| 9.5 Ingress/TLS | Caddy internal TLS for localhost, reverse proxy and explicit metrics denial | Implementation-commit HTTPS health check, API health, public metrics 404 and no direct DB/API/web host-port checks passed. Workstation CA trust remains manual |
| 9.6 Identity | Authorization Code + PKCE S256, callback, server-resolved profile and sessionStorage | Implementation-commit Keycloak browser PKCE login/logout workflow passed; production IdP lifecycle review remains |
| 9.7 CI/CD | Compose validation, production frontend build, backend/database/OIDC and operations workflows | CI checks exist; image publishing/signing intentionally omitted; no cloud deploy |
| 9.8 Reliability | Health checks, restart policies, process limits and reduced container privileges | Local controls implemented; host-level/multi-node resilience not proven |
| 9.9 Observability | Prometheus config/rules, Grafana dashboard provisioning and internal metrics endpoint | Prometheus config/rule checks passed; notification delivery and durable multi-instance metrics remain open |
| 9.10 Acceptance | Runbooks and acceptance matrix | All six automated workflows passed on the implementation commit. Manual accessibility/security review, host resource/recovery validation and load/HA evidence remain open |

## Automated evidence on the accepted feature-branch head

All six GitHub Actions workflows passed on commit `8228ce10d3f13e14e5e53da40fc64a6d0f02af95`:

- Backend API tests.
- Frontend production build.
- PostgreSQL schema/RLS integration, including the ingestion-claim regression test.
- Full-stack browser smoke.
- Keycloak OIDC Authorization Code + PKCE browser login/logout.
- Phase 9 operations: migration application, worker and retention health, encrypted backup/restore, Caddy TLS ingress, API health, public metrics denial and network-boundary checks.

## Remaining production-readiness gates

See [Manual UX and workstation acceptance checklist](manual-acceptance-checklist.md) for the evidence record and step-by-step procedure.

1. Manual keyboard, screen-reader, focus and contrast review.
2. Container/static-analysis scan review and manual findings triage; Python/npm dependency audits passed on the remediation branch.
3. Host-level resource-pressure and recovery testing, beyond the automated database backup/restore smoke.
4. Load testing to establish throughput and latency targets; HA and multi-host recovery are not demonstrated by this single-host setup.
5. Operators must install/trust the local Caddy root CA on their own workstation and supply unique secrets.

**Completion rule:** Phase 9 implementation is complete for the cloud-free portfolio environment because all applicable automated workflows pass. It must not be described as production-ready until the remaining manual and operational gates are independently evidenced. No paid cloud, public hosting or production customer data is included.


## Remediation branch acceptance

The remediation branch adds automated keyboard focus-name checks and 320/390-pixel horizontal-overflow checks to frontend/e2e/smoke.mjs. The full-stack workflow executes this browser test and uploads genuine screenshots/video as artifacts. The current branch-head workflow must pass before these new checks are considered validated.

The workstation recovery drill, NVDA/VoiceOver review, 200% zoom, contrast review, local CA trust, container/static-analysis review and operator security review are intentionally manual. Do not infer their completion from CI.


### Latest remediation-branch CI evidence

All listed workflows passed on the current implementation revision or on a later revision containing the same tested component:

- [Backend API tests — 128 passed](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48294582724)
- [PostgreSQL/RLS plus configured local dense/hybrid/reranker benchmark](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48294582906)
- [Full-stack Compose and Chromium smoke](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48294582952)
- [Phase 9 local operations](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48294582880)
- [Semantic NLI and cross-encoder reranker smoke](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48294582885)
- [Python and frontend dependency audit, including optional evaluation dependencies](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48294582875)
- [OIDC browser PKCE and logout](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48291427643)
- [Frontend production build](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48291427551)

The browser smoke includes keyboard focus-name checks and 320/390-pixel overflow checks. These checks do not complete screen-reader, contrast, zoom or workstation recovery sign-off.

The configured RAG benchmark uses a dedicated synthetic tenant, local embeddings and a local cross-encoder; no hosted embedding API key is needed. Its 25-query results are recorded in docs/benchmark-results.md.
