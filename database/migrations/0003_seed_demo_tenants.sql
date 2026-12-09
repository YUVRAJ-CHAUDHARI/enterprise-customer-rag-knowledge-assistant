-- Stable synthetic tenant IDs used by the public demo login accounts.
INSERT INTO tenants (id, name, slug, status)
VALUES
  ('10000000-0000-4000-8000-000000000001', 'Northstar SaaS', 'northstar-demo', 'active'),
  ('10000000-0000-4000-8000-000000000002', 'BluePeak SaaS', 'bluepeak-demo', 'active')
ON CONFLICT (id) DO NOTHING;
