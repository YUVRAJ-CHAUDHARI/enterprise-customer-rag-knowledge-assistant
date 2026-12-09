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

The implemented stack is a Python/FastAPI modular monolith, bounded LangGraph workflow, PostgreSQL 16 + pgvector, React + TypeScript, provider adapters, Docker Compose, structured telemetry and optional OpenTelemetry. Dense embeddings and cross-encoder reranking are configurable; use the root README and implementation status for the exact validation boundaries.

## Demonstration path
1. Ask a product question and inspect source citations.
2. Troubleshoot a synthetic SSO issue using an approved runbook.
3. Ask an account question and verify customer authorization.
4. Attempt cross-customer and cross-tenant access and confirm denial.
5. Inject malicious instructions into a test document and verify policy is not overridden.
6. Ask an unsupported roadmap question and confirm abstention.
7. Submit a blocking issue for tenant-admin approval, approve it as a different administrator, and verify one idempotent mock ticket is created.

Detailed prompts, seeded fictional data, expected outcomes, and screenshot capture instructions: [Demo scenarios](demo-scenarios.md).

## Current maturity
**Implemented synthetic full-stack MVP; external and production validation remains open.** The repository includes FastAPI APIs, PostgreSQL migrations/RLS, PDF/DOCX ingestion, optional S3/ClamAV worker paths, sparse/dense/hybrid retrieval, optional cross-encoder reranking, bounded LangGraph orchestration, OIDC/Keycloak integration, governed ticket approvals, React support console, telemetry, hardened local Compose and CI browser/operations checks. CI validates the default local paths. Configured embedding/reranker/NLI benchmarks, live external providers, manual accessibility, host-level recovery and production security review remain acceptance work.

## What a reviewer can inspect today
- Product requirements and acceptance criteria
- Logical architecture and trust boundaries
- Executable database schema and setup notes
- Threat model and security test plan
- Evaluation methodology and proposed (not measured) targets
- Delivery roadmap and synthetic demo scripts

## Portfolio integrity
This is an independent portfolio project. Use fictional data only. Do not include employer/client source code, customer records, credentials, screenshots of internal systems, or claims of production deployment. Proposed targets must never be represented as achieved results.
