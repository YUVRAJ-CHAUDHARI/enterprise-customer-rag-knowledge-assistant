-- LOCAL SYNTHETIC DATA ONLY. Run after migrations and Keycloak realm import.
INSERT INTO users (id,email,display_name,identity_provider,provider_subject,status,email_verified_at)
VALUES
 ('20000000-0000-4000-8000-000000000001','agent@northstar.demo','Northstar Support Agent','keycloak-local','20000000-0000-4000-8000-000000000001','active',now()),
 ('20000000-0000-4000-8000-000000000002','maya@northstar.demo','Maya Shah','keycloak-local','20000000-0000-4000-8000-000000000002','active',now()),
 ('20000000-0000-4000-8000-000000000003','agent@bluepeak.demo','BluePeak Support Agent','keycloak-local','20000000-0000-4000-8000-000000000003','active',now())
ON CONFLICT (id) DO UPDATE SET email=EXCLUDED.email,identity_provider=EXCLUDED.identity_provider,
 provider_subject=EXCLUDED.provider_subject,status='active';
INSERT INTO tenant_memberships (id,tenant_id,user_id,status,joined_at)
VALUES
 ('30000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000001','20000000-0000-4000-8000-000000000001','active',now()),
 ('30000000-0000-4000-8000-000000000002','10000000-0000-4000-8000-000000000001','20000000-0000-4000-8000-000000000002','active',now()),
 ('30000000-0000-4000-8000-000000000003','10000000-0000-4000-8000-000000000002','20000000-0000-4000-8000-000000000003','active',now())
ON CONFLICT (id) DO UPDATE SET status='active';
INSERT INTO membership_roles (tenant_id,membership_id,role_code) VALUES
 ('10000000-0000-4000-8000-000000000001','30000000-0000-4000-8000-000000000001','support_agent'),
 ('10000000-0000-4000-8000-000000000001','30000000-0000-4000-8000-000000000002','customer'),
 ('10000000-0000-4000-8000-000000000002','30000000-0000-4000-8000-000000000003','support_agent')
ON CONFLICT DO NOTHING;
INSERT INTO customers (id,tenant_id,external_ref,full_name,status) VALUES
 ('40000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000001','customer-maya','Maya Shah','active'),
 ('40000000-0000-4000-8000-000000000002','10000000-0000-4000-8000-000000000001','customer-arjun','Arjun Mehta','active'),
 ('40000000-0000-4000-8000-000000000003','10000000-0000-4000-8000-000000000002','customer-olivia','Olivia Chen','active')
ON CONFLICT (id) DO NOTHING;
INSERT INTO customer_user_access (tenant_id,customer_id,membership_id,access_level)
VALUES ('10000000-0000-4000-8000-000000000001','40000000-0000-4000-8000-000000000001',
 '30000000-0000-4000-8000-000000000002','self') ON CONFLICT DO NOTHING;
