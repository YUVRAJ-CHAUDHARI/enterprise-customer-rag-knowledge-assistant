# Solution Architecture

## Architectural decisions

| Concern | V1 decision | Rationale |
|---|---|---|
| Application shape | Modular monolith | Clear boundaries without premature distributed complexity |
| API | Python + FastAPI | Typed contracts and mature integration ecosystem |
| Workflow | LangGraph bounded state machine | Explicit state, transitions, retries, and escalation |
| Data | PostgreSQL + pgvector | Relational system of record and dense retrieval |
| Sparse retrieval | PostgreSQL full-text search | Avoid a second search service in V1 |
| UI | React + TypeScript | Separate support-facing experience |
| Telemetry | Langfuse + structured logs/metrics | LLM traces, latency, token and cost visibility |
| Local runtime | Docker Compose | Reproducible local environment |

These are intended stack choices. The knowledge pipeline and bounded LangGraph RAG workflow are implemented on the feature branch; external model, identity and operational integrations remain configuration-dependent.

## Logical view

```mermaid
flowchart TB
  USER[Customer / support agent] --> WEB[React support console]
  WEB --> API[FastAPI modular monolith]
  API --> AUTH[Identity, sessions, RBAC]
  AUTH --> FLOW[Bounded LangGraph workflow]
  FLOW --> RET[Hybrid retrieval]
  RET --> PG[(PostgreSQL + pgvector)]
  FLOW --> CRM[Customer API adapter]
  CRM --> CUST[(Authorized customer context)]
  FLOW --> MODEL[LLM / embedding adapters]
  FLOW --> TICKET[Ticketing adapter]
  TICKET --> HUMAN[Human support queue]
  API --> OBS[Tracing, metrics, audit]
```

## Query lifecycle
1. Validate request and authenticate the session.
2. Resolve active tenant membership and role server-side.
3. Authorize requested customer/document scope before retrieval or tool calls.
4. Classify request and choose permitted workflow path.
5. Retrieve tenant- and role-filtered dense and sparse candidates.
6. Fuse ranks and rerank candidates; assemble only authorized evidence.
7. Fetch minimum necessary customer context if required and authorized.
8. Generate a grounded answer or choose clarification/abstention/escalation.
9. Validate citations against retrieved source IDs.
10. If escalation is approved, validate ticket payload and call the ticket adapter with an idempotency key.
11. Return the outcome and correlation ID; record redacted telemetry.

## Knowledge ingestion lifecycle
Approved source → file/URL validation → text extraction → version/checksum → chunking → embedding + lexical indexing → status update. Re-indexing creates a new version. Deactivation/deletion removes content from retrieval eligibility and propagates to derived indexes.

## Workflow model

```mermaid
stateDiagram-v2
  [*] --> Authenticate
  Authenticate --> Authorize
  Authorize --> Denied: invalid membership/scope
  Authorize --> Classify
  Classify --> Retrieve
  Retrieve --> CustomerContext: authorized context required
  Retrieve --> AssessEvidence: docs only
  CustomerContext --> AssessEvidence
  AssessEvidence --> Generate: evidence sufficient
  AssessEvidence --> Clarify: missing context
  AssessEvidence --> Escalate: unsupported or sensitive
  Generate --> ValidateCitations
  ValidateCitations --> Respond: valid
  ValidateCitations --> Escalate: invalid
  Escalate --> CreateTicket: approved action
  Escalate --> HumanHandoff: manual review
  CreateTicket --> Respond
  Clarify --> Respond
  Denied --> [*]
  Respond --> [*]
  HumanHandoff --> [*]
```

The model cannot grant permissions or expand the tool registry. Authorization, state limits, action validation, and idempotency are deterministic application controls.

## Module boundaries

| Module | Owns | Must not |
|---|---|---|
| Identity/access | Sessions, membership, roles, tenant scope | Delegate authorization to model |
| Knowledge | Sources, parsing, versions, chunks, lifecycle | Trust document instructions |
| Retrieval | Filters, hybrid search, fusion, reranking | Search outside authorized scope |
| Answering | Prompt assembly, generation, citation validation | Invent source references |
| Customer adapter | Scoped customer reads | Accept arbitrary unverified IDs |
| Workflow | State transitions, retries, escalation | Run unrestricted generated code |
| Ticket adapter | Validated ticket creation | Execute financial/account mutations |
| Observability | Traces, metrics, redaction, audit | Store secrets or unnecessary PII |

## Trust boundaries and failure handling
- Browser input is untrusted; validate every request.
- Tenant context is derived from authenticated membership, not a request field.
- Retrieved documents and API responses are untrusted content.
- Model output is untrusted; validate tool arguments and citations.
- External calls use narrow credentials, timeouts, allow-lists, and audit events.
- Authorization failures fail closed; weak evidence leads to abstention; ticket provider failures must clearly report that no ticket was created.
- Use a modular monolith for V1; introduce distributed services only when evidence justifies them.

See [database design](database-design.md) and [threat model](threat-model.md).
