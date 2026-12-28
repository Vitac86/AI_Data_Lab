"""Verify the archive, student kit, and CLI examples without external services."""

import ast, json, subprocess, sys, tempfile, zipfile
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
    ar.extractall(Path(work.name) / "Проверка курса")
    print(len(ar.infolist()), "entries.")
    P = Path(work.name) / "Проверка курса/AI_Data_Lab"
    C = json.loads((P / "library/chapters.json").read_text(encoding="utf-8"))
    assert len(C) == 12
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
        assert (
            c["seminar"] in doc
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


print(call("check.py"))
for args in [
    ["basics/lab.py", "facts", "ДН?Д?Н"],
    ["basics/lab.py", "prompt", "holdout", "A"],
    ["basics/lab.py", "check", "A", "basics/expected_A.json"],
    ["data_labs/orders.py", "--verify", "--file", "data_labs/solution.sql"],
    ["data_labs/delivery.py", "--weight", "0.7"],
    ["data_labs/iss.py"],
    ["rag/lab.py", "--eval"],
    ["rag/lab.py", "--prompt", "--docs", "project/rules", "-q", "Какая загрузка зала?"],
    ["agents/rooms.py", "--people", "13"],
    ["agents/workflow.py"],
    ["agents/audit.py"],
    ["agents/review.py", "--all"],
    ["project/compare.py", "--demo"],
    ["rag/contexts.py", "--variant", "3"],
    ["rag/lab.py", "--explain"],
]:
    print(" ".join(args), call(*args)[:40])
print("All offline checks passed")

work.cleanup()
