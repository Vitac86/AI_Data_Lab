"""Учебный API личного кабинета. Никаких переводов, внешних адресов и ключей."""

import argparse
from contextlib import contextmanager
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Thread

import lab

CHECK = "/lab/import-check"
STATUS = "/lab/withdrawals/LK-1042"


def check(data):
    if not isinstance(data, dict) or set(data) != {"items"}:
        return 422, {"field": "items", "error": "Ожидается объект с полем items"}
    records = data["items"]
    if not isinstance(records, list) or len(records) != 1:
        return 422, {"field": "items", "error": "Нужен массив из одной записи"}
    row = records[0]
    if isinstance(row, dict):
        for field in lab.parse(lab.read(lab.ROOT / "schema.json"))["required"]:
            if field not in row:
                return 422, {"field": "items[0]." + field, "error": "Нет ключа"}
    try:
        lab.validate(row)
    except ValueError as exc:
        return 422, {"field": "items[0]", "error": str(exc)}
    return 200, {"valid": True, "saved": False}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code, data):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path != STATUS:
            return self.reply(404, {"error": "В учебном снимке нет такого пути"})
        self.reply(
            200,
            {
                "request_id": "LK-1042",
                "amount_rub": 10000,
                "submitted_on": "2026-05-19",
                "state": "registered",
            },
        )

    def do_POST(self):
        if self.path != CHECK:
            return self.reply(404, {"error": "Нет такого пути"})
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {"error": "Нужен application/json"})
        try:
            size = int(self.headers["Content-Length"] or "0")
            if not 0 < size <= lab.LIMIT:
                return self.reply(413, {"error": "Проверьте размер тела"})
            data = lab.parse(self.rfile.read(size).decode())
        except (ValueError, RecursionError):
            return self.reply(400, {"error": "Ошибка разбора JSON или повтор ключа"})
        self.reply(*check(data))


@contextmanager
def local_server():
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join()


def request(port, method, path, body=None):
    conn = HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request(method, path, body, {"Content-Type": "application/json"})
        response = conn.getresponse()
        return response.status, lab.parse(response.read().decode())
    finally:
        conn.close()


def runs():
    row = lab.parse(lab.read(lab.ROOT / "expected_A.json"))
    alias = {**row, "accountCode": row["account_code"]}
    del alias["account_code"]
    yield {"items": alias}
    yield {"items": [alias]}
    yield {"items": [{k: v for k, v in row.items() if k != "account_code"}]}
    yield {"items": [row]}
    yield {"items": [lab.parse(lab.read(lab.ROOT / "bad.json"))]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--serve",
        action="store_true",
        help="оставить учебный сервер запущенным до Enter",
    )
    mode.add_argument("--record", help="Одна запись без обёртки")
    mode.add_argument("--body", help="Готовое тело POST из файла")
    args = parser.parse_args()
    if args.serve:
        with local_server() as port:
            origin = f"http://127.0.0.1:{port}"
            print(origin + STATUS, flush=True)
            print("Откройте адрес выше в браузере. Учебный сервер ничего не сохраняет.")
            print("Для проверки формы в другом терминале PowerShell выполните:")
            print(
                f"Invoke-RestMethod -Uri '{origin}{CHECK}' -Method Post "
                """-ContentType 'application/json' -Body '{"items":[]}'"""
            )
            try:
                input("Enter — завершить работу сервера > ")
            except (KeyboardInterrupt, EOFError):
                pass
        return
    if args.body:
        bodies = [lab.read(args.body)]
    elif args.record:
        bodies = ['{"items":[' + lab.read(args.record) + "]}"]
    else:
        bodies = [json.dumps(r, ensure_ascii=False) for r in runs()]
    with local_server() as port:
        for body in bodies:
            print("POST", CHECK, body)
            code, data = request(port, "POST", CHECK, body.encode())
            print("HTTP", code, json.dumps(data, ensure_ascii=False), "\n")
        print("GET", STATUS, "· независимый снимок ЛК")
        code, data = request(port, "GET", STATUS)
        print("HTTP", code, json.dumps(data, ensure_ascii=False))


if __name__ == "__main__":
    main()
