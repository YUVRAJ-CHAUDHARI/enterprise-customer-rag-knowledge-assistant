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
