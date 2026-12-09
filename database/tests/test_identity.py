"""Identity membership and customer-resource authorization integration tests."""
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


def test_oidc_membership_resolver_enforces_provider_tenant_status_role_and_customer_links():
    tenant_id = str(uuid.uuid4())
    user_id = str(uuid.uuid4())
    membership_id = str(uuid.uuid4())
    linked_customer_id = str(uuid.uuid4())
    unlinked_customer_id = str(uuid.uuid4())
    inactive_customer_id = str(uuid.uuid4())
    subject = "identity-test-" + uuid.uuid4().hex
    provider = "identity-test-provider"
    slug = "identity-test-" + uuid.uuid4().hex

    with psycopg.connect(ADMIN_URL) as admin:
        admin.execute(
            "INSERT INTO tenants(id,name,slug,status) VALUES (%s,%s,%s,'active')",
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
            "VALUES (%s,%s,'customer'),(%s,%s,'tenant_admin')",
            (tenant_id, membership_id, tenant_id, membership_id),
        )
        admin.execute(
            "INSERT INTO customers(id,tenant_id,external_ref,full_name,status) "
            "VALUES (%s,%s,%s,'Linked customer','active'),"
            "(%s,%s,%s,'Unlinked customer','active'),"
            "(%s,%s,%s,'Inactive customer','inactive')",
            (
                linked_customer_id, tenant_id, "linked-" + slug,
                unlinked_customer_id, tenant_id, "unlinked-" + slug,
                inactive_customer_id, tenant_id, "inactive-" + slug,
            ),
        )
        admin.execute(
            "INSERT INTO customer_user_access(tenant_id,customer_id,membership_id,access_level) "
            "VALUES (%s,%s,%s,'self'),(%s,%s,%s,'delegate')",
            (tenant_id, linked_customer_id, membership_id,
             tenant_id, inactive_customer_id, membership_id),
        )
        admin.commit()

    def fetch_membership(runtime, lookup_subject=subject, lookup_provider=provider,
                         lookup_slug=slug):
        return runtime.execute(
            "SELECT tenant_id,membership_id,user_id,role_code "
            "FROM app.resolve_membership(%s,%s,%s)",
            (lookup_subject, lookup_provider, lookup_slug),
        ).fetchone()

    def fetch_customer_links(runtime):
        return runtime.execute(
            "SELECT customer_ref,access_level "
            "FROM app.resolve_customer_access(%s,%s,%s) ORDER BY customer_ref",
            (subject, provider, slug),
        ).fetchall()

    try:
        with psycopg.connect(RUNTIME_URL) as runtime:
            membership = fetch_membership(runtime)
            assert tuple(str(value) for value in membership[:3]) == (
                tenant_id, membership_id, user_id
            )
            # A customer grant must never be elevated by an additional admin grant.
            assert membership[3] == "customer"
            assert fetch_membership(runtime, lookup_provider="untrusted-provider") is None
            assert fetch_membership(runtime, lookup_slug="another-tenant") is None
            assert fetch_customer_links(runtime) == [("linked-" + slug, "self")]

        with psycopg.connect(ADMIN_URL) as admin:
            admin.execute(
                "UPDATE tenant_memberships SET status='suspended' WHERE id=%s",
                (membership_id,),
            )
            admin.commit()
        with psycopg.connect(RUNTIME_URL) as runtime:
            assert fetch_membership(runtime) is None
            assert fetch_customer_links(runtime) == []

        with psycopg.connect(ADMIN_URL) as admin:
            admin.execute(
                "UPDATE tenant_memberships SET status='active' WHERE id=%s",
                (membership_id,),
            )
            admin.execute("UPDATE tenants SET status='suspended' WHERE id=%s", (tenant_id,))
            admin.commit()
        with psycopg.connect(RUNTIME_URL) as runtime:
            assert fetch_membership(runtime) is None
            assert fetch_customer_links(runtime) == []

        with psycopg.connect(ADMIN_URL) as admin:
            admin.execute("UPDATE tenants SET status='active' WHERE id=%s", (tenant_id,))
            admin.execute("UPDATE users SET status='disabled' WHERE id=%s", (user_id,))
            admin.commit()
        with psycopg.connect(RUNTIME_URL) as runtime:
            assert fetch_membership(runtime) is None
            assert fetch_customer_links(runtime) == []

        with psycopg.connect(ADMIN_URL) as admin:
            admin.execute("UPDATE users SET status='active' WHERE id=%s", (user_id,))
            admin.execute(
                "UPDATE tenant_memberships SET status='revoked' WHERE id=%s",
                (membership_id,),
            )
            admin.commit()
        with psycopg.connect(RUNTIME_URL) as runtime:
            assert fetch_membership(runtime) is None
            assert fetch_customer_links(runtime) == []
    finally:
        with psycopg.connect(ADMIN_URL) as admin:
            admin.execute("DELETE FROM tenant_memberships WHERE tenant_id=%s", (tenant_id,))
            admin.execute("DELETE FROM users WHERE id=%s", (user_id,))
            admin.execute("DELETE FROM customers WHERE tenant_id=%s", (tenant_id,))
            admin.execute("DELETE FROM tenants WHERE id=%s", (tenant_id,))
            admin.commit()
