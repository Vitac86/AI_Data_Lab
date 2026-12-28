"""Сеанс локального поиска и генерации в терминале. Из корня запустите python rag/live.py --doctor."""

import argparse
from collections import Counter
from contextlib import nullcontext
import json
from pathlib import Path
import sys
from time import perf_counter

if __package__:
    from . import lab
else:
    import lab

SOURCE = lab.HERE / "docs"
WORKSHOP = lab.HERE.parent / "rag_workshop"
TRIAL = ("A1", "A9", "N2", "N3")
HELP = """Введите вопрос или /ask A9. Каждый вопрос начинается без истории.
  /ask A1   срок проверки прав     /ask A9   полномочия в Z-42
  /ask N2   тариф ускорения        /ask N3   срок восстановления
  /k 2      взять два абзаца       /reload   перечитать папку
  /help     команды                /exit     завершить"""


def model_id(name):
    return name if ":" in name else name + ":latest"


def models(mode):
    """Проверяем наличие весов, сведения о модели и её роль до передачи корпуса."""
    if mode == "search":
        return {}
    required = {"qwen2.5:3b": "completion"}
    if mode == "hybrid":
        required["bge-m3"] = "embedding"
    listed = lab.request("tags").get("models")
    if not isinstance(listed, list):
        raise ValueError("В /api/tags нет списка моделей. Проверьте версию Ollama.")
    inventory = {}
    for entry in listed:
        if isinstance(entry, dict):
            name = entry.get("name") or entry.get("model")
            if isinstance(name, str):
                inventory[model_id(name)] = entry
    missing = [m for m in required if model_id(m) not in inventory]
    if missing:
        raise ValueError(
            "Не хватает локальных моделей. Выполните в терминале\n"
            + "\n".join("ollama pull " + name for name in missing)
        )
    versions = {}
    for model, capability in required.items():
        row = inventory[model_id(model)]
        meta = lab.post("show", {"model": lab.local_name(model)})
        for result in (row, meta):
            if result.get("remote_host") or result.get("remote_model"):
                raise ValueError(
                    f"Модель {model} указывает на удалённый сервер. Остановка."
                )
        if (
            type(row.get("size")) is not int
            or row["size"] <= 0
            or not meta.get("model_info")
            or not isinstance(row.get("digest"), str)
            or not row["digest"]
        ):
            raise ValueError(
                f"Не удалось проверить установку {model}. Проверьте ollama show {model}."
            )
        if "capabilities" in meta and capability not in (meta["capabilities"] or []):
            raise ValueError(
                f"Для {model} нет ожидаемой функции {capability}. Обновите модель или Ollama."
            )
        versions[model] = row["digest"]
        print(f"Модель {model}, версия {row['digest'][:12]}, функция {capability}.")
    return versions


def doctor(mode):
    """Нейтральные контрольные запросы, без текстов из папок."""
    if mode == "search":
        print("Проверка поиска по словам. Сервер и генератор не используются.")
        print(lab.Search(lab.paragraphs(SOURCE)).retrieve(lab.EXAMPLE, k=1)[0][1].ref)
        return
    if mode == "hybrid":
        vector = lab.embed(["Проверка связи."], "bge-m3")[0]
        print("Локальное вычисление вектора. Координат", len(vector))
    reply = lab.post(
        "generate",
        {
            "model": "qwen2.5:3b",
            "prompt": "Ответьте одним словом «да».",
            "stream": False,
            "options": {"temperature": 0, "num_predict": 32},
        },
    )
    if (
        reply.get("done") is not True
        or not isinstance(reply.get("response"), str)
        or not reply["response"].strip()
        or reply.get("done_reason") not in (None, "stop")
    ):
        raise ValueError("Генератор не вернул завершённую строку.")
    print("Генерация завершена. Контрольный текст", repr(reply["response"][:100]))
    print("Модели отвечают. Дальше проверьте ссылки и содержание в обычном сеансе.")


def prepare(root):
    """Только при первом запуске копируем активные документы в отдельную папку."""
    if root.is_symlink():
        raise ValueError("Используйте обычную папку практикума.")
    if root.exists():
        if not root.is_dir() or not (root / ".rag-workshop").is_file():
            raise ValueError(
                f"Путь {root} уже занят. Оставьте чужие файлы на месте и выберите отдельную копию курса."
            )
        return
    parts = lab.paragraphs(SOURCE)
    if len(parts) != 19:
        raise ValueError(
            "Для первого запуска распакуйте исходный комплект с 19 абзацами."
        )
    root.mkdir()
    files = sorted({p.ref.rsplit("#", 1)[0] for p in parts})
    for name in files:
        dest = root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as out:
            out.write((SOURCE / name).read_bytes())
    (root / ".rag-workshop").touch(exist_ok=False)


def index(root, mode):
    parts = lab.paragraphs(root)
    if root == SOURCE and len(parts) != 19:
        raise ValueError(
            "В rag/docs ожидаются 19 учебных абзацев. Для своих файлов запустите --workshop."
        )
    print("Папка", root)
    print(f"Абзацев {len(parts)}. Строю индекс в памяти…", flush=True)
    engine = lab.Search(parts, "hybrid" if mode == "hybrid" else "bm25", "bge-m3")
    if mode == "hybrid":
        print(f"Размерность векторов {len(engine.matrix[0])}.")
    print("Поиск готов.")
    return engine


def ask(engine, question, k, mode):
    """Индекс не видит эталонов. Для каждого вопроса создаётся отдельный контекст."""
    started = perf_counter()
    record = {"question": question, "k": k, "hits": [], "mode": mode}
    print("\nВопрос.", question)
    try:
        hits = engine.retrieve(question, k)
        for score, part in hits:
            record["hits"].append({"score": score, **vars(part)})
            print(f"[{part.ref}] {score:.5f} · {part.title}\n{part.body}")
        if not hits:
            print("Ничего не найдено. Генерация пропущена.")
            record["status"] = "empty"
        elif mode == "search":
            print("Только поиск. Модель не вызывалась.")
            record["status"] = "search"
        else:
            print("Формирую ответ по найденным абзацам…", flush=True)
            record["raw"] = lab.generate_text(question, hits, "qwen2.5:3b")
            try:
                result = lab.decode_json(record["raw"])
                message = lab.checked(result, hits)
            except ValueError as exc:
                record.update(status="invalid", error=str(exc))
                print(
                    "Ответ отклонён.",
                    exc,
                    "\nПервичный текст",
                    repr(record["raw"][:2000]),
                )
            else:
                record["status"] = "cited" if result["evidence"] else "abstain"
                print(message)
    except (ValueError, OSError, RecursionError) as exc:
        record.update(status="error", error=str(exc))
        print("Сбой при запросе.", exc)
    record["seconds"] = round(perf_counter() - started, 3)
    print(f"Время запроса {record['seconds']} с.")
    return record


def trial(engine, mode, questions, k, versions, log):
    counts = Counter()
    for code in TRIAL:
        print("\nОпыт", code)
        row = ask(engine, questions[code], k, mode)
        counts[row["status"]] += 1
        if log:
            row.update(id=code, models=versions)
            print(json.dumps(row, ensure_ascii=False), file=log, flush=True)
    print(
        f"\nВопросов {len(TRIAL)}. С проверенными адресами и цитатами {counts['cited']}. "
        f"Отказов модели {counts['abstain']}. Пустых выдач {counts['empty']}. "
        f"Отклонено проверкой {counts['invalid']}. Сбоев {counts['error']}."
    )
    print("Оцените смысл по документам. Сверяйтесь с rag/cases.json после опыта.")
    if counts["error"]:
        raise ValueError("Серия завершена с техническими сбоями. Учтите их в журнале.")


def interactive(root, mode, questions, k):
    engine = index(root, mode)
    print(HELP)
    while True:
        try:
            line = input(f"\n{k} абз. > ").strip()
        except EOFError:
            return
        if line == "/exit":
            return
        if line == "/reload":
            # Не отвечаем по устаревшему индексу после неудачного обновления.
            engine = None
            try:
                engine = index(root, mode)
            except (OSError, ValueError) as exc:
                print(
                    "Индекс не обновлён.", exc, "Исправьте ошибку и повторите /reload."
                )
            continue
        tokens = line.split()
        if (
            len(tokens) == 2
            and tokens[0] == "/k"
            and tokens[1] in {"1", "2", "3", "4", "5"}
        ):
            k = int(tokens[1])
            continue
        if len(tokens) == 2 and tokens[0] == "/ask" and tokens[1].upper() in questions:
            line = questions[tokens[1].upper()]
        elif not line or line.startswith("/"):
            print(HELP)
            continue
        if engine is None:
            print("Сначала выполните /reload.")
        elif len(line) > 500:
            print("Сократите вопрос до 500 символов.")
        else:
            ask(engine, line, k, mode)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    action = cli.add_mutually_exclusive_group()
    action.add_argument(
        "--doctor", action="store_true", help="проверить запуск моделей"
    )
    action.add_argument(
        "--trial", action="store_true", help="серия четырёх вопросов с генерацией"
    )
    action.add_argument(
        "--workshop",
        action="store_true",
        help="создать или открыть отдельную копию документов",
    )
    method = cli.add_mutually_exclusive_group()
    method.add_argument(
        "--search", action="store_true", help="только поиск по словам без Ollama"
    )
    method.add_argument(
        "--lexical", action="store_true", help="поиск по словам с генерацией без bge-m3"
    )
    cli.add_argument(
        "--log", type=Path, help="записать результаты --trial в новый файл .jsonl"
    )
    cli.add_argument(
        "-k", choices=range(1, 6), type=int, default=3, help="сколько абзацев отбирать"
    )
    args = cli.parse_args()
    if args.search and args.trial:
        cli.error(
            "Для --trial нужна локальная генерация. Для оценки без неё используйте python rag/lab.py --eval."
        )
    if args.log and (not args.trial or args.log.suffix.lower() != ".jsonl"):
        cli.error("Для журнала используйте --trial --log имя.jsonl.")
    mode = "search" if args.search else "bm25" if args.lexical else "hybrid"
    label = {
        "search": "по словам без генерации",
        "bm25": "по словам и генерация",
        "hybrid": "гибридный и генерация",
    }
    print("Поиск", label[mode])
    if mode != "search":
        print(
            "Только учебные данные. Проверьте локальный режим Ollama и запрет облачных функций."
        )
    versions = models(mode)
    if args.doctor:
        doctor(mode)
        return
    cases = lab.decode_json((lab.HERE / "cases.json").read_text(encoding="utf-8-sig"))
    questions = {row["id"]: row["q"] for row in cases}
    if args.trial:
        engine = index(SOURCE, mode)
        with args.log.open("x", encoding="utf-8") if args.log else nullcontext() as log:
            trial(engine, mode, questions, args.k, versions, log)
        return
    if args.workshop:
        prepare(WORKSHOP)
    interactive(WORKSHOP if args.workshop else SOURCE, mode, questions, args.k)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("Сеанс завершён.")
    except (ValueError, OSError) as exc:
        sys.exit(f"Остановка. {exc}")
