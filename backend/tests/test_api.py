"""Проверки против настоящего сервера на временной базе.

    uv run --with-requirements backend/requirements.txt python -m unittest discover -s backend/tests

С DATABASE_URL проверки идут на Postgres (база должна быть пустой и временной).

Перед этим интерфейс должен быть собран (frontend/dist), см. README.md.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
PORT = 8765
TODAY = datetime.now(timezone(timedelta(hours=5))).date().isoformat()
GOOD = {"route": 0, "date": TODAY, "seat": "12"}
CAR_LIST = json.loads((BACKEND / "cars.json").read_text(encoding="utf-8"))
CARS = [c["code"] for c in CAR_LIST]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


opener = urllib.request.build_opener(NoRedirect)


def call(path, data=None, content_type="application/json", cookie="", client="10.0.0.1"):
    request = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}")
    request.add_header("Cookie", cookie)
    request.add_header("X-Real-IP", client)
    if data is not None:
        request.data = json.dumps(data).encode()
        request.add_header("Content-Type", content_type)
    try:
        with opener.open(request) as response:
            call.headers = response.headers
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        with error:
            call.headers = error.headers
            return error.code, error.read()


def log_in(password="test-only", login="admin", **extra):
    status = call("/login", {"login": login, "password": password}, **extra)[0]
    return status, (call.headers.get("Set-Cookie") or "").split(";")[0]


def send(answers, **extra):
    return call("/opros/api/answers", {"car": "e9q3", "lang": "ru", "answers": answers}, **extra)


class ApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Windows отпускает файл журнала чуть позже остановки сервера — это не ошибка проверки
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        env = dict(os.environ, PORT=str(PORT), HOST="127.0.0.1",
                   DB_PATH=str(Path(cls.tmp.name) / "test.db"), RESULTS_PASSWORD="test-only", RESULTS_LOGIN="admin",
                   TRUST_PROXY="1", CRON_SECRET="cron-test", RESEND_API_KEY="")
        cls.env = env
        cls.log = Path(cls.tmp.name) / "server.log"
        with cls.log.open("wb") as log:
            cls.server = subprocess.Popen([sys.executable, str(BACKEND / "server.py")], env=env,
                                          stdout=log, stderr=subprocess.STDOUT)
        for _ in range(150):
            try:
                call("/health")
                return
            except OSError:
                time.sleep(0.1)
        cls.server.kill()
        raise RuntimeError("сервер не поднялся")

    @classmethod
    def tearDownClass(cls):
        cls.server.kill()
        cls.server.wait()
        cls.tmp.cleanup()

    def test_all_car_codes_any_case(self):
        for code in CARS:
            body = call(f"/opros/api/survey?code={code.lower()}")[1]
            self.assertEqual(json.loads(body)["car"], code)

    def test_form_opens_at_any_spelling(self):
        for path in ("/OPROS/e9q3", "/opros/e9q3/"):
            status, body = call(path)
            self.assertEqual(status, 200, path)
            self.assertIn(b"/opros/static/assets/", body)

    def test_unknown_car_code(self):
        # страница отдаётся (главная подскажет, что кода нет), анкета с таким кодом — нет
        for path in ("/opros/ZZZZ", "/ZZZZ"):
            self.assertEqual(call(path)[0], 200, path)  # главная с подсказкой «такого кода нет»
        self.assertIsNone(json.loads(call("/opros/api/survey?code=ZZZZ")[1])["car"])
        self.assertEqual(call("/opros/e9q3/x")[0], 404)
        self.assertEqual(call("/opros/api/answers", {"car": "ZZZZ", "lang": "ru", "answers": GOOD})[0], 400)

    def test_answers_need_car_code(self):
        """Без кода вагона анкета не принимается: на главной нет входа без кода."""
        self.assertEqual(call("/opros/api/answers", {"lang": "ru", "answers": GOOD})[0], 400)
        self.assertEqual(call("/opros/api/answers", {"car": "", "lang": "ru", "answers": GOOD})[0], 400)

    def test_new_cars_have_number_and_type(self):
        self.assertEqual(len([c for c in CAR_LIST if c.get("type")]), 64)  # файл от 19.12
        self.assertEqual(len([c for c in CAR_LIST if c.get("number")]), 68)  # + 4 номера из предложений 20.12
        self.assertEqual(len(CARS), len(set(CARS)))
        cookie = log_in()[1]
        info = json.loads(call("/api/results", cookie=cookie)[1])["carInfo"]
        self.assertEqual(info["H5NK"], {"number": "18876", "type": "Купе", "group": "kupe"})
        self.assertEqual(info["JXU8"], {"number": "18643"})
        self.assertEqual(info["KFX5"]["group"], "platz")
        self.assertEqual(call("/opros/api/answers", {"car": "kfx5", "lang": "ru", "answers": GOOD})[0], 201)
        csv = call("/results.csv?car=KFX5", cookie=cookie)[1].decode("utf-8-sig")
        self.assertIn("26101", csv)
        self.assertIn("Плацкарт", csv)
        # фильтр по группе: плацкарт KFX5 есть, в купе его нет
        self.assertIn("KFX5", call("/results.csv?group=platz", cookie=cookie)[1].decode("utf-8-sig"))
        self.assertNotIn("KFX5", call("/results.csv?group=kupe", cookie=cookie)[1].decode("utf-8-sig"))

    def test_resent_form_is_saved_once(self):
        """Плохая связь: браузер повторяет ту же анкету — в базе она одна."""
        body = {"car": "M888", "lang": "ru", "answers": GOOD, "sid": "retry-test-0001"}
        for _ in range(3):
            self.assertEqual(call("/opros/api/answers", body)[0], 201)
        cookie = log_in()[1]
        items = json.loads(call("/api/results?car=M888", cookie=cookie)[1])["items"]
        self.assertEqual(len(items), 1)

    def test_daily_report(self):
        cookie = log_in()[1]
        self.assertEqual(call("/api/settings", cookie=cookie)[0], 200)
        self.assertEqual(call("/api/settings")[0], 401)
        request = urllib.request.Request(f"http://127.0.0.1:{PORT}/api/settings", method="PUT",
                                         data=json.dumps({"emails": "A@railways.kz, b@railways.kz\nне адрес"}).encode(),
                                         headers={"Content-Type": "application/json", "Cookie": cookie})
        with opener.open(request) as response:
            self.assertEqual(json.loads(response.read())["emails"], ["a@railways.kz", "b@railways.kz"])
        settings = json.loads(call("/api/settings", cookie=cookie)[1])
        self.assertEqual(settings["emails"], ["a@railways.kz", "b@railways.kz"])
        self.assertFalse(settings["mailReady"])
        # без ключа почтового сервиса письмо не уходит и это видно
        status, body = call("/api/report/send", {}, cookie=cookie)
        self.assertEqual(status, 502)
        self.assertIn("RESEND_API_KEY", body.decode())
        # cron — только с секретом
        self.assertEqual(call("/api/cron/daily-report")[0], 401)
        request = urllib.request.Request(f"http://127.0.0.1:{PORT}/api/cron/daily-report",
                                         headers={"Authorization": "Bearer cron-test"})
        with opener.open(request) as response:
            self.assertIn("RESEND_API_KEY", json.loads(response.read())["result"])
        # текст сводки собирается из анкет за день
        send({**GOOD, "toilet": 2, "comment": "Сводка <тест>"})
        script = ("import sys; sys.path.insert(0, sys.argv[1]); import answers, report;"
                  "subject, body = report.build(answers.today().isoformat()); print(subject); print(body)")
        out = subprocess.run([sys.executable, "-c", script, str(BACKEND)], env=self.env,
                             capture_output=True, text=True, check=True).stdout
        self.assertIn("Голос пассажира: сводка за", out)
        self.assertIn("Туалет: перебои или не работал", out)
        self.assertIn("Сводка &lt;тест&gt;", out)  # текст пассажира экранирован

    def test_zz_purge(self):
        """Удаление тестовых ответов: только после входа и с фразой-подтверждением. Идёт последним."""
        send(GOOD)
        self.assertEqual(call("/api/results/purge", {"confirm": "УДАЛИТЬ ВСЕ ОТВЕТЫ"})[0], 401)
        cookie = log_in()[1]
        self.assertEqual(call("/api/results/purge", {"confirm": "да"}, cookie=cookie)[0], 400)
        status, body = call("/api/results/purge", {"confirm": "УДАЛИТЬ ВСЕ ОТВЕТЫ"}, cookie=cookie)
        self.assertEqual(status, 200)
        self.assertGreater(json.loads(body)["deleted"], 0)
        self.assertEqual(json.loads(call("/api/results", cookie=cookie)[1])["items"], [])

    def test_seat_as_number(self):
        self.assertEqual(send({**GOOD, "seat": 12})[0], 201)
        self.assertEqual(send({**GOOD, "seat": 0})[0], 400)

    def test_home_and_form_without_code(self):
        for path in ("/", "/opros", "/opros/", "/OPROS"):
            self.assertEqual(call(path)[0], 200, path)
        for path in ("/something", "/opros/admin/x", "/abc/def"):
            self.assertEqual(call(path)[0], 404, path)

    def test_admin_address(self):
        for path in ("/opros/admin", "/OPROS/Admin/"):
            self.assertEqual(call(path)[0], 302, path)
            self.assertEqual(call.headers["Location"], "/results")

    def test_short_car_address(self):
        """Будущий адрес вида opros.railways.kz/J22P."""
        for code in CARS:
            for path in (f"/{code}", f"/{code.lower()}/"):
                self.assertEqual(call(path)[0], 200, path)

    def test_no_external_services(self):
        """Страницы не обращаются к сторонним сервисам."""
        frontend = BACKEND.parent / "frontend"
        sources = [frontend / "index.html", frontend / "dist" / "index.html",
                   *(f for f in (frontend / "src").rglob("*") if f.suffix in (".js", ".jsx", ".css"))]
        for file in sources:
            # единственный внешний адрес — ссылка на сайт КТЖ на главной: переход по клику, без загрузки
            text = file.read_text(encoding="utf-8").replace('"https://railways.kz"', "")
            self.assertNotRegex(text, r"https?://", file.name)
        call("/opros/e9q3")
        self.assertIn("default-src 'self'", call.headers["Content-Security-Policy"])
        # документация FastAPI тянет чужие файлы; /docs похож на код вагона и получает главную
        for path in ("/redoc", "/openapi.json"):
            self.assertEqual(call(path)[0], 404, path)
        self.assertNotIn(b"swagger", call("/docs")[1].lower())

    def test_kazakh_export(self):
        self.assertEqual(send({**GOOD, "temp": 0})[0], 201)
        csv = call("/results.csv?ui=kk", cookie=log_in()[1])[1].decode("utf-8-sig")
        for part in ("Алынды (Астана)", "Вагондағы температура қандай болды?", "Суық"):
            self.assertIn(part, csv)

    def test_built_files_are_served_with_right_types(self):
        page = call("/opros/e9q3")[1].decode()
        script = re.search(r'src="(/opros/static/assets/[^"]+\.js)"', page).group(1)
        self.assertEqual(call(script)[0], 200)
        self.assertTrue(call.headers["Content-Type"].startswith("text/javascript"))
        self.assertIn("immutable", call.headers["Cache-Control"])
        self.assertEqual(call("/opros/static/assets/no-such.js")[0], 404)

    def test_visitor_requests_are_not_logged(self):
        call("/opros/e9q3")
        self.assertNotIn("HTTP/1.1", self.log.read_text(encoding="utf-8", errors="replace"))

    def test_english(self):
        survey = json.loads(call("/opros/api/survey")[1])["survey"]
        for section in survey["sections"]:
            for q in section["questions"]:
                self.assertTrue(q["title"]["en"], q["key"])
                self.assertTrue(all(o["en"] for o in q["options"]), q["key"])
        payload = {"car": "e9q3", "lang": "en", "answers": {**GOOD, "temp": 0, "comment": "Too cold"}}
        self.assertEqual(call("/opros/api/answers", payload)[0], 201)
        csv = call("/results.csv?ui=en", cookie=log_in()[1])[1].decode("utf-8-sig")
        for part in ("Received (Astana)", "What was the temperature in the car?", "Cold", "Too cold"):
            self.assertIn(part, csv)

    def test_trip_date_limits_match_the_form(self):
        info = json.loads(call("/opros/api/survey")[1])
        self.assertEqual(send({**GOOD, "date": info["minDate"]})[0], 201)
        self.assertEqual(send({**GOOD, "date": "2026-01-10"})[0], 400)

    def test_invalid_answers_rejected(self):
        for bad in ({"date": TODAY, "seat": "1"}, {**GOOD, "seat": "ab"}, {**GOOD, "date": "2030-01-01"},
                    {**GOOD, "temp": 9}, {**GOOD, "temp": True}):
            self.assertEqual(send(bad)[0], 400, bad)
        self.assertEqual(send(GOOD, content_type="text/plain")[0], 415)
        self.assertEqual(send({**GOOD, "comment": "x" * 30000})[0], 413)

    def test_answers_saved_and_exported(self):
        full = {**GOOD, "temp": 0, "cold": [1, -1], "cold_other": "=1+1", "toilet": 0,
                "toilet_what": [0], "comment": "Тест ҚТЖ"}
        self.assertEqual(send(full)[0], 201)
        cookie = log_in()[1]
        items = json.loads(call("/api/results?car=E9Q3", cookie=cookie)[1])["items"]
        self.assertNotIn("toilet_what", items[0]["answers"])  # скрытый вопрос не сохраняется
        csv = call("/results.csv", cookie=cookie)[1].decode("utf-8-sig")
        self.assertIn("Тест ҚТЖ", csv)
        self.assertIn("Другое: =1+1", csv)

    def test_period_filter(self):
        self.assertEqual(send(GOOD)[0], 201)
        cookie = log_in()[1]
        count = lambda query: len(json.loads(call("/api/results" + query, cookie=cookie)[1])["items"])
        self.assertGreater(count(f"?from={TODAY}&to={TODAY}"), 0)
        self.assertEqual(count("?to=2000-01-01"), 0)

    def test_private_things_stay_private(self):
        for path in ("/api/results", "/results.csv"):
            self.assertEqual(call(path)[0], 401, path)
            self.assertEqual(call(path, cookie="opros_session=made-up")[0], 401, path)
        self.assertEqual(call("/results")[0], 302)
        self.assertEqual(call.headers["Location"], "/login")
        for path in ("/opros/static/../server.py", "/server.py", "/backend/data/opros.db"):
            self.assertEqual(call(path)[0], 404, path)

    def test_login_and_logout(self):
        self.assertEqual(call("/login")[0], 200)
        self.assertEqual(log_in("wrong")[0], 401)
        self.assertEqual(log_in(login="root")[0], 401)
        status, cookie = log_in(login="Admin@railways.kz")
        self.assertEqual(status, 200)
        self.assertIn("HttpOnly", call.headers["Set-Cookie"])
        self.assertEqual(call("/results", cookie=cookie)[0], 200)
        self.assertEqual(call("/logout", {}, cookie=cookie)[0], 200)
        self.assertEqual(call("/api/results", cookie=cookie)[0], 401)

    def test_password_guessing_is_blocked(self):
        for _ in range(5):
            self.assertEqual(log_in("wrong", client="10.9.9.9")[0], 401)
        self.assertEqual(log_in(client="10.9.9.9")[0], 429)  # даже с верным паролем
        self.assertEqual(log_in(client="10.0.0.2")[0], 200)


if __name__ == "__main__":
    unittest.main()
