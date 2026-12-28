"""Проверки корпуса, поиска и обмена с отдельным тестовым сервером на loopback."""
import contextlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import json
from pathlib import Path
import tempfile
from threading import Thread
import unittest
from unittest.mock import patch
import sys
sys.dont_write_bytecode = True
if __package__:
    from . import lab, contexts
else:
    import lab, contexts


class TestServer(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        item = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.requests.append((self.path, item))
        if self.path == "/api/embed":
            # Имитация двух признаков. Это не языковая модель.
            vectors = [[3, 0] if "ждать синхронизацию" in text else [0, 4] for text in item["input"]]
            response = {"embeddings": vectors}
        elif self.path == "/api/generate":
            response = {"done": True, "response": json.dumps({"answer": "Пятнадцать минут.",
                        "evidence": [{"ref": "sync.md#1", "quote": "15 минут"}]})}
        else:
            self.send_error(404)
            return
        body = json.dumps(response).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class Checks(unittest.TestCase):
    def setUp(self):
        self.parts = lab.paragraphs(lab.HERE / "docs")
        self.bm = lab.Search(self.parts)
        self.hits = self.bm.retrieve(lab.EXAMPLE)

    def test_examples(self):
        self.assertEqual(len(self.parts), 19)
        self.assertEqual(self.hits[0][1].ref, "sync.md#1")
        self.assertEqual(self.bm.retrieve("Каков тариф брокера?"), [])
        self.assertEqual(self.bm.retrieve("Ошибка E-17")[0][1].ref, "trading.txt#1")
        self.assertEqual(self.bm.retrieve(lab.EXAMPLE, floor=50), [])

    def test_archive(self):
        full = lab.Search(lab.paragraphs(lab.HERE / "docs", archive=True))
        old, current = full.retrieve(lab.EXAMPLE, k=2)
        self.assertEqual((old[1].ref, current[1].ref), ("_archive/sync_old.md#1", "sync.md#1"))
        self.assertEqual((round(old[0], 5), round(current[0], 5)), (14.50729, 11.55554))

    def test_aggregation(self):
        cases = json.loads((lab.HERE / "cases.json").read_text(encoding="utf-8"))
        self.assertTrue(all(set(c["gold"]) <= {p.ref for p in self.parts} for c in cases))
        by_id = {c["id"]: c for c in cases}
        self.assertEqual(by_id["A1"]["q"], lab.EXAMPLE)
        self.assertEqual(self.bm.retrieve(by_id["A10"]["q"]), [])
        self.assertEqual(self.bm.retrieve("Разрешает ли роль «Обзор» подачу заявок для акций?")[0][1].ref, "roles.md#1")
        self.assertEqual([c["id"] for c in cases if not c["gold"] and self.bm.retrieve(c["q"], floor=4)], ["N3"])
        self.assertEqual([p.ref for _, p in self.bm.retrieve(by_id["A9"]["q"], k=2)],
                         ["ticket.md#1", "roles.md#1"])
        self.assertEqual(self.bm.retrieve(by_id["N2"]["q"])[0][1].ref, "feedback.md#1")
        with contextlib.redirect_stdout(io.StringIO()) as log:
            lab.evaluate(self.bm, cases, 3, 0)
        self.assertIn("Recall@3 = 0.900   MRR@3 = 0.850   Лишняя выдача = 3/4", log.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as log:
            lab.evaluate(self.bm, cases, 3, 4)
        self.assertIn("Recall@3 = 0.800   MRR@3 = 0.800   Лишняя выдача = 1/4", log.getvalue())

    def test_own_documents(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            (path / "text.txt").write_text("Один абзац", encoding="utf-8-sig")
            (path / "other.md").write_text("# Заголовок\n\nТекст\n\nКонец", encoding="utf-8")
            (path / ".skip.txt").write_text("скрытый", encoding="utf-8")
            self.assertEqual([p.body for p in lab.paragraphs(path)], ["Текст", "Конец", "Один абзац"])

    def test_refusal(self):
        self.assertEqual(lab.generate("Вопрос", [], "qwen2.5:3b"), "Недостаточно данных")
        with self.assertRaises(ValueError):
            lab.checked({"answer": "15", "evidence": []}, self.hits)
        self.assertEqual(lab.checked({"answer": "Недостаточно данных", "evidence": []}, self.hits),
                         "Недостаточно данных")
        for ref, quote in [("sync.md#1", "30 минут"), ("x", "15 минут")]:
            with self.assertRaises(ValueError):
                lab.checked({"answer":"15","evidence":[{"ref":ref,"quote":quote}]}, self.hits)

    def test_fragment_boundaries(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            (path / "text.txt").write_text("Комиссия 0,1%.\n \n \nТариф действует в мае.", encoding="utf-8")
            parts = lab.paragraphs(path)
            self.assertEqual([p.body for p in parts], ["Комиссия 0,1%.", "Тариф действует в мае."])
            self.assertEqual([p.ref for p in parts], ["text.txt#1", "text.txt#2"])
            (path / "text.txt").write_text("# Только заголовок", encoding="utf-8")
            with self.assertRaises(ValueError):
                lab.paragraphs(path)

    def test_custom_cases(self):
        base = dict(id="x", q=lab.EXAMPLE, gold=["sync.md#1"])
        for candidates in ([], [base, base], [dict(base, gold=["sync.md#10"])],
                           [dict(base, q="  ")], [dict(base, gold=["sync.md#1"]*2)]):
            with self.assertRaises(ValueError):
                lab.validate_cases(candidates, self.parts)
        with contextlib.redirect_stdout(io.StringIO()) as log:
            lab.evaluate(self.bm, [base], 3, 0)
        self.assertIn("Лишняя выдача = н/д", log.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as log:
            lab.evaluate(self.bm, [dict(base, gold=[])], 3, 0)
        self.assertIn("Recall@3 = н/д", log.getvalue())

    def test_bm25_by_hand(self):
        index = [i for i, p in enumerate(self.parts) if p.ref == "sync.md#1"][0]
        self.assertEqual(self.bm.bm.counts[index].total(), 23)
        self.assertEqual(self.bm.bm.avg, 280 / 19)
        self.assertAlmostEqual(self.hits[0][0], 13.917727253298171)
        terms = list(self.bm.bm.contributions(lab.EXAMPLE, index))
        self.assertEqual(dict((t, (tf, df)) for t, tf, df, _, _ in terms)["минут"], (1, 1))
        self.assertAlmostEqual(sum(row[-1] for row in terms), self.hits[0][0])

    def test_incomplete_retrieval(self):
        prompts = contexts.prompts()
        snapshots = [json.loads(p.removeprefix(lab.SYSTEM)) for p in prompts]
        self.assertEqual(len({s["question"] for s in snapshots}), 1)
        self.assertEqual([[p["ref"] for p in s["passages"]] for s in snapshots],
                         [[], ["ticket.md#1"], ["ticket.md#1","roles.md#1"]])
        self.assertTrue(all(set(s) == {"question", "passages"} for s in snapshots))
        self.assertTrue(all(set(p) == {"ref", "title", "body"} for s in snapshots for p in s["passages"]))
        cases = lab.decode_json((lab.HERE / "cases.json").read_text(encoding="utf-8"))
        with contextlib.redirect_stdout(io.StringIO()) as log:
            lab.evaluate(self.bm, cases, 1, 0)
        self.assertIn("Recall@1 = 0.750", log.getvalue())
        self.assertIn("Полное покрытие оснований = 0.700", log.getvalue())

    def test_schema_not_meaning(self):
        # Цитата настоящая, единица времени в выводе неверна. Это задача смысловой проверки.
        bad = {"answer":"15 часов", "evidence":[{"ref":"sync.md#1", "quote":"15 минут"}]}
        self.assertIn("15 часов", lab.checked(bad, self.hits))
        for text in ['{"answer": "неверно", "answer": "верно"}', '{"x": [NaN]}']:
            with self.assertRaises(ValueError):
                lab.decode_json(text)

    def test_rrf_distinct_before_rounding(self):
        result = lab.fuse([(1, 2), (.5, 1)], [(.96, 0), (.80, 1), (.60, 2)], 3)
        self.assertEqual([i for _, i in result], [2, 1, 0])
        self.assertAlmostEqual(result[0][0]-result[1][0], 2/(61*62*63))

    def test_numerics(self):
        for v in ([0, 0], ["text"], [float("nan")]):
            with self.assertRaises(ValueError):
                lab.unit(v)
        self.assertEqual(lab.unit([3,4]), [0.6,0.8])
        self.assertEqual(lab.fuse([(3, 1), (2, 0)], [(4, 0)], 2)[0][1], 0)
        with self.assertRaises(ValueError):
            lab.local_name("model:cloud")

    def test_http(self):
        with HTTPServer(("127.0.0.1", 0), TestServer) as http, patch.object(lab, "PORT", http.server_port):
            http.requests = []
            thread = Thread(target=http.serve_forever, daemon=True)
            thread.start()
            try:
                for mode in ("vector", "hybrid"):
                    search = lab.Search(self.parts, mode)
                    hits = search.retrieve(lab.EXAMPLE)
                    self.assertEqual(hits[0][1].ref, "sync.md#1")
                    self.assertIn("Пятнадцать минут", lab.generate(lab.EXAMPLE, hits, "qwen2.5:3b"))
                self.assertEqual(len(http.requests), 10)
                self.assertIs(http.requests[0][1]["truncate"], False)
                endpoint, item = http.requests[-1]
                self.assertEqual(endpoint, "/api/generate")
                self.assertIs(item["stream"], False)
                self.assertEqual(item["format"], lab.SCHEMA)
                self.assertEqual(json.loads(item["prompt"])["question"], lab.EXAMPLE)
                with self.assertRaises(ValueError):
                    lab.post("unknown", {})
            finally:
                http.shutdown()
                thread.join()


if __name__ == "__main__":
    unittest.main(verbosity=2)
