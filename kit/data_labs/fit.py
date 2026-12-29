"""Глава 4. Обучение логистической регрессии на учебных счетах поставщиков.

Каждая запись — отдельный счёт. days — полных дней с плановой даты оплаты.
y = 1, если последующая ручная сверка подтвердила расхождение в сумме.
"""

import argparse
import csv
from math import exp, fsum, log1p
from pathlib import Path

SAMPLE = Path(__file__).with_name("invoices.csv")


def read_sample():
    """Проверяем формат опыта. В каждой части на каждый день приходится два счёта."""
    with SAMPLE.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream)
        if next(rows, []) != ["split", "days", "y"]:
            raise ValueError("Ожидался заголовок split,days,y")
        data = list(rows)
    if len(data) != 20:
        raise ValueError("В опыте должно быть ровно 20 счетов")
    groups = {"train": [], "validation": []}
    for i, row in enumerate(data):
        split = "train" if i < 10 else "validation"
        day = (i % 10) // 2
        if len(row) != 3 or row[:2] != [split, str(day)] or row[2] not in ("0", "1"):
            raise ValueError(f"Проверьте строку {i+2} в invoices.csv")
        groups[split].append((int(row[1]) - 2, int(row[2])))
    return groups["train"], groups["validation"]


def probability(x, b, w):
    """Вероятность расхождения. Здесь x = days − 2."""
    return 1.0 / (1.0 + exp(-(b + w * x)))


def log_loss(rows, b, w):
    """Средняя двоичная логарифмическая потеря в натуральных логарифмах."""

    def loss(x, y):
        # Для y=1 потеря равна ln(1+exp(-z)), для y=0 — ln(1+exp(z)).
        z = b + w * x
        return log1p(exp(-z if y == 1 else z))

    return fsum(loss(x, y) for x, y in rows) / len(rows)


def train_model(rows, steps, rate):
    """На каждом шаге оба градиента вычисляются со старыми b и w."""
    b, w = 0.0, 0.0
    for _ in range(steps):
        errors = [(x, probability(x, b, w) - y) for x, y in rows]
        db = fsum(error for _, error in errors) / len(rows)
        dw = fsum(error * x for x, error in errors) / len(rows)
        b, w = b - rate * db, w - rate * dw
        # Симметричная выборка. Округление у нуля не должно менять решение при p=0,5.
        if abs(b) < 1e-14:
            b = 0.0
    return b, w


def result(steps=10, rate=1.0, threshold=0.5):
    """Параметры, потери двух выборок и матрица ошибок на проверочной части."""
    if type(steps) is not int or not 0 <= steps <= 100:
        raise ValueError("Число шагов должно быть целым от 0 до 100")
    if type(rate) not in (int, float) or not 0.1 <= rate <= 2:
        raise ValueError("Скорость обучения должна быть от 0.1 до 2")
    if type(threshold) not in (int, float) or not 0 <= threshold <= 1:
        raise ValueError("Порог должен быть от 0 до 1")

    train, validation = read_sample()
    b, w = train_model(train, steps, rate)
    counts = dict(tp=0, fp=0, fn=0, tn=0)
    for x, y in validation:
        if probability(x, b, w) >= threshold:
            counts["tp" if y else "fp"] += 1
        else:
            counts["fn" if y else "tn"] += 1
    return dict(
        b=b,
        w=w,
        train_loss=log_loss(train, b, w),
        validation_loss=log_loss(validation, b, w),
        **counts,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--steps", type=int, default=10, help="число шагов, от 0 до 100"
    )
    parser.add_argument(
        "--rate", type=float, default=1.0, help="скорость обучения, от 0.1 до 2"
    )
    parser.add_argument(
        "--threshold", type=float, default=0.5, help="порог тревоги, от 0 до 1"
    )
    args = parser.parse_args()
    try:
        r = result(args.steps, args.rate, args.threshold)
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
    print("Учебные счета поставщиков · 10 для обучения и 10 для проверки")
    print(
        f"Шагов {args.steps} · скорость обучения {args.rate:g} · порог {args.threshold}"
    )
    print(f"Свободный член b = {r['b']:.9f} · вес признака w = {r['w']:.9f}")
    print(
        "Вероятность расхождения в сумме. Сигнал при p ≥ порог. Сравнение до округления."
    )
    for day in range(5):
        p = probability(day - 2, r["b"], r["w"])
        print(f"День {day} · p = {p:.9f} · сигнал {int(p >= args.threshold)}")
    print("Средняя логарифмическая потеря")
    print(f"  Обучение {r['train_loss']:.9f} · проверка {r['validation_loss']:.9f}")
    print("На проверочной выборке")
    print(f"  Верные тревоги (TP) {r['tp']} · ложные тревоги (FP) {r['fp']}")
    print(f"  Пропуски (FN) {r['fn']} · верные решения без тревоги (TN) {r['tn']}")
    print(f"Суммарные потери FP + 5 × FN = {r['fp'] + 5 * r['fn']} баллов")


if __name__ == "__main__":
    main()
