-- Resolve customer-specific access from active OIDC memberships.
-- The provider subject, provider ID and tenant slug are always re-bound to an
-- active database membership; customer IDs are never trusted from token claims.
CREATE OR REPLACE FUNCTION app.resolve_customer_access(
  p_subject text, p_provider text, p_tenant_slug text
)
RETURNS TABLE(customer_ref varchar, access_level varchar)
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog, public, app
AS $$
  SELECT c.external_ref, cua.access_level
  FROM public.users u
  JOIN public.tenant_memberships m
    ON m.user_id = u.id AND m.status = 'active'
  JOIN public.tenants t
    ON t.id = m.tenant_id AND t.status = 'active'
  JOIN public.customer_user_access cua
    ON cua.tenant_id = m.tenant_id AND cua.membership_id = m.id
  JOIN public.customers c
    ON c.tenant_id = cua.tenant_id AND c.id = cua.customer_id AND c.status = 'active'
  WHERE u.provider_subject = p_subject
    AND u.identity_provider = p_provider
    AND u.status = 'active'
    AND t.slug = p_tenant_slug
  ORDER BY c.external_ref
$$;

REVOKE ALL ON FUNCTION app.resolve_customer_access(text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.resolve_customer_access(text,text,text) TO app_runtime;

COMMENT ON FUNCTION app.resolve_customer_access(text,text,text) IS
'Returns only active customer resource links belonging to the authenticated active tenant membership.';
