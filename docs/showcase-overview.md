# Project Showcase Overview

## One-line pitch
A multi-tenant AI customer-support assistant that combines versioned product knowledge, authorized customer context, evidence-grounded answers, and controlled human escalation.

## The business problem
Support teams often switch between documentation, CRM/customer records, and ticketing systems to answer one request. A generic chatbot can produce unsupported instructions, disclose another customer's information, or initiate an action without proper approval.

## Proposed solution
A support-facing application that authenticates the user, resolves tenant and customer permissions, retrieves approved knowledge, fetches only permitted customer context, and then answers with citations, asks for clarification, abstains, or escalates.

## What makes this more than a document chatbot?
- **Knowledge + customer context:** product guidance can be combined with authorized account information.
- **Security as an application property:** tenant membership, role checks, customer mapping, document ACLs, and database RLS are outside model control.
- **Evidence-first responses:** hybrid retrieval, reranking, citation validation, and abstention.
- **Bounded actions:** human escalation and an idempotent ticket adapter; no autonomous financial/account mutations.
- **Measurable quality:** retrieval, citation, answer, security, latency, token, and cost evaluation.

## Target users and buyer
- SaaS support teams handling recurring product and account questions.
- Support operations leaders seeking faster first-line resolution and consistent answers.
- SaaS engineering teams needing a secure assistant integrated with existing customer systems.

## V1 scope
Included: multi-tenant identity/RBAC, approved document ingestion, hybrid RAG, customer-context read adapter, bounded workflow, citations/abstention, human escalation, mock ticketing, evaluation and observability.

Excluded: autonomous refunds or subscription changes, GraphRAG, voice support, open-ended multi-agent autonomy, Kubernetes/Kafka, and multiple vector databases.

## Architecture at a glance
![System architecture](assets/system-architecture.svg)

The target stack is a Python/FastAPI modular monolith, LangGraph bounded workflow, PostgreSQL 16 + pgvector, React + TypeScript, provider adapters, Docker Compose, and Langfuse/structured telemetry. These are design choices; the status table in the root README is the source of truth for what is actually implemented.

## Demonstration path
1. Ask a product question and inspect source citations.
2. Troubleshoot a synthetic SSO issue using an approved runbook.
3. Ask an account question and verify customer authorization.
4. Attempt cross-customer and cross-tenant access and confirm denial.
5. Inject malicious instructions into a test document and verify policy is not overridden.
6. Ask an unsupported roadmap question and confirm abstention.
7. Escalate a blocking issue and verify a single idempotent mock ticket.

Detailed prompts, seeded fictional data, expected outcomes, and screenshot capture instructions: [Demo scenarios](demo-scenarios.md).

## Current maturity
**Design + database foundation published.** The PostgreSQL 16 + pgvector schema is in the repository and a GitHub Actions workflow applies it and checks structural invariants. The application API, authentication integration, ingestion/retrieval, workflow, UI, and end-to-end scenarios remain future implementation work.

## What a reviewer can inspect today
- Product requirements and acceptance criteria
- Logical architecture and trust boundaries
- Executable database schema and setup notes
- Threat model and security test plan
- Evaluation methodology and proposed (not measured) targets
- Delivery roadmap and synthetic demo scripts

## Portfolio integrity
This is an independent portfolio project. Use fictional data only. Do not include employer/client source code, customer records, credentials, screenshots of internal systems, or claims of production deployment. Proposed targets must never be represented as achieved results.
