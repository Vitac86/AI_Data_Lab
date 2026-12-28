"""Учебная SQLite на диске либо отдельный коннектор SQL Server для чтения."""

import argparse
from contextlib import closing
from pathlib import Path
import re
import sqlite3
import sys

if __package__:
    from .withdrawals import permit
else:
    from withdrawals import permit


HERE = Path(__file__).resolve().parent
DB = HERE.parent / "local" / "broker.sqlite"
SAMPLE = """SELECT o.external_id, o.amount, COALESCE(SUM(e.amount),0) AS debited
FROM orders o LEFT JOIN entries e ON e.order_id=o.id
 AND e.kind='withdrawal' AND e.status='posted'
WHERE o.external_id=? GROUP BY o.external_id, o.amount"""


def initialize(path):
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("xb"):
        pass
    try:
        with closing(sqlite3.connect(path)) as conn:
            conn.executescript(
                "BEGIN;\n" + (HERE / "broker.sql").read_text(encoding="utf-8-sig")
            )
            if conn.execute("PRAGMA foreign_key_check").fetchall():
                raise ValueError("Нарушена связность таблиц")
            conn.commit()
    except Exception:
        path.unlink(missing_ok=True)
        raise


def execute(path, query, params=()):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        db.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 0)
        db.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 12000)
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 16000)
        db.set_authorizer(permit)
        budget = iter(range(300))
        db.set_progress_handler(lambda: next(budget, None) is None, 1000)
        cursor = db.execute(query, params)
        if not cursor.description:
            raise ValueError("Нужен один SELECT")
        return [col[0] for col in cursor.description], cursor.fetchmany(51)


def display(result):
    names, rows = result
    print(" | ".join(names))
    for row in rows[:50]:
        print(" | ".join("NULL" if item is None else str(item) for item in row))
    if not rows:
        print("Нет строк")
    if len(rows) > 50:
        print("Показаны первые 50 строк")


def shell(path):
    print(
        "Чтение local/broker.sqlite. Таблицы orders, events, entries. Закончите SQL точкой с запятой."
    )
    print("Пример: SELECT * FROM orders;  Команды .demo, .clear, .exit")
    lines = []
    while True:
        try:
            line = input("SQL> " if not lines else "... ")
        except (EOFError, KeyboardInterrupt):
            return
        if line.strip() in (".exit", ".quit"):
            return
        if line.strip() == ".clear":
            lines = []
            continue
        if line.strip() == ".demo":
            print(SAMPLE)
            display(execute(path, SAMPLE, ("LK-1042",)))
            lines = []
            continue
        lines.append(line)
        sql = "\n".join(lines)
        if not sqlite3.complete_statement(sql):
            continue
        try:
            display(execute(path, sql))
        except (ValueError, sqlite3.Error) as exc:
            print("Запрос отклонён.", exc)
        lines = []


def connection_string(server, base):
    if not re.fullmatch(r"[\w.-]+(?:\\[\w.-]+|,\d{1,5})?", server) or not re.fullmatch(
        r"[\w.-]+", base
    ):
        raise ValueError("Проверьте имя сервера и базы")
    return (
        "DRIVER={ODBC Driver 18 for SQL Server};SERVER="
        + server
        + ";DATABASE="
        + base
        + ";Trusted_Connection=yes;Encrypt=yes;TrustServerCertificate=no;ApplicationIntent=ReadOnly;"
    )


def lookup(view):
    if not re.fullmatch(r"[A-Za-z_]\w{0,127}\.[A-Za-z_]\w{0,127}", view):
        raise ValueError("Нужно имя вида схема.представление")
    schema, name = view.split(".")
    return f"SELECT TOP (2) state, amount, debited FROM [{schema}].[{name}] WHERE external_id=?"


def server(read_view):
    """Только фиксированные команды. Буфер консоли SQLite сюда не передаётся."""
    try:
        import pyodbc
    except ImportError:
        sys.exit(
            "Для SQL Server установите pyodbc и Microsoft ODBC Driver 18. SQLite работает без них."
        )
    print(
        "Режим SQL Server. Нужен разрешённый сервер и Windows-пользователь с правами чтения."
    )
    connection = connection_string(input("Сервер: ").strip(), input("База: ").strip())
    if read_view:
        sql = lookup(input("Согласованное представление (схема.имя): ").strip())
        key = input("Внешний номер одной тестовой заявки: ").strip()
        if not key or len(key) > 100:
            raise ValueError("Проверьте номер")
    try:
        with closing(pyodbc.connect(connection, timeout=8, autocommit=False)) as conn:
            conn.timeout = 12
            with closing(conn.cursor()) as cursor:
                if cursor.execute("SELECT 1").fetchone()[0] != 1:
                    raise ValueError("Не подтверждено соединение")
                print("SQL Server · SELECT 1 выполнен")
                if read_view:
                    rows = cursor.execute(sql, key).fetchmany(2)
                    if len(rows) != 1:
                        raise ValueError("Нет однозначного совпадения по номеру")
                    print("Статус, запрошено, списано (рубли)", *rows[0])
            conn.rollback()
    except pyodbc.Error:
        sys.exit(
            "SQL Server не подтвердил результат. Сверьте драйвер, сеть, сертификат, права чтения и поля представления."
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--init",
        action="store_true",
        help="создать новую локальную базу без перезаписи",
    )
    group.add_argument(
        "--shell", action="store_true", help="вводить SELECT к учебной базе"
    )
    group.add_argument("--order", help="номер поручения для SQLite")
    group.add_argument("--file", type=Path, help="файл с одним SELECT для SQLite")
    group.add_argument(
        "--sqlserver",
        action="store_true",
        help="Windows, проверка доступности SQL Server",
    )
    parser.add_argument(
        "--lookup",
        action="store_true",
        help="с --sqlserver, чтение одной строки представления",
    )
    args = parser.parse_args()
    if args.lookup and not args.sqlserver:
        parser.error("--lookup только для --sqlserver")
    try:
        if args.sqlserver:
            return server(args.lookup)
        if args.init:
            initialize(DB)
            print("Создана локальная БД local/broker.sqlite")
        if not DB.is_file():
            parser.error("Сначала создайте базу через --init")
        if args.shell:
            return shell(DB)
        if args.file:
            if args.file.stat().st_size > 12000:
                raise ValueError("Учебный запрос слишком велик")
            display(execute(DB, args.file.read_text(encoding="utf-8-sig")))
        else:
            display(execute(DB, SAMPLE, (args.order or "LK-1042",)))
    except FileExistsError:
        print(
            "Файл уже существует. Сохранён без изменений. Для чтения используйте --shell."
        )
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
