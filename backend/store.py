"""База: Postgres, если задан DATABASE_URL (Neon на Vercel), иначе файл SQLite.

Запросы пишутся с плейсхолдером «?», для Postgres он меняется на «%s».
"""
import os
import sqlite3
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parent
URL = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL") or ""
DB_PATH = Path(os.environ.get("DB_PATH", ROOT / "data" / "opros.db"))
PG = bool(URL)

SCHEMA = (
    "CREATE TABLE IF NOT EXISTS answers (id {serial}, created_at TEXT NOT NULL, car TEXT,"
    " lang TEXT NOT NULL, data TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, expires DOUBLE PRECISION NOT NULL)",
    "CREATE TABLE IF NOT EXISTS login_fails (client TEXT PRIMARY KEY, count INTEGER NOT NULL,"
    " until DOUBLE PRECISION NOT NULL)",
)
_ready = False


def _connect():
    if PG:
        import psycopg
        return psycopg.connect(URL, autocommit=True, connect_timeout=10)
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, timeout=10, isolation_level=None)
    return connection


def run(sql, params=(), fetch=False):
    """Выполнить один запрос; с fetch=True вернуть все строки."""
    global _ready
    with closing(_connect()) as connection:
        if not _ready:
            serial = "BIGSERIAL PRIMARY KEY" if PG else "INTEGER PRIMARY KEY"
            for statement in SCHEMA:
                connection.execute(statement.format(serial=serial))
            _ready = True
        if PG:
            sql = sql.replace("?", "%s")
        cursor = connection.execute(sql, params)
        return cursor.fetchall() if fetch else None
