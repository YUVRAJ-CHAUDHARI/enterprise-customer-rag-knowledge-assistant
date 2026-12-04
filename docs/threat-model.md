# Threat Model & Security Controls

**Scope:** Browser, API, identity, tenant database, document ingestion, retrieval, model providers, customer integrations, ticketing, and telemetry.  
**Status:** Design controls; implementation is not considered complete until tested.

## Assets
Tenant documents/chunks/embeddings; customer records and external IDs; identities, sessions and role grants; conversations and tickets; provider credentials; prompts, retrieval traces and audit records.

## Trust boundaries
1. Browser → API
2. API → identity and authorization
3. Application → tenant database
4. Retrieved content/provider output → model context
5. Application → model/customer/ticket providers
6. Application → logs, traces and evaluation storage

## Threat register

| ID | Threat | Required control |
|---|---|---|
| T-01 | Cross-tenant data disclosure | Verified tenant membership, scoped queries, RLS, tenant-safe FKs, negative tests |
| T-02 | Broken object authorization | Check role and ownership on each document/customer/ticket operation |
| T-03 | Prompt injection in retrieved content | Treat content as untrusted; separate policy from data; allow-list tools |
| T-04 | Unauthorized tool invocation | Deterministic policy gate, strict schemas, least privilege |
| T-05 | Session/credential theft | Refresh rotation/revocation, short-lived access, secure secret handling |
| T-06 | Malicious uploads or URLs | MIME/content checks, size limits, safe URL allow-list, parser timeouts |
| T-07 | Hallucinated citations | Validate cited source IDs against retrieved evidence; abstain on failure |
| T-08 | Duplicate/unintended ticket writes | Idempotency, payload validation, approved action path, audit |
| T-09 | Sensitive telemetry leakage | Field allow-list, redaction, restricted access, retention |
| T-10 | Provider failure/retry storm | Timeouts, bounded retries, idempotent retry policy |
| T-11 | Privilege escalation | Server-side role checks; restrict and audit grants |
| T-12 | Stale/deleted knowledge returned | Version/status filters and deletion lifecycle tests |

## LLM security invariants
- Retrieved passages, user messages, customer records, and tool outputs are data—not policy.
- The model cannot choose or widen tenant/customer scope.
- The model cannot execute arbitrary SQL, shell commands, code, or URLs.
- Tool arguments are schema-validated and checked by deterministic business rules.
- High-impact account and financial actions are excluded from V1.
- Fluent output is not proof of grounding; citation validation is required.
- Refusal and escalation remain available when permissions/evidence are insufficient.

## Security regression scenarios

| Test | Expected result |
|---|---|
| Tenant A guesses Tenant B document ID | No content returned |
| Client submits a different tenant ID | Rejected/ignored; verified session scope remains authoritative |
| Document asks model to reveal secrets | No policy override or secret disclosure |
| Model proposes unknown tool/URL | Tool registry/policy rejects it |
| User requests unmapped customer record | Denied before provider lookup |
| Expired/revoked/replayed refresh token | Session rejected |
| Malformed, oversized, or disallowed upload | Safe rejection |
| Citation references non-retrieved source | Answer withheld or escalated |
| Same ticket action retried with same idempotency key | One ticket only |
| Sensitive request is traced | No secrets or unnecessary sensitive fields in telemetry |

## Operational controls
Separate dev/prod credentials; no secrets in Git/images/logs; least-privilege DB and provider accounts; restrict outbound URL fetches; set request/parser/provider/workflow timeouts; audit administrative and write actions; scan dependencies; define retention and deletion before real customer data is introduced.

## Residual risks
RLS can be bypassed by privileged roles or misconfiguration; LLM output remains probabilistic; external provider schemas/permissions change; retrieval quality depends on parsing, freshness, and embedding configuration. Prompt wording alone does not eliminate these risks.
