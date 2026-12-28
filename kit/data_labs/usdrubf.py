"""Проверка MR1 для USDRUBF. Учебная выборка по умолчанию, запрос к бирже только с --live."""
from argparse import ArgumentParser
from datetime import date, datetime, time, timezone
from decimal import Decimal, DecimalException
from pathlib import Path
from time import sleep
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

if __package__:
    from .iss import decode, parse_date, parse_json
else:
    from iss import decode, parse_date, parse_json

FIXTURE = Path(__file__).with_name("usdrubf.json")
ROOT = "https://iss.moex.com/iss/rms/engines/futures/objects/"
ASSET = "USDRUBTOM"
LOT_USD = 1000
FIRST_CATEGORY_DAY = date(2025, 4, 1)


def clock(value):
    for pattern in ("%H:%M", "%H:%M:%S"):
        try:
            stamp = datetime.strptime(value, pattern)
            if stamp.strftime(pattern) == value:
                return stamp.time()
        except ValueError:
            pass
    raise ValueError("Ожидается время ЧЧ:ММ или ЧЧ:ММ:СС")


def request_url(block, day, start):
    return ROOT + block + ".json?" + urlencode({"date": day.isoformat(), "start": start})


def network(url, start):
    if start:
        sleep(1)
    print("GET", url)
    with urlopen(Request(url, headers={"Accept": "application/json"}), timeout=12) as response:
        if response.status != 200:
            raise ValueError(f"Статус HTTP {response.status}")
        raw = response.read(4_000_001)
        if len(raw) > 4_000_000:
            raise ValueError("Страница превышает учебный лимит в 4 мегабайта")
        print("HTTP", response.status, "| время получения по UTC", datetime.now(timezone.utc).isoformat())
    return parse_json(raw.decode("utf-8-sig"))


def read_all(fetch, block):
    """Отбор выполняется после чтения. Смещение учитывает все активы и категории."""
    fields = ["TRADEDATE", "ASSETCODE", "UPDATETIME", "MR1"]
    if block == "rclimits":
        fields.append("LEVEL")
    rows, total = [], None
    for _ in range(40):
        start = len(rows)
        page = fetch(start)
        if not isinstance(page, dict):
            raise ValueError("Ожидается объект со страницей ИСС")
        data = decode(page.get(block), fields)
        if block == "limits" and any("LEVEL" in row for row in data):
            raise ValueError("В базовой таблице неожиданно появилась категория")
        cursor = decode(page.get(block + ".cursor"), ("INDEX", "TOTAL"))
        if len(cursor) != 1:
            raise ValueError("Нет однозначного курсора")
        index, count = cursor[0]["INDEX"], cursor[0]["TOTAL"]
        size = cursor[0].get("PAGESIZE", max(1, len(data)))
        if not all(type(x) is int for x in (index, count, size)):
            raise ValueError("Поля курсора должны быть целыми числами")
        if index != start or count < start + len(data) or size < max(1, len(data)):
            raise ValueError("Курсор не согласован со страницей")
        if total is not None and count != total:
            raise ValueError("Изменился TOTAL")
        total = count
        rows.extend(data)
        if len(rows) == total:
            return rows
        if not data:
            raise ValueError("Пустая страница до конца выдачи")
    raise ValueError("Превышен учебный лимит в 40 страниц")


def select(rows, day, at, level):
    """level=None для базового ряда. Пустое последнее значение исключает подстановку старого."""
    cutoff = datetime.combine(day, at)
    updates = {}
    for row in rows:
        if row["TRADEDATE"] != day.isoformat():
            raise ValueError("TRADEDATE не совпадает с запросом")
        if row["ASSETCODE"] != ASSET:
            continue
        if level is not None and row["LEVEL"] not in ("L", "M", "H", "E"):
            raise ValueError("Неизвестная категория LEVEL")
        if row.get("LEVEL") != level:
            continue
        raw = row["UPDATETIME"]
        if not isinstance(raw, str):
            raise ValueError("Отсутствует время обновления")
        stamp = datetime.strptime(raw, "%Y-%m-%d %H:%M:%S")
        if stamp.isoformat(" ") != raw:
            raise ValueError("Неожиданный формат UPDATETIME")
        if stamp > cutoff:
            continue
        if stamp in updates:
            raise ValueError("Повтор ключа с тем же UPDATETIME")
        updates[stamp] = row["MR1"]

    if not updates:
        raise ValueError("Нет подходящего обновления к моменту среза")
    stamp = max(updates)
    rate = updates[stamp]
    if rate is None:
        raise ValueError("Последняя MR1 пуста. Перенос прежней ставки запрещён")
    if type(rate) not in (int, Decimal) or not Decimal(rate).is_finite() or not 0 < rate < 1:
        raise ValueError("MR1 вне учебного диапазона (0, 1). Проверьте единицы и методику")
    return stamp, Decimal(rate)


def scenario(price, rate):
    """Чувствительность к ставке при фиксированной условной цене одного доллара."""
    if type(price) not in (int, Decimal) or not Decimal(price).is_finite() or price <= 0:
        raise ValueError("Проверьте учебную цену в рублях за доллар")
    return price * LOT_USD * rate


def main():
    parser = ArgumentParser(description="Срез минимальной ставки первого уровня для USDRUBF")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--fixture", type=Path, help="учебная копия usdrubf.json")
    source.add_argument("--url", action="store_true", help="показать адрес первой страницы без сети")
    source.add_argument("--live", action="store_true", help="выполнить запрос к ИСС Мосбиржи")
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--base", action="store_true", help="общий ряд limits без категории")
    scope.add_argument("--level", choices=("L", "M", "H", "E"), help="категория в rclimits, по умолчанию H")
    parser.add_argument("--date", type=parse_date, help="для --live или --url, ГГГГ-ММ-ДД")
    parser.add_argument("--at", type=clock, default=time(12), help="по московскому времени, по умолчанию 12:00")
    args = parser.parse_args()
    if args.live and not args.date:
        parser.error("Для запроса к бирже укажите --date ГГГГ-ММ-ДД")
    if args.date and not (args.live or args.url):
        parser.error("Дата учебного набора берётся из файла")
    block = "limits" if args.base else "rclimits"
    level = None if args.base else args.level or "H"
    try:
        if args.live or args.url:
            day = args.date or date(2025, 4, 3)
        else:
            bundle = parse_json((args.fixture or FIXTURE).read_text(encoding="utf-8-sig"))
            if not isinstance(bundle, dict) or bundle.get("origin") != "SYNTHETIC":
                raise ValueError("Ожидается только синтетический набор")
            day = parse_date(bundle["date"])
        if level and day < FIRST_CATEGORY_DAY:
            raise ValueError("В этой задаче категории рассматриваются с 01.04.2025")
        if args.url:
            print(request_url(block, day, 0))
            return
        if args.live:
            print("ИСС Мосбиржи. Перед интерпретацией сверьте поля, единицы и часовой пояс.")
        else:
            print("Учебные данные. Все значения вымышлены. Запросов к бирже нет.")
        print("USDRUBF |", ASSET, "|", block, "|", f"LEVEL={level}" if level else "без категории")
        print("Дата параметров", day, "| срез на", args.at, "по московскому времени")

        def fetch(start):
            if args.live:
                return network(request_url(block, day, start), start)
            return bundle[block][str(start)]

        rows = read_all(fetch, block)
        stamp, rate = select(rows, day, args.at, level)
        print("Прочитано строк", len(rows), "| UPDATETIME", stamp)
        estimate = None if args.live else scenario(bundle["scenario_price_rub_per_usd"], rate)
        percent = format((rate * 100).normalize(), "f")
        print("MR1 =", str(rate).replace(".", ","), "=", percent.replace(".", ","), "%")
        if estimate is not None:
            print("Учебный сценарий | цена, рублей за доллар", bundle["scenario_price_rub_per_usd"])
            print("Цена ×", LOT_USD, "× MR1 =", f"{estimate:.2f}".replace(".", ","), "руб.")
        print("Гарантийное обеспечение по позиции не рассчитано.")
        print("История публикаций и доступность данных на момент среза не подтверждены.")
    except HTTPError as error:
        parser.error(f"HTTP {error.code}. Проверьте доступ к источнику. Ставка не установлена.")
    except (OSError, ValueError, TypeError, KeyError, DecimalException) as error:
        parser.error(f"Ставка не установлена ({error}). Проверьте источник, данные и параметры.")


if __name__ == "__main__":
    main()
