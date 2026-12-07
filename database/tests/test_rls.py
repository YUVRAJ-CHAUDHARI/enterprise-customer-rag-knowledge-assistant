"""PostgreSQL RLS integration tests using admin fixtures and the real runtime role."""
import os
import uuid

import psycopg
import pytest

ADMIN_URL = os.getenv("DATABASE_ADMIN_URL")
RUNTIME_URL = os.getenv("DATABASE_URL")
pytestmark = pytest.mark.skipif(not ADMIN_URL or not RUNTIME_URL,
                                reason="Set DATABASE_ADMIN_URL and DATABASE_URL for PostgreSQL RLS tests")


def test_runtime_role_is_not_privileged():
    with psycopg.connect(RUNTIME_URL) as conn:
        row = conn.execute("""SELECT rolsuper, rolcreatedb, rolcreaterole, rolbypassrls
                              FROM pg_roles WHERE rolname = current_user""").fetchone()
        assert row == (False, False, False, False)
        owned = conn.execute("""SELECT count(*) FROM pg_class c
            JOIN pg_roles r ON r.oid = c.relowner
            WHERE r.rolname = current_user AND c.relkind IN ('r','p')""").fetchone()[0]
        assert owned == 0
        assert conn.execute("SELECT has_table_privilege(current_user, 'schema_migrations', 'SELECT')").fetchone()[0] is False


def test_tenant_context_isolation_and_write_check():
    tenant_a, tenant_b = str(uuid.uuid4()), str(uuid.uuid4())
    customer_a, customer_b = str(uuid.uuid4()), str(uuid.uuid4())
    with psycopg.connect(ADMIN_URL) as admin:
        admin.execute("INSERT INTO tenants(id,name,slug) VALUES (%s,'Tenant A',%s),(%s,'Tenant B',%s)",
                      (tenant_a, f"a-{tenant_a}", tenant_b, f"b-{tenant_b}"))
        for tenant_id, customer_id, ref in [(tenant_a, customer_a, "A-1"), (tenant_b, customer_b, "B-1")]:
            admin.execute("INSERT INTO customers(id,tenant_id,external_ref,full_name) VALUES (%s,%s,%s,%s)",
                          (customer_id, tenant_id, ref, ref))
        admin.commit()
    try:
        with psycopg.connect(RUNTIME_URL) as runtime:
            with runtime.transaction():
                runtime.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant_a,))
                rows = runtime.execute("SELECT id FROM customers ORDER BY id").fetchall()
                assert [str(row[0]) for row in rows] == [customer_a]
                with pytest.raises(psycopg.errors.InsufficientPrivilege):
                    with runtime.transaction():
                        runtime.execute("INSERT INTO customers(tenant_id,external_ref) VALUES (%s,'forbidden')",
                                        (tenant_b,))
            # A local tenant setting must not survive transaction completion.
            with runtime.transaction():
                assert runtime.execute("SELECT count(*) FROM customers").fetchone()[0] == 0
            with runtime.transaction():
                runtime.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant_b,))
                rows = runtime.execute("SELECT id FROM customers ORDER BY id").fetchall()
                assert [str(row[0]) for row in rows] == [customer_b]
    finally:
        with psycopg.connect(ADMIN_URL) as admin:
            admin.execute("DELETE FROM customers WHERE tenant_id IN (%s,%s)", (tenant_a, tenant_b))
            admin.execute("DELETE FROM tenants WHERE id IN (%s,%s)", (tenant_a, tenant_b))


def test_document_and_chunk_retrieval_isolated_between_tenants():
    """The real runtime role must never see another tenant's knowledge rows."""
    tenant_a, tenant_b = str(uuid.uuid4()), str(uuid.uuid4())
    document_a, document_b = str(uuid.uuid4()), str(uuid.uuid4())
    version_a, version_b = str(uuid.uuid4()), str(uuid.uuid4())
    with psycopg.connect(ADMIN_URL) as admin:
        admin.execute(
            "INSERT INTO tenants(id,name,slug) VALUES (%s,'Knowledge A',%s),(%s,'Knowledge B',%s)",
            (tenant_a, f"knowledge-a-{tenant_a}", tenant_b, f"knowledge-b-{tenant_b}"),
        )
        for tenant_id, document_id, version_id, title, checksum, content in (
            (tenant_a, document_a, version_a, "Tenant A handbook", "a" * 64,
             "Tenant A confidential knowledge"),
            (tenant_b, document_b, version_b, "Tenant B handbook", "b" * 64,
             "Tenant B confidential knowledge"),
        ):
            admin.execute(
                "INSERT INTO documents(id,tenant_id,source_type,title,lifecycle_status) "
                "VALUES (%s,%s,'upload',%s,'active')",
                (document_id, tenant_id, title),
            )
            admin.execute(
                "INSERT INTO document_versions(id,tenant_id,document_id,version_number,"
                "checksum_sha256,storage_uri,extraction_status) "
                "VALUES (%s,%s,%s,1,%s,%s,'ready')",
                (version_id, tenant_id, document_id, checksum, f"inline://{checksum}"),
            )
            admin.execute(
                "UPDATE documents SET current_version_id=%s WHERE id=%s",
                (version_id, document_id),
            )
            admin.execute(
                "INSERT INTO document_chunks(tenant_id,document_version_id,chunk_index,content) "
                "VALUES (%s,%s,0,%s)",
                (tenant_id, version_id, content),
            )
        admin.commit()
    try:
        with psycopg.connect(RUNTIME_URL) as runtime:
            with runtime.transaction():
                runtime.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant_a,))
                rows = runtime.execute(
                    "SELECT d.title, c.content FROM document_chunks c "
                    "JOIN document_versions v ON v.tenant_id=c.tenant_id AND v.id=c.document_version_id "
                    "JOIN documents d ON d.tenant_id=v.tenant_id AND d.id=v.document_id "
                    "ORDER BY d.title"
                ).fetchall()
                assert rows == [("Tenant A handbook", "Tenant A confidential knowledge")]
                assert "Tenant B confidential knowledge" not in {row[1] for row in rows}
            with runtime.transaction():
                runtime.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant_b,))
                rows = runtime.execute(
                    "SELECT d.title, c.content FROM document_chunks c "
                    "JOIN document_versions v ON v.tenant_id=c.tenant_id AND v.id=c.document_version_id "
                    "JOIN documents d ON d.tenant_id=v.tenant_id AND d.id=v.document_id"
                ).fetchall()
                assert rows == [("Tenant B handbook", "Tenant B confidential knowledge")]
    finally:
        with psycopg.connect(ADMIN_URL) as admin:
            admin.execute("DELETE FROM documents WHERE tenant_id IN (%s,%s)", (tenant_a, tenant_b))
            admin.execute("DELETE FROM tenants WHERE id IN (%s,%s)", (tenant_a, tenant_b))

def test_postgres_hybrid_store_search_is_tenant_and_role_scoped():
    from sqlalchemy import create_engine
    from app.knowledge.postgres_store import PostgresKnowledgeStore

    tenant_a, tenant_b = str(uuid.uuid4()), str(uuid.uuid4())
    document_a, document_b = str(uuid.uuid4()), str(uuid.uuid4())
    version_a, version_b = str(uuid.uuid4()), str(uuid.uuid4())
    with psycopg.connect(ADMIN_URL) as admin:
        admin.execute(
            "INSERT INTO tenants(id,name,slug) VALUES (%s,'Search A',%s),(%s,'Search B',%s)",
            (tenant_a, f"search-a-{tenant_a}", tenant_b, f"search-b-{tenant_b}"),
        )
        for tenant_id, document_id, version_id, title, checksum, content in (
            (tenant_a, document_a, version_a, "Tenant A SSO handbook", "c" * 64,
             "Tenant A confidential SSO configuration procedure"),
            (tenant_b, document_b, version_b, "Tenant B SSO handbook", "d" * 64,
             "Tenant B confidential SSO configuration procedure"),
        ):
            admin.execute(
                "INSERT INTO documents(id,tenant_id,source_type,title,lifecycle_status) "
                "VALUES (%s,%s,'upload',%s,'active')",
                (document_id, tenant_id, title),
            )
            admin.execute(
                "INSERT INTO document_versions(id,tenant_id,document_id,version_number,"
                "checksum_sha256,storage_uri,extraction_status) "
                "VALUES (%s,%s,%s,1,%s,%s,'ready')",
                (version_id, tenant_id, document_id, checksum, f"inline://{checksum}"),
            )
            admin.execute("UPDATE documents SET current_version_id=%s WHERE id=%s",
                          (version_id, document_id))
            admin.execute(
                "INSERT INTO document_chunks(tenant_id,document_version_id,chunk_index,content) "
                "VALUES (%s,%s,0,%s)",
                (tenant_id, version_id, content),
            )
            admin.execute(
                "INSERT INTO document_role_grants(tenant_id,document_id,role_code,permission) "
                "VALUES (%s,%s,'support_agent','read')",
                (tenant_id, document_id),
            )
        admin.commit()
    engine = create_engine(RUNTIME_URL)
    try:
        store = PostgresKnowledgeStore(engine)
        hits_a = store.search(tenant_a, "support_agent", "confidential SSO configuration", None, 5)
        hits_b = store.search(tenant_b, "support_agent", "confidential SSO configuration", None, 5)
        assert len(hits_a) == 1
        assert str(hits_a[0]["document_id"]) == document_a
        assert "Tenant A confidential" in hits_a[0]["content"]
        assert len(hits_b) == 1
        assert str(hits_b[0]["document_id"]) == document_b
        assert "Tenant B confidential" in hits_b[0]["content"]
        assert store.search(tenant_a, "customer", "confidential SSO configuration", None, 5) == []
    finally:
        engine.dispose()
        with psycopg.connect(ADMIN_URL) as admin:
            admin.execute("DELETE FROM documents WHERE tenant_id IN (%s,%s)", (tenant_a, tenant_b))
            admin.execute("DELETE FROM tenants WHERE id IN (%s,%s)", (tenant_a, tenant_b))
