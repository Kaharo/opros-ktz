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
# вагоны: код с таблички; у новых ещё инвентарный номер и тип (купе, плацкарт, штабной)
CAR_LIST = json.loads((ROOT / "cars.json").read_text(encoding="utf-8"))
CARS = [c["code"] for c in CAR_LIST]
CAR_SET = set(CARS)
CAR_INFO = {c["code"]: {k: c[k] for k in ("number", "type") if c.get(k)} for c in CAR_LIST}
# группа для сравнения: штабной вагон относится к купе; без типа — группа неизвестна
GROUPS = {"Купе": "kupe", "Штабной": "kupe", "Плацкарт": "platz"}
for _info in CAR_INFO.values():
    if _info.get("type") in GROUPS:
        _info["group"] = GROUPS[_info["type"]]
QUESTIONS = [q for s in SURVEY["sections"] for q in s["questions"]]

# заголовки выгрузки на языке панели
CSV_HEAD = {
    "kk": ["№", "Алынды (Астана)", "Вагон коды", "Инвентарлық нөмір", "Вагон түрі", "Тіл", "Сапар бағыты (түзетілген)", "Сапар күні (түзетілген)"],
    "ru": ["№", "Получен (Астана)", "Код вагона", "Инв. номер", "Тип вагона", "Язык", "Маршрут поездки (уточнён)", "Дата поездки (уточнена)"],
    "en": ["#", "Received (Astana)", "Car code", "Inventory no.", "Car type", "Language", "Trip route (corrected)", "Trip date (corrected)"],
}
TRIP_WINDOW = timedelta(hours=6)
OTHER = {"kk": "Басқа", "ru": "Другое", "en": "Other"}


def today():
    return datetime.now(ALMATY).date()


def car_code(raw):
    code = (raw or "").strip().upper()
    return code if code in CAR_SET else None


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

    # анкета принимается только с настоящим кодом вагона
    raw_car = payload.get("car")
    car = car_code(raw_car) if isinstance(raw_car, str) else None
    if not car:
        raise ValueError("неизвестный код вагона")
    return car, lang, result


def submission_id(payload):
    """Код отправки от браузера: повтор той же анкеты после обрыва связи не создаёт дубль."""
    sid = payload.get("sid")
    return sid if isinstance(sid, str) and re.fullmatch(r"[A-Za-z0-9-]{8,64}", sid) else None


def now_text():
    return datetime.now(ALMATY).strftime("%Y-%m-%d %H:%M:%S")


def save(car, lang, answers, sid=None):
    store.run(
        "INSERT INTO answers (created_at, car, lang, data, sid) VALUES (?, ?, ?, ?, ?) ON CONFLICT (sid) DO NOTHING",
        (now_text(), car, lang, json.dumps(answers, ensure_ascii=False), sid),
    )


def purge():
    """Удалить все анкеты (перед запуском — тестовые). Возвращает число удалённых."""
    return store.run("DELETE FROM answers")


def received_on(day):
    """Анкеты, полученные в этот день (по времени Астаны)."""
    rows = store.run("SELECT id, created_at, car, lang, data FROM answers WHERE created_at LIKE ? ORDER BY id",
                     (day + "%",), fetch=True)
    return [{"id": r[0], "created_at": r[1], "car": r[2], "lang": r[3], "answers": json.loads(r[4])} for r in rows]


def _reverse_routes():
    """Маршрут → обратный ему: «Нурлы жол — Семей» ↔ «Семей — Нурлы жол»."""
    names = [" — ".join(o["ru"].split(" — ")) for o in SURVEY["sections"][0]["questions"][0]["options"]]
    flipped = [" — ".join(reversed(n.split(" — "))) for n in names]
    return {i: names.index(f) for i, f in enumerate(flipped) if f in names}


REVERSE = _reverse_routes()


def assign_trips(items):
    """Отнести ответ к фактической поездке вагона (предложения к панели, 20.12.2026, п. 5).

    Пассажиры иногда пишут дату прибытия вместо даты отправления или выбирают обратное
    направление. Соседи ответа — анкеты того же вагона, полученные в пределах 6 часов.
    Если у соседей нет такой же поездки (маршрут и дата), а самая частая их поездка —
      · тот же маршрут на день раньше (дата прибытия вместо отправления), или
      · обратный маршрут (дата ±1 день),
    ответ относится к ней. В базе ничего не меняется: исходные значения — в item["orig"].
    """
    by_car = {}
    for item in items:
        if item["car"] and "route" in item["answers"] and item["answers"].get("date"):
            by_car.setdefault(item["car"], []).append(item)
    for group in by_car.values():
        times = [datetime.strptime(i["created_at"], "%Y-%m-%d %H:%M:%S") for i in group]
        trips = [(i["answers"]["route"], i["answers"]["date"]) for i in group]
        for k, item in enumerate(group):
            near = [trips[j] for j in range(len(group)) if j != k and abs(times[j] - times[k]) <= TRIP_WINDOW]
            if not near or trips[k] in near:
                continue
            best = max(set(near), key=lambda trip: (near.count(trip), trip[1]))
            route, day = trips[k]
            earlier = (date.fromisoformat(day) - timedelta(days=1)).isoformat()
            near_days = {earlier, day, (date.fromisoformat(day) + timedelta(days=1)).isoformat()}
            if best == (route, earlier) or (REVERSE.get(route) == best[0] and best[1] in near_days):
                item["orig"] = {"route": route, "date": day}
                item["answers"] = {**item["answers"], "route": best[0], "date": best[1]}
    return items


def load(filters):
    rows = store.run("SELECT id, created_at, car, lang, data FROM answers ORDER BY id DESC", fetch=True)
    items = assign_trips([
        {"id": r[0], "created_at": r[1], "car": r[2], "lang": r[3], "answers": json.loads(r[4])}
        for r in rows
    ])
    group = filters.get("group")  # купе / плацкарт
    car, route, day = filters.get("car"), filters.get("route"), filters.get("date")
    first, last = filters.get("from"), filters.get("to")  # период по дате поездки
    return [
        i for i in items
        if (not group or CAR_INFO.get(i["car"] or "", {}).get("group") == group)
        and (not car or (i["car"] or "-") == car)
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
        info = CAR_INFO.get(item["car"] or "", {})
        trip = item["answers"]
        routes = QUESTIONS[0]["options"]
        row = [item["id"], item["created_at"], item["car"] or "", info.get("number", ""), info.get("type", ""), item["lang"],
               routes[trip["route"]][ui] if "orig" in item else "", trip["date"] if "orig" in item else ""]
        source = {**item["answers"], **item.get("orig", {})}  # в столбцах вопросов — как ответил пассажир
        for q in QUESTIONS:
            value = source.get(q["key"])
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
