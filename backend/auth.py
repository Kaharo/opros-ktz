"""Вход к результатам: один логин, сессии и счётчик неудачных попыток — в базе.

На Vercel запросы обслуживают разные экземпляры, поэтому в памяти ничего не держим.
В базе лежит только хеш токена: утечка таблицы не даёт войти.
"""
import hashlib
import hmac
import secrets
import time

import store

SESSION_TTL = 8 * 3600
MAX_FAILS, BLOCK_SECONDS = 5, 60


def _digest(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class Sessions:
    def __init__(self, login, password):
        self.name, self.password = login.lower(), password

    def login(self, client, login, password):
        """Возвращает (HTTP-статус, токен или None)."""
        now = time.time()
        rows = store.run("SELECT count, until FROM login_fails WHERE client = ?", (client,), fetch=True)
        count, until = rows[0] if rows else (0, 0)
        if until <= now:
            count = 0
        if count >= MAX_FAILS:
            return 429, None
        name = login.strip().lower().removesuffix("@railways.kz")
        good_login = hmac.compare_digest(name.encode("utf-8"), self.name.encode("utf-8"))
        good_password = hmac.compare_digest(password.encode("utf-8"), self.password.encode("utf-8"))
        if not (good_login and good_password):
            store.run(
                "INSERT INTO login_fails (client, count, until) VALUES (?, ?, ?)"
                " ON CONFLICT (client) DO UPDATE SET count = excluded.count, until = excluded.until",
                (client, count + 1, now + BLOCK_SECONDS),
            )
            return 401, None
        store.run("DELETE FROM login_fails WHERE client = ? OR until < ?", (client, now))
        store.run("DELETE FROM sessions WHERE expires < ?", (now,))
        token = secrets.token_urlsafe(32)
        store.run("INSERT INTO sessions (token, expires) VALUES (?, ?)", (_digest(token), now + SESSION_TTL))
        return 200, token

    def valid(self, token):
        if not token:
            return False
        rows = store.run("SELECT expires FROM sessions WHERE token = ?", (_digest(token),), fetch=True)
        return bool(rows) and rows[0][0] > time.time()

    def logout(self, token):
        if token:
            store.run("DELETE FROM sessions WHERE token = ?", (_digest(token),))
