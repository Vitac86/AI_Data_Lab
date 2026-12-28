"""Проверки сеанса. HTTP-сервер ниже имитирует протокол, весов моделей в тесте нет."""

from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

if __package__:
    from . import live, lab
else:
    import live, lab


class Stub(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def emit(self, obj):
        raw = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        self.server.sent.append((self.path, None))
        if self.path == "/api/tags":
            self.emit(
                {
                    "models": [
                        {"name": m, "size": 1, "digest": "v1"}
                        for m in ["qwen2.5:3b", "bge-m3:latest"]
                    ]
                }
            )
        else:
            self.send_error(404)

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.sent.append((self.path, data))
        if self.path == "/api/show":
            self.emit(
                {
                    "model_info": {"arch": "test"},
                    "capabilities": [
                        "embedding" if data["model"] == "bge-m3" else "completion"
                    ],
                }
            )
        elif self.path == "/api/embed":
            # Числа для проверки обмена. Осмысленные векторы здесь не вычисляются.
            self.emit(
                {
                    "embeddings": [
                        [int("синхронизацию" in text), 1] for text in data["input"]
                    ]
                }
            )
        elif self.path == "/api/generate":
            if "format" not in data:
                self.emit({"response": "Да", "done": True})
                return
            question = json.loads(data["prompt"])["question"]
            obj = {"answer": "Недостаточно данных", "evidence": []}
            if question == lab.EXAMPLE:
                obj = {
                    "answer": "15 минут",
                    "evidence": [{"ref": "sync.md#1", "quote": "15 минут"}],
                }
            self.emit(
                {"response": json.dumps(obj), "done": True, "done_reason": "stop"}
            )
        else:
            self.send_error(404)


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.out = self.enterContext(redirect_stdout(io.StringIO()))

    def run_cli(self, *args):
        with patch.object(sys, "argv", ["live.py", *args]):
            live.main()

    def test_protocol(self):
        with HTTPServer(("127.0.0.1", 0), Stub) as server, patch.object(
            lab, "PORT", server.server_port
        ):
            server.sent = []
            thread = Thread(target=server.serve_forever, args=(0.05,), daemon=True)
            thread.start()
            try:
                self.run_cli("--doctor")
                self.assertEqual(
                    [path for path, _ in server.sent],
                    [
                        "/api/tags",
                        "/api/show",
                        "/api/show",
                        "/api/embed",
                        "/api/generate",
                    ],
                )
                server.sent.clear()
                log = self.root / "опыт 1.jsonl"
                self.run_cli("--trial", "--log", str(log))
                rows = [
                    json.loads(line)
                    for line in log.read_text(encoding="utf-8").splitlines()
                ]
                self.assertEqual([r["id"] for r in rows], list(live.TRIAL))
                self.assertEqual(
                    [r["status"] for r in rows],
                    ["cited", "abstain", "abstain", "abstain"],
                )
                prompts = [
                    json.loads(d["prompt"])
                    for path, d in server.sent
                    if path == "/api/generate"
                ]
                self.assertEqual(len(prompts), 4)
                for item in prompts:
                    self.assertEqual(set(item), {"question", "passages"})
                    self.assertTrue(
                        all(
                            set(p) == {"title", "body", "ref"} for p in item["passages"]
                        )
                    )
                with self.assertRaises(FileExistsError):
                    self.run_cli("--trial", "--log", str(log))
            finally:
                server.shutdown()
                thread.join()

    def test_search_and_own_file(self):
        # Копия не содержит ни архива, ни разметки. Повторный запуск сохраняет изменения.
        root = self.root / "проверка поиска"
        q = "Куда направить сверку R-85?"
        with patch.object(
            lab,
            "request",
            side_effect=AssertionError("Поиск по словам не требует HTTP"),
        ):
            live.prepare(root)
            baseline = live.index(root, "search")
            self.assertEqual(live.ask(baseline, q, 1, "search")["status"], "empty")
            self.assertFalse(
                (root / "_archive").exists() or (root / "cases.json").exists()
            )
            doc = root / "route.md"
            doc.write_text(
                "# Сверка\n\nСверку R-85 нужно направить в отдел расчётов.",
                encoding="utf-8",
            )
            (root / "standards.json").write_text('{"answer": "R-85"}')
            live.prepare(root)
            self.assertEqual(baseline.retrieve(q), [])
            updated = live.index(root, "search")
            r = live.ask(updated, q, 2, "search")
            self.assertEqual(r["status"], "search")
            self.assertEqual([h["ref"] for h in r["hits"]], ["route.md#1"])
            self.assertEqual(len(updated.chunks), 20)
            self.assertEqual(len(lab.paragraphs(live.SOURCE)), 19)

    def test_terminal(self):
        with patch(
            "builtins.input",
            side_effect=["/ask A1", "/k 2", "/ask A9", "/reload", "/exit"],
        ):
            self.run_cli("--search", "-k", "1")
        report = self.out.getvalue()
        self.assertIn("ticket.md#1", report)
        self.assertIn("roles.md#1", report)
        self.assertEqual(report.count("Поиск готов."), 2)

    def test_aliases_and_absence(self):
        row = {"name": "qwen2.5:3b", "size": 1, "digest": "test"}
        with patch.object(
            lab, "request", side_effect=[{"models": [row]}, {"remote_host": "external"}]
        ):
            with self.assertRaisesRegex(ValueError, "удалённый"):
                live.models("bm25")
        with patch.object(lab, "request", return_value={"models": []}) as req:
            with self.assertRaisesRegex(ValueError, "pull qwen"):
                live.models("hybrid")
            req.assert_called_once_with("tags")
        with patch.object(
            lab,
            "request",
            side_effect=[
                {"models": [row]},
                {"model_info": {"a": 1}, "capabilities": ["embedding"]},
            ],
        ):
            with self.assertRaisesRegex(ValueError, "функции"):
                live.models("bm25")
        with self.assertRaises(ValueError):
            live.prepare(self.root)

    def test_distinct_outcomes(self):
        idx = live.index(live.SOURCE, "bm25")
        with patch.object(
            lab,
            "generate_text",
            side_effect=[
                '{"answer":"15 минут","evidence":[]}',
                ValueError("нет сервера"),
            ],
        ):
            self.assertEqual(live.ask(idx, lab.EXAMPLE, 1, "bm25")["status"], "invalid")
            self.assertEqual(live.ask(idx, lab.EXAMPLE, 1, "bm25")["status"], "error")
        with patch.object(
            lab,
            "post",
            return_value={"done_reason": "length", "response": "текст", "done": True},
        ):
            self.assertEqual(live.ask(idx, lab.EXAMPLE, 1, "bm25")["status"], "error")


if __name__ == "__main__":
    unittest.main(verbosity=2)
