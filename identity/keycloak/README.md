# Local Keycloak identity provider

Synthetic fixtures only. The password-grant client is for isolated local smoke testing; do not use this flow or credentials in production.

1. Start PostgreSQL and migrations: `docker compose up -d db migrate`.
2. Start Keycloak: `docker compose --profile identity up -d keycloak`.
3. After Keycloak starts, provision matching database identities:
   `docker compose exec -T db psql -U postgres -d support_assistant < identity/keycloak/provision-demo-identities.sql`.
4. Set `.env`:
   ```dotenv
   APP_ENV=development
   OIDC_ISSUER=http://localhost:8080/realms/customer-rag
   OIDC_AUDIENCE=customer-rag-api
   OIDC_JWKS_URI=http://keycloak:8080/realms/customer-rag/protocol/openid-connect/certs
   OIDC_PROVIDER_ID=keycloak-local
   OIDC_TENANT_CLAIM=tenant_slug
   ```
5. Restart API: `docker compose up -d --build api`.
6. Request a token from `POST http://localhost:8080/realms/customer-rag/protocol/openid-connect/token` using `grant_type=password`, `client_id=customer-rag-api`, `username`, and `password`.

Users: `agent@northstar.demo` / `northstar-demo`; `maya@northstar.demo` / `maya-demo`; `agent@bluepeak.demo` / `bluepeak-demo`.

Verify Maya can access `customer-maya`, cannot access `customer-arjun`, and cannot access BluePeak's `customer-olivia`. Support agents can access customers only inside their tenant.

To revoke access immediately at application level, set the matching `tenant_memberships.status='revoked'` or `users.status='disabled'`. Membership is resolved on each API request, so an unexpired access token stops authorizing. Provider-side disable alone does not revoke an already-issued self-contained JWT.

These assets enable reproducible local smoke tests, not hosted-provider certification or production provisioning. Production lifecycle operations should use provider Admin APIs/SCIM plus audited application membership changes.
