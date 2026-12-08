"""Fictional seed content. Never replace with employer or real customer data."""
TENANTS = {
    "northstar": "10000000-0000-4000-8000-000000000001",
    "bluepeak": "10000000-0000-4000-8000-000000000002",
}
USERS = {
    "agent@northstar.demo": {"password":"northstar-demo", "sub":"agent-1", "tenant_id":TENANTS["northstar"], "role":"support_agent"},
    "admin@northstar.demo": {"password":"northstar-admin", "sub":"admin-1", "tenant_id":TENANTS["northstar"], "role":"tenant_admin"},
    "maya@northstar.demo": {"password":"maya-demo", "sub":"maya-1", "tenant_id":TENANTS["northstar"], "role":"customer", "customer_id":"customer-maya"},
    "agent@bluepeak.demo": {"password":"bluepeak-demo", "sub":"agent-2", "tenant_id":TENANTS["bluepeak"], "role":"support_agent"}
}
CUSTOMERS = {
    "customer-maya": {"tenant_id":TENANTS["northstar"], "name":"Maya Shah", "plan":"Growth", "billing_period_end":"2027-01-01"},
    "customer-arjun": {"tenant_id":TENANTS["northstar"], "name":"Arjun Mehta", "plan":"Enterprise", "billing_period_end":"2027-01-15"},
    "customer-olivia": {"tenant_id":TENANTS["bluepeak"], "name":"Olivia Chen", "plan":"Starter", "billing_period_end":"2027-01-20"}
}
DOCUMENTS = [
    {"id":"doc-ns-sso-v1","tenant_id":TENANTS["northstar"],"title":"Northstar SSO Setup Guide","version":1,"section":"Prerequisites","text":"To enable SSO, a tenant administrator needs the identity provider entity ID, the assertion consumer service URL, and a valid signing certificate. Configure the SAML connection in Workspace Settings > Security > Single Sign-On."},
    {"id":"doc-ns-sso-v1","tenant_id":TENANTS["northstar"],"title":"Northstar SSO Setup Guide","version":1,"section":"Troubleshooting","text":"For an invalid SAML response, verify the entity ID, ACS URL, certificate validity, and identity provider clock synchronization. Do not share private signing keys with support."},
    {"id":"doc-bp-runbook-v1","tenant_id":TENANTS["bluepeak"],"title":"BluePeak Internal SSO Runbook","version":1,"section":"Internal settings","text":"BluePeak tenant-specific internal SSO configuration. This record must never be visible to Northstar."}
]
