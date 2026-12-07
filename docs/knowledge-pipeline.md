# Knowledge Pipeline

## Scope

This phase adds a runnable document-to-retrieval path for PDF and DOCX support knowledge. The current adapter stores extracted chunks in process memory so the pipeline can be exercised independently of the database foundation. PostgreSQL/pgvector persistence, document lifecycle transactions, OCR and asynchronous job workers remain follow-on integration work.

## Flow

1. Authenticated user uploads a PDF or DOCX through the knowledge upload API.
2. API enforces a 10 MB upload limit and derives tenant scope from the signed demo principal.
3. Parser extracts PDF page text or DOCX paragraphs, headings and table rows.
4. Chunker creates bounded word-window chunks with configurable overlap and source metadata.
5. SHA-256 checksum prevents duplicate content ingestion within the same tenant.
6. Embedding adapter calls an OpenAI-compatible embeddings endpoint (text-embedding-3-small, 1536 dimensions) when OPENAI_API_KEY is configured. Without a key, ingestion remains usable with sparse retrieval only.
7. Search computes BM25-style sparse scores and optional cosine dense scores, then fuses ranked lists with Reciprocal Rank Fusion (RRF).

## API

- POST /knowledge/documents — multipart upload field file; PDF/DOCX only.
- GET /knowledge/documents — list current-process documents for the authenticated tenant.
- POST /knowledge/search — JSON body with query and optional limit.

The endpoints are demo APIs and use in-memory storage. Restarting the backend clears uploaded knowledge. Existing /chat still uses its original synthetic fixture corpus; this pipeline is exposed through the dedicated knowledge search endpoint and is not yet the chat retrieval source.

## Local setup

Install backend dependencies with pip install -e ".[dev]". Optional semantic embeddings:

    export OPENAI_API_KEY="..."
    export EMBEDDING_MODEL="text-embedding-3-small"

For PowerShell, use $env:OPENAI_API_KEY="...". Never commit API keys. Without the key, the API reports sparse fallback behavior and does not fabricate vectors.

Run tests:

    cd backend
    pytest -q

## Operational and security boundaries

- Tenant ID comes from the authenticated principal, never a multipart field or query parameter.
- Search filters records by tenant before ranking.
- PDF parsing is text extraction only; scanned/image-only PDFs require a future OCR adapter and currently return a clear validation error.
- Uploads are held in memory and are not retained as original files.
- Production rollout requires malware scanning, archive-bomb controls, content moderation/classification, encrypted object storage, PostgreSQL transactions with RLS, document ACL checks, deletion propagation, durable job retries and audit events.
- Embedding calls send document text to the configured provider. Use only approved content and a provider/data-processing configuration suitable for the tenant.

## Current limitations

This is an executable portfolio pipeline, not a production document service. It does not yet persist documents, document versions, chunks or ingestion jobs in PostgreSQL. The in-memory store is process-local and not suitable for multiple API replicas. Semantic retrieval is enabled only when all indexed chunks have embeddings; otherwise search uses sparse ranking. No OCR, reranker, multilingual tokenizer or hosted vector index is configured.
