# Knowledge Pipeline

## Architecture

The ingestion path is: authenticated upload → PDF/DOCX extraction → chunking with source provenance → optional embedding generation → tenant-scoped persistence → sparse/dense retrieval → Reciprocal Rank Fusion → cited deterministic response.

## Supported formats and extraction

- PDF: extracts embedded page text and records page numbers. Image-only/scanned PDFs are sent through Tesseract OCR (Tesseract and Poppler must be installed); extraction fails closed when OCR is unavailable or yields no readable text.
- DOCX: extracts paragraphs, heading context and table rows.
- Upload API accepts PDF/DOCX only and enforces a 10 MB request-file limit.
- Chunking uses word windows with overlap and retains page and section metadata.
- SHA-256 content checksums provide tenant-scoped idempotency. Re-uploading identical bytes returns the existing document version; changed content under the same filename creates a new version.

## PostgreSQL and pgvector persistence

When DATABASE_URL is configured, the API initializes PostgresKnowledgeStore and persists:
- documents: logical document and current version pointer.
- document_versions: immutable checksum, MIME type, parser/chunking profile and extraction status.
- document_chunks: extracted text, token count, page/section metadata, generated English tsvector and optional vector(1536).
- document_role_grants: default read access for tenant_admin and support_agent roles.
- ingestion_jobs: successful ingestion and soft-delete lifecycle records.

A numbered migration seeds stable UUIDs for the fictional Northstar and BluePeak tenants. Docker Compose also seeds these IDs during fresh-volume initialization. The signed demo principal supplies tenant scope; callers cannot submit a tenant ID to choose another tenant. Each database operation uses a transaction-local app.tenant_id setting and database RLS policies.

The API's demo login uses synthetic identities and fixed tenant mapping. This is not a substitute for production membership lookup, OIDC, user provisioning or tenant lifecycle management.

## Embeddings and hybrid retrieval

Set OPENAI_API_KEY to enable the OpenAI-compatible embedding adapter. The default model is text-embedding-3-small with 1536 dimensions, matching the schema's vector(1536). Without a key, indexing continues without vectors and retrieval uses PostgreSQL full-text search only.

With vectors available, search computes:
- Sparse rank from PostgreSQL websearch_to_tsquery and ts_rank_cd.
- Dense rank from pgvector cosine distance.
- Reciprocal Rank Fusion with k=60.

Search joins document grants and filters active documents before ranking. The customer role has no default document grant. Retrieval results carry document/version, section/page, chunk ID and ranking provenance.

## API

- POST /knowledge/documents — multipart upload field file.
- GET /knowledge/documents — support-staff document library.
- POST /knowledge/search — JSON query and optional limit.
- DELETE /knowledge/documents/{document_id} — soft-delete the document and its versions.
- POST /chat — uses the uploaded-knowledge retrieval path when indexed chunks exist; otherwise it falls back to the original tenant-filtered synthetic fixture corpus.

## Local setup

Copy .env.example to .env and set unique local secrets. For a fresh database volume:

    docker compose down -v
    docker compose up --build

The API uses app_runtime rather than the PostgreSQL bootstrap user. On an existing database volume, Docker init scripts do not rerun; apply numbered migrations with the dedicated migration connection and provision runtime credentials separately.

For semantic embeddings, configure OPENAI_API_KEY and EMBEDDING_MODEL in the API environment. Do not commit secrets. Embedding requests send document text to the configured provider; use only approved content and an appropriate data-processing configuration.

Run backend tests:

    cd backend
    pip install -e ".[dev]"
    pytest -q

Run PostgreSQL integration tests after applying migrations and provisioning the least-privilege app_runtime role:

    DATABASE_ADMIN_URL=... DATABASE_URL=... pytest -q database/tests

## Versioning and deletion

A changed file with the same tenant and filename creates a new immutable document version and moves current_version_id to it. Previous versions remain available for audit but search only uses the current version. Delete is a soft-delete: the document is hidden from search and listing, and versions are marked deleted. The retention worker selects documents after the configured 30-day grace period, deletes S3 object versions referenced by the document, then removes the database document and dependent version/chunk/ACL rows. Failed object deletion leaves the database record eligible for retry. Configure bucket versioning/lifecycle, backup expiry and legal-hold controls separately; the worker cannot verify those infrastructure policies.

## Explicit production gaps

- S3-compatible object storage is optional and must be configured. Server-side encryption is requested by the adapter (AES-256 by default or KMS when configured), but bucket policy, KMS key policy, versioning, public-access blocks, backups and lifecycle settings require infrastructure validation.
- OCR requires Tesseract and Poppler runtime packages; scanned-document quality and mixed digital/scanned page behavior still need representative fixture tests.
- ClamAV scanning is fail-closed when required. Validate the actual ClamAV daemon, signature-update operations, timeouts and maximum stream size in the deployment environment.
- The asynchronous worker and retention worker are implemented, but need operational validation for concurrency, crash recovery, alerting, dead-letter handling and object-store failure scenarios.
- OIDC token validation and database membership resolution are implemented behind OIDC configuration; provider-specific claims, provisioning, key rotation, account lifecycle and production identity-provider tests remain deployment work.
- Retrieval supports sparse/dense RRF and optional cross-encoder reranking. A reranker is not active unless RERANKER_MODEL and its optional dependency are configured.
- Retrieval metric calculation is implemented, but a frozen gold dataset, benchmark execution, thresholds and measured results are still pending.
- In-memory fallback and synthetic demo login remain available only for local demos/tests. They are not production identity or persistence modes.

This is a portfolio implementation, not a production-ready support platform.
