# Manual UX and workstation acceptance checklist

**Purpose:** record checks that GitHub Actions cannot honestly complete on an operator's workstation. Use synthetic data only. Do not attach screenshots containing real customer, employer or personal information.

Record the date, OS/browser, tester, result and evidence for every item. Do not mark the release gate complete while any required item is unchecked.

## Accessibility and UX

- [ ] Keyboard-only: start from a fresh page load; reach every navigation item, form field, action button, dialog and table control using Tab/Shift+Tab; activate with Enter/Space; verify focus order follows the visual order.
- [ ] Focus visibility: verify the active control always has a visible focus indicator and focus is not trapped or lost after route changes, loading, errors or modal interactions.
- [ ] Screen reader: test with NVDA + Firefox/Chrome on Windows or VoiceOver + Safari on macOS; verify page landmarks, headings, control names, table headers, status announcements, errors and login/logout state.
- [ ] Zoom/reflow: test 200% browser zoom and 320 CSS-pixel viewport; verify no clipped controls, hidden content or unintended horizontal scrolling.
- [ ] Contrast: check text, disabled controls, status pills, borders, focus indicators and error/success states against WCAG 2.2 AA contrast targets.
- [ ] Forms: verify labels are programmatically associated, required fields are announced, validation errors are actionable and keyboard focus moves to the relevant error.
- [ ] Dynamic updates: verify chat responses, upload state, approval outcomes and API errors are announced without requiring a visual-only cue.
- [ ] Responsive layouts: manually inspect 320, 390, 768, 1024 and 1440 CSS-pixel widths.

Automated browser smoke coverage is in frontend/e2e/smoke.mjs. It checks keyboard focus names, 320/390-pixel overflow, login/logout, role separation and tenant-session cleanup. It is not a substitute for assistive-technology testing.

## Workstation backup and recovery

Perform this only on a disposable local Compose database. Never test destructive restore against a database containing important user data.

- [ ] Confirm the Compose stack is healthy and the database contains only synthetic test fixtures.
- [ ] Generate an encrypted backup using scripts/backup-postgres.sh; confirm the output file is non-empty and has restrictive filesystem permissions.
- [ ] Verify the backup cannot be decrypted with an incorrect passphrase.
- [ ] Restore with scripts/restore-postgres.sh into a disposable database after explicitly setting CONFIRM_RESTORE=YES.
- [ ] Verify migrations, tenant rows, document metadata, RLS and application health after restore.
- [ ] Run the full API/browser smoke suite against the restored database.
- [ ] Record recovery duration, backup size, restore duration, and any data loss window.
- [ ] Verify local Caddy CA trust and HTTPS ingress from the workstation browser.
- [ ] Verify a backup is retained outside the machine/volume being tested; local backup on the same disk is not disaster recovery.

CI has an encrypted PostgreSQL backup/restore smoke test. A successful CI restore does not prove the operator's workstation, credentials, filesystem, Docker installation or recovery procedure.

## Security review

- [ ] Review dependency and container image scan findings; classify and remediate critical/high vulnerabilities.
- [ ] Verify secrets are unique, excluded from Git, not present in frontend bundles and not written to logs.
- [ ] Verify the hardened profile exposes only the intended Caddy ingress and does not expose PostgreSQL or the API directly.
- [ ] Verify OIDC issuer, audience, redirect URIs, PKCE, session expiry, logout and membership revocation with the intended IdP configuration.
- [ ] Verify object-store bucket policy, encryption/KMS permissions, versioning, noncurrent-version expiry and retention/legal-hold policy.
- [ ] Verify ClamAV availability and fail-closed behavior where malware scanning is required.
- [ ] Review audit-log redaction, tenant isolation and approval separation-of-duties behavior.

## Sign-off record

| Field | Value |
|---|---|
| Tester | |
| Date/time | |
| OS and version | |
| Browser and version | |
| Screen reader and version | |
| Backup/restore duration | |
| Security scan reference | |
| Open findings | |
| Final result | Pending |
