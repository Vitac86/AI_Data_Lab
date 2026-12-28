"""Одна заявка ЛК по локальному описанию OpenAPI. По умолчанию только разбор схемы."""

from argparse import ArgumentParser
from base64 import b64encode
from getpass import getpass
from http.client import HTTPSConnection, HTTPException
import json
from pathlib import Path
import re
import ssl
import sys
from urllib.parse import urlsplit

if __package__:
    from .lab import parse
else:
    from lab import parse


def contract(spec):
    # Поддерживаем только GET с одним целочисленным id и объектом заявки.
    if not isinstance(spec, dict) or not str(spec.get("openapi", "")).startswith("3."):
        raise ValueError("Ожидается описание OpenAPI версии 3")
    candidates = []
    for path, methods in spec.get("paths", {}).items():
        if not re.fullmatch(r"(?:/[a-zA-Z0-9_-]+)+/\{id\}/?", path):
            continue
        op = methods.get("get")
        if not op or "requestBody" in op:
            continue
        params = methods.get("parameters", []) + op.get("parameters", [])
        required = [v for v in params if v.get("required")]
        if len(required) != 1:
            continue
        param = required[0]
        if (
            param.get("name"),
            param.get("in"),
            param.get("schema", {}).get("type"),
        ) != ("id", "path", "integer"):
            continue
        responses = op.get("responses", {})
        ok = responses.get("200", responses.get(200, {}))
        schema = ok.get("content", {}).get("application/json", {}).get("schema", {})
        fields = schema.get("properties", {}).get("claim", {}).get("properties", {})
        if (
            fields.get("id", {}).get("type") == "integer"
            and fields.get("status", {}).get("type") == "string"
        ):
            candidates.append((path, op))
    if len(candidates) != 1:
        raise ValueError(
            "Нет единственного совместимого GET заявки. Сверьте версию и вложенные поля."
        )
    path, op = candidates[0]
    schemes = spec.get("components", {}).get("securitySchemes", {})

    def basic(name):
        method = schemes.get(name, {})
        return (
            method.get("type") == "http" and method.get("scheme", "").lower() == "basic"
        )

    if not any(
        len(req) == 1 and basic(next(iter(req)))
        for req in op.get("security", spec.get("security", []))
    ):
        raise ValueError("В выбранном методе не заявлена поддерживаемая схема Basic")
    base = spec.get("basePath", "").rstrip("/")
    if (
        base
        and not re.fullmatch(r"(/[a-zA-Z0-9_.-]+)+", base)
        or any(x in (".", "..") for x in base.split("/"))
    ):
        raise ValueError("Нужен относительный базовый путь")
    return base + path


def load_spec(path):
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() == ".json":
        return json.loads(text)
    try:
        import yaml
    except ImportError:
        raise ValueError(
            "Для YAML установите PyYAML или выберите файл OpenAPI в JSON"
        ) from None
    return yaml.safe_load(text)


def target(origin, template, number):
    if not re.fullmatch(r"https://[a-zA-Z0-9.-]+(?::[0-9]{1,5})?/?", origin):
        raise ValueError(
            "Нужен адрес вида https://имя-сервера без пути, параметров и пароля"
        )
    url = urlsplit(origin)
    if not url.hostname or url.port == 0:
        raise ValueError("Проверьте адрес сервера")
    if not re.fullmatch(r"[1-9][0-9]{0,17}", number):
        raise ValueError("Ожидается положительный целый номер")
    return url.hostname, url.port or 443, template.replace("{id}", number)


def extract(raw, number):
    data = parse(raw.decode("utf-8-sig"))
    row = data.get("claim") if isinstance(data, dict) else None
    if (
        not isinstance(row, dict)
        or type(row.get("id")) is not int
        or row["id"] != int(number)
    ):
        raise ValueError("Номер заявки не подтверждён")
    status = row.get("status")
    if (
        not isinstance(status, str)
        or not re.fullmatch(r"[\w .-]{1,72}", status)
        or not status.strip()
    ):
        raise ValueError("Нет распознанного статуса")
    partial = row.get("partially_completed")
    if partial is not None and type(partial) is not bool:
        raise ValueError("Проверьте тип признака частичного исполнения")
    return {"status": status, "partially_completed": partial}


def read_one(dest, number, user, password):
    if not user or not password or ":" in user:
        raise ValueError("Проверьте имя и пароль")
    host, port, path = dest
    credential = b64encode(f"{user}:{password}".encode("utf-8")).decode("ascii")
    conn = HTTPSConnection(host, port, timeout=15, context=ssl.create_default_context())
    try:
        conn.request(
            "GET",
            path,
            headers={
                "Accept": "application/json",
                "Authorization": "Basic " + credential,
            },
        )
        reply = conn.getresponse()
        print("HTTP", reply.status)
        if reply.status != 200:
            raise ValueError(
                "Ожидался HTTP 200. Повторов и переходов по другим адресам нет."
            )
        if (
            reply.getheader("Content-Type", "").split(";")[0].strip().lower()
            != "application/json"
        ):
            raise ValueError("Ожидался JSON")
        raw = reply.read(1_000_001)
        if len(raw) > 1_000_000:
            raise ValueError("Превышен предел размера ответа")
        return extract(raw, number)
    finally:
        conn.close()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument(
        "--spec", required=True, type=Path, help="локальное описание YAML или JSON"
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="запросить одну заявку на разрешённом сервере",
    )
    args = parser.parse_args()
    try:
        path = contract(load_spec(args.spec))
    except Exception:
        parser.error(
            "Не удалось сопоставить OpenAPI и метод. Проверьте путь, PyYAML для YAML, типы id/status и схему Basic. Ничего не отправлено."
        )
    print("Определён маршрут GET", path, "· Basic · поля номера и статуса")
    if not args.live:
        print("Проверено только описание. Сетевых запросов нет.")
        return
    if not sys.stdin.isatty():
        parser.error("Откройте интерактивный терминал для безопасного ввода")
    try:
        origin = input(
            "Проверенный адрес разрешённого стенда, только https://хост[:порт] без пути: "
        ).strip()
        number = input("Числовой id одной доступной тестовой заявки: ").strip()
        dest = target(origin, path, number)
        print(
            "Только GET на",
            origin.rstrip("/") + path,
            "· адрес сверьте с документацией",
        )
        if input("Для отправки введите GET, для выхода Enter: ").strip() != "GET":
            return
        row = read_one(dest, number, getpass("Имя пользователя: "), getpass("Пароль: "))
        print(
            "Номер совпал · статус",
            row["status"],
            "· частичное исполнение",
            row["partially_completed"],
        )
        print("Статус заявки сам по себе не подтверждает зачисление средств.")
    except (EOFError, KeyboardInterrupt):
        parser.exit(1, "Остановлено пользователем.\n")
    except (ValueError, OSError, HTTPException, RecursionError):
        parser.error(
            "Ответ не подтверждён. Сверьте адрес, сертификат, права и контракт. Тело ответа не выводится."
        )


if __name__ == "__main__":
    main()
