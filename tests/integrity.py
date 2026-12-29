"""Verify the archive, student kit, and CLI examples without external services."""

import ast, json, re, subprocess, sys, tempfile, zipfile
from pathlib import Path

base = Path(__file__).resolve().parents[1]
out = base / "output"
work = tempfile.TemporaryDirectory()

with zipfile.ZipFile(out / "AI_Data_Lab.zip") as ar:
    assert not ar.testzip()
    assert (
        ar.read("AI_Data_Lab/AI_Data_Lab.html")
        == (out / "AI_Data_Lab.html").read_bytes()
    )
    expected = (base / "content/kit-files.txt").read_text(encoding="utf-8").splitlines()
    for rel in expected:
        assert ar.read("AI_Data_Lab/" + rel).decode("utf-8") == (
            base / "kit" / rel
        ).read_text(encoding="utf-8-sig"), rel
    # Include the HTML widget templates and every Markdown / CLI copy of the lessons.
    obsolete = re.compile(
        r"\b(?:музе[яеюйив]\w*|билет\w*|достав[ко]\w*|конференци\w*(?!\w| по машинному обучению))\b"
        r"|museum\.sql|(?:orders|delivery|rooms)\.py|deliveries\.csv|reservation_[AB]\.txt"
        r"|(?:pickup(?:_old)?|locker|repair|observations)\.(?:md|txt|csv)\b",
        re.IGNORECASE,
    )
    for name in ar.namelist():
        assert not obsolete.search(name), name
        if Path(name).suffix in {
            ".md",
            ".txt",
            ".json",
            ".html",
            ".sql",
            ".py",
            ".csv",
        }:
            match = obsolete.search(ar.read(name).decode("utf-8"))
            assert not match, (name, match.group(0))
    ar.extractall(Path(work.name) / "Проверка курса")
    print(len(ar.infolist()), "entries.")
    P = Path(work.name) / "Проверка курса/AI_Data_Lab"
    C = json.loads((P / "library/chapters.json").read_text(encoding="utf-8"))
    assert len(C) == 12
    assert len({study["title"] for c in C for study in c["studies"]}) == 24
    page = (P / "AI_Data_Lab.html").read_text(encoding="utf-8")
    payload = json.loads(page.split('id="payload">', 1)[1].split("</script>", 1)[0])
    introduction = (P / "library/00-intro.md").read_text(encoding="utf-8")
    assert len(payload["intro"]) == 6
    for lesson in payload["intro"]:
        assert lesson["title"] in introduction
        assert lesson["before"] and lesson["after"] and len(lesson["quiz"]) == 2
        for question, options, correct, reason in lesson["quiz"]:
            assert question in introduction and reason in introduction
            assert len(set(options)) == 3 and 0 <= correct < len(options)
    assert len(payload["aliases"]) == len(payload["gloss"]) >= 242
    assert all(payload["aliases"][t] and d for _, t, d in payload["gloss"])
    guide = (P / "ABBREVIATIONS.md").read_text(encoding="utf-8")
    assert guide == payload["files"]["ABBREVIATIONS.md"]
    codes = set()
    for _, title, explanation in payload["gloss"]:
        if title in payload["abbreviations"]:
            code, expansion = payload["abbreviations"][title]
            assert code in payload["aliases"][title] and code not in codes
            assert explanation.startswith(expansion + ". ") and explanation in guide
            codes.add(code)
    assert (
        set(
            "TP FP FN TN FPR F1 ЛК QORT QUIK USDRUBF ASSETCODE MR1 НКЦ КПУР КСУР ГО LLM HTTP JSON ID EDA CSV SQL ISS RAG BM25 MRR RRF IDF MCP DAG MAST".split()
        )
        <= codes
    )
    for full in ["True Positive", "False Positive", "False Negative", "True Negative"]:
        assert full in C[1]["theory"]
    assert len(payload["chatSteps"]) == len(C) and all(payload["chatSteps"])
    assert "CHAT.md" in expected
    assert sum(c["hours"] for c in C) == 42
    print(
        "Lecture words", sum(len((c["theory"] + " " + c["seminar"]).split()) for c in C)
    )
    print("Quiz sizes", set(len(q["options"]) for c in C for q in c["quiz"]))
    print("Refs distinct", len(set(r["url"] for c in C for r in c["refs"])))
    for f in P.rglob("*.py"):
        ast.parse(f.read_text(encoding="utf-8"), feature_version=(3, 11))
    for c in C:
        print(c["id"], c["seminarTitle"])
        doc = (P / f"library/{c['id']:02}.md").read_text(encoding="utf-8")
        assert len(c["studies"]) == 2 and 1 <= c["readFrom"] <= len(c["refs"])
        for task in c["studies"]:
            assert all(
                task[k] and task[k] in doc for k in ("task", "solution", "title")
            )
        assert [x["title"] for x in c["studies"]] == [
            x["title"] for x in payload["ch"][c["id"] - 1]["studies"]
        ]
        assert (
            c["seminar"] in doc
            and all(c["practice"][k] in doc for k in ("heading", "task", "solution"))
            and c["practice"] == payload["ch"][c["id"] - 1]["practice"]
            and c["problem"]["solution"] in doc
            and c["problem"]["q"] in doc
        )


def call(*args, code=0):
    proc = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", *args],
        cwd=P,
        capture_output=True,
        encoding="utf-8",
    )
    assert proc.returncode == code, (args, proc.stderr)
    return proc.stdout


def verify_first_lab():
    content = base / "content"
    source = json.loads((content / "basics_chapters.json").read_text(encoding="utf-8"))[
        0
    ]
    problem = json.loads((content / "problems.json").read_text(encoding="utf-8"))[0]
    prompt = (P / "basics/facts_A.txt").read_text(encoding="utf-8").strip()
    rule = (P / "basics/rule_B.txt").read_text(encoding="utf-8").strip()
    rendered = payload["ch"][0]
    assert prompt and rule
    for chapter in (source, C[0], rendered):
        assert chapter["id"] == 1 and chapter["prompt"].strip() == prompt
    assert rule in source["lab"] and rule in C[0]["lab"]
    assert C[0]["problem"] == rendered["problem"] == problem
    assert source["answer"] == C[0]["answer"]
    key = re.findall(r"^(\d+)\. \*\*([ДН?])\*\*\.", source["answer"], re.MULTILINE)
    assert [int(i) for i, _ in key] == list(range(1, 7)), key
    score = call("basics/lab.py", "facts", "".join(label for _, label in key))
    assert "Совпало 6 из 6." in score, score
    assert "K08" in prompt and "D-12" in prompt and "62,5" in source["answer"]
    assert C[1]["prompt"].strip() == call("basics/lab.py", "prompt", "dev", "A").strip()
    assert call("basics/lab.py", "triage", "ДД?").startswith("0 ")
    assert call("basics/lab.py", "triage", "ДДД").startswith("1 ")
    comparison = call("data_labs/access.py", "--compare")
    assert "Z-43 | futures | D-21 | 0 | D-21 | 1 | granted" in comparison
    assert "Пар ключей 7 · требуют проверки 5" in comparison


def verify_broker_lab():
    # Execute the snippets in the actual exercise, independently of the Python tests.
    source = C[4]
    assert source["id"] == payload["ch"][4]["id"] == 5
    for target in [source, payload["ch"][4]]:
        assert "LK-1042" in target["lab"]
        assert "n_orders" in target["prompt"]
    for path in [
        "data_labs/broker.sql",
        "data_labs/withdrawals.py",
        "data_labs/candidate.sql",
        "data_labs/solution.sql",
    ]:
        assert path in source["lab"] and path in payload["files"], path
    assert "broker.sql" in payload["chatSteps"][4]

    def run_sql(query):
        (P / "mine.sql").write_text(query, encoding="utf-8")
        return call("data_labs/withdrawals.py", "--file", "mine.sql").splitlines()[1:]

    console_queries, diagnostic, split = re.findall(
        r"```sql\n(.*?)\n```", source["lab"], re.S
    )
    order, states, entries = [run_sql(sql) for sql in console_queries.splitlines()]
    assert order == ["1 | 'LK-1042' | 10000"]
    assert states == ["1 | 'accepted'", "2 | 'processing'"]
    assert entries == [
        "11 | 'withdrawal' | 'posted' | 3000",
        "12 | 'withdrawal' | 'posted' | 3000",
    ]
    assert run_sql(diagnostic) == [
        "1 | 4 | 2 | 2",
        "2 | 2 | 2 | 1",
        "3 | 1 | 1 | 0",
        "4 | 1 | 1 | 0",
        "5 | 1 | 1 | 0",
    ]
    assert (
        run_sql(diagnostic.replace("LEFT JOIN entries p", split))[1] == "2 | 4 | 2 | 2"
    )
    (independent,) = re.findall(r"```sql\n(.*?)\n```", source["answer"], re.S)
    assert run_sql(independent) == ["4 | 23000 | 10000"]
    assert "5 | 65000 | 20000 | 45000" in call("data_labs/withdrawals.py")
    candidate = payload["files"]["data_labs/candidate.sql"]
    assert run_sql(candidate.replace("LEFT JOIN entries p", split)) == [
        "5 | 73000 | 20000 | 53000"
    ]
    report = call(
        "data_labs/withdrawals.py", "--verify", "--file", "data_labs/solution.sql"
    )
    assert report.count("[OK]") == 7 and "4 | 23000 | 10000 | 13000" in report
    print("Withdrawals: verified lesson SQL and all seven scenarios.")


def verify_shift():
    # Cross-check the exercise handoff using the student's archived files.
    import sqlite3
    from contextlib import closing

    assert C[2]["prompt"].strip() == call("basics/lab.py", "extract", "A").strip()
    run = call("basics/cabinet.py")
    assert re.findall(r"^HTTP (\d+)", run, re.M) == [
        "422",
        "422",
        "422",
        "200",
        "200",
        "200",
    ]
    snapshot = json.loads(run.strip().splitlines()[-1].removeprefix("HTTP 200 "))
    a, b = [json.loads(payload["files"][f"basics/expected_{k}.json"]) for k in "AB"]
    assert all(
        snapshot[k] == a[k] for k in ("amount_rub", "request_id", "submitted_on")
    )
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(payload["files"]["data_labs/broker.sql"])
        first, second = [
            db.execute(
                "SELECT amount FROM orders WHERE external_id=?", (r["request_id"],)
            ).fetchone()[0]
            for r in [a, b]
        ]
        assert first == a["amount_rub"] == 10000 and b["amount_rub"] - second == 3500
    assert "15 %" in call("data_labs/usdrubf.py")
    assert "16 %" in call("data_labs/usdrubf.py", "--at", "12:30")
    assert "18 %" in call("data_labs/usdrubf.py", "--level", "M")
    assert "sync_old.md#1" in call("project/desk.py", "6", "A")
    assert "sync.md#1" in call("project/desk.py", "6", "B")
    assert "проведено по выводу 6000" in call("project/desk.py", "4", "B")
    print("Student archive: verified linked cases, rate selection and retrieval.")


verify_shift()

verify_first_lab()
verify_broker_lab()
# Upgrading by overlaying the archive can silently change BM25 scores.
extra = P / "rag/docs/extra.md"
with extra.open("x", encoding="utf-8") as handle:
    handle.write("Дополнительная запись об отчёте брокера.")
mixed = subprocess.run(
    [sys.executable, "-B", "-X", "utf8", "rag/lab.py"],
    cwd=P,
    capture_output=True,
    encoding="utf-8",
    check=True,
)
assert "20 абзацев вместо 19" in mixed.stderr and "отдельную папку" in mixed.stderr
extra.unlink()
print(call("check.py"))
for args in [
    ["basics/lab.py", "prompt", "holdout", "A"],
    ["basics/lab.py", "check", "A", "basics/expected_A.json"],
    ["data_labs/access.py", "--weight", "0.7"],
    ["data_labs/iss.py"],
    ["rag/lab.py", "--eval"],
    [
        "rag/lab.py",
        "--prompt",
        "--docs",
        "project/rules",
        "-q",
        "Как рассчитывают долю использования лимита и порог рассмотрения?",
    ],
    ["data_labs/access.py", "--compare"],
    ["basics/cabinet_read.py", "--spec", "basics/openapi.json"],
    ["data_labs/database.py", "--init"],
    ["data_labs/database.py", "--order", "LK-1042"],
    ["data_labs/database.py", "--file", "data_labs/solution.sql"],
    ["data_labs/fit.py", "--steps", "1"],
    ["data_labs/market.py", "--date", "2025-04-01", "--url"],
    ["agents/agent.py", "--case", "withdrawal"],
    ["agents/workflow.py"],
    ["agents/audit.py"],
    ["agents/workflow.py", "--fault", "duplicate"],
    ["project/compare.py", "--demo"],
    ["rag/contexts.py", "--variant", "3"],
    ["rag/lab.py", "--explain"],
]:
    print(" ".join(args), call(*args)[:40])
print("All offline checks passed")

work.cleanup()
