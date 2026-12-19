"""«Голос пассажира»: API на FastAPI и раздача собранного React-приложения.

Работает на Vercel (точка входа backend.server:app, см. pyproject.toml) и локально
(python backend/server.py). IP-адреса посетителей не пишутся в базу.

Анкета — /<код вагона> и /opros/<код вагона>. Результаты — /results, после входа.
"""
import hmac
import json
import mimetypes
import os
import re
import secrets
import sys
from datetime import timedelta
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles

# на Vercel модуль грузится как backend.server: соседние файлы должны импортироваться напрямую
sys.path.insert(0, str(Path(__file__).resolve().parent))
import answers  # noqa: E402
import report  # noqa: E402
import store  # noqa: E402
from auth import SESSION_TTL, Sessions  # noqa: E402

DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
PORT = int(os.environ.get("PORT", "8080"))
HOST = os.environ.get("HOST", "127.0.0.1")
LOGIN = os.environ.get("RESULTS_LOGIN", "admin").lower()
PASSWORD = os.environ.get("RESULTS_PASSWORD") or secrets.token_urlsafe(9)
# база с вымышленными анкетами: на панели появляется предупреждение
DEMO_DATA = os.environ.get("DEMO_DATA") == "1"
# Vercel сам задаёт VERCEL=1: там всегда HTTPS и адрес клиента приходит в X-Real-IP
ON_VERCEL = os.environ.get("VERCEL") == "1"
# по HTTPS cookie входа не уходит по обычному HTTP
COOKIE_SECURE = os.environ.get("COOKIE_SECURE") == "1" or ON_VERCEL
# адрес клиента для защиты от подбора пароля; без прокси этому заголовку не верим
TRUST_PROXY = os.environ.get("TRUST_PROXY") == "1" or ON_VERCEL
MAX_BODY = 20_000
COOKIE = "opros_session"
ASSETS_URL = "/opros/static/assets"

SESSIONS = Sessions(LOGIN, PASSWORD)

# на Windows типы берутся из реестра и бывают неверными, а с nosniff браузер тогда не запустит скрипт
for kind, suffix in (("text/javascript", ".js"), ("text/css", ".css"), ("font/woff2", ".woff2")):
    mimetypes.add_type(kind, suffix)

# страницы документации FastAPI тянут файлы с чужих адресов и раскрывают API — выключены
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(GZipMiddleware, minimum_size=1000)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    # имя собранного файла меняется вместе с содержимым, его можно не качать заново
    cached = request.url.path.startswith(ASSETS_URL + "/") and response.status_code == 200
    response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if cached else "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'"
    return response


def token(request):
    return request.cookies.get(COOKIE, "")


def logged_in(request):
    return SESSIONS.valid(token(request))


def require_login(request):
    if not logged_in(request):
        raise HTTPException(401, "нужен вход")


def set_session(response, value, max_age):
    response.set_cookie(COOKIE, value, max_age=max_age, httponly=True, samesite="strict", secure=COOKIE_SECURE)


def page():
    return FileResponse(DIST / "index.html", media_type="text/html")


async def read_json(request):
    # JSON-тип не даёт чужой странице отправить форму от имени посетителя
    if not request.headers.get("content-type", "").startswith("application/json"):
        raise HTTPException(415, "json only")
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BODY:
            raise HTTPException(413, "too large")
    try:
        return json.loads(bytes(body))
    except (ValueError, RecursionError):
        raise HTTPException(400, "неверный формат") from None


# ---------- анкета ----------

@app.get("/opros/api/survey")
def get_survey(code: str = ""):
    today = answers.today()
    return {"survey": answers.SURVEY, "car": answers.car_code(code), "today": today.isoformat(),
            "minDate": (today - timedelta(days=answers.MAX_TRIP_AGE_DAYS)).isoformat()}


@app.post("/opros/api/answers", status_code=201)
async def post_answers(request: Request):
    payload = await read_json(request)
    try:
        car, lang, result = answers.validate(payload)
    except (ValueError, TypeError) as error:
        raise HTTPException(400, str(error)) from None
    await run_in_threadpool(answers.save, car, lang, result, answers.submission_id(payload))
    return {"ok": True}


# ---------- вход и результаты ----------

@app.post("/login")
async def log_in(request: Request):
    payload = await read_json(request)
    try:
        login = answers.clean_text(payload.get("login"), 100)
        password = answers.clean_text(payload.get("password"), 200)
    except (ValueError, AttributeError):
        raise HTTPException(400, "неверный формат") from None
    client = (TRUST_PROXY and request.headers.get("x-real-ip")) or request.client.host
    status, value = SESSIONS.login(client, login, password)
    response = JSONResponse({}, status)
    if value:
        set_session(response, value, SESSION_TTL)
    return response


@app.post("/logout")
async def log_out(request: Request):
    await read_json(request)
    SESSIONS.logout(token(request))
    response = PlainTextResponse("ok")
    set_session(response, "", 0)
    return response


@app.get("/api/results")
def get_results(request: Request):
    require_login(request)
    return {"survey": answers.SURVEY, "cars": answers.CARS, "carInfo": answers.CAR_INFO,
            "items": answers.load(request.query_params), "demo": DEMO_DATA, "today": answers.today().isoformat()}


PURGE_PHRASE = "УДАЛИТЬ ВСЕ ОТВЕТЫ"


@app.post("/api/results/purge")
async def purge_results(request: Request):
    """Удалить все анкеты (тестовые перед запуском). Нужна фраза-подтверждение."""
    require_login(request)
    payload = await read_json(request)
    if payload.get("confirm") != PURGE_PHRASE:
        raise HTTPException(400, f"нужно подтверждение: {PURGE_PHRASE}")
    return {"deleted": await run_in_threadpool(answers.purge)}


# ---------- ежедневная сводка ----------

@app.get("/api/settings")
def get_settings(request: Request):
    require_login(request)
    return {"emails": report.emails(), "mailReady": bool(report.API_KEY), "sender": report.SENDER}


@app.put("/api/settings")
async def put_settings(request: Request):
    require_login(request)
    payload = await read_json(request)
    try:
        found = report.parse_emails(payload.get("emails") if isinstance(payload.get("emails"), str) else "")
    except ValueError as error:
        raise HTTPException(400, str(error)) from None
    await run_in_threadpool(store.set_setting, "report_emails", json.dumps(found))
    return {"emails": found}


@app.post("/api/report/send")
async def send_report_now(request: Request):
    """Отправить сводку за сегодня сейчас — проверить, что почта доходит."""
    require_login(request)
    await read_json(request)
    subject, body = await run_in_threadpool(report.build, answers.today().isoformat())
    error = await run_in_threadpool(report.send, report.emails(), "[Проверка] " + subject, body)
    if error:
        raise HTTPException(502, error)
    return {"ok": True}


@app.get("/api/cron/daily-report")
def cron_daily_report(request: Request):
    """Вызывает Vercel Cron каждый вечер (vercel.json). Без секрета CRON_SECRET — отказ."""
    secret = os.environ.get("CRON_SECRET", "")
    if not secret or not hmac.compare_digest(request.headers.get("authorization", ""), f"Bearer {secret}"):
        raise HTTPException(401, "нет доступа")
    return {"result": report.daily(answers.today().isoformat())}


@app.get("/results.csv")
def get_csv(request: Request, ui: str = "ru"):
    require_login(request)
    return Response(answers.to_csv(answers.load(request.query_params), ui), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="opros.csv"'})


# ---------- страницы ----------

@app.api_route("/health", methods=["GET", "HEAD"])
def health():
    return PlainTextResponse("ok")


@app.api_route("/login", methods=["GET", "HEAD"])
def login_page(request: Request):
    return RedirectResponse("/results", 302) if logged_in(request) else page()


@app.api_route("/results", methods=["GET", "HEAD"])
def results_page(request: Request):
    return page() if logged_in(request) else RedirectResponse("/login", 302)


app.mount(ASSETS_URL, StaticFiles(directory=DIST / "assets", check_dir=False), name="assets")


# объявлен последним: ловит /<код вагона>, /opros/<код вагона> в любом регистре и всё незнакомое
@app.api_route("/{path:path}", methods=["GET", "HEAD"])
def form_page(path: str):
    if re.fullmatch(r"opros/admin/?", path, re.I):
        return RedirectResponse("/results", 302)
    # главная (/), анкета без кода (/opros) и по коду вагона (/J22P, /opros/J22P);
    # неизвестный код тоже получает страницу: там главная подскажет, что кода нет
    rest = path.removesuffix("/")
    if rest == "" or re.fullmatch(r"opros", rest, re.I):
        return page()
    if re.fullmatch(r"(opros/)?[A-Za-z0-9]{4}", rest, re.I):
        return page()
    return PlainTextResponse("Не найдено", 404)


if __name__ == "__main__":
    if not (DIST / "index.html").is_file():
        sys.exit("Нет собранного интерфейса (frontend/dist). Как собрать — в README.md.")
    print(f"Анкета:     http://{HOST}:{PORT}/opros/{answers.CARS[0]}", flush=True)
    # пароль печатаем, только если его придумал сам сервер: в журналах ему не место
    shown = "" if os.environ.get("RESULTS_PASSWORD") else f", пароль {PASSWORD}"
    print(f"Результаты: http://{HOST}:{PORT}/results  логин {LOGIN}{shown}", flush=True)
    uvicorn.run(app, host=HOST, port=PORT, access_log=False, server_header=False, proxy_headers=False,
                log_level="warning")
