# Dependency security review

**Scope:** Python and frontend dependency vulnerability audit for the synthetic portfolio application. This is not a full application penetration test or container image assessment.

## Automated checks

The remediation branch adds:

- .github/workflows/security-audit.yml — runs pip-audit against installed Python dependencies including the optional NLI/reranker evaluation extra, and npm audit with high-severity threshold.
- .github/dependabot.yml — weekly update monitoring for pip, npm and GitHub Actions dependencies.

Verified CI evidence:

- Dependency audit workflow on the current remediation branch head: [run 48295179987](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48295179987) — Python audit reported no known vulnerabilities; frontend audit reported 0 vulnerabilities.
- The initial scan identified pytest 8.4.2 with PYSEC-2026-1845. The development dependency was upgraded to pytest >=9.0.3,<10, which is the listed fixed version range.
- The latest audit also installs and audits the optional sentence-transformers evaluation dependency. The audit skips the repository's editable local package itself; its declared and installed dependencies are audited.

## Remaining security review

- [ ] Review container images with a vulnerability scanner (for example, Trivy) and triage critical/high findings.
- [ ] Review static-analysis and secret-scanning results.
- [ ] Review OIDC issuer/audience/redirect/PKCE settings and provider session policy.
- [ ] Review ticket approval separation-of-duties, tenant RLS and audit redaction.
- [ ] Review object-store IAM/KMS/bucket versioning/retention and ClamAV fail-closed behavior.
- [ ] Review backup encryption, key custody and restore permissions.
- [ ] Perform manual threat-model walkthrough and targeted penetration testing.

A clean dependency audit means no known dependency vulnerabilities were reported by these two scanners at the time of the run. It does not establish that application code, infrastructure configuration or deployment is secure or production-ready.


## Portfolio-release branch-head checks

The following automated checks all completed successfully on commit `43c2c153aeb5c10a28d3a2aab413acc22e063597`:

- [Backend API tests](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48295179630)
- [PostgreSQL/RLS and configured retrieval benchmark](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48295179976)
- [Frontend build](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48295179491)
- [Full-stack Chromium smoke](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48295179580)
- [Keycloak/OIDC browser integration](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48295179834)
- [Semantic NLI and reranker smoke](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48295179551)
- [Dependency audit](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48295179987)
- [Phase 9 local operations](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48295179513)

The dependency scan is limited to Python and npm packages. Container images, application-specific static analysis, secrets, live infrastructure and manual penetration testing are not covered by that result.