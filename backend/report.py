"""Ежедневная сводка по анкетам за день — письмом на адреса из панели.

Письма уходят через Resend (resend.com): ключ RESEND_API_KEY, отправитель REPORT_FROM.
Что считается проблемой — так же, как в панели (frontend/src/results/stats.js).
"""
import html
import json
import os
import re
import urllib.error
import urllib.request

import answers
import store

API_KEY = os.environ.get("RESEND_API_KEY", "")
SENDER = os.environ.get("REPORT_FROM", "Голос пассажира <report@ktz-opros.com>")
SITE = os.environ.get("SITE_URL", "https://ktz-opros.com")
EMAIL = re.compile(r"[^@\s,;]+@[^@\s,;]+\.[^@\s,;]+")
MAX_EMAILS = 20

PROBLEMS = [  # (вопрос, плохие ответы, учитываемые ответы, название)
    ("temp", (0, 1), (0, 1, 2, 3), "Холодно или прохладно"),
    ("temp", (3,), (0, 1, 2, 3), "Жарко"),
    ("toilet", (1, 2), (0, 1, 2), "Туалет: перебои или не работал"),
    ("sink", (1, 2), (0, 1, 2), "Перебои с водой в умывальнике"),
    ("boiled", (1, 2), (0, 1, 2), "Перебои с кипятком"),
    ("clean", (1, 2), (0, 1, 2), "Грязно в вагоне"),
    ("noise", (2,), (0, 1, 2), "Сильный шум и вибрация"),
    ("bed", (0, 1), (0, 1, 2, 3, 4), "Неудобное спальное место"),
    ("equip", (1,), (0, 1), "Неисправное оборудование"),
    ("conductor", (0, 1), (0, 1, 2, 3, 4), "Низкая оценка проводника"),
]
OVERALL = ["хорошее", "среднее", "плохое"]


def emails():
    return [e for e in json.loads(store.get_setting("report_emails", "[]")) if EMAIL.fullmatch(e)]


def parse_emails(text):
    """Адреса из текста (через запятую, пробел или с новой строки)."""
    found = list(dict.fromkeys(e.lower() for e in EMAIL.findall(text or "")))
    if len(found) > MAX_EMAILS:
        raise ValueError(f"не больше {MAX_EMAILS} адресов")
    return found


def car_name(code):
    info = answers.CAR_INFO.get(code or "", {})
    if not code:
        return "без кода"
    return f"{info['number']} ({code})" if info.get("number") else code


def pct(part, total):
    return f"{round(100 * part / total)}%" if total else "—"


def build(day):
    """Тема и HTML письма за день (ГГГГ-ММ-ДД, время Астаны)."""
    items = answers.received_on(day)
    shown = ".".join(reversed(day.split("-")))
    subject = f"Голос пассажира: сводка за {shown} — анкет: {len(items)}"
    esc = html.escape
    parts = [f"<h2 style='margin:0 0 4px'>Голос пассажира — сводка за {shown}</h2>",
             f"<p style='margin:0 0 16px;color:#51677a'>Анкет получено за день: <b>{len(items)}</b></p>"]
    if not items:
        parts.append("<p>За день анкет не было.</p>")
    else:
        rated = [i["answers"]["overall"] for i in items if "overall" in i["answers"]]
        if rated:
            parts.append("<p><b>Общее впечатление:</b> " + ", ".join(
                f"{name} — {pct(rated.count(n), len(rated))}" for n, name in enumerate(OVERALL)) + "</p>")
        rows = []
        for key, bad, base, name in PROBLEMS:
            values = [i["answers"].get(key) for i in items if i["answers"].get(key) in base]
            hits = sum(v in bad for v in values)
            if hits:
                rows.append((hits / len(values), f"<tr><td>{esc(name)}</td><td align='right'>{hits} из {len(values)}"
                                                 f" ({pct(hits, len(values))})</td></tr>"))
        if rows:
            parts.append("<p style='margin-bottom:4px'><b>Жалобы</b></p><table cellpadding='4' style='border-collapse:collapse'>"
                         + "".join(r for _, r in sorted(rows, reverse=True)) + "</table>")
        routes = answers.SURVEY["sections"][0]["questions"][0]["options"]
        by_route = {}
        for i in items:
            route = i["answers"].get("route")
            by_route[route] = by_route.get(route, 0) + 1
        parts.append("<p style='margin-bottom:4px'><b>По маршрутам</b></p><ul style='margin-top:0'>" + "".join(
            f"<li>{esc(routes[r]['ru'] if r is not None else '—')}: {n}</li>"
            for r, n in sorted(by_route.items(), key=lambda kv: -kv[1])) + "</ul>")
        by_car = {}
        for i in items:
            by_car[i["car"]] = by_car.get(i["car"], 0) + 1
        top = sorted(by_car.items(), key=lambda kv: -kv[1])[:10]
        parts.append("<p style='margin-bottom:4px'><b>Вагоны с наибольшим числом анкет</b></p><ul style='margin-top:0'>"
                     + "".join(f"<li>{esc(car_name(c))}: {n}</li>" for c, n in top) + "</ul>")
        comments = [(i, i["answers"]["comment"]) for i in items if i["answers"].get("comment")]
        if comments:
            parts.append("<p style='margin-bottom:4px'><b>Комментарии</b></p><ul style='margin-top:0'>" + "".join(
                f"<li>{esc(text)} <span style='color:#728797'>— вагон {esc(car_name(i['car']))}</span></li>"
                for i, text in comments[:50]) + "</ul>")
    parts.append(f"<p style='color:#728797;font-size:12px'>Подробно: <a href='{SITE}/results'>{SITE}/results</a>."
                 " Адреса рассылки меняются в панели, раздел «Рассылка».</p>")
    body = "<div style='font-family:Arial,sans-serif;font-size:14px;color:#17324d'>" + "".join(parts) + "</div>"
    return subject, body


def send(to, subject, body):
    """Отправить письмо через Resend. Возвращает текст ошибки или пустую строку."""
    if not API_KEY:
        return "почта не настроена: нет переменной RESEND_API_KEY"
    if not to:
        return "не указаны адреса рассылки"
    request = urllib.request.Request(
        "https://api.resend.com/emails", method="POST",
        data=json.dumps({"from": SENDER, "to": to, "subject": subject, "html": body}).encode("utf-8"),
        headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json",
                 "User-Agent": "opros-ktz/1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=20):
            return ""
    except urllib.error.HTTPError as error:
        return f"почтовый сервис ответил {error.code}: {error.read(300).decode('utf-8', 'replace')}"
    except OSError as error:
        return f"нет связи с почтовым сервисом: {error}"


def daily(day):
    """Сводка от cron: один раз за день, даже если cron сработал дважды."""
    if not store.run("INSERT INTO report_log (day, sent_at) VALUES (?, ?) ON CONFLICT (day) DO NOTHING",
                     (day, answers.now_text())):
        return "уже отправлена"
    error = send(emails(), *build(day))
    if error:  # не ушла — пусть следующий вызов попробует снова
        store.run("DELETE FROM report_log WHERE day = ?", (day,))
    return error or "отправлена"
