"""Анкета: вопросы, проверка ответов, база SQLite, выгрузка CSV."""
import csv
import io
import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import store

ROOT = Path(__file__).resolve().parent
ALMATY = timezone(timedelta(hours=5))
MAX_TEXT = 2000
# за какой срок назад принимается дата поездки
MAX_TRIP_AGE_DAYS = 60
LANGS = ("kk", "ru", "en")

SURVEY = json.loads((ROOT / "survey.json").read_text(encoding="utf-8"))
CARS = json.loads((ROOT / "cars.json").read_text(encoding="utf-8"))
QUESTIONS = [q for s in SURVEY["sections"] for q in s["questions"]]

# заголовки выгрузки на языке панели
CSV_HEAD = {"kk": ["№", "Алынды (Астана)", "Вагон", "Тіл"], "ru": ["№", "Получен (Астана)", "Вагон", "Язык"], "en": ["#", "Received (Astana)", "Car", "Language"]}
OTHER = {"kk": "Басқа", "ru": "Другое", "en": "Other"}


def today():
    return datetime.now(ALMATY).date()


def car_code(raw):
    code = (raw or "").strip().upper()
    return code if code in CARS else None


def clean_text(value, limit=MAX_TEXT):
    if not isinstance(value, str):
        raise ValueError("ожидалась строка")
    return value.strip()[:limit]


def validate(payload):
    """Возвращает (car, lang, answers) или бросает ValueError."""
    if not isinstance(payload, dict) or not isinstance(payload.get("answers"), dict):
        raise ValueError("неверный формат")
    lang = payload.get("lang")
    if lang not in LANGS:
        raise ValueError("неверный язык")
    raw, result = payload["answers"], {}

    for q in QUESTIONS:
        key, kind = q["key"], q["type"]
        condition = q.get("showIf")
        if condition and result.get(condition["key"]) not in condition["in"]:
            continue
        value = raw.get(key)
        other = clean_text(raw.get(key + "_other", ""), 300) if q["other"] else ""
        count = len(q["options"])

        def is_option(v):
            # -1 — вариант «Другое»
            return type(v) is int and (0 <= v < count or (v == -1 and q["other"]))

        if kind == "radio" and value is not None:
            if not is_option(value):
                raise ValueError(f"{key}: нет такого варианта")
            result[key] = value
        elif kind == "checkbox" and value:
            if not isinstance(value, list) or not all(is_option(v) for v in value):
                raise ValueError(f"{key}: нет такого варианта")
            result[key] = sorted(set(value))
        elif kind == "date" and value:
            day = date.fromisoformat(clean_text(value, 10))
            if not today() - timedelta(days=MAX_TRIP_AGE_DAYS) <= day <= today() + timedelta(days=1):
                raise ValueError("дата вне допустимого периода")
            result[key] = day.isoformat()
        elif kind == "number" and value:
            text = str(value) if type(value) is int else clean_text(value, 10)
            if not re.fullmatch(r"[0-9]{1,3}", text) or int(text) == 0:
                raise ValueError("номер места — число от 1 до 999")
            result[key] = int(text)
        elif kind == "text" and value:
            text = clean_text(value)
            if text:
                result[key] = text

        chosen = result.get(key)
        if other and (chosen == -1 or (isinstance(chosen, list) and -1 in chosen)):
            result[key + "_other"] = other
        if q["required"] and key not in result:
            raise ValueError(f"{key}: обязательный вопрос")

    # без кода (вход с главной) — вагон не указан; неизвестный код не принимаем
    raw_car = payload.get("car") or ""
    if not isinstance(raw_car, str):
        raise ValueError("неверный код вагона")
    car = car_code(raw_car)
    if raw_car.strip() and not car:
        raise ValueError("неизвестный код вагона")
    return car, lang, result


def save(car, lang, answers):
    store.run(
        "INSERT INTO answers (created_at, car, lang, data) VALUES (?, ?, ?, ?)",
        (datetime.now(ALMATY).strftime("%Y-%m-%d %H:%M:%S"), car, lang, json.dumps(answers, ensure_ascii=False)),
    )


def load(filters):
    rows = store.run("SELECT id, created_at, car, lang, data FROM answers ORDER BY id DESC", fetch=True)
    items = [
        {"id": r[0], "created_at": r[1], "car": r[2], "lang": r[3], "answers": json.loads(r[4])}
        for r in rows
    ]
    car, route, day = filters.get("car"), filters.get("route"), filters.get("date")
    first, last = filters.get("from"), filters.get("to")  # период по дате поездки
    return [
        i for i in items
        if (not car or (i["car"] or "-") == car)
        and (not route or str(i["answers"].get("route")) == route)
        and (not day or i["answers"].get("date") == day)
        and (not first or i["answers"].get("date", "") >= first)
        and (not last or i["answers"].get("date", "") <= last)
    ]


def safe_cell(value):
    """Защита от формул в Excel: текст пассажира не должен исполняться."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def to_csv(items, ui="ru"):
    ui = ui if ui in CSV_HEAD else "ru"

    def label(q, value, extra):
        if value == -1:
            return f"{OTHER[ui]}: {extra}" if extra else OTHER[ui]
        return q["options"][value][ui]

    out = io.StringIO()
    writer = csv.writer(out, delimiter=";")
    writer.writerow(CSV_HEAD[ui] + [q["title"][ui] for q in QUESTIONS])
    for item in items:
        row = [item["id"], item["created_at"], item["car"] or "", item["lang"]]
        for q in QUESTIONS:
            value = item["answers"].get(q["key"])
            extra = item["answers"].get(q["key"] + "_other", "")
            if value is None:
                row.append("")
            elif q["type"] == "radio":
                row.append(label(q, value, extra))
            elif q["type"] == "checkbox":
                row.append(", ".join(label(q, v, extra) for v in value))
            else:
                row.append(value)
        writer.writerow([safe_cell(c) for c in row])
    return ("﻿" + out.getvalue()).encode("utf-8")
