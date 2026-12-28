"""ИСС. Получить страницы по USDRUBF, повторить расчёт и сверить с дневным архивом."""

import argparse
from contextlib import closing
import hashlib
import os
import sqlite3
import ssl
from urllib.parse import urlencode
import csv
from datetime import datetime, timezone
from decimal import Decimal, DecimalException
from pathlib import Path
import time
from urllib.error import HTTPError
from urllib.request import Request, HTTPSHandler, HTTPRedirectHandler, build_opener

if __package__:
    from . import usdrubf as risk
else:
    import usdrubf as risk


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def connection(extra_ca):
    context = ssl.create_default_context()
    if extra_ca:
        # Доверие к конкретному публичному корню только в этом соединении с ИСС.
        cert = (
            Path(__file__).with_name("iss_root.txt").read_text(encoding="ascii").strip()
        )
        der = ssl.PEM_cert_to_DER_cert(cert)
        if (
            hashlib.sha256(der).hexdigest()
            != "d26d2d0231b7c39f92cc738512ba54103519e4405d68b5bd703e9788ca8ecf31"
        ):
            raise ValueError("Неверный отпечаток корня ИСС")
        context.load_verify_locations(cadata=der)
    return build_opener(NoRedirect(), HTTPSHandler(context=context)).open


def address(day, block, start):
    fields = (
        "tradedate,assetcode,"
        + ("level," if block == "rclimits" else "")
        + "mr1,updatetime"
    )
    params = {
        "date": day.isoformat(),
        "iss.meta": "off",
        "iss.only": block + "," + block + ".cursor",
        block + ".columns": fields,
        "start": start,
    }
    return risk.ROOT + block + ".json?" + urlencode(sorted(params.items()))


def from_cache(source, day, at, level):
    """Формат локальной базы MOEX Risks 0.7. Читается только таблица ставок."""
    if source == "auto":
        if not os.getenv("APPDATA"):
            raise ValueError("Укажите путь к risk-v1.sqlite после --cache")
        path = Path(os.environ["APPDATA"]) / "MOEX Risks" / "risk-v1.sqlite"
    else:
        path = Path(source)
    if not path.is_file():
        raise ValueError(
            "Кэш не найден. Сначала загрузите историю ставок в MOEX Risks."
        )
    with closing(
        sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=3)
    ) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        if db.execute(
            "SELECT type FROM sqlite_master WHERE name='rates'"
        ).fetchone() != ("table",):
            raise ValueError("В этом файле не найдена таблица rates")
        records = db.execute(
            """SELECT updated, ppm FROM rates
            WHERE session=? AND asset=? AND level=? ORDER BY updated DESC LIMIT 10001""",
            (day.isoformat(), risk.ASSET, level or "BASE"),
        ).fetchall()
    if not records:
        raise ValueError(
            "Нет записей для актива, сессии и категории. Проверьте загрузку истории ставок."
        )
    if len(records) > 10000:
        raise ValueError("Слишком много записей за сессию")
    rows = []
    for stamp, ppm in records:
        if type(ppm) is not int:
            raise ValueError("Ожидалось целое значение ppm")
        rows.append(
            dict(
                TRADEDATE=day.isoformat(),
                ASSETCODE=risk.ASSET,
                LEVEL=level,
                MR1=Decimal(ppm) / 1_000_000,
                UPDATETIME=stamp,
            )
        )
    return risk.select(rows, day, at, level)


def daily(path, day):
    """Отдельный экспорт. Не приписываем ему категорию или время публикации."""
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, delimiter=";")
        names = next(rows, [])
        keys = ["Дата", "Расчётная цена, ₽", "MR1, %"]
        if any(names.count(k) != 1 for k in keys):
            raise ValueError(
                "Нужны уникальные столбцы Дата, Расчётная цена, ₽ и MR1, %"
            )
        i, j, k = map(names.index, keys)
        matches = []
        for row in rows:
            if not row:
                continue
            if len(row) != len(names):
                raise ValueError("Нарушена структура строки архива")
            if row[i] == day.strftime("%d.%m.%Y"):
                price, percent = (
                    Decimal(row[n].strip().replace(",", ".")) for n in [j, k]
                )
                if not all(x.is_finite() and x > 0 for x in (price, percent)):
                    raise ValueError("Некорректная цена или ставка архива")
                matches.append((price, percent))
    if len(matches) != 1:
        raise ValueError("Дата архива пропущена или повторяется")
    return matches[0]


def collect(day, block, *, save=None, replay=None, opener=None, report=print):
    """Каждая сохранённая страница остаётся в исходных байтах. Дату и поля проверяет select."""
    if save is not None:
        save.mkdir(parents=True, exist_ok=False)

    def read(start):
        name = f"{block}-{day}-{start}.json"
        if replay is not None:
            path = replay / name
            if path.stat().st_size > 4_000_000:
                raise ValueError("Слишком большой файл")
            raw = path.read_bytes()
            report("Локальная копия", name)
        else:
            url = address(day, block, start)
            if start:
                time.sleep(1)
            report("GET", url, flush=True)
            with (opener or connection(False))(
                Request(
                    url,
                    headers={
                        "Accept": "application/json",
                        "User-Agent": "AI-Data-Lab/1.7",
                    },
                ),
                timeout=25,
            ) as res:
                if res.status != 200 or res.geturl() != url:
                    raise ValueError("Неожиданный адрес или статус. Проверьте доступ")
                raw = res.read(4_000_001)
            if len(raw) > 4_000_000:
                raise ValueError("Слишком большая страница")
            received = datetime.now(timezone.utc).isoformat()
            report("HTTP 200 · получено UTC", received)
        obj = risk.parse_json(raw.decode("utf-8-sig"))
        if not isinstance(obj, dict) or not isinstance(obj.get(block), dict):
            raise ValueError(f"Не найден блок {block}. Проверьте метод и права")
        if save is not None:
            with (save / name).open("xb") as file:
                file.write(raw)
            with (save / "requests.tsv").open("a", encoding="utf-8") as log:
                log.write(f"{received}\t{url}\t{name}\n")
        report("Столбцы", obj[block].get("columns"))
        return obj

    return risk.read_all(read, block)


def run(args):
    day = args.date
    block = "limits" if day < risk.FIRST_CATEGORY_DAY else "rclimits"
    if block == "limits" and args.level:
        raise ValueError("Для ранней даты нет выбора категории в этой работе")
    level = (args.level or "H") if block == "rclimits" else None
    stamp = rate = None
    if args.url:
        print("GET", address(day, block, 0))
        return
    cached = None
    if args.cache:
        cached = from_cache(args.cache, day, args.at, level)
        print(
            "Только кэш MOEX Risks ·", day, risk.ASSET, level or "BASE", "на", args.at
        )
        print(
            "UPDATETIME",
            cached[0],
            "| MR1",
            cached[1],
            "| в процентах",
            cached[1] * 100,
            "%",
        )
        rate = cached[1]

    if args.live or args.replay:
        print(
            "ИСС · запрос к бирже"
            if args.live
            else "Повтор сохранённого файла · без сети"
        )
        print(
            day,
            "USDRUBF →",
            risk.ASSET,
            block,
            level or "без категории",
            "срез по Москве",
            args.at,
        )
        rows = collect(
            day,
            block,
            save=args.save,
            replay=args.replay,
            opener=connection(args.moex_ca) if args.live else None,
        )
        print("Прочитано строк", len(rows))
        stamp, rate = risk.select(rows, day, args.at, level)
        print(
            "UPDATETIME",
            stamp,
            "| MR1",
            rate,
            "| в процентах",
            format(rate * 100, "f"),
            "%",
        )
        if cached:
            print(
                "Совпали метка и ставка"
                if cached == (stamp, rate)
                else "Расхождение. Проверьте дату обновления кэша."
            )
        if args.save:
            print("Страницы и время загрузки сохранены в новой папке.")
    if args.csv:
        price, percent = daily(args.csv, day)
        print(
            "Отдельная дневная выгрузка", day, "· цена", price, "₽ · MR1", percent, "%"
        )
        print(
            "Сценарий цены × 1000 × доли ставки",
            risk.scenario(price, percent / 100),
            "₽",
        )
        if rate is not None:
            print(
                "Разность выбранной ставки и архива, процентных пунктов",
                rate * 100 - percent,
            )
            print(
                "Проверьте совпадение категорий и времени. Само равенство чисел этого не доказывает."
            )
    print(
        "Фактическое гарантийное обеспечение не рассчитано. Время первой публикации не установлено."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--url", action="store_true", help="показать первый запрос без подключения"
    )
    parser.add_argument(
        "--moex-ca",
        action="store_true",
        help="также доверять проверенному корню НУЦ только в клиенте ИСС",
    )
    parser.add_argument(
        "--cache",
        nargs="?",
        const="auto",
        metavar="SQLITE",
        help="прочитать rates из MOEX Risks по пути или в APPDATA",
    )
    mode.add_argument("--live", action="store_true", help="запросить ИСС по сети")
    mode.add_argument(
        "--replay", type=Path, help="папка с ранее сохранёнными страницами"
    )
    parser.add_argument(
        "--save", type=Path, help="новая папка для исходных ответов ИСС"
    )
    parser.add_argument(
        "--date", required=True, type=risk.parse_date, help="ГГГГ-ММ-ДД"
    )
    parser.add_argument(
        "--at", type=risk.clock, default=risk.clock("23:59:59"), help="ЧЧ:ММ по Москве"
    )
    parser.add_argument(
        "--level", choices=["L", "M", "H", "E"], help="после 31.03.2025 по умолчанию H"
    )
    parser.add_argument(
        "--csv", type=Path, help="отдельная дневная выгрузка для сравнения"
    )
    args = parser.parse_args()
    if args.moex_ca and not args.live:
        parser.error("--moex-ca относится только к запросу --live")
    if args.url and (args.csv or args.cache):
        parser.error("--url не совмещается с --csv и --cache")
    if args.save and not args.live:
        parser.error("--save только вместе с --live")
    if not (args.url or args.live or args.replay or args.csv or args.cache):
        parser.error("Выберите --url, --live, --replay, --cache или --csv")
    try:
        run(args)
    except HTTPError as exc:
        parser.error(
            f"HTTP {exc.code}. Данные ИСС не получены. Не подставляйте учебные ставки."
        )
    except FileExistsError:
        parser.error(
            "Папка уже существует. Используйте --replay или укажите новое имя."
        )
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        DecimalException,
        csv.Error,
        sqlite3.Error,
    ) as exc:
        parser.error(
            f"Проверка не завершена ({exc}). Проверьте дату, доступ и формат. Частичные выгрузки не используйте."
        )


if __name__ == "__main__":
    main()
