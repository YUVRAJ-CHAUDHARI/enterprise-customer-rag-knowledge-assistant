# Identity provider integration

## Authentication contract

The API accepts an OIDC access token as a Bearer token. The backend validates the token signature using the configured JWKS endpoint, restricts accepted algorithms to RS256/ES256, and verifies issuer, audience, expiry, issued-at time and subject.

Required environment variables:

| Variable | Purpose |
|---|---|
| `OIDC_ISSUER` | Exact issuer value expected in the token's `iss` claim |
| `OIDC_AUDIENCE` | API audience expected in the token's `aud` claim |
| `OIDC_JWKS_URI` | HTTPS JWKS endpoint used to resolve signing keys |
| `OIDC_PROVIDER_ID` | Stable provider key used in the database; defaults to issuer |
| `OIDC_TENANT_CLAIM` | Signed claim containing the tenant slug; defaults to `tenant_slug` |

Any OIDC setting disables synthetic demo login. Partial OIDC configuration fails closed. Outside `development` and `test`, OIDC is mandatory.

## Authorization contract

The token's role and tenant ID are not authorization authorities. After cryptographic validation, the API resolves the tuple (provider subject, provider ID, tenant slug) through database functions. The database must confirm an active user, active tenant, active membership and an assigned application role.

For customer-role memberships, a second database resolver returns only active customer resources explicitly linked through `customer_user_access`. The API uses these database-resolved resource references for customer ownership checks. Support-agent and tenant-admin permissions remain server-side role checks.

Provisioning order:
1. Create the identity in the provider.
2. Store its immutable provider subject and stable provider ID on the application user.
3. Create an active tenant membership.
4. Grant the required role through `membership_roles`.
5. For customer users, create explicit `customer_user_access` links.
6. Disable the provider identity or revoke/suspend the database membership when access ends.

Removing a provider user alone is not a substitute for revoking application membership. The database membership is checked on each API request, so a suspended/revoked membership is rejected even while a previously issued provider token remains unexpired.

## Provider setup

The implementation is provider-neutral and works with Keycloak, Auth0, Okta, ZITADEL, Amazon Cognito and other OIDC providers that issue signed JWT access tokens with the configured audience and tenant claim.

For a local test, Keycloak is a suitable self-hosted option. Configure a realm/client to:
- issue RS256-signed access tokens;
- include the API audience;
- include a trusted `tenant_slug` user attribute in the access token;
- use a stable subject identifier;
- expose a reachable JWKS endpoint;
- use HTTPS outside isolated local development.

Set the five variables above in the API environment. The issuer must exactly match the token's `iss` claim. The provider ID must match `users.identity_provider`, and the token subject must match `users.provider_subject`.

## Verification

Run unit tests:
```bash
cd backend
pytest -q tests/test_security.py tests/test_customer_authorization.py
```

Run PostgreSQL membership tests after applying migrations and provisioning the least-privilege runtime role:
```bash
pytest -q ../database/tests/test_identity.py
```

For a live provider smoke test, obtain an access token from the configured provider and call an authenticated endpoint such as `GET /customers/{customer_id}`. Verify:
- valid active membership is accepted;
- invalid signature, issuer, audience and expired tokens are rejected;
- absent or revoked membership is rejected;
- a customer can access only linked customer references;
- changing a client-supplied tenant/customer identifier never widens access.

The repository's automated cryptographic tests use generated signing keys and mocked JWKS/database boundaries. They do not claim that a hosted identity provider has been configured or live-tested.


## Browser Authorization Code + PKCE

The React client optionally uses `oidc-client-ts` when `VITE_OIDC_AUTHORITY` and `VITE_OIDC_CLIENT_ID` are set. It requests Authorization Code (`response_type=code`), uses the library's S256 PKCE handling, accepts the redirect at `/auth/callback`, and uses API `GET /auth/me` to obtain the database-resolved application role and tenant. OIDC user state, including the access token, is stored in browser sessionStorage (not localStorage); the React application also holds the active access token in memory. This reduces persistence across browser restarts but does not protect against same-origin XSS.

Required frontend build variables:
- `VITE_OIDC_AUTHORITY`: exact realm issuer URL.
- `VITE_OIDC_CLIENT_ID`: public OIDC client ID.
- `VITE_OIDC_REDIRECT_URI`: exact allowed callback URL.
- `VITE_OIDC_POST_LOGOUT_REDIRECT_URI`: exact allowed post-logout URL.

The synthetic demo-login form remains available only when OIDC frontend variables are absent. Backend OIDC configuration must also be complete; partial configuration disables demo login and fails closed. Verify login, logout, expired sessions, revoked membership and cross-tenant denial in a live local Keycloak run before calling browser identity validated.
