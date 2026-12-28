"""Две ветви одной проверки. Аналитик выбирает вызовы, ревизор работает вслепую."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPException
import sqlite3

from agent import SHAPE, compact, investigate, manual, model_text
from tools import KIT, rag

SHAPE_REVIEW = {
    "type": "object",
    "additionalProperties": False,
    "required": ["requested", "paid", "ids"],
    "properties": {
        "requested": {"type": "integer"},
        "paid": {"type": "integer"},
        "ids": {"type": "array", "items": {"type": "integer"}},
    },
}


def independent():
    """У ревизора свой запрос. Наблюдения аналитика в него не попадают."""
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript((KIT / "data_labs/broker.sql").read_text(encoding="utf-8"))
        db.execute("PRAGMA query_only=ON")
        rows = db.execute(
            """SELECT o.amount, p.id, p.kind, p.status, p.amount
            FROM orders o LEFT JOIN entries p ON o.id=p.order_id
            WHERE o.external_id=? ORDER BY p.id""",
            ("LK-1042",),
        ).fetchall()
        if not rows:
            raise ValueError("Поручение не найдено")
        total = db.execute(
            """SELECT COALESCE(SUM(amount),0) FROM entries
          WHERE order_id=(SELECT id FROM orders WHERE external_id=?)
          AND kind='withdrawal' AND status='posted'""",
            ("LK-1042",),
        ).fetchone()[0]
    ids = [i for _, i, k, s, _ in rows if k == "withdrawal" and s == "posted"]
    return rows, {"requested": rows[0][0], "paid": total, "ids": ids}


def analyst(decide=None, fault=None):
    log = []
    status, text, obs = investigate("withdrawal", decide, log.append)
    if status != "draft":
        raise ValueError(f"Справка аналитика не сформирована. {text}")
    data = obs["ledger"]
    summary = {
        "requested": obs["cabinet"]["registered_rub"],
        "paid": data["debited_rub"],
        "ids": data["entry_ids"][:],
    }
    # Искажения моделируют ошибки передачи между исполнителями, база остаётся прежней.
    if fault == "duplicate":
        summary["ids"] *= 2
        summary["paid"] *= 2
    elif fault == "amount":
        summary["requested"] += 5000
    elif fault == "identity":
        summary["ids"][-1] = summary["ids"][0]
    return summary, log


def reviewer(ask=None):
    rows, reference = independent()
    if ask is None:
        return reference, reference
    prompt = """Проверьте LK-1042 независимо. Поля каждой строки: сумма поручения (повторяется),
номер проводки, вид, статус, сумма проводки. Для вывода учитывайте ровно один раз
каждую проводку withdrawal со статусом posted. Верните единственный объект JSON в одну
строку. requested — сумма поручения, paid — сумма списания, ids — номера включённых
проводок по возрастанию. Суммы в целых рублях. Данные. """ + compact(
        rows
    )
    item = rag.decode_json(ask(prompt))
    if (
        type(item) is not dict
        or set(item) != {"requested", "paid", "ids"}
        or any(type(item[k]) is not int for k in ("requested", "paid"))
        or type(item["ids"]) is not list
        or not all(type(i) is int for i in item["ids"])
    ):
        raise ValueError("Ответ ревизора не соответствует схеме")
    return item, reference


def compare(first, second, reference):
    return {
        "analyst": first,
        "reviewer": second,
        "control": reference,
        "differences": [
            k for k in reference if not first[k] == second[k] == reference[k]
        ],
        "status": "draft" if first == second == reference else "handoff",
    }


def run(fault=None, manual_mode=False, model=None):
    ask = decide = None
    if model:
        ask = lambda p: model_text(model, p, SHAPE_REVIEW)
        decide = lambda p: model_text(model, p, SHAPE)
    if manual_mode:
        # В ручном режиме ревизор начинает первым и не видит расчёта аналитика.
        print("Ревизор. Откройте новый чат.")
        second, reference = reviewer(manual)
        print("Аналитик. Откройте другой чат.")
        first, log = analyst(manual, fault)
    else:
        with ThreadPoolExecutor(max_workers=2) as pool:
            author = pool.submit(analyst, decide, fault)
            audit = pool.submit(reviewer, ask)
            first, log = author.result()
            second, reference = audit.result()
    return {"fault": fault, "trace": log, **compare(first, second, reference)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fault", choices=["duplicate", "amount", "identity"])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--manual", action="store_true")
    mode.add_argument("--ollama", metavar="MODEL")
    args = parser.parse_args()
    try:
        print(compact(run(args.fault, args.manual, args.ollama)))
    except (
        ValueError,
        OSError,
        sqlite3.Error,
        EOFError,
        HTTPException,
        KeyError,
        RecursionError,
    ) as exc:
        parser.error(f"Технический отказ или незавершённая сверка. {exc}")
