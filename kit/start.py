"""Пусковое меню практикума. Для самого меню достаточно Python 3.11+."""

from datetime import date
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
DEFAULT_DATE = "2025-04-01"

# Запускаемые скрипты и флаги фиксированы. Дата и путь к описанию — отдельные аргументы.
MENU = {
    "main": (
        "ИИ и анализ данных · практикум",
        (
            ("Проверить установку и выполнить тесты", "check.py"),
            ("Личный кабинет (ЛК)", "cabinet"),
            ("Данные · SQLite, SQL Server и обучение модели", "sql"),
            ("Мосбиржа · ставки риска USDRUBF", "market"),
            ("RAG · поиск и ответ по документам QUIK", "rag"),
            ("Агенты брокерской поддержки", "agents"),
        ),
    ),
    "cabinet": (
        "Личный кабинет · проверка интерфейса",
        (
            ("Учебный сервер и клиент", "basics/cabinet.py"),
            (
                "Проверить локальное описание OpenAPI",
                "basics/cabinet_read.py --spec ФАЙЛ",
            ),
            (
                "Прочитать одну тестовую заявку",
                "basics/cabinet_read.py --spec ФАЙЛ --live",
            ),
            ("Открыть сервер для работы из браузера", "basics/cabinet.py --serve"),
        ),
    ),
    "sql": (
        "База поручений · SQL",
        (
            ("Создать учебную базу", "data_labs/database.py --init"),
            ("Открыть консоль запросов", "data_labs/database.py --shell"),
            (
                "Проверить готовую сверку на семи снимках",
                "data_labs/withdrawals.py --file data_labs/solution.sql --verify",
            ),
            (
                "SQL Server · проверить соединение через SELECT 1",
                "data_labs/database.py --sqlserver",
            ),
            (
                "SQL Server · найти одну заявку в представлении",
                "data_labs/database.py --sqlserver --lookup",
            ),
            ("Обучить модель на счетах поставщиков", "data_labs/fit.py"),
        ),
    ),
    "market": (
        "Мосбиржа · информационно-статистический сервер (ИСС)",
        (
            ("Запросить ставку по дате", "data_labs/market.py --live --date ДАТА"),
            (
                "Запросить с дополнительным доверенным корнем НУЦ",
                "data_labs/market.py --live --moex-ca --date ДАТА",
            ),
            (
                "Прочитать локальную базу MOEX Risks",
                "data_labs/market.py --cache --date ДАТА",
            ),
            ("Показать адрес без подключения", "data_labs/market.py --url --date ДАТА"),
            ("Разобрать учебную выгрузку", "data_labs/usdrubf.py"),
        ),
    ),
    "rag": (
        "RAG · генерация с опорой на найденные документы",
        (
            ("Проверить обе модели", "rag/live.py --doctor"),
            ("Поиск по словам без моделей", "rag/live.py --search"),
            ("Отдельная копия документов и Qwen", "rag/live.py --lexical --workshop"),
            ("Гибридный поиск и ответ Qwen", "rag/live.py"),
            ("Четыре контрольных вопроса с генерацией", "rag/live.py --trial"),
            ("Проверить только Qwen", "rag/live.py --doctor --lexical"),
            (
                "Отдельная копия документов без моделей",
                "rag/live.py --workshop --search",
            ),
        ),
    ),
    "agents": (
        "Агенты · учебные обращения",
        (
            ("Сверка вывода по правилам", "agents/agent.py --case withdrawal"),
            ("Предложить действия вручную", "agents/agent.py --manual"),
            ("Доверить выбор действия Qwen", "agents/agent.py --ollama qwen2.5:3b"),
            ("Независимая перепроверка", "agents/workflow.py"),
            ("Проверка качества ответов", "agents/audit.py"),
            ("Остановиться при нехватке сведений", "agents/agent.py --case bank"),
            ("Проверить права в QUIK", "agents/agent.py --case access"),
            ("Запросить учебную ставку риска", "agents/agent.py --case risk"),
        ),
    ),
}


def scope(command):
    if command in MENU:
        return "выбор режима" if command in {"market", "cabinet", "sql"} else "локально"
    args = command.split()
    if "--live" in args or "--sqlserver" in args:
        return "сеть"
    if "--ollama" in args or (args[0] == "rag/live.py" and "--search" not in args):
        return "локально · Ollama"
    return "локально"


def display(section):
    title, items = MENU[section]
    print(f"\n{title}")
    if section == "main":
        print("Вводите только учебные данные. Установка программ не выполняется.")
        print("Сетевые запросы требуют отдельного выбора и подтверждения.")
    if section == "cabinet":
        print(
            "Для OpenAPI укажите свой доверенный локальный файл. Для YAML нужен PyYAML."
        )
    if section == "sql":
        print(
            "Пункты 4–5 требуют прав чтения в Windows, pyodbc и Microsoft ODBC Driver 18."
        )
        print("В консоли SQLite введите .demo для примера или .exit для выхода.")
    if section == "rag":
        print("В сеансе введите /ask A9 для примера и /exit для выхода.")
    if section in {"rag", "agents"}:
        print(
            "Для Qwen нужен локальный сервер Ollama с отключёнными облачными функциями."
        )
    for n, (name, command) in enumerate(items, 1):
        print(f"  {n}. {name} [{scope(command)}]")
        if command not in MENU:
            print(f"     python {command}")
    print("  0.", "Выход" if section == "main" else "Назад")


def select_date():
    while True:
        day = input(f"Дата ГГГГ-ММ-ДД, Enter для {DEFAULT_DATE} (0 — назад) > ").strip()
        if day == "0":
            return None
        if not day:
            return DEFAULT_DATE
        try:
            if date.fromisoformat(day).isoformat() == day:
                return day
        except ValueError:
            pass
        print("Проверьте дату и дефисы. Пример", DEFAULT_DATE)


def select_spec():
    while True:
        raw = input(
            "Путь к локальному OpenAPI (.json, .yaml или .yml), Enter — назад > "
        ).strip()
        if not raw:
            return None
        if len(raw) > 1 and raw[0] in {"'", '"'} and raw[-1] == raw[0]:
            raw = raw[1:-1]
        if "://" in raw or raw.replace("\\", "/").startswith("//"):
            print("Нужен локальный файл на диске.")
            continue
        file = ROOT / raw
        if file.suffix.lower() in {".json", ".yaml", ".yml"} and file.is_file():
            return str(file)
        print("Не удалось открыть файл. Проверьте путь и расширение.")


def launch(command):
    args = command.split()
    if ("ФАЙЛ" in args or "--sqlserver" in args) and not sys.stdin.isatty():
        print("Для этих настроек откройте интерактивный терминал.")
        return
    if "ДАТА" in args:
        day = select_date()
        if not day:
            return
        args[args.index("ДАТА")] = day
    print("\npython", *args, flush=True)
    if "ФАЙЛ" in args:
        spec = select_spec()
        if not spec:
            return
        args[args.index("ФАЙЛ")] = spec
    question = None
    if "--sqlserver" in args:
        question = "Подключиться к согласованному SQL Server только для чтения?"
    elif "--live" in args and "--spec" in args:
        question = "Запустить чтение одной заявки на разрешённом стенде ЛК?"
    elif "--live" in args:
        if "--moex-ca" in args:
            print(
                "Только в этом клиенте ИСС дополнительно используется корневой сертификат"
            )
            print(
                "Национального удостоверяющего центра (НУЦ). Хранилище Windows не меняется."
            )
        question = "Запросить данные по сети у iss.moex.com?"
    if question:
        if input(question + " [д/Н] > ").strip().lower() not in {"д", "да", "y", "yes"}:
            print("Запрос отменён.")
            return
    result = subprocess.run([sys.executable, "-B", "-X", "utf8", *args], cwd=ROOT)
    if result.returncode:
        print(
            f"\nКод завершения {result.returncode}. Проверьте сообщение программы выше."
        )
    else:
        print("\nПрограмма завершена.")
    input("Enter — вернуться в меню > ")


def main():
    if sys.version_info < (3, 11):
        sys.exit("Требуется Python 3.11 или новее.")
    section = "main"
    while True:
        try:
            display(section)
            pick = input("Номер > ").strip()
            if pick == "0":
                if section == "main":
                    break
                section = "main"
                continue
            options = MENU[section][1]
            if pick not in {str(n) for n in range(1, len(options) + 1)}:
                print("Введите номер из меню.")
                continue
            _, command = options[int(pick) - 1]
            if command in MENU:
                section = command
            else:
                launch(command)
        except KeyboardInterrupt:
            print("\nПрервано. Для выхода выберите 0.")
        except EOFError:
            break
        except OSError as error:
            print("Не удалось запустить программу.", error)


if __name__ == "__main__":
    main()
