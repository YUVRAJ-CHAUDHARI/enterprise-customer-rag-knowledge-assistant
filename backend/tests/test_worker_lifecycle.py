from contextlib import contextmanager
from io import BytesIO

import pytest

from app.knowledge import async_upload, object_storage, retention, worker
from app.knowledge.chunking import DocumentChunk
from app.knowledge.documents import ExtractedPage
from app.knowledge.scanning import MalwareScanError


class Result:
    def __init__(self, row=None):
        self.row = row

    def mappings(self):
        return self

    def first(self):
        return self.row


class Connection:
    def __init__(self, claimed=None):
        self.claimed = claimed
        self.statements = []

    def execute(self, statement, params=None):
        sql = str(statement)
        self.statements.append((sql, params or {}))
        if "claim_ingestion_job" in sql:
            return Result(self.claimed)
        if "claim_retention_candidate" in sql:
            return Result(self.claimed)
        return Result()


class Engine:
    def __init__(self, connection):
        self.connection = connection

    @contextmanager
    def begin(self):
        yield self.connection


def job(attempt_count=1):
    return {
        "tenant_id": "tenant-1",
        "job_id": "job-1",
        "version_id": "version-1",
        "storage_uri": "s3://private-bucket/tenants/tenant-1/guide.pdf",
        "attempt_count": attempt_count,
    }


def install_worker_fakes(monkeypatch, conn, storage, scan=None):
    monkeypatch.setattr(worker, "tenant_transaction",
                        lambda *_args, **_kwargs: _transaction(conn))
    monkeypatch.setattr(worker, "ObjectStorage", lambda: storage)
    monkeypatch.setattr(worker, "scan_bytes", scan or (lambda _content: None))
    monkeypatch.setattr(worker, "extract_document",
                        lambda _name, _content: [ExtractedPage("A synthetic support guide.", 1)])
    monkeypatch.setattr(worker, "chunk_pages",
                        lambda _pages: [DocumentChunk(0, "A synthetic support guide.", 1, None, 5)])

    class NoEmbeddings:
        def embed(self, _texts):
            raise worker.EmbeddingConfigurationError("not configured")

    monkeypatch.setattr(worker, "OpenAIEmbeddingProvider", NoEmbeddings)


@contextmanager
def _transaction(connection):
    yield connection


def test_worker_marks_successful_ingestion(monkeypatch):
    conn = Connection(job())
    storage = type("Storage", (), {"get": lambda self, _uri: b"document"})()
    install_worker_fakes(monkeypatch, conn, storage)

    assert worker.process_one(Engine(conn)) is True
    sql = "\n".join(statement for statement, _ in conn.statements)
    assert "extraction_status='ready'" in sql
    assert "status='succeeded'" in sql


def test_worker_requeues_transient_storage_failure(monkeypatch):
    conn = Connection(job(attempt_count=1))

    class BrokenStorage:
        def get(self, _uri):
            raise RuntimeError("temporary object-store outage")

    install_worker_fakes(monkeypatch, conn, BrokenStorage())
    assert worker.process_one(Engine(conn)) is True
    version_update = [(sql, params) for sql, params in conn.statements if "UPDATE document_versions" in sql][-1]
    job_update = [(sql, params) for sql, params in conn.statements if "UPDATE ingestion_jobs" in sql][-1]
    assert version_update[1]["state"] == "pending"
    assert job_update[1]["status"] == "queued"


def test_worker_marks_exhausted_retries_failed(monkeypatch):
    conn = Connection(job(attempt_count=3))

    class BrokenStorage:
        def get(self, _uri):
            raise RuntimeError("persistent object-store outage")

    install_worker_fakes(monkeypatch, conn, BrokenStorage())
    assert worker.process_one(Engine(conn)) is True
    version_update = [(sql, params) for sql, params in conn.statements if "UPDATE document_versions" in sql][-1]
    job_update = [(sql, params) for sql, params in conn.statements if "UPDATE ingestion_jobs" in sql][-1]
    assert version_update[1]["state"] == "failed"
    assert job_update[1]["status"] == "failed"


def test_worker_marks_malware_as_permanent_failure(monkeypatch):
    conn = Connection(job(attempt_count=1))
    storage = type("Storage", (), {"get": lambda self, _uri: b"infected"})()

    def infected(_content):
        raise MalwareScanError("malware detected")

    install_worker_fakes(monkeypatch, conn, storage, scan=infected)
    assert worker.process_one(Engine(conn)) is True
    retry = [(sql, params) for sql, params in conn.statements if "UPDATE ingestion_jobs" in sql][-1]
    assert retry[1]["status"] == "failed"
    assert retry[1]["code"] == "MALWARE_REJECTED"


def test_worker_returns_false_when_no_job_is_available():
    conn = Connection()
    assert worker.process_one(Engine(conn)) is False


def test_object_storage_uses_kms_and_safe_object_keys(monkeypatch):
    calls = {}

    class FakeS3:
        def put_object(self, **kwargs):
            calls["put"] = kwargs

        def get_object(self, **kwargs):
            calls["get"] = kwargs
            return {"Body": BytesIO(b"payload")}

        def delete_object(self, **kwargs):
            calls["delete"] = kwargs

    monkeypatch.setenv("S3_BUCKET", "private-bucket")
    monkeypatch.setenv("S3_KMS_KEY_ID", "kms-key-test")
    monkeypatch.setattr(object_storage.boto3, "client", lambda *_args, **_kwargs: FakeS3())
    storage = object_storage.ObjectStorage()
    uri = storage.put("tenant-1", "doc-1", "version-1", "../unsafe/guide.pdf", b"payload")

    assert uri.startswith("s3://private-bucket/tenants/tenant-1/documents/doc-1/")
    assert calls["put"]["ServerSideEncryption"] == "aws:kms"
    assert calls["put"]["SSEKMSKeyId"] == "kms-key-test"
    assert "../unsafe/" not in calls["put"]["Key"]
    assert storage.get(uri) == b"payload"
    storage.delete(uri)
    assert calls["delete"]["Bucket"] == "private-bucket"


def test_object_storage_rejects_non_s3_uris():
    with pytest.raises(ValueError, match="Invalid S3 object URI"):
        object_storage.ObjectStorage._parse("https://example.test/file.pdf")


def test_async_upload_deletes_object_when_database_enqueue_fails(monkeypatch):
    deleted = []

    class FakeStorage:
        def put(self, *_args):
            return "s3://private-bucket/upload.pdf"

        def delete(self, uri):
            deleted.append(uri)

    monkeypatch.setattr(async_upload, "ObjectStorage", FakeStorage)
    monkeypatch.setattr(async_upload, "tenant_transaction",
                        lambda *_args, **_kwargs: _raise_transaction())
    with pytest.raises(RuntimeError, match="database unavailable"):
        async_upload.queue_upload("tenant-1", "guide.pdf", b"document")
    assert deleted == ["s3://private-bucket/upload.pdf"]


@contextmanager
def _raise_transaction():
    raise RuntimeError("database unavailable")
    yield


def test_retention_restores_retryable_state_when_object_delete_fails(monkeypatch):
    candidate = {
        "tenant_id": "tenant-1",
        "document_id": "document-1",
        "storage_uris": ["s3://private-bucket/object.pdf"],
    }
    conn = Connection(candidate)
    monkeypatch.setattr(retention, "tenant_transaction",
                        lambda *_args, **_kwargs: _transaction(conn))

    class BrokenStorage:
        def delete(self, _uri):
            raise RuntimeError("object storage unavailable")

    monkeypatch.setattr(retention, "ObjectStorage", BrokenStorage)
    assert retention.purge_one(Engine(conn)) is False
    assert any("lifecycle_status='deleted'" in sql for sql, _ in conn.statements)
