# Enterprise Customer RAG Knowledge Assistant

A portfolio project for a secure customer-support knowledge assistant combining enterprise RAG, customer-specific data access, controlled support workflows and evaluation.

## Project status

**Phase 1 — database foundation:** initial PostgreSQL/pgvector schema and local Docker setup committed. Application APIs, authentication, ingestion workers, retrieval, UI and evaluation are not implemented yet.

## Database foundation

- PostgreSQL 16 + pgvector
- Tenant-scoped membership and role model
- Explicit mapping between customer logins and customer records
- Composite tenant-safe foreign keys
- Row-level security policies
- Versioned documents, chunks, dense embeddings and full-text search
- Conversations, tickets, tool logs, retrieval evidence, feedback and audit records
- Hashed refresh-session records

## Run locally

1. Copy `.env.example` to `.env` and set a strong local password.
2. Run `docker compose up -d db`.
3. Follow the verification and security notes in [database/README.md](database/README.md).

The SQL baseline is [database/schema.sql](database/schema.sql); the data model and security boundaries are documented in [docs/database-design.md](docs/database-design.md).

## Scope and safety

This repository uses synthetic/demo data only. Do not add employer, customer, production, payment-card or credential data. The LLM is never an authorization authority and must not execute arbitrary SQL. Ticket creation is a controlled server-side operation.

## Planned implementation sequence

1. Database baseline and local setup
2. Backend configuration, SQLAlchemy models and Alembic migration workflow
3. Authentication, tenant membership and authorization tests
4. Document ingestion and hybrid retrieval
5. Customer-data adapters and bounded LangGraph workflow
6. Controlled escalation and ticket creation
7. Evaluation, observability, frontend and CI

Performance and quality metrics are targets until measured by the project's evaluation suite.
