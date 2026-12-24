import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from app.config import settings


class Database:
    """Lightweight dual-backend DB adapter supporting SQLite locally and PostgreSQL in Docker."""

    def __init__(self, database_url: str | None = None):
        self.database_url = database_url or settings.database_url
        self.is_postgres = self.database_url.startswith("postgresql")

    @contextmanager
    def connect(self) -> Iterator[Any]:
        if self.is_postgres:
            import psycopg
            from psycopg.rows import dict_row

            conn = psycopg.connect(self.database_url, row_factory=dict_row)
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()
        else:
            db_path = self.database_url.replace("sqlite:///", "", 1)
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(db_path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON;")
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    def _adapt_sql(self, sql: str) -> str:
        if self.is_postgres:
            return sql.replace("?", "%s")
        return sql

    def init_schema(self) -> None:
        schema_sql = settings.schema_file.read_text(encoding="utf-8")
        with self.connect() as conn:
            if self.is_postgres:
                with conn.cursor() as cur:
                    cur.execute(schema_sql)
            else:
                conn.executescript(schema_sql)

    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> None:
        q = self._adapt_sql(sql)
        with self.connect() as conn:
            cur = conn.cursor()
            cur.execute(q, params)

    def fetchone(self, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        q = self._adapt_sql(sql)
        with self.connect() as conn:
            cur = conn.cursor()
            cur.execute(q, params)
            row = cur.fetchone()
            return dict(row) if row is not None else None

    def fetchall(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        q = self._adapt_sql(sql)
        with self.connect() as conn:
            cur = conn.cursor()
            cur.execute(q, params)
            rows = cur.fetchall()
            return [dict(r) for r in rows]


db = Database()
