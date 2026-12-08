# Phase 8 — Enterprise UI validation

## Implemented workspace

The React/TypeScript workspace provides these API-backed views:

- Overview: live counts from tenant-scoped documents, approvals and demo tickets; current-session message count is explicitly labeled.
- Conversations: support chat, workflow name, abstention reason, claim-support status and source citation details.
- Knowledge base: PDF/DOCX upload, tenant-scoped document listing and deletion.
- Customers: customer context lookup through the authenticated API; only returned allow-listed fields are rendered.
- Escalations: create synthetic demo tickets with an idempotency key and inspect the current tenant ticket queue.
- Agent approvals: inspect pending/decided requests; approve/reject controls are shown only to tenant administrators, with API enforcement remaining authoritative.
- Audit & access: tenant-admin audit events and process-local Prometheus metrics snapshot.

## API behavior

- GET /tickets is restricted to support agents and tenant administrators and filters records by authenticated tenant.
- Existing knowledge, customer, approval and audit endpoints continue to enforce server-side authorization.
- The browser does not treat hidden controls as a security boundary.
- The UI does not invent confidence percentages. It distinguishes cited answers, claim-support checks and abstentions.

## Validation performed

- Production TypeScript/Vite build is required in frontend-build.yml.
- Backend API tests cover ticket queue role and tenant scoping.
- Full-stack Compose smoke test verifies that the application can start and that the authenticated chat flow responds.
- Responsive breakpoints and semantic labels/status announcements are implemented in the stylesheet and components.

## Validation still required

- Capture genuine screenshots and a short screen recording from a running browser session.
- Manually verify keyboard-only navigation, visible focus, screen-reader announcements and color contrast.
- Test representative narrow mobile, tablet and desktop viewports in a real browser.
- Verify complete user flows against configured external customer/ticket providers; the current ticket queue is a synthetic in-memory demo.
