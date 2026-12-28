"""Chapter 4. Audit, standardise and plot synthetic delivery records."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from csv import DictReader, writer
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        table = DictReader(stream)
        if table.fieldnames != ["id", "team", "route", "minutes"]:
            raise ValueError("Ожидаются id,team,route,minutes в таком порядке")
        rows = list(table)
        if any(None in r or None in r.values() for r in rows):
            raise ValueError("Число полей в строке отличается от заголовка")
        return rows


def clean(rows):
    by_id, audit = defaultdict(list), []
    for line, row in enumerate(rows, 2):
        key = row["id"].strip()
        if not re.fullmatch(r"D[0-9]{3}", key):
            audit.append((line, key, "invalid"))
            continue
        attributes = row["team"].strip().upper(), row["route"].strip().lower(), row["minutes"].strip()
        by_id[key].append((line, attributes))
    accepted = []
    for key, records in sorted(by_id.items()):
        if len({r for _, r in records}) > 1:
            audit.extend((line, key, "conflict") for line, _ in records)
            continue
        first, (team, route, minutes) = records[0]
        audit.extend((line, key, "duplicate") for line, _ in records[1:])
        if (team not in ("A", "B") or route not in ("easy", "hard")
                or not re.fullmatch(r"[0-9]{1,4}", minutes)
                or not 1 <= int(minutes) <= 1440):
            audit.append((first, key, "invalid"))
            continue
        accepted.append((key, team, route, int(minutes)))
    if len(accepted) + len(audit) != len(rows):
        raise RuntimeError("Нарушен баланс строк")
    return accepted, sorted(audit)


def summary(rows, weight=0.5):
    """Report proportions as fractions. Weight is the common share of easy routes."""
    if not 0 <= weight <= 1:
        raise ValueError("Доля лёгких маршрутов должна быть в диапазоне от 0 до 1")
    out = {}
    for team in ("A", "B"):
        for route in ("easy", "hard", "all"):
            flags = [m <= 60 for _, t, k, m in rows if t == team and (k == route or route == "all")]
            if not flags:
                raise ValueError(f"Нет наблюдений в группе {team} / {route}. Сравнение не определено.")
            out[team, route] = (sum(flags), len(flags), sum(flags) / len(flags))
        adjusted = weight * out[team, "easy"][2] + (1 - weight) * out[team, "hard"][2]
        out[team, "adjusted"] = (None, None, adjusted)
    return out


TITLES = {"all": "Все доставки", "easy": "Лёгкие", "hard": "Сложные", "adjusted": "Общий состав"}


def export(folder, rows, audit, result, weight):
    # A new directory protects existing results against accidental overwrites.
    folder.mkdir()
    for name, fields, records in (
        ("clean.csv", ["id", "team", "route", "minutes"], rows),
        ("audit.csv", ["line", "id", "reason"], audit),
    ):
        with (folder / name).open("w", newline="", encoding="utf-8-sig") as f:
            w = writer(f)
            w.writerow(fields)
            w.writerows(records)
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="730" height="435" viewBox="0 0 730 435">',
           '<rect width="100%" height="100%" fill="white"/>',
           '<g font-family="Arial, sans-serif" fill="#192d3e" font-size="16">',
           '<text x="25" y="34" font-size="21">Доля доставок за 60 минут или быстрее</text>',
           f'<text x="25" y="62">Учебные данные. В общем составе лёгких маршрутов {weight:.1%}.</text>']
    for i, caption in enumerate(("0%", "25%", "50%", "75%", "100%")):
        x = 225 + i * 105
        svg.append(f'<path d="M{x} 107V420" stroke="#d4dee8"/><text x="{x}" y="98" text-anchor="middle">{caption}</text>')
    for i, (route, title) in enumerate(TITLES.items()):
        y = 114 + 79*i
        svg.append(f'<text x="25" y="{y+33}">{title}</text>')
        for team, colour in (("A", "#007066"), ("B", "#4e52a4")):
            pct = result[team, route][2]
            svg.append(f'<rect x="225" y="{y}" width="{420*pct}" height="21" fill="{colour}"/>')
            svg.append(f'<text x="193" y="{y+17}">{team}</text><text x="{234+420*pct}" y="{y+17}">{pct:.1%}</text>')
            y += 28
    (folder / "rates.svg").write_text("\n".join(svg + ["</g></svg>"]), encoding="utf-8")


def main():
    parser = ArgumentParser(description="Аудит синтетического журнала доставок")
    parser.add_argument("--csv", type=Path, default=HERE / "deliveries.csv", help="входной CSV")
    parser.add_argument("--weight", type=float, default=0.5, help="общая доля лёгких маршрутов, от 0 до 1")
    parser.add_argument("--profile", action="store_true", help="только первичный осмотр")
    parser.add_argument("--export", type=Path, help="новая папка для clean.csv, audit.csv и rates.svg")
    args = parser.parse_args()
    try:
        raw = read_rows(args.csv)
        print(f"Строк {len(raw)}. Различных id до очистки {len({x['id'] for x in raw})}.")
        if args.profile:
            for field in ("team", "route"):
                print(field, dict(Counter(x[field] for x in raw)))
            print("Пропущенных minutes", sum(not x["minutes"].strip() for x in raw))
            return
        rows, audit = clean(raw)
        print("Исключено", dict(Counter(r[2] for r in audit)), "Осталось", len(rows))
        result = summary(rows, args.weight)
        print(f"Общая доля лёгких маршрутов для сравнения {args.weight:.1%}")
        for route, label in TITLES.items():
            cells = []
            for team in "AB":
                ok, n, p = result[team, route]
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
