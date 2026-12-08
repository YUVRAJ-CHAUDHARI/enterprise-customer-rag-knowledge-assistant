"""Identity membership and customer resource authorization integration tests."""
import os
import uuid

import psycopg
import pytest

ADMIN_URL = os.getenv("DATABASE_ADMIN_URL")
RUNTIME_URL = os.getenv("DATABASE_URL")
pytestmark = pytest.mark.skipif(
    not ADMIN_URL or not RUNTIME_URL,
    reason="Set DATABASE_ADMIN_URL and DATABASE_URL for identity integration tests",
)


def test_oidc_membership_resolver_enforces_active_membership_and_customer_links():
    tenant_id = str(uuid.uuid4())
    user_id = str(uuid.uuid4())
    membership_id = str(uuid.uuid4())
    linked_customer_id = str(uuid.uuid4())
    unlinked_customer_id = str(uuid.uuid4())
    subject = "identity-test-" + uuid.uuid4().hex
    provider = "identity-test-provider"
    slug = "identity-test-" + uuid.uuid4().hex

    with psycopg.connect(ADMIN_URL) as admin:
        admin.execute(
            "INSERT INTO tenants(id,name,slug) VALUES (%s,%s,%s)",
            (tenant_id, "Identity test tenant", slug),
        )
        admin.execute(
            "INSERT INTO users(id,email,identity_provider,provider_subject,status) "
            "VALUES (%s,%s,%s,%s,'active')",
            (user_id, subject + "@example.test", provider, subject),
        )
        admin.execute(
            "INSERT INTO tenant_memberships(id,tenant_id,user_id,status,joined_at) "
            "VALUES (%s,%s,%s,'active',now())",
            (membership_id, tenant_id, user_id),
        )
        admin.execute(
            "INSERT INTO membership_roles(tenant_id,membership_id,role_code) "
            "VALUES (%s,%s,'customer')",
            (tenant_id, membership_id),
        )
        # An extra admin grant must not elevate this customer's effective role.
        admin.execute(
            "INSERT INTO membership_roles(tenant_id,membership_id,role_code) "
            "VALUES (%s,%s,'tenant_admin')",
            (tenant_id, membership_id),
        )
        admin.execute(
            "INSERT INTO customers(id,tenant_id,external_ref,full_name) "
            "VALUES (%s,%s,%s,'Linked customer'),(%s,%s,%s,'Unlinked customer')",
            (linked_customer_id, tenant_id, "linked-" + slug,
             unlinked_customer_id, tenant_id, "unlinked-" + slug),
        )
        admin.execute(
            "INSERT INTO customer_user_access(tenant_id,customer_id,membership_id,access_level) "
            "VALUES (%s,%s,%s,'self')",
            (tenant_id, linked_customer_id, membership_id),
        )
        admin.commit()

    try:
        with psycopg.connect(RUNTIME_URL) as runtime:
            membership = runtime.execute(
                "SELECT tenant_id,membership_id,user_id,role_code "
                "FROM app.resolve_membership(%s,%s,%s)",
                (subject, provider, slug),
            ).fetchone()
            assert tuple(str(value) for value in membership[:3]) == (tenant_id, membership_id, user_id)
            assert membership[3] == "customer"

            customer_links = runtime.execute(
                "SELECT customer_ref,access_level "
                "FROM app.resolve_customer_access(%s,%s,%s) ORDER BY customer_ref",
                (subject, provider, slug),
            ).fetchall()
            assert customer_links == [("linked-" + slug, "self")]

        with psycopg.connect(ADMIN_URL) as admin:
            admin.execute(
                "UPDATE tenant_memberships SET status='revoked' WHERE id=%s",
                (membership_id,),
            )
            admin.commit()

        with psycopg.connect(RUNTIME_URL) as runtime:
            assert runtime.execute(
                "SELECT count(*) FROM app.resolve_membership(%s,%s,%s)",
                (subject, provider, slug),
            ).fetchone()[0] == 0
            assert runtime.execute(
                "SELECT count(*) FROM app.resolve_customer_access(%s,%s,%s)",
                (subject, provider, slug),
            ).fetchone()[0] == 0
    finally:
        with psycopg.connect(ADMIN_URL) as admin:
            admin.execute("DELETE FROM tenant_memberships WHERE tenant_id=%s", (tenant_id,))
            admin.execute("DELETE FROM users WHERE id=%s", (user_id,))
            admin.execute("DELETE FROM customers WHERE tenant_id=%s", (tenant_id,))
            admin.execute("DELETE FROM tenants WHERE id=%s", (tenant_id,))
            admin.commit()
