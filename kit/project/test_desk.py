"""Сверка материалов до передачи в модель, без оценки генерации."""

import csv
from pathlib import Path
import unittest

from desk import CASES, prompt


class Desk(unittest.TestCase):
    def test_pairing(self):
        with Path(__file__).with_name("paired_template.csv").open(
            encoding="utf-8-sig"
        ) as src:
            rows = list(csv.DictReader(src))
        self.assertEqual(len(CASES), 12)
        for i, (question, _, _) in enumerate(CASES, 1):
            group = [row for row in rows if row["case_id"] == f"К{i:02}"]
            self.assertEqual(len(group), 3 if i in (1, 3, 12) else 1)
            self.assertEqual(
                {row["answerable"] for row in group}, {"1" if i <= 10 else "0"}
            )
            a, b = prompt(i, "A"), prompt(i, "B")
            self.assertEqual(a.splitlines()[:3], b.splitlines()[:3])
            self.assertIn(question, a)
            self.assertNotEqual(a, b)
            for text in (a, b):
                self.assertNotIn("solution.md", text)
                self.assertNotIn("cases.json", text)

    def test_ledger(self):
        self.assertIn("по выводу 4000, налог 500", prompt(1, "B"))
        self.assertIn("7500 рублей", prompt(1, "A"))
        self.assertIn("по выводу 0", prompt(2, "B"))
        self.assertIn("по выводу 6000", prompt(4, "B"))
        self.assertIn("статус cancelled", prompt(5, "B"))
        self.assertNotIn("время зачисления", prompt(11, "B"))

    def test_as_of(self):
        self.assertIn("12:30:00 · MR1=0.16", prompt(3, "B"))
        self.assertIn("09:30:00 · MR1=0.15", prompt(7, "B"))
        self.assertIn("_archive/sync_old.md", prompt(6, "A"))
        self.assertNotIn("_archive", prompt(6, "B"))
        self.assertIn("sync.md#1", prompt(6, "B"))

    def test_evidence(self):
        for i, refs in [
            (8, ["trading.txt#2", "funds.md#1"]),
            (9, ["roles.md#2", "ticket.md#2"]),
            (10, ["ticket.md#1", "roles.md#1"]),
            (12, ["feedback.md#1"]),
        ]:
            for ref in refs:
                self.assertIn(ref, prompt(i, "B"))


if __name__ == "__main__":
    unittest.main()
