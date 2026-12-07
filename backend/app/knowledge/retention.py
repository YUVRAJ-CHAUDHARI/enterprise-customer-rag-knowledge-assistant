from __future__ import annotations

import os
import time

from sqlalchemy import text

from ..database import tenant_transaction
from .object_storage import ObjectStorage


def purge_one(engine) -> bool:
    with engine.begin() as connection:
        candidate = connection.execute(text("SELECT * FROM app.claim_retention_candidate()")).mappings().first()
    if not candidate:
        return False
    tenant_id, document_id = str(candidate["tenant_id"]), str(candidate["document_id"])
    storage = ObjectStorage()
    for uri in candidate["storage_uris"] or []:
        storage.delete(uri)
    with tenant_transaction(tenant_id, engine) as connection:
        connection.execute(text("DELETE FROM documents WHERE tenant_id=:tenant_id AND id=:id"),
                           {"tenant_id": tenant_id, "id": document_id})
    return True


def run_retention_worker() -> None:
    from sqlalchemy import create_engine
    url = os.getenv("WORKER_DATABASE_URL")
    if not url:
        raise RuntimeError("WORKER_DATABASE_URL is required")
    engine = create_engine(url, pool_pre_ping=True)
    interval = int(os.getenv("RETENTION_POLL_SECONDS", "3600"))
    while True:
        if not purge_one(engine):
            time.sleep(interval)


if __name__ == "__main__":
    run_retention_worker()
