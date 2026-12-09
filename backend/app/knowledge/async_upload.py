from __future__ import annotations

import hashlib
import uuid

from sqlalchemy import text

from ..database import tenant_transaction
from .object_storage import ObjectStorage


def queue_upload(tenant_id: str, filename: str, content: bytes) -> dict:
    checksum = hashlib.sha256(content).hexdigest()
    document_id = str(uuid.uuid4())
    version_id = str(uuid.uuid4())
    uri = ObjectStorage().put(tenant_id, document_id, version_id, filename, content)
    try:
        with tenant_transaction(tenant_id) as connection:
            existing = connection.execute(text("""
                SELECT d.id, v.id AS version_id, v.version_number
                FROM documents d JOIN document_versions v
                  ON v.tenant_id=d.tenant_id AND v.document_id=d.id
                WHERE d.tenant_id=:tenant_id AND v.checksum_sha256=:checksum
                  AND d.lifecycle_status='active' LIMIT 1
            """), {"tenant_id": tenant_id, "checksum": checksum}).mappings().first()
            if existing:
                ObjectStorage().delete(uri)
                return {"document_id": str(existing["id"]), "version": existing["version_number"],
                        "duplicate": True, "status": "ready"}
            connection.execute(text("""
                INSERT INTO documents(id, tenant_id, source_type, title, lifecycle_status)
                VALUES (:id,:tenant_id,'upload',:filename,'active')
            """), {"id": document_id, "tenant_id": tenant_id, "filename": filename})
            connection.execute(text("""
                INSERT INTO document_versions(id,tenant_id,document_id,version_number,
                  checksum_sha256,mime_type,storage_uri,extraction_status,
                  chunking_profile,parser_version)
                VALUES (:version_id,:tenant_id,:document_id,1,:checksum,:mime,:uri,
                  'pending','word-900-overlap-150-v1','pypdf-docx-ocr-v1')
            """), {"version_id": version_id, "tenant_id": tenant_id, "document_id": document_id,
                    "checksum": checksum,
                    "mime": "application/pdf" if filename.lower().endswith(".pdf") else
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    "uri": uri})
            connection.execute(text("""
                UPDATE documents SET current_version_id=:version_id WHERE tenant_id=:tenant_id AND id=:id
            """), {"version_id": version_id, "tenant_id": tenant_id, "id": document_id})
            for role in ("tenant_admin", "support_agent"):
                connection.execute(text("""
                    INSERT INTO document_role_grants(tenant_id,document_id,role_code,permission)
                    VALUES (:tenant_id,:document_id,:role,'read')
                """), {"tenant_id": tenant_id, "document_id": document_id, "role": role})
            connection.execute(text("""
                INSERT INTO ingestion_jobs(tenant_id,document_id,document_version_id,job_type,status)
                VALUES (:tenant_id,:document_id,:version_id,'ingest','queued')
            """), {"tenant_id": tenant_id, "document_id": document_id, "version_id": version_id})
    except Exception:
        ObjectStorage().delete(uri)
        raise
    return {"document_id": document_id, "version_id": version_id, "version": 1,
            "duplicate": False, "status": "queued", "storage": "private-object-storage"}
