"""Локальная самопроверка. Из папки практикума — python data_labs/test_usdrubf.py."""
import unittest
from datetime import date, datetime, time
from decimal import Decimal

if __package__:
    from . import usdrubf as lab
else:
    import usdrubf as lab


class RiskSnapshot(unittest.TestCase):
    def setUp(self):
        self.bundle = lab.parse_json(lab.FIXTURE.read_text(encoding="utf-8-sig"))
        self.day = date(2025, 4, 3)
        self.pages = self.bundle["rclimits"]
        self.rows = self.read()

    def read(self, block="rclimits"):
        return lab.read_all(lambda start: self.bundle[block][str(start)], block)

    def pick(self, at="12:00", level="H"):
        return lab.select(self.rows, self.day, lab.clock(at), level)

    def test_asset_category_and_time(self):
        self.assertEqual(len(self.rows), 4)
        self.assertEqual(self.pick(), (datetime(2025, 4, 3, 9, 30), Decimal("0.15")))
        self.assertEqual(self.pick(level="M")[1], Decimal("0.18"))
        self.assertEqual(self.pick("12:29:59")[1], Decimal("0.15"))
        self.assertEqual(self.pick("12:30")[1], Decimal("0.16"))
        self.rows.reverse()
        self.assertEqual(self.pick()[1], Decimal("0.15"))

    def test_scenario(self):
        price = self.bundle["scenario_price_rub_per_usd"]
        self.assertEqual(lab.scenario(price, self.pick()[1]), 12000)
        self.assertEqual(lab.scenario(price, self.pick("12:30")[1]), 12800)
        with self.assertRaises(ValueError):
            lab.scenario(-1, self.pick()[1])

    def test_base_and_category_are_separate(self):
        self.rows = self.read("limits")
        self.assertEqual(self.pick(level=None)[1], Decimal("0.14"))
        self.rows = self.read()
        with self.assertRaisesRegex(ValueError, "Нет подходящего"):
            self.pick(level="E")

    def test_no_lookahead_or_forward_fill(self):
        with self.assertRaisesRegex(ValueError, "Нет подходящего"):
            self.pick("09:29")
        self.rows[2]["MR1"] = None
        self.assertEqual(self.pick()[1], Decimal("0.15"))
        with self.assertRaisesRegex(ValueError, "пуста"):
            self.pick("12:30")

    def test_wrong_units_and_types(self):
        for bad in (True, "0.15", 0, 15, Decimal("-0.1"), Decimal("NaN")):
            self.rows[0]["MR1"] = bad
            with self.subTest(value=bad), self.assertRaisesRegex(ValueError, "диапазона"):
                self.pick()

    def test_ambiguous_key_and_bad_dates(self):
        self.rows.append(dict(self.rows[0], MR1=Decimal("0.19")))
        with self.assertRaisesRegex(ValueError, "Повтор"):
            self.pick()
        self.rows.pop()
        self.rows[0]["TRADEDATE"] = "2025-04-02"
        with self.assertRaisesRegex(ValueError, "TRADEDATE"):
            self.pick()
        self.rows[0]["TRADEDATE"] = "2025-04-03"
        self.rows[0]["UPDATETIME"] = "09:30"
        with self.assertRaises(ValueError):
            self.pick()

    def test_page_integrity(self):
        cursor = self.pages["2"]["rclimits.cursor"]["data"]
        for bad in ([[1, 4, 2]], [[2, 5, 2]], [[2, 4, 1]], [[2, 4, True]], []):
            cursor[:] = bad
            with self.subTest(cursor=bad), self.assertRaises(ValueError):
                self.read()
        cursor[:] = [[2, 4, 2]]
        self.pages["2"]["rclimits"]["data"].clear()
        with self.assertRaisesRegex(ValueError, "Пустая страница"):
            self.read()

    def test_bad_columns(self):
        block = self.pages["0"]["rclimits"]
        block["columns"][-1] = "assetcode"
        with self.assertRaises(ValueError):
            self.read()

    def test_addresses_without_network(self):
        for block in ("limits", "rclimits"):
            self.assertEqual(
                lab.request_url(block, self.day, 2),
                f"https://iss.moex.com/iss/rms/engines/futures/objects/{block}.json?date=2025-04-03&start=2",
            )


if __name__ == "__main__":
    unittest.main()
