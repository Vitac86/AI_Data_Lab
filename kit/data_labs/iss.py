"""ISS history lab. Offline by default. Real GETs only after explicit --live."""
from argparse import ArgumentParser
from datetime import date, datetime, timezone
from decimal import Decimal, DecimalException
import json
from pathlib import Path
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

FIXTURE = Path(__file__).with_name("synthetic_iss.json")
BASE = "https://iss.moex.com/iss/history/engines/stock/markets/index/boards/SNDX/securities/IMOEX.json"


def request_url(start, begin, end):
    return BASE + "?" + urlencode({
        "from": begin, "till": end, "start": start, "iss.meta": "off",
        "history.columns": "SECID,TRADEDATE,CLOSE",
    })


def parse_date(value):
    """Require the documented calendar representation, including hyphens."""
    if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
        raise ValueError("Ожидается дата в формате ГГГГ-ММ-ДД")
    return date.fromisoformat(value)


def parse_json(raw):
    def unique(pairs):
        record = dict(pairs)
        if len(record) != len(pairs):
            raise ValueError("Повторный ключ в объекте JSON")
        return record

    def reject_constant(token):
        raise ValueError(f"Недопустимая числовая константа {token}")

    return json.loads(raw, parse_float=Decimal, parse_constant=reject_constant, object_pairs_hook=unique)


def network(start, begin, end):
    url = request_url(start, begin, end)
    print("GET", url)
    if start:
        time.sleep(1)
    with urlopen(Request(url, headers={"Accept": "application/json"}), timeout=12) as res:
        if res.status != 200:
            raise ValueError(f"Статус HTTP {res.status}")
        raw = res.read(1_000_001)
        if len(raw) > 1_000_000:
            raise ValueError("Ответ превышает учебный лимит 1 МБ")
        print("HTTP", res.status, "| получено UTC", datetime.now(timezone.utc).isoformat())
    return parse_json(raw.decode("utf-8-sig"))


def decode(block, required):
    if not isinstance(block, dict) or not {"columns", "data"}.issubset(block):
        raise ValueError("Отсутствуют columns или data")
    names, rows = block["columns"], block["data"]
    if not isinstance(names, list) or not isinstance(rows, list) or not all(isinstance(s, str) for s in names):
        raise ValueError("Нарушена структура блока")
    names = [name.upper() for name in names]
    if len(set(names)) != len(names) or not set(required).issubset(names):
        raise ValueError(f"Проверьте схему столбцов {names}")
    if any(not isinstance(row, list) or len(row) != len(names) for row in rows):
        raise ValueError("Не совпадают размерности columns и data")
    return [dict(zip(names, row)) for row in rows]


def collect(fetch, expected_id, begin, end):
    """Advance by actual rows, require cursor consistency or an explicit empty page."""
    out, start, declared = {}, 0, None
    for page_number in range(12):
        page = fetch(start)
        if not isinstance(page, dict) or "history" not in page:
            raise ValueError("Отсутствует блок history")
        entries = decode(page["history"], ("TRADEDATE", "SECID", "CLOSE"))
        if page_number and ("history.cursor" in page) != (declared is not None):
            raise ValueError("Наличие курсора меняется между страницами")
        if "history.cursor" in page:
            cursor = decode(page["history.cursor"], ("INDEX", "TOTAL", "PAGESIZE"))
            if len(cursor) != 1:
                if not cursor and not entries and not start:
                    break
                raise ValueError("Нет однозначной позиции курсора")
            i, total, size = (cursor[0][field] for field in ("INDEX", "TOTAL", "PAGESIZE"))
            if not all(type(v) is int for v in (i, total, size)):
                raise ValueError("Поля курсора должны быть целыми числами")
            if i != start or total < start + len(entries) or size < max(1, len(entries)):
                raise ValueError("Непоследовательный курсор")
            if declared is not None and declared != total:
                raise ValueError("TOTAL меняется в процессе чтения")
            declared = total
        if not entries:
            if declared is not None and declared != start:
                raise ValueError("Пустая страница до конца выдачи")
            break
        for row in entries:
            day = parse_date(row["TRADEDATE"])
            if row["SECID"] != expected_id or day in out or not begin <= day <= end:
                raise ValueError(f"Чужой инструмент, дубль или дата вне диапазона {day}")
            value = row["CLOSE"]
            if value is not None:
                if type(value) not in (int, float, Decimal):
                    raise ValueError("Ожидается числовой CLOSE или null")
                value = Decimal(str(value))
                if not value.is_finite() or value <= 0:
                    raise ValueError("Некорректный уровень индекса")
            out[day] = value
        start += len(entries)
        if start == declared:
            break
    else:
        raise ValueError("Лимит страниц достигнут. Сузьте период.")
    if not out:
        raise ValueError("Пустая выдача. Проверьте период, инструмент и доступ.")
    return sorted(out.items())


def describe(series):
    changes = []
    previous = None
    for day, close in series:
        step = close / previous - 1 if previous is not None and close is not None else None
        changes.append((day, close, step))
        previous = close
    first, last = series[0][1], series[-1][1]
    total = last / first - 1 if first and last and len(series) > 1 else None
    return changes, total


def main():
    parser = ArgumentParser(description="Синтетический ряд DEMO или учебный запрос индекса IMOEX")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true", help="выполнить HTTPS-запрос к ISS Московской биржи")
    mode.add_argument("--url", action="store_true", help="только показать URL, без обращения к сети")
    mode.add_argument("--fixture", type=Path, help="локальная копия synthetic_iss.json")
    parser.add_argument("--begin", type=parse_date, help="для --url и --live, ГГГГ-ММ-ДД")
    parser.add_argument("--end", type=parse_date, help="для --url и --live, ГГГГ-ММ-ДД")
    args = parser.parse_args()
    if (args.begin or args.end) and not (args.live or args.url):
        parser.error("Для выбора дат используйте --url или --live")
    begin = args.begin or date(2024, 6, 3)
    end = args.end or date(2024, 6, 11)
    if not 0 <= (end - begin).days <= 365:
        parser.error("Период от 1 до 366 календарных дней")
    if args.url:
        print(request_url(0, begin, end))
        return
    try:
        if args.live:
            print("Источник — Московская биржа, ISS, IMOEX / SNDX")
            series = collect(lambda start: network(start, begin, end), "IMOEX", begin, end)
        else:
            print("DEMO — вымышленные значения. Запросов к бирже нет.")
            bundle = parse_json((args.fixture or FIXTURE).read_text(encoding="utf-8-sig"))
            if bundle["origin"] != "SYNTHETIC":
                raise ValueError("Для этой задачи нужны учебные данные")
            def local(start):
                print("Локальная страница, start =", start)
                return bundle["pages"][str(start)]
            series = collect(local, "DEMO", begin, end)
        changes, total = describe(series)
        print("Фактические границы", series[0][0], "—", series[-1][0])
        if series[0][0] != begin or series[-1][0] != end:
            print("Границы наблюдений отличаются от запроса. Проверьте торговый календарь.")
        print("Полнота по календарю не проверялась.")
        print("Дата         Закрытие    Изменение к предыдущей строке")
        for day, price, ret in changes:
            print(day, str(price if price is not None else "—").rjust(10),
                  f"{ret:+.3%}" if ret is not None else "—")
        print("Строк", len(series), "| определено изменений", sum(x[2] is not None for x in changes))
        print("Изменение между крайними строками", f"{total:+.3%}" if total is not None else "не определено")
    except HTTPError as err:
        parser.error(f"Ошибка HTTP {err.code}. Проверьте доступ и лимиты. Без --live доступен пример DEMO.")
    except (OSError, ValueError, TypeError, KeyError, DecimalException) as err:
        parser.error(f"Нельзя подтвердить полноту серии ({err}). Проверьте формат, даты и источник.")


if __name__ == "__main__":
    main()
