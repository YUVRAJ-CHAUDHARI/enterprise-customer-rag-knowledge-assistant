from __future__ import annotations

import logging
import os
import time

from sqlalchemy import text

from ..database import tenant_transaction
from .object_storage import ObjectStorage

log = logging.getLogger(__name__)


def purge_one(engine) -> bool:
    """Delete object binaries first, then tenant rows; failed object deletion stays retryable."""
    with engine.begin() as connection:
        candidate = connection.execute(
            text("SELECT * FROM app.claim_retention_candidate()")
        ).mappings().first()
    if not candidate:
        return False

    tenant_id = str(candidate["tenant_id"])
    document_id = str(candidate["document_id"])
    try:
        object_uris = [uri for uri in (candidate["storage_uris"] or [])
                       if uri and uri.startswith("s3://")]
        if object_uris:
            storage = ObjectStorage()
            for uri in object_uris:
                storage.delete(uri)

        with tenant_transaction(tenant_id, engine) as connection:
            connection.execute(
                text("DELETE FROM ingestion_jobs WHERE tenant_id=:tenant AND document_id=:document"),
                {"tenant": tenant_id, "document": document_id},
            )
            connection.execute(
                text("DELETE FROM documents WHERE tenant_id=:tenant AND id=:document"),
                {"tenant": tenant_id, "document": document_id},
            )
        return True
    except Exception:
        log.exception("Retention purge failed for document %s", document_id)
        # Restore eligibility for retry; an already deleted S3 key is idempotent to delete.
        with tenant_transaction(tenant_id, engine) as connection:
            connection.execute(
                text("""
                    UPDATE documents SET lifecycle_status='deleted'
                    WHERE tenant_id=:tenant AND id=:document
                      AND lifecycle_status='deleting'
                """),
                {"tenant": tenant_id, "document": document_id},
            )
        return False


def run_retention_worker() -> None:
    from sqlalchemy import create_engine

    url = os.getenv("WORKER_DATABASE_URL")
    if not url:
        raise RuntimeError("WORKER_DATABASE_URL is required")
    engine = create_engine(url, pool_pre_ping=True)
    interval = max(30, int(os.getenv("RETENTION_POLL_SECONDS", "3600")))
    while True:
        if not purge_one(engine):
            time.sleep(interval)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_retention_worker()
