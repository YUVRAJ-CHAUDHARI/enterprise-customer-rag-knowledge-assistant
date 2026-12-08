# Local Keycloak identity provider

Synthetic fixtures only. The browser uses Authorization Code + PKCE (S256). Direct access grants remain enabled only for isolated API smoke testing; do not use password-grant flow in production.

1. Start PostgreSQL and migrations: `docker compose up -d db migrate`.
2. Start Keycloak: `docker compose --profile identity up -d keycloak`.
3. Provision matching database identities:
   `docker compose exec -T db psql -U postgres -d support_assistant < identity/keycloak/provision-demo-identities.sql`.
4. Set these values in root `.env`:
   ```dotenv
   APP_ENV=development
   OIDC_ISSUER=http://localhost:8080/realms/customer-rag
   OIDC_AUDIENCE=customer-rag-api
   OIDC_JWKS_URI=http://keycloak:8080/realms/customer-rag/protocol/openid-connect/certs
   OIDC_PROVIDER_ID=keycloak-local
   OIDC_TENANT_CLAIM=tenant_slug
   VITE_OIDC_AUTHORITY=http://localhost:8080/realms/customer-rag
   VITE_OIDC_CLIENT_ID=customer-rag-api
   VITE_OIDC_REDIRECT_URI=http://localhost:5173/auth/callback
   VITE_OIDC_POST_LOGOUT_REDIRECT_URI=http://localhost:5173/
   ```
5. Rebuild/restart API and frontend: `docker compose up -d --build api web`.
6. Open `http://localhost:5173` and choose Continue with single sign-on. The browser client uses Authorization Code + PKCE with S256 and stores OIDC user state in sessionStorage. The access token remains in application memory.
7. For the hardened local profile, set the authority/redirect URLs to `https://localhost:8443`, then start Compose with the `identity` profile. Keycloak is published only on loopback at port 8080 so the browser can reach the local issuer.

Users: `agent@northstar.demo` / `northstar-demo`; `maya@northstar.demo` / `maya-demo`; `agent@bluepeak.demo` / `bluepeak-demo`.

Verify Maya can access `customer-maya`, cannot access `customer-arjun`, and cannot access BluePeak's `customer-olivia`. Support agents can access customers only inside their tenant.

To revoke access immediately at application level, set the matching `tenant_memberships.status='revoked'` or `users.status='disabled'`. Membership is resolved on each API request, so an unexpired access token stops authorizing. Provider-side disable alone does not revoke an already-issued self-contained JWT.

This local realm is not a production IdP configuration. Production requires HTTPS, exact redirect allow-lists, removal of password grant, separate public client registration, secret-free browser configuration and audited provider lifecycle controls.
