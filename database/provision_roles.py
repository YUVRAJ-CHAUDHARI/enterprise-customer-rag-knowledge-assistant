"""Provision non-owner application and worker roles using out-of-band secrets."""
from __future__ import annotations

import os

import psycopg
from psycopg import sql


def main() -> None:
    url = os.environ["MIGRATION_DATABASE_URL"]
    app_password = os.environ["APP_DB_PASSWORD"]
    worker_password = os.environ["WORKER_DB_PASSWORD"]
    with psycopg.connect(url, autocommit=True) as connection:
        for role, password in (("app_runtime", app_password), ("app_worker", worker_password)):
            connection.execute(
                sql.SQL("ALTER ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS")
                .format(sql.Identifier(role))
            )
            connection.execute(
                sql.SQL("ALTER ROLE {} PASSWORD {}").format(
                    sql.Identifier(role), sql.Literal(password)
                )
            )
        connection.execute("GRANT CONNECT ON DATABASE support_assistant TO app_runtime, app_worker")
        connection.execute("GRANT USAGE ON SCHEMA public, app TO app_runtime, app_worker")
        connection.execute("GRANT EXECUTE ON FUNCTION app.current_tenant_id() TO app_runtime")
        connection.execute(
            "GRANT EXECUTE ON FUNCTION app.resolve_membership(text,text,text) TO app_runtime"
        )
        connection.execute("GRANT EXECUTE ON FUNCTION app.claim_ingestion_job() TO app_worker")
        connection.execute("GRANT EXECUTE ON FUNCTION app.claim_retention_candidate() TO app_worker")
    print("Provisioned app_runtime and app_worker with separate credentials")


if __name__ == "__main__":
    main()
