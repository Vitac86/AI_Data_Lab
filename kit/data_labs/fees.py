"""Chapter 5. Try one reviewed SELECT on a private, disposable SQLite database."""
from argparse import ArgumentParser
from contextlib import closing
from pathlib import Path
import sqlite3 as db

HERE = Path(__file__).resolve().parent
EXPECTED = ("n_accounts", "charged", "rebated", "net")
# All setup SQL is part of the exercise. Only the single student SELECT goes to execute().
SCENARIOS = [
    ("Базовый отчёт", "", (4, 8500, 1500, 7000)),
    ("Счёт с повторяющимися суммами", """
        INSERT INTO accounts VALUES (6, 'active');
        INSERT INTO charges VALUES (61,6,400),(62,6,400);
        INSERT INTO rebates VALUES (611,6,100),(612,6,100);
     """, (5, 9300, 1700, 7600)),
    ("Ни одного возврата", "DELETE FROM rebates;", (4, 8500, 0, 8500)),
    ("Нет активных счетов", "UPDATE accounts SET status='closed';", (0, 0, 0, 0)),
    ("Активный счёт без операций",
     "INSERT INTO accounts VALUES (6, 'active');", (5, 8500, 1500, 7000)),
    ("Полный возврат двумя операциями", """
        INSERT INTO accounts VALUES (6, 'active');
        INSERT INTO charges VALUES (61,6,600),(62,6,600);
        INSERT INTO rebates VALUES (611,6,600),(612,6,600);
     """, (5, 9700, 2700, 7000)),
    ("Возврат комиссии прошлого месяца без новых списаний", """
        INSERT INTO accounts VALUES (6, 'active');
        INSERT INTO rebates VALUES (611,6,200);
     """, (5, 8500, 1700, 6800)),
]


def permit(action, arg1, arg2, database, trigger):
    if action == db.SQLITE_SELECT:
        return db.SQLITE_OK
    if action == db.SQLITE_READ and arg1 in {"accounts", "charges", "rebates"}:
        return db.SQLITE_OK
    if action == db.SQLITE_FUNCTION and (arg2 or "").lower() in {
        "count", "sum", "min", "max", "avg", "round", "abs", "coalesce", "ifnull", "nullif"
    }:
        return db.SQLITE_OK
    return db.SQLITE_DENY


def run(query, scenario=0):
    # These restrictions suit a teaching example, not hostile input.
    budget = 300

    def over_budget():
        nonlocal budget
        budget -= 1
        return budget < 0

    with closing(db.connect(":memory:")) as con:
        con.execute("PRAGMA temp_store=MEMORY")
        con.executescript((HERE / "broker.sql").read_text(encoding="utf-8-sig"))
        con.executescript(SCENARIOS[scenario][1])
        con.execute("PRAGMA query_only=ON")
        con.setlimit(db.SQLITE_LIMIT_ATTACHED, 0)
        con.setlimit(db.SQLITE_LIMIT_COLUMN, 16)
        con.setlimit(db.SQLITE_LIMIT_LENGTH, 16000)
        con.setlimit(db.SQLITE_LIMIT_SQL_LENGTH, 12000)
        con.setlimit(db.SQLITE_LIMIT_EXPR_DEPTH, 40)
        con.setlimit(db.SQLITE_LIMIT_COMPOUND_SELECT, 8)
        con.set_authorizer(permit)
        con.set_progress_handler(over_budget, 1000)
        cursor = con.execute(query)
        if not cursor.description:
            raise ValueError("Ожидается SELECT с результатом")
        fields = tuple(c[0].lower() for c in cursor.description)
        return fields, cursor.fetchmany(51)


def check(query):
    report = []
    for i, (name, _, reference) in enumerate(SCENARIOS):
        fields, rows = run(query, i)
        passed = fields == EXPECTED and rows == [reference] and all(type(v) is int for v in rows[0])
        report.append((name, passed, reference, rows[:2]))
    return report


def main():
    parser = ArgumentParser(description="Сравнить запросы к учебному реестру брокерских комиссий")
    parser.add_argument("--file", type=Path, default=HERE / "candidate.sql", help="файл одного SELECT")
    parser.add_argument("--verify", action="store_true", help="проверить результат на семи вариантах")
    args = parser.parse_args()
    try:
        if args.file.stat().st_size > 12000:
            raise ValueError("Учебный запрос должен занимать до 12 000 байт")
        query = args.file.read_text(encoding="utf-8-sig")
        fields, rows = run(query)
        print(" | ".join(fields))
        for row in rows[:50]:
            print(" | ".join(repr(value) for value in row))
        if len(rows) > 50:
            print("Показаны только первые 50 строк.")
        if args.verify:
            print("Ожидается одна строка целых чисел", EXPECTED)
            report = check(query)
            for name, passed, expected, actual in report:
                print("[OK]" if passed else "[X]", name, "ожидалось", expected, "получено", actual)
            if not all(item[1] for item in report):
                raise SystemExit(1)
    except (OSError, ValueError, db.Error) as err:
        parser.error(f"Запрос не выполнен. {err}")


if __name__ == "__main__":
    main()
