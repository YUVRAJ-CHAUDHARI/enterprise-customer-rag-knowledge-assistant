"""Apply ordered SQL migrations exactly once using a migration-only connection."""
from pathlib import Path
import os
import re

import psycopg

MIGRATIONS = Path(__file__).parent / "migrations"


def main() -> None:
    database_url = os.environ.get("MIGRATION_DATABASE_URL")
    if not database_url:
        raise SystemExit("MIGRATION_DATABASE_URL is required; do not use the app_runtime role")
    with psycopg.connect(database_url, autocommit=True) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS public.schema_migrations (
                version varchar(120) PRIMARY KEY,
                applied_at timestamptz NOT NULL DEFAULT now()
            )
        """)
        applied = {row[0] for row in connection.execute(
            "SELECT version FROM public.schema_migrations"
        ).fetchall()}
        for path in sorted(MIGRATIONS.glob("[0-9][0-9][0-9][0-9]_*.sql")):
            version = path.name
            if version in applied:
                print(f"skip {version} (already applied)")
                continue
            sql = path.read_text(encoding="utf-8")
            if re.search(r"\\b(BEGIN|COMMIT|ROLLBACK)\\s*;", sql, re.IGNORECASE):
                raise RuntimeError(f"{version} controls its own transaction; migrations must not")
            with connection.transaction():
                connection.execute(sql, prepare=False)
                connection.execute(
                    "INSERT INTO public.schema_migrations(version) VALUES (%s)", (version,)
                )
            print(f"applied {version}")


if __name__ == "__main__":
    main()
