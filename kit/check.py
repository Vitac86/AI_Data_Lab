"""Проверка рабочей среды без выдачи решений. HTTP-тесты слушают только loopback."""

import pathlib
import re
import subprocess
import sys

root = pathlib.Path(__file__).resolve().parent
if sys.version_info < (3, 11):
    sys.exit("Выберите Python 3.11 или новее")
print("Python", sys.version, flush=True)
failed = []
total = 0
for path in (
    "test_connections.py",
    "basics/test_lab.py",
    "basics/test_cabinet.py",
    "data_labs/test_usdrubf.py",
    "data_labs/check.py",
    "data_labs/test_fit.py",
    "rag/test_lab.py",
    "rag/test_live.py",
    "agents/test_labs.py",
    "project/test_compare.py",
    "project/test_desk.py",
    "project/reference.py",
):
    result = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", path],
        cwd=root,
        encoding="utf-8",
        capture_output=True,
    )
    log = result.stderr + "\n" + result.stdout
    count = re.search(r"Ran (\d+) tests? in ", log)
    if (
        result.returncode
        or (not count and path != "project/reference.py")
        or "skipped=" in log
    ):
        print(path, "· ошибка или пропуск\n", log, flush=True)
        if path == "rag/test_lab.py":
            print(
                "Проверьте состав папки rag/docs. Если там остались документы прежней редакции, "
                "распакуйте новый архив в отдельную папку и повторите проверку.",
                flush=True,
            )
        failed.append(path)
    elif count:
        total += int(count[1])
        print(path, "· выполнено тестов", count[1], flush=True)
    else:
        print(path, "· пример рассчитан", flush=True)
if failed:
    sys.exit("Не прошли проверки. " + ", ".join(failed))
print("\nГотово. Тестов пройдено", total, "· Контрольный расчёт выполнен.")
print("Реальные модели Ollama и биржа не вызывались.")
