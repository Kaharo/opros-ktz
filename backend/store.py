"""База: Postgres, если задан DATABASE_URL (Neon на Vercel), иначе файл SQLite.

Запросы пишутся с плейсхолдером «?», для Postgres он меняется на «%s».
"""
import os
import sqlite3
import threading
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parent
URL = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL") or ""
DB_PATH = Path(os.environ.get("DB_PATH", ROOT / "data" / "opros.db"))
PG = bool(URL)

SCHEMA = (
    "CREATE TABLE IF NOT EXISTS answers (id {serial}, created_at TEXT NOT NULL, car TEXT,"
    " lang TEXT NOT NULL, data TEXT NOT NULL, sid TEXT)",
    "CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, expires DOUBLE PRECISION NOT NULL)",
    "CREATE TABLE IF NOT EXISTS login_fails (client TEXT PRIMARY KEY, count INTEGER NOT NULL,"
    " until DOUBLE PRECISION NOT NULL)",
    "CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
    # день, за который сводка уже ушла: повторный вызов cron не шлёт её второй раз
    "CREATE TABLE IF NOT EXISTS report_log (day TEXT PRIMARY KEY, sent_at TEXT NOT NULL)",
)
# для баз, созданных до появления sid (код отправки: повтор после плохой связи не создаёт дубль)
MIGRATIONS = (
    "ALTER TABLE answers ADD COLUMN sid TEXT",
    "CREATE UNIQUE INDEX IF NOT EXISTS answers_sid ON answers (sid)",
)
_ready = False
_lock = threading.Lock()


def _connect():
    if PG:
        import psycopg
        # prepare_threshold=None: пул Neon (pgbouncer) не держит подготовленные запросы
        return psycopg.connect(URL, autocommit=True, connect_timeout=10, prepare_threshold=None)
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, timeout=10, isolation_level=None)
    return connection


def _prepare(connection):
    """Создать таблицы один раз. Много экземпляров сервера стартуют разом (Vercel),
    поэтому в Postgres — под общей блокировкой, иначе одновременный CREATE падает."""
    if PG:
        # блокировка на транзакцию: пул Neon (pgbouncer) отдаёт каждый запрос любому соединению,
        # поэтому блокировка «на соединение» там не снимается; эта снимается при COMMIT сама.
        # lock_timeout — чтобы запрос не ждал вечно, если что-то пойдёт не так
        with connection.transaction():
            connection.execute("SET LOCAL lock_timeout = '10s'")
            connection.execute("SELECT pg_advisory_xact_lock(7302)")
            _create(connection)
    else:
        _create(connection)


def _create(connection):
    serial = "BIGSERIAL PRIMARY KEY" if PG else "INTEGER PRIMARY KEY"
    for statement in SCHEMA:
        connection.execute(statement.format(serial=serial))
    for statement in MIGRATIONS:
        if PG:
            statement = statement.replace("ADD COLUMN", "ADD COLUMN IF NOT EXISTS")
        try:
            connection.execute(statement)
        except sqlite3.OperationalError:  # столбец уже есть (в SQLite нет IF NOT EXISTS)
            pass


def run(sql, params=(), fetch=False):
    """Выполнить один запрос; с fetch=True вернуть строки, иначе — число затронутых строк."""
    global _ready
    with closing(_connect()) as connection:
        if not _ready:
            with _lock:
                if not _ready:
                    _prepare(connection)
                    _ready = True
        if PG:
            sql = sql.replace("?", "%s")
        cursor = connection.execute(sql, params)
        return cursor.fetchall() if fetch else cursor.rowcount


def get_setting(key, default=""):
    rows = run("SELECT value FROM settings WHERE key = ?", (key,), fetch=True)
    return rows[0][0] if rows else default


def set_setting(key, value):
    run("INSERT INTO settings (key, value) VALUES (?, ?)"
        " ON CONFLICT (key) DO UPDATE SET value = excluded.value", (key, value))
