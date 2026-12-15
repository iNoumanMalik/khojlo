"""Copy the team's database to this computer, for a fast demo that needs no internet.

    python -m app.jobs.local_db

Needs PostgreSQL running locally. It reads the database in `.env` (and never changes it) and
rebuilds the local database `khojlo_ai` from scratch, so run it again for fresh data.
Then start the API on the copy:

    DATABASE_URL=postgresql+psycopg2://localhost:5432/khojlo_ai uvicorn app.main:app
"""
from __future__ import annotations

import argparse
import hashlib
import io
import os
import subprocess
import sys

import psycopg2
from psycopg2 import sql
from sqlalchemy.engine import URL, make_url

import app.models  # noqa: F401  (registers every table)
from app.core.config import settings
from app.core.database import Base

NAME = "khojlo_ai"
# Fixed, so a typo can't rebuild any other database.
HOST = "localhost"


def check_source(source: URL) -> None:
    """The copy starts by deleting `khojlo_ai`, so it must never be the source."""
    if source.get_backend_name() != "postgresql" or source.database == NAME:
        raise SystemExit("DATABASE_URL in .env should be the team's database. Put it back, "
                         "then run this again.")


def _connect(url: URL):
    return psycopg2.connect(host=url.host, port=url.port or 5432, user=url.username,
                            password=url.password, dbname=url.database, **url.query)


def _rows(cur, table: str, columns: list[str]) -> bytes:
    out = io.BytesIO()
    cur.copy_expert(sql.SQL("COPY (SELECT {} FROM {}) TO STDOUT").format(
        sql.SQL(",").join(map(sql.Identifier, columns)), sql.Identifier(table)), out)
    return out.getvalue()


def _fingerprint(rows: bytes) -> str:
    """The same for the same rows, in any order."""
    return hashlib.sha256(b"\n".join(sorted(rows.splitlines()))).hexdigest()


def _version(cur) -> str:
    cur.execute("SELECT version_num FROM alembic_version")
    return cur.fetchone()[0]


def copy(source, target) -> int:
    """Copy every row in one transaction and check it arrived. Returns how many rows."""
    source.set_session(isolation_level="REPEATABLE READ", readonly=True)
    src, dst = source.cursor(), target.cursor()
    if _version(src) != _version(dst):
        raise SystemExit("The team's database and this code are on different migrations. "
                         "Pull the latest dev, then run this again.")
    for cur in (src, dst):
        cur.execute("SET timezone = 'UTC'")
        cur.execute("SET extra_float_digits = 3")
    tables = [t.name for t in Base.metadata.sorted_tables]

    # Users and photos point at each other, so the links come off for the copy. Adding them
    # back re-checks every row.
    dst.execute("SELECT conrelid::regclass::text, conname, pg_get_constraintdef(oid) FROM "
                "pg_constraint WHERE contype = 'f' AND connamespace = 'public'::regnamespace")
    links = dst.fetchall()
    for table, link, _ in links:
        dst.execute(f'ALTER TABLE {table} DROP CONSTRAINT "{link}"')
    dst.execute(sql.SQL("TRUNCATE {}").format(sql.SQL(",").join(map(sql.Identifier, tables))))

    total = 0
    for table in tables:
        dst.execute("SELECT column_name FROM information_schema.columns WHERE "
                    "table_schema = 'public' AND table_name = %s", (table,))
        columns = [c for (c,) in dst.fetchall()]
        rows = _rows(src, table, columns)
        dst.copy_expert(sql.SQL("COPY {} ({}) FROM STDIN").format(
            sql.Identifier(table), sql.SQL(",").join(map(sql.Identifier, columns))),
            io.BytesIO(rows))
        if _fingerprint(rows) != _fingerprint(_rows(dst, table, columns)):
            raise SystemExit(f"{table} didn't copy correctly. Run this again.")
        total += len(rows.splitlines())
        if "id" in columns:  # new rows continue after the copied ones
            dst.execute("SELECT pg_get_serial_sequence(%s, 'id')", (f'public."{table}"',))
            sequence = dst.fetchone()[0]
            if sequence:
                dst.execute(sql.SQL("SELECT setval(%s, COALESCE(MAX(id), 0) + 1, false) FROM {}")
                            .format(sql.Identifier(table)), (sequence,))
    for table, link, definition in links:
        dst.execute(f'ALTER TABLE {table} ADD CONSTRAINT "{link}" {definition}')
    target.commit()
    return total


def main() -> None:
    parser = argparse.ArgumentParser(description="Copy the team's database to this computer.")
    parser.add_argument("--port", type=int, default=5432, help="local PostgreSQL's port")
    port = parser.parse_args().port
    source_url = make_url(settings.DATABASE_URL)
    check_source(source_url)
    try:
        source = _connect(source_url)
    except psycopg2.OperationalError:
        sys.exit("Can't reach the team's database. Check the internet, and DATABASE_URL in .env.")
    try:
        admin = psycopg2.connect(host=HOST, port=port, dbname="postgres")
    except psycopg2.OperationalError:
        sys.exit("Local PostgreSQL isn't running. Start it: brew services start postgresql@14")

    admin.autocommit = True
    with admin.cursor() as cur:
        # WITH (FORCE) also closes anything still connected, such as a running local API.
        cur.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(NAME)))
        cur.execute(sql.SQL("CREATE DATABASE {} ENCODING 'UTF8' TEMPLATE template0").format(
            sql.Identifier(NAME)))
    admin.close()

    target_url = f"postgresql+psycopg2://{HOST}:{port}/{NAME}"
    print("Building the tables…")
    built = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"],
                           env=os.environ | {"DATABASE_URL": target_url},
                           capture_output=True, text=True)
    if built.returncode:
        sys.exit(built.stderr)
    print("Copying the data…")
    total = copy(source, psycopg2.connect(host=HOST, port=port, dbname=NAME))
    print(f"Done: {total} rows copied, and every table matches.\nStart the API on the copy:\n"
          f"  DATABASE_URL={target_url} uvicorn app.main:app")


if __name__ == "__main__":
    main()
