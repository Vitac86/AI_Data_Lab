"""Chapter 4. Audit, standardise and plot synthetic QUIK permission reviews."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from csv import DictReader, writer
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        table = DictReader(stream)
        if table.fieldnames != ["id", "team", "kind", "minutes"]:
            raise ValueError("Ожидаются id,team,kind,minutes в таком порядке")
        rows = list(table)
        if any(None in r or None in r.values() for r in rows):
            raise ValueError("Число полей в строке отличается от заголовка")
        return rows


def clean(rows):
    by_id, audit = defaultdict(list), []
    for line, row in enumerate(rows, 2):
        key = row["id"].strip()
        if not re.fullmatch(r"Q[0-9]{3}", key):
            audit.append((line, key, "invalid"))
            continue
        attributes = row["team"].strip().upper(), row["kind"].strip().lower(), row["minutes"].strip()
        by_id[key].append((line, attributes))
    accepted = []
    for key, records in sorted(by_id.items()):
        if len({r for _, r in records}) > 1:
            audit.extend((line, key, "conflict") for line, _ in records)
            continue
        first, (team, kind, minutes) = records[0]
        audit.extend((line, key, "duplicate") for line, _ in records[1:])
        if (team not in ("A", "B") or kind not in ("standard", "complex")
                or not re.fullmatch(r"[0-9]{1,4}", minutes)
                or not 1 <= int(minutes) <= 1440):
            audit.append((first, key, "invalid"))
            continue
        accepted.append((key, team, kind, int(minutes)))
    if len(accepted) + len(audit) != len(rows):
        raise RuntimeError("Нарушен баланс строк")
    return accepted, sorted(audit)


def summary(rows, weight=0.5):
    """Report proportions as fractions. Weight is the common share of standard reviews."""
    if not 0 <= weight <= 1:
        raise ValueError("Доля стандартных обращений должна быть в диапазоне от 0 до 1")
    out = {}
    for team in ("A", "B"):
        for kind in ("standard", "complex", "all"):
            flags = [m <= 60 for _, t, k, m in rows if t == team and (k == kind or kind == "all")]
            if not flags:
                raise ValueError(f"Нет наблюдений в группе {team} / {kind}. Сравнение не определено.")
            out[team, kind] = (sum(flags), len(flags), sum(flags) / len(flags))
        adjusted = weight * out[team, "standard"][2] + (1 - weight) * out[team, "complex"][2]
        out[team, "adjusted"] = (None, None, adjusted)
    return out


TITLES = {"all": "Все обращения", "standard": "Стандартные", "complex": "Сложные", "adjusted": "Общий состав"}


def export(folder, rows, audit, result, weight):
    # A new directory protects existing results against accidental overwrites.
    folder.mkdir()
    for name, fields, records in (
        ("clean.csv", ["id", "team", "kind", "minutes"], rows),
        ("audit.csv", ["line", "id", "reason"], audit),
    ):
        with (folder / name).open("w", newline="", encoding="utf-8-sig") as f:
            w = writer(f)
            w.writerow(fields)
            w.writerows(records)
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="730" height="435" viewBox="0 0 730 435">',
           '<rect width="100%" height="100%" fill="white"/>',
           '<g font-family="Arial, sans-serif" fill="#192d3e" font-size="16">',
           '<text x="25" y="34" font-size="21">Доля обращений, проверенных за 60 минут или быстрее</text>',
           f'<text x="25" y="62">Учебные данные. В общем составе стандартных обращений {weight:.1%}.</text>']
    for i, caption in enumerate(("0%", "25%", "50%", "75%", "100%")):
        x = 225 + i * 105
        svg.append(f'<path d="M{x} 107V420" stroke="#d4dee8"/><text x="{x}" y="98" text-anchor="middle">{caption}</text>')
    for i, (kind, title) in enumerate(TITLES.items()):
        y = 114 + 79*i
        svg.append(f'<text x="25" y="{y+33}">{title}</text>')
        for team, colour in (("A", "#007066"), ("B", "#4e52a4")):
            pct = result[team, kind][2]
            svg.append(f'<rect x="225" y="{y}" width="{420*pct}" height="21" fill="{colour}"/>')
            svg.append(f'<text x="193" y="{y+17}">{team}</text><text x="{234+420*pct}" y="{y+17}">{pct:.1%}</text>')
            y += 28
    (folder / "rates.svg").write_text("\n".join(svg + ["</g></svg>"]), encoding="utf-8")


def read_snapshot(path, before):
    """Only the course format, not an import format of the actual trading system."""
    columns = ["ticket", *(["old_code", "new_code"] if before else ["client_code"]),
               "market_class", "can_order"]
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = DictReader(stream)
        if reader.fieldnames != columns:
            raise ValueError("Проверьте имена полей " + ", ".join(columns))
        rows = []
        seen = set()
        for n, row in enumerate(reader, 2):
            if None in row or not all(row.values()):
                raise ValueError(f"Неполная строка или лишние поля, строка {n}")
            key = row["ticket"], row["market_class"]
            if key in seen:
                raise ValueError(f"Повтор пары обращение и класс, строка {n}")
            seen.add(key)
            codes = [row[c] for c in columns if c.endswith("_code")]
            if (not re.fullmatch(r"Z-[0-9]+", row["ticket"])
                    or any(not re.fullmatch(r"D-[0-9]+", code) for code in codes)
                    or row["market_class"] not in ("shares", "bonds", "futures")
                    or row["can_order"] not in ("0", "1")):
                raise ValueError(f"Недопустимое значение в снимке, строка {n}")
            rows.append(tuple(row[c] for c in columns))
        if not rows:
            raise ValueError("Пустой снимок. Проверьте выгрузку")
        return rows


def compare(before, after):
    """Use the union of keys, so that missing and unplanned rights stay visible."""
    import sqlite3
    from contextlib import closing

    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("""
            CREATE TABLE plan(ticket, old_code, new_code, market_class, can_order);
            CREATE TABLE observed(ticket, client_code, market_class, can_order);
        """)
        db.executemany("INSERT INTO plan VALUES (?,?,?,?,?)", read_snapshot(before, True))
        db.executemany("INSERT INTO observed VALUES (?,?,?,?)", read_snapshot(after, False))
        return db.execute("""
            WITH keys AS (
                SELECT ticket, market_class FROM plan
                UNION
                SELECT ticket, market_class FROM observed
            )
            SELECT k.ticket, k.market_class,
                   p.new_code, p.can_order, o.client_code, o.can_order,
                   CASE
                     WHEN p.ticket IS NULL THEN 'unplanned'
                     WHEN o.ticket IS NULL THEN 'missing'
                     WHEN p.new_code <> o.client_code THEN 'wrong_code'
                     WHEN p.can_order = o.can_order THEN 'match'
                     WHEN o.can_order = '1' THEN 'granted'
                     ELSE 'revoked'
                   END
            FROM keys k
            LEFT JOIN plan p USING (ticket, market_class)
            LEFT JOIN observed o USING (ticket, market_class)
            ORDER BY k.ticket, k.market_class
        """).fetchall()


def main():
    parser = ArgumentParser(description="Аудит синтетического журнала проверки прав в QUIK")
    parser.add_argument("--csv", type=Path, help="входной CSV")
    parser.add_argument("--weight", type=float, help="общая доля стандартных обращений, от 0 до 1")
    parser.add_argument("--profile", action="store_true", help="только первичный осмотр")
    parser.add_argument("--export", type=Path, help="новая папка для clean.csv, audit.csv и rates.svg")
    parser.add_argument("--compare", action="store_true", help="сверить перенос прав из двух снимков")
    parser.add_argument("--before", type=Path, help="исходный снимок в формате rights_before.csv")
    parser.add_argument("--after", type=Path, help="новый снимок в формате rights_after.csv")
    args = parser.parse_args()
    if not args.compare and (args.before or args.after):
        parser.error("Для чтения снимков укажите --compare")
    if args.compare and (args.profile or args.export or args.weight is not None or args.csv):
        parser.error("Сверку снимков выполняют отдельно от расчёта длительности")
    try:
        if args.compare:
            comparison = compare(args.before or HERE / "rights_before.csv",
                                 args.after or HERE / "rights_after.csv")
            print("Обращение | Класс | План-код | Право до | Факт-код | Право после | Итог")
            for row in comparison:
                print(" | ".join(x if x is not None else "—" for x in row))
            print("Пар ключей", len(comparison), "· требуют проверки",
                  sum(row[-1] != "match" for row in comparison))
            return
        if args.weight is None:
            args.weight = 0.5
        raw = read_rows(args.csv or HERE / "access.csv")
        print(f"Строк {len(raw)}. Различных id до очистки {len({x['id'] for x in raw})}.")
        if args.profile:
            for field in ("team", "kind"):
                print(field, dict(Counter(x[field] for x in raw)))
            print("Пропущенных minutes", sum(not x["minutes"].strip() for x in raw))
            return
        rows, audit = clean(raw)
        print("Исключено", dict(Counter(r[2] for r in audit)), "Осталось", len(rows))
        result = summary(rows, args.weight)
        print(f"Общая доля стандартных обращений для сравнения {args.weight:.1%}")
        for kind, label in TITLES.items():
            cells = []
            for team in "AB":
                ok, n, p = result[team, kind]
                ratio = f" ({ok}/{n})" if n else ""
                cells.append(f"{team} {p:.1%}{ratio}")
            print(label, " | ".join(cells))
        if args.export:
            export(args.export, rows, audit, result, args.weight)
            print("Результаты в", args.export)
    except (OSError, ValueError) as err:
        parser.error(str(err))


if __name__ == "__main__":
    main()
