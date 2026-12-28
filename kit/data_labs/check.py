"""Run without network from the kit root via python data_labs/check.py."""
import json
import sqlite3
import sys
import unittest
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

sys.dont_write_bytecode = True
import delivery
import iss
import orders

HERE = Path(__file__).resolve().parent


class Delivery(unittest.TestCase):
    def setUp(self):
        self.rows, self.audit = delivery.clean(delivery.read_rows(HERE / "deliveries.csv"))

    def test_accounting(self):
        self.assertEqual(len(self.rows), 100)
        self.assertEqual(len(set(x[0] for x in self.rows)), 100)
        self.assertEqual(Counter(x[2] for x in self.audit), {"duplicate": 2, "invalid": 3, "conflict": 2})

    def test_comparison(self):
        observed = delivery.summary(self.rows)
        self.assertEqual(observed["A", "all"][:2], (33, 50))
        self.assertEqual(observed["B", "all"][:2], (37, 50))
        for w in [0, .5, .7, 1]:
            result = delivery.summary(self.rows, w)
            self.assertAlmostEqual(result["A", "adjusted"][2] - result["B", "adjusted"][2], .1)

    def test_permutation_and_audit(self):
        source = delivery.read_rows(HERE / "deliveries.csv")
        rows, audit = delivery.clean(list(reversed(source)))
        self.assertEqual(self.rows, rows)
        self.assertEqual(Counter(x[1:] for x in audit), Counter(x[1:] for x in self.audit))
        groups = delivery.summary(rows)
        for key, counts in {("A", "easy"): (9,10), ("A","hard"): (24,40),
                            ("B","easy"): (32,40), ("B","hard"): (5,10)}.items():
            self.assertEqual(groups[key][:2], counts)

    def test_empty_group(self):
        with self.assertRaises(ValueError):
            delivery.summary([row for row in self.rows if row[2] == "hard"])

    def test_plot(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / "report"
            delivery.export(target, self.rows, self.audit, delivery.summary(self.rows), .5)
            ElementTree.parse(target / "rates.svg")
            self.assertEqual(delivery.clean(delivery.read_rows(target / "clean.csv")), (self.rows, []))


class Museum(unittest.TestCase):
    def test_independent_sums(self):
        independent = """
        WITH paid AS (SELECT id FROM orders WHERE status = 'paid')
        SELECT (SELECT COUNT(*) FROM paid) AS n_orders,
               COALESCE((SELECT SUM(price) FROM tickets
                         WHERE order_id IN (SELECT id FROM paid)), 0) AS gross,
               COALESCE((SELECT SUM(amount) FROM refunds
                         WHERE order_id IN (SELECT id FROM paid)), 0) AS refunded
        """
        for i, (name, _, reference) in enumerate(orders.SCENARIOS):
            n, gross, refunded = orders.run(independent, i)[1][0]
            self.assertEqual((n, gross, refunded, gross-refunded), reference, name)

    def test_split_refund(self):
        split = """(SELECT id, order_id, amount FROM refunds WHERE id <> 311
                    UNION ALL SELECT 312, 3, 100
                    UNION ALL SELECT 313, 3, 300)"""
        candidate = (HERE / "candidate.sql").read_text(encoding="utf-8")
        solution = (HERE / "solution.sql").read_text(encoding="utf-8")
        self.assertEqual(orders.run(candidate)[1], [(4,10900,2500,8400)])
        self.assertEqual(orders.run(candidate.replace("JOIN refunds", "JOIN " + split))[1],
                         [(4,14900,2500,12400)])
        self.assertEqual(orders.run(solution.replace("FROM refunds", "FROM " + split)), orders.run(solution))

    def test_missing_ticket_order(self):
        text = (HERE / "solution.sql").read_text(encoding="utf-8").replace("LEFT JOIN sales", "JOIN sales")
        self.assertEqual([x[1] for x in orders.check(text)], [True,True,True,True,False,True])

    def test_solution(self):
        self.assertTrue(all(x[1] for x in orders.check((HERE / "solution.sql").read_text(encoding="utf-8"))))
        self.assertFalse(orders.check((HERE / "candidate.sql").read_text(encoding="utf-8"))[0][1])

    def test_block_changes(self):
        for command in ["UPDATE orders SET status='cancelled'", "PRAGMA query_only=OFF", "SELECT 1; SELECT 2"]:
            with self.assertRaises(sqlite3.Error):
                orders.run(command)


class Series(unittest.TestCase):
    def setUp(self):
        self.pages = json.loads(iss.FIXTURE.read_text(encoding="utf-8"))["pages"]

    def load(self):
        return iss.collect(lambda offset: self.pages[str(offset)], "DEMO", date(2024, 6, 3), date(2024, 6, 11))

    def test_shape_and_gaps(self):
        changes, total = iss.describe(self.load())
        self.assertEqual(total, Decimal(".029"))
        self.assertEqual([x[-1] for x in changes], [None, Decimal(".10"), Decimal("-.10"), None, None, Decimal(".05"), Decimal("-.02")])

    def test_cursor_consistency(self):
        self.pages["3"]["history.cursor"]["data"][0][1] = 9
        with self.assertRaises(ValueError):
            self.load()

    def test_missing_cursor(self):
        for item in self.pages.values():
            del item["history.cursor"]
        self.pages["7"] = {"history": {"columns": ["SECID","TRADEDATE","CLOSE"],"data":[]}}
        self.assertEqual(len(self.load()), 7)

    def test_cursor_disappears(self):
        del self.pages["3"]["history.cursor"]
        with self.assertRaises(ValueError):
            self.load()

    def test_cursor_types(self):
        for value in (False, 0.1, "0"):
            self.pages["0"]["history.cursor"]["data"][0][0] = value
            with self.assertRaises(ValueError):
                self.load()

    def test_short_page(self):
        self.pages["3"]["history"]["data"] = []
        with self.assertRaises(ValueError):
            self.load()

    def test_parse_json(self):
        for raw in ('{"x":0,"x":1}', '{"x":NaN}'):
            with self.assertRaises(ValueError):
                iss.parse_json(raw)

    def test_values_and_dates(self):
        row = self.pages["0"]["history"]["data"][0]
        for value in (True, "100", 0, -1):
            row[2] = value
            with self.assertRaises(ValueError):
                self.load()
        row[2] = 100
        for value in ("2024-W23-1", "20240603", "2024-06-02", None):
            row[1] = value
            with self.assertRaises(ValueError):
                self.load()

    def test_gap_invariance(self):
        for value in (98, 108):
            self.pages["3"]["history"]["data"][0][0] = value
            changes, total = iss.describe(self.load())
            product = Decimal(1)
            for _, _, ret in changes[1:]:
                product *= 1 + ret
            self.assertEqual(total, Decimal(".029"))
            self.assertAlmostEqual(product - 1, total, places=24)
        self.pages["3"]["history"]["data"][0][0] = None
        self.pages["0"]["history"]["data"][0][2] = None
        changes, total = iss.describe(self.load())
        self.assertIsNone(total)
        self.assertEqual(sum(r is not None for _, _, r in changes), 3)

    def test_repeated_date(self):
        self.pages["6"]["history"]["data"][0][1] = "2024-06-03"
        with self.assertRaises(ValueError):
            self.load()

    def test_schema(self):
        self.pages["0"]["history"]["columns"][0] = "OTHER"
        with self.assertRaises(ValueError):
            self.load()


if __name__ == "__main__":
    unittest.main(verbosity=2)
