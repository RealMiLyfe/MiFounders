from __future__ import annotations
import os, sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.getenv("MIFOUNDERS_DB_PATH", str(ROOT / "mifounders.sqlite3")))
DATABASE_URL = os.getenv("MIFOUNDERS_DATABASE_URL", "").strip()
MIGRATIONS = sorted((ROOT / "migrations").glob("*.sql"))

class PostgresAdapter:
    """Small DB-API bridge so the existing parameterized query layer can run on psycopg."""
    is_postgres = True

    def __init__(self, dsn: str):
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as exc:
            raise RuntimeError("PostgreSQL selected but psycopg is missing; install requirements.txt") from exc
        self.raw = psycopg.connect(dsn, row_factory=dict_row, connect_timeout=8)

    def __enter__(self): return self
    def __exit__(self, exc_type, exc, tb): return self.raw.__exit__(exc_type, exc, tb)
    def execute(self, sql: str, params: tuple = ()):
        return self.raw.execute(sql.replace("?", "%s"), params)
    def executescript(self, script: str):
        # psycopg's parameterized protocol accepts one statement at a time.
        clean = "\n".join(line for line in script.splitlines() if not line.lstrip().startswith("--"))
        for statement in clean.split(";"):
            if statement.strip(): self.raw.execute(statement)
    def commit(self): self.raw.commit()
    def rollback(self): self.raw.rollback()
    def close(self): self.raw.close()

def connect():
    if DATABASE_URL.startswith(("postgresql://", "postgres://")):
        return PostgresAdapter(DATABASE_URL)
    if DATABASE_URL:
        raise RuntimeError("MIFOUNDERS_DATABASE_URL must use postgresql:// or postgres://")
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    return conn

def initialize() -> None:
    """Apply pending migrations once each and record each version in its own commit."""
    conn = connect()
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version TEXT PRIMARY KEY, applied_at TEXT NOT NULL)")
        conn.commit()
        applied = {row["version"] for row in conn.execute("SELECT version FROM schema_migrations").fetchall()}
        for migration in MIGRATIONS:
            version = migration.stem
            if version in applied: continue
            try:
                conn.executescript(migration.read_text(encoding="utf-8"))
                conn.execute("INSERT INTO schema_migrations(version,applied_at) VALUES(?,?)", (version, datetime.now(timezone.utc).isoformat()))
                conn.commit()
            except Exception:
                conn.rollback()
                raise
    finally:
        conn.close()

def one(conn, sql: str, params: tuple = ()):
    row = conn.execute(sql, params).fetchone()
    return dict(row) if row else None

def many(conn, sql: str, params: tuple = ()):
    return [dict(r) for r in conn.execute(sql, params).fetchall()]