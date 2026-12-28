"""Пять инструментов чтения. Внешних запросов и подключения к рабочей базе здесь нет."""

from contextlib import closing
from datetime import date
from pathlib import Path
import re
import sqlite3
import sys

KIT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(KIT), str(KIT / "basics")]
from basics import cabinet
from data_labs import usdrubf
from rag import lab as rag


def registered(key):
    """Настоящий GET к одноразовому серверу из главы 3."""
    with cabinet.local_server() as port:
        status, item = cabinet.request(port, "GET", "/lab/withdrawals/" + key)
    if (
        status != 200
        or item.get("request_id") != key
        or type(item.get("amount_rub")) is not int
        or item["amount_rub"] <= 0
        or item.get("state") != "registered"
    ):
        raise ValueError("Поручение не подтверждено снимком ЛК")
    return {
        "source": "GET /lab/withdrawals/" + key,
        "status": status,
        "registered_rub": item["amount_rub"],
        "state": item["state"],
    }


def ledger(key):
    """Вместо соединения журналов запрашиваем подтверждённые движения по номеру."""
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript((KIT / "data_labs/broker.sql").read_text(encoding="utf-8"))
        db.execute("PRAGMA query_only=ON")
        order = db.execute(
            "SELECT id, amount FROM orders WHERE external_id=?", (key,)
        ).fetchone()
        if order is None:
            raise ValueError("Нет такого поручения в учёте")
        number, requested = order
        payments = db.execute(
            """SELECT id, amount FROM entries
               WHERE order_id=? AND status='posted' AND kind='withdrawal'
               ORDER BY id""",
            (number,),
        ).fetchall()
    return {
        "source": "broker.sql / orders + entries",
        "order_id": number,
        "requested_rub": requested,
        "entry_ids": [i for i, _ in payments],
        "debited_rub": sum(x for _, x in payments),
    }


def passage(filename, marker):
    docs = rag.paragraphs(KIT / "rag" / "docs")
    matches = [p for p in docs if p.ref.startswith(filename + "#") and marker in p.body]
    if len(matches) != 1:
        raise ValueError("Нужен один подтверждающий абзац")
    return matches[0]


def ticket(key):
    # Строгий разбор поддерживает только этот формат учебных карточек доступа.
    p = passage("ticket.md", "обращении " + key + " ")
    roles = re.findall("роль «([^»]+)»", p.body)
    if (
        len(roles) != 1
        or roles[0] not in ("Обзор", "Торги")
        or "для акций" not in p.body
    ):
        raise ValueError("Не удалось установить единственную роль для акций")
    return {"source": p.ref, "role": roles[0], "quote": p.body}


def permissions(key):
    p = passage("roles.md", "роль «" + key + "»")
    flags = [
        w in p.body for w in ("разрешает подачу заявок", "запрещает подачу заявок")
    ]
    if sum(flags) != 1 or not p.body.startswith("Для акций "):
        raise ValueError("Проверьте правило для акций вручную")
    return {"source": p.ref, "can_submit": flags[0], "quote": p.body}


def rate(key, *, cache=None, replay=None):
    if key != "USDRUBF|H|12:00":
        raise ValueError("Условия отчёта изменены")
    day = date(2025, 4, 3)
    cutoff = usdrubf.clock("12:00")
    if replay is not None:
        from data_labs import market

        rows = market.collect(
            day, "rclimits", replay=Path(replay), report=lambda *args: None
        )
        at, value = usdrubf.select(rows, day, cutoff, "H")
        source = "локальные страницы ИСС / rclimits"
    elif cache is not None:
        from data_labs import market

        # Только локальный путь оператора. Передача Path исключает автопоиск.
        at, value = market.from_cache(Path(cache), day, cutoff, "H")
        source = "MOEX Risks / rates"
    else:
        fixture = usdrubf.parse_json(usdrubf.FIXTURE.read_text(encoding="utf-8-sig"))
        if fixture["origin"] != "SYNTHETIC" or fixture["date"] != day.isoformat():
            raise ValueError("Изменился учебный источник ставок")
        rows = usdrubf.read_all(lambda idx: fixture["rclimits"][str(idx)], "rclimits")
        at, value = usdrubf.select(rows, day, cutoff, "H")
        source = "usdrubf.json / rclimits"
    return {
        "source": source,
        "time": at.isoformat(" "),
        "asset": usdrubf.ASSET,
        "mr1_pct": format((100 * value).normalize(), "f"),
    }


TOOLS = {
    "cabinet": registered,
    "ledger": ledger,
    "ticket": ticket,
    "permissions": permissions,
    "rate": rate,
}
