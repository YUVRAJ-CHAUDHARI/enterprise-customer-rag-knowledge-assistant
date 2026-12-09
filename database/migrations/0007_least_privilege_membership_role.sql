-- Resolve multi-role memberships using least-privilege precedence.
CREATE OR REPLACE FUNCTION app.resolve_membership(
  p_subject text, p_provider text, p_tenant_slug text
)
RETURNS TABLE(tenant_id uuid, membership_id uuid, user_id uuid, role_code varchar)
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog, public, app
AS $$
  SELECT t.id, m.id, u.id, mr.role_code
  FROM public.users u
  JOIN public.tenant_memberships m ON m.user_id = u.id AND m.status = 'active'
  JOIN public.tenants t ON t.id = m.tenant_id AND t.status = 'active'
  JOIN public.membership_roles mr ON mr.tenant_id = m.tenant_id AND mr.membership_id = m.id
  WHERE u.provider_subject = p_subject
    AND u.identity_provider = p_provider
    AND u.status = 'active'
    AND t.slug = p_tenant_slug
  ORDER BY CASE mr.role_code
    WHEN 'customer' THEN 1
    WHEN 'support_agent' THEN 2
    WHEN 'tenant_admin' THEN 3
    ELSE 4
  END
  LIMIT 1
$$;
REVOKE ALL ON FUNCTION app.resolve_membership(text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.resolve_membership(text,text,text) TO app_runtime;
COMMENT ON FUNCTION app.resolve_membership(text,text,text) IS
'Resolves active provider-backed membership using least-privilege role precedence.';
