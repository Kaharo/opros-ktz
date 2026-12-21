"""Отнесение ответа к фактической поездке вагона (предложения к панели, 20.12.2026, п. 5)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import answers  # noqa: E402


def item(n, time, route, day, car="H5NK"):
    return {"id": n, "created_at": f"2026-12-{time}", "car": car, "lang": "ru", "answers": {"route": route, "date": day}}


class TripTest(unittest.TestCase):
    def test_reverse_routes(self):
        self.assertEqual(answers.REVERSE, {0: 1, 1: 0, 2: 3, 3: 2, 4: 5, 5: 4})

    def test_arrival_date_moves_to_departure(self):
        """Дата на день позже поездки, по которой вагон уже отвечал, в пределах 6 часов."""
        items = [item(1, "19 22:00:00", 0, "2026-12-19"), item(2, "19 23:30:00", 0, "2026-12-19"),
                 item(3, "20 02:00:00", 0, "2026-12-20")]
        answers.assign_trips(items)
        self.assertEqual(items[2]["answers"]["date"], "2026-12-19")
        self.assertEqual(items[2]["orig"], {"route": 0, "date": "2026-12-20"})
        self.assertNotIn("orig", items[0])

    def test_reverse_direction_moves(self):
        items = [item(1, "19 21:00:00", 2, "2026-12-19"), item(2, "19 22:00:00", 2, "2026-12-19"),
                 item(3, "19 23:00:00", 3, "2026-12-19")]
        answers.assign_trips(items)
        self.assertEqual(items[2]["answers"]["route"], 2)
        self.assertEqual(items[2]["orig"]["route"], 3)

    def test_far_in_time_or_other_car_untouched(self):
        items = [item(1, "19 08:00:00", 0, "2026-12-19"), item(2, "20 02:00:00", 0, "2026-12-20"),  # 18 часов
                 item(3, "19 09:00:00", 1, "2026-12-19", car="KFX5")]  # другой вагон
        answers.assign_trips(items)
        self.assertFalse(any("orig" in i for i in items))

    def test_other_route_or_earlier_date_untouched(self):
        """Не обратное направление и дата на день раньше — не трогаем."""
        items = [item(1, "19 22:00:00", 0, "2026-12-19"), item(2, "19 23:00:00", 2, "2026-12-19"),
                 item(3, "19 23:30:00", 0, "2026-12-18")]
        answers.assign_trips(items)
        self.assertNotIn("orig", items[1])
        self.assertNotIn("orig", items[2])

    def test_majority_kept(self):
        """Ответ, совпадающий хотя бы с одним соседом, остаётся как есть."""
        items = [item(1, "19 22:00:00", 0, "2026-12-19"), item(2, "20 01:00:00", 0, "2026-12-20"),
                 item(3, "20 01:30:00", 0, "2026-12-20")]
        answers.assign_trips(items)
        self.assertFalse(any("orig" in i for i in items))


if __name__ == "__main__":
    unittest.main()
