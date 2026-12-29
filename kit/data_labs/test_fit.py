"""Проверки учебной модели главы 4. Из практикума запустите python data_labs/test_fit.py."""

from math import log
import unittest
from unittest.mock import patch

if __package__:
    from . import fit
else:
    import fit


def counts(r):
    return r["tp"], r["fp"], r["fn"], r["tn"]


class InvoiceModel(unittest.TestCase):
    def test_fixed_sample(self):
        train, valid = fit.read_sample()
        for rows, labels in ((train, "0001010111"), (valid, "0100010110")):
            self.assertEqual([x for x, _ in rows], [-2, -2, -1, -1, 0, 0, 1, 1, 2, 2])
            self.assertEqual("".join(str(y) for _, y in rows), labels)

    def test_zero_steps_and_tie(self):
        r = fit.result(0, 1, 0.5)
        self.assertEqual((r["b"], r["w"]), (0, 0))
        self.assertAlmostEqual(r["train_loss"], log(2))
        self.assertAlmostEqual(r["validation_loss"], log(2))
        self.assertEqual(counts(r), (4, 6, 0, 0))
        self.assertEqual(counts(fit.result(0, 1, 0.50001)), (0, 0, 4, 6))

    def test_first_step(self):
        # При p=0,5 градиенты равны 0 и −4/10.
        for rate in (0.1, 1, 2):
            r = fit.result(1, rate, 0.5)
            self.assertEqual(r["b"], 0.0)
            self.assertAlmostEqual(r["w"], 0.4 * rate)
            self.assertEqual(counts(r), (3, 3, 1, 3))

    def test_gradients_by_finite_differences(self):
        # Несимметричный набор обнаруживает обновление w с уже изменённым b.
        rows = [(-1, 0), (1, 1), (2, 1)]
        b, w = fit.train_model(rows, 1, 0.9)
        b2, w2 = fit.train_model(rows, 2, 0.9)
        h = 1e-5
        db = (fit.log_loss(rows, b + h, w) - fit.log_loss(rows, b - h, w)) / (2 * h)
        dw = (fit.log_loss(rows, b, w + h) - fit.log_loss(rows, b, w - h)) / (2 * h)
        self.assertAlmostEqual(b2, b - 0.9 * db, places=9)
        self.assertAlmostEqual(w2, w - 0.9 * dw, places=9)

    def test_reference_values(self):
        # Независимый расчёт с 60 значащими десятичными цифрами.
        r = fit.result()
        self.assertEqual(
            set(r), {"b", "w", "train_loss", "validation_loss", "tp", "fp", "fn", "tn"}
        )
        self.assertAlmostEqual(r["w"], 0.9789475387007062, places=14)
        self.assertAlmostEqual(r["train_loss"], 0.5148222980512099, places=14)
        self.assertAlmostEqual(r["validation_loss"], 0.8085065596614218, places=14)
        self.assertEqual(counts(r), (3, 3, 1, 3))
        self.assertEqual(r["fp"] + 5 * r["fn"], 8)

    def test_loss_from_probabilities(self):
        train, valid = fit.read_sample()
        for rows in (train, valid):
            p = [fit.probability(x, -0.3, 0.7) for x, _ in rows]
            reference = -sum(
                log(v if y == 1 else 1 - v) for v, (_, y) in zip(p, rows)
            ) / len(rows)
            self.assertAlmostEqual(fit.log_loss(rows, -0.3, 0.7), reference, places=14)

    def test_validation_is_not_training(self):
        train, valid = fit.read_sample()
        initial = fit.result()
        with patch.object(
            fit, "read_sample", return_value=(train, [(x, 1 - y) for x, y in valid])
        ):
            changed = fit.result()
        for key in ("b", "w", "train_loss"):
            self.assertEqual(changed[key], initial[key])
        self.assertNotEqual(changed["validation_loss"], initial["validation_loss"])

    def test_threshold_only_changes_decision(self):
        a, b = fit.result(threshold=0), fit.result(threshold=1)
        self.assertEqual(counts(a), (4, 6, 0, 0))
        self.assertEqual(counts(b), (0, 0, 4, 6))
        for key in ("b", "w", "train_loss", "validation_loss"):
            self.assertEqual(a[key], b[key])

    def test_center_and_symmetry(self):
        for rate in (0.1, 0.7, 1, 2):
            for steps in (1, 10, 100):
                r = fit.result(steps, rate, 0.5)
                p = [fit.probability(x, r["b"], r["w"]) for x in (-2, -1, 0, 1, 2)]
                self.assertEqual(r["b"], 0.0)
                self.assertEqual(p[2], 0.5)
                self.assertEqual(counts(r), (3, 3, 1, 3))
                self.assertAlmostEqual(p[0] + p[4], 1)
                self.assertAlmostEqual(p[1] + p[3], 1)
                self.assertEqual(p, sorted(p))

    def test_invalid_args(self):
        for field, values in {
            "steps": (-1, 101, 2.5, True),
            "rate": (0.09, 2.1, float("nan"), True),
            "threshold": (-0.01, 1.01, float("inf"), False),
        }.items():
            for value in values:
                with self.subTest(field=field, value=value), self.assertRaises(
                    ValueError
                ):
                    fit.result(**{field: value})


if __name__ == "__main__":
    unittest.main()
