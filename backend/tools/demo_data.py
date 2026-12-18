"""Вымышленные анкеты для показа панели аналитики.

    uv run backend/tools/demo_data.py            # создаёт backend/data/demo.db заново
    uv run backend/tools/demo_data.py --add 200  # дописывает ещё 200 к имеющимся

Рабочую базу opros.db не трогает. Сервер с этой базой запускать с DEMO_DATA=1,
тогда на панели видна пометка, что данные вымышленные.
"""
import json
import os
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
DEMO_DB = BACKEND / "data" / "demo.db"
os.environ["DB_PATH"] = str(DEMO_DB)
# вымышленные анкеты — только в локальный файл, никогда в рабочую базу
os.environ.pop("DATABASE_URL", None)
os.environ.pop("POSTGRES_URL", None)
sys.path.insert(0, str(BACKEND))
import answers as store  # noqa: E402
import store as db  # noqa: E402

DAYS = 21
TOTAL = 1100
COMMENTS = [
    "В вагоне было очень холодно ночью.", "Проводник помог, спасибо!", "Туалет не работал половину пути.",
    "Розетка у места не заряжает телефон.", "Всё понравилось, чисто и тихо.", "Хотелось бы кипяток без перебоев.",
    "Дуло из окна, спали в куртках.", "Удобное место, выспался.", "Поздно убирали вагон.",
    "Жылы болды, бәрі ұнады.", "Дәретханада су болмады.", "Жолсерікке рақмет!",
    "Very comfortable ride, thank you.", "The socket at my berth did not work.",
]
# вагоны с выраженной неисправностью — чтобы в рейтинге было что находить
TROUBLE = {"5KVV": "cold", "A3PQ": "toilet", "YH56": "dirty", "J22P": "equip", "EN29": "cold", "CM5U": "toilet"}


def pick(rnd, weights):
    return rnd.choices(range(len(weights)), weights)[0]


def one(rnd, car, day_index, day):
    trouble = TROUBLE.get(car)
    cold_wave = 2.5 if 9 <= day_index <= 14 else 1  # несколько холодных дней
    cold = (6 if trouble == "cold" else 1) * cold_wave
    answers = {
        "route": pick(rnd, [28, 26, 14, 13, 10, 9]), "date": day, "seat": str(rnd.randint(1, 60)),
        "temp": pick(rnd, [7 * cold, 11 * cold, 70, 9]),
        "temp_change": pick(rnd, [65, 10, 15, 10]),
        "toilet": pick(rnd, [78, 8, 4, 10] if trouble != "toilet" else [30, 28, 34, 8]),
        "sink": pick(rnd, [80, 9, 3, 8] if trouble != "toilet" else [50, 25, 18, 7]),
        "boiled": pick(rnd, [78, 8, 4, 10]),
        "bed": pick(rnd, [4, 8, 20, 32, 28, 8]),
        "noise": pick(rnd, [68, 25, 7]),
        "clean": pick(rnd, [82, 15, 3] if trouble != "dirty" else [35, 45, 20]),
        "equip": pick(rnd, [78, 10, 12] if trouble != "equip" else [35, 58, 7]),
        "conductor": pick(rnd, [3, 4, 12, 30, 47, 4]),
    }
    if answers["temp"] in (0, 1):
        answers["cold"] = sorted(rnd.sample(range(6), rnd.choice([1, 1, 2])))
    if answers["toilet"] in (1, 2):
        answers["toilet_what"] = [pick(rnd, [30, 35, 20, 15])]
    if answers["equip"] == 1:
        answers["equip_what"] = [pick(rnd, [45, 20, 15, 10, 10])]
    if answers["conductor"] in (0, 1):
        answers["conductor_what"] = [pick(rnd, [25, 35, 25, 15])]
    troubles = sum((answers["temp"] in (0, 1), answers["toilet"] in (1, 2), answers["clean"] > 0,
                    answers["equip"] == 1, answers["conductor"] in (0, 1)))
    answers["overall"] = pick(rnd, [[85, 13, 2], [50, 40, 10], [20, 50, 30]][min(2, troubles)])
    if rnd.random() < 0.07:
        answers["comment"] = rnd.choice(COMMENTS)
    return answers


def generate(rnd, total, cars):
    now = datetime.now(store.ALMATY).strftime("%Y-%m-%d %H:%M:%S")
    today = store.today()
    rows = []
    for _ in range(total):
        day_index = pick(rnd, [30 + i * 2 for i in range(DAYS)])
        day = today - timedelta(days=DAYS - 1 - day_index)
        car = rnd.choice(cars)
        payload = {"car": car, "lang": rnd.choices(["kk", "ru", "en"], [45, 47, 8])[0],
                   "answers": one(rnd, car, day_index, day.isoformat())}
        car, lang, answers = store.validate(payload)  # те же проверки, что и у настоящих анкет
        created = f"{day} {rnd.randint(7, 22):02d}:{rnd.randint(0, 59):02d}:00"
        rows.append((min(created, now), car, lang, json.dumps(answers, ensure_ascii=False)))
    return sorted(rows)


def main():
    add = int(sys.argv[sys.argv.index("--add") + 1]) if "--add" in sys.argv else 0
    rnd = random.Random(52)
    cars = rnd.sample(store.CARS, 34) + [c for c in TROUBLE]  # вагоны всегда одни и те же
    if not add:
        DEMO_DB.unlink(missing_ok=True)
    count = lambda: db.run("SELECT COUNT(*) FROM answers", fetch=True)[0][0]
    before = count()
    if add:
        rnd = random.Random(before)  # каждая добавка отличается от предыдущей
    for row in generate(rnd, add or TOTAL, cars):
        db.run("INSERT INTO answers (created_at, car, lang, data) VALUES (?, ?, ?, ?)", row)
    after = count()
    print(f"вымышленные анкеты в {DEMO_DB}: было {before}, стало {after}")


if __name__ == "__main__":
    main()
