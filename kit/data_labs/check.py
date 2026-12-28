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
import access
import iss
import withdrawals

HERE = Path(__file__).resolve().parent


class AccessReview(unittest.TestCase):
    def setUp(self):
        self.rows, self.audit = access.clean(access.read_rows(HERE / "access.csv"))

    def test_accounting(self):
        self.assertEqual(len(self.rows), 100)
        self.assertEqual(len(set(x[0] for x in self.rows)), 100)
        self.assertEqual(Counter(x[2] for x in self.audit), {"duplicate": 2, "invalid": 3, "conflict": 2})

    def test_comparison(self):
        observed = access.summary(self.rows)
        self.assertEqual(observed["A", "all"][:2], (33, 50))
        self.assertEqual(observed["B", "all"][:2], (37, 50))
        for w in [0, .5, .7, 1]:
            result = access.summary(self.rows, w)
            self.assertAlmostEqual(result["A", "adjusted"][2] - result["B", "adjusted"][2], .1)

    def test_permutation_and_audit(self):
        source = access.read_rows(HERE / "access.csv")
        rows, audit = access.clean(list(reversed(source)))
        self.assertEqual(self.rows, rows)
        self.assertEqual(Counter(x[1:] for x in audit), Counter(x[1:] for x in self.audit))
        groups = access.summary(rows)
        for key, counts in {("A", "standard"): (9,10), ("A","complex"): (24,40),
                            ("B","standard"): (32,40), ("B","complex"): (5,10)}.items():
            self.assertEqual(groups[key][:2], counts)

    def test_empty_group(self):
        with self.assertRaises(ValueError):
            access.summary([row for row in self.rows if row[2] == "complex"])

    def test_plot(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / "report"
            access.export(target, self.rows, self.audit, access.summary(self.rows), .5)
            ElementTree.parse(target / "rates.svg")
            self.assertEqual(access.clean(access.read_rows(target / "clean.csv")), (self.rows, []))


    def test_permissions(self):
        before, after = HERE / "rights_before.csv", HERE / "rights_after.csv"
        observed = access.compare(before, after)
        self.assertEqual([x[-1] for x in observed], [
            "match", "granted", "match", "missing", "wrong_code", "unplanned", "revoked"
        ])
        self.assertEqual(observed[0], ("Z-42", "shares", "D-12", "0", "D-12", "0", "match"))
        self.assertEqual(observed[1], ("Z-43", "futures", "D-21", "0", "D-21", "1", "granted"))
        with TemporaryDirectory() as folder:
            copy = Path(folder) / "seen.csv"
            header, *rest = after.read_text(encoding="utf-8").splitlines()
            lines = [header] + list(reversed(rest))
            copy.write_text("\n".join(lines), encoding="utf-8")
            self.assertEqual(access.compare(before, copy), observed)
            copy.write_text("\n".join(lines).replace("Z-43,D-21,futures,1", "Z-43,D-21,futures,0"), encoding="utf-8")
            changed = access.compare(before, copy)
            self.assertEqual([i for i, (x, y) in enumerate(zip(observed, changed)) if x != y], [1])
            self.assertEqual(changed[1][-1], "match")

    def test_permission_errors(self):
        before, after = HERE / "rights_before.csv", HERE / "rights_after.csv"
        header, record, *_ = after.read_text(encoding="utf-8").splitlines()
        with TemporaryDirectory() as folder:
            copy = Path(folder) / "copy.csv"
            for rows in ([],[record, record],[record + ",0"],[record[:-1] + "2"],[record.replace("shares", "")]):
                copy.write_text("\n".join([header, *rows]), encoding="utf-8")
                with self.assertRaises(ValueError):
                    access.compare(before, copy)


class Withdrawals(unittest.TestCase):
    def setUp(self):
        self.candidate = (HERE / "candidate.sql").read_text(encoding="utf-8")
        self.solution = (HERE / "solution.sql").read_text(encoding="utf-8")

    def test_independent_sums(self):
        independent = """
        WITH valid AS (
            SELECT o.id, o.amount FROM orders o
            WHERE (SELECT state FROM events WHERE order_id = o.id
                   ORDER BY step DESC LIMIT 1) <> 'cancelled'
        )
        SELECT COUNT(*), COALESCE(SUM(amount), 0),
               COALESCE((SELECT SUM(amount) FROM entries
                         WHERE kind = 'withdrawal' AND status = 'posted'
                         AND order_id IN (SELECT id FROM valid)), 0)
        FROM valid
        """
        for i, (name, _, reference) in enumerate(withdrawals.SCENARIOS):
            n, requested, debited = withdrawals.run(independent, i)[1][0]
            self.assertEqual((n, requested, debited, requested - debited), reference, name)

    def test_split_entry(self):
        self.assertEqual(withdrawals.run(self.candidate)[1], [(5, 65000, 20000, 45000)])
        self.assertEqual(withdrawals.run(self.candidate, 4)[1], [(5, 73000, 20000, 53000)])
        self.assertEqual(withdrawals.run(self.solution, 4), withdrawals.run(self.solution))

    def test_support_card(self):
        query = self.solution.split("SELECT COUNT(*)")[0] + """
            SELECT id, external_id, requested, debited, requested - debited, state
            FROM per_order ORDER BY id
        """
        self.assertEqual(withdrawals.run(query)[1], [
            (1, "LK-1042", 10000, 6000, 4000, "processing"),
            (2, "LK-1043", 4000, 4000, 0, "executed"),
            (3, "LK-1044", 5000, 0, 5000, "accepted"),
            (5, "LK-1046", 4000, 0, 4000, "accepted"),
        ])

    def test_solution(self):
        self.assertTrue(all(x[1] for x in withdrawals.check(self.solution)))
        self.assertFalse(any(x[1] for x in withdrawals.check(self.candidate)))
        for original, replacement in [
            ("LEFT JOIN debits", "JOIN debits"),
            ("SUM(amount)", "SUM(DISTINCT amount)"),
            ("MAX(step)", "MIN(step)"),
            ("kind = 'withdrawal' AND ", ""),
        ]:
            with self.subTest(mutation=replacement):
                mutated = self.solution.replace(original, replacement)
                self.assertFalse(all(x[1] for x in withdrawals.check(mutated)))

    def test_block_changes(self):
        for command in ["DELETE FROM orders", "PRAGMA query_only=OFF", "SELECT 1; SELECT 2"]:
            with self.assertRaises(sqlite3.Error):
                withdrawals.run(command)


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
