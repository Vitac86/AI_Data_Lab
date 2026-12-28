"""Тесты вызывают локальный HTTP, SQLite и поиск по документам. Сервер модели замещён."""

from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing
import sqlite3
import json
import subprocess
import sys
import unittest
from unittest.mock import patch

import agent
import audit
import tools
import workflow


def replay(*calls):
    raw = iter(agent.compact({"tool": t, "key": k}) for t, k in calls)
    return lambda prompt: next(raw)


class AgentChecks(unittest.TestCase):
    def test_withdrawal(self):
        events = []
        status, text, obs = agent.investigate("withdrawal", emit=events.append)
        self.assertEqual(status, "draft")
        self.assertEqual(obs["cabinet"]["status"], 200)
        self.assertEqual(obs["ledger"]["entry_ids"], [11, 12])
        self.assertIn("4000 ₽", text)
        self.assertEqual(
            [x["event"] for x in events],
            ["start", "call", "observation", "call", "observation", "stop"],
        )
        self.assertEqual(agent.investigate("bank")[0], "handoff")

    def test_alternative_order(self):
        self.assertEqual(
            agent.investigate(
                "withdrawal", replay(("ledger", "LK-1042"), ("cabinet", "LK-1042"))
            )[0],
            "draft",
        )

    def test_partial_order(self):
        self.assertEqual(
            agent.investigate("access", replay(("permissions", "Обзор")))[0], "blocked"
        )
        self.assertEqual(
            agent.investigate(
                "access", replay(("ticket", "Z-42"), ("permissions", "Торги"))
            )[0],
            "blocked",
        )
        status, _, got = agent.investigate("access")
        self.assertEqual(status, "draft")
        self.assertIs(got["permissions"]["can_submit"], False)
        self.assertEqual(got["ticket"]["source"], "ticket.md#1")

    def test_replay_local_pages(self):
        pages = json.loads(tools.usdrubf.FIXTURE.read_text(encoding="utf-8"))[
            "rclimits"
        ]
        pages["0"]["rclimits"]["data"][0][-1] = 0.17125
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for offset, content in pages.items():
                (root / f"rclimits-2025-04-03-{offset}.json").write_text(
                    json.dumps(content), encoding="utf-8"
                )
            with patch(
                "data_labs.market.connection", side_effect=AssertionError("network")
            ):
                events = []
                status, _, memo = agent.investigate(
                    "risk", emit=events.append, replay=root
                )
                self.assertEqual(status, "draft")
                self.assertEqual(memo["rate"]["mr1_pct"], "17.125")
                self.assertNotIn(str(root), agent.compact(events))
                self.assertIn("ИСС", memo["rate"]["source"])
                (root / "rclimits-2025-04-03-2.json").unlink()
                with self.assertRaises(FileNotFoundError):
                    agent.investigate("risk", replay=root)
                with self.assertRaises(ValueError):
                    agent.investigate("risk", replay=root, cache=root)
                with self.assertRaises(ValueError):
                    agent.investigate("access", replay=root)

    def test_risk(self):
        self.assertEqual(agent.investigate("risk")[2]["rate"]["mr1_pct"], "15")
        self.assertEqual(
            agent.investigate("risk", replay(("rate", "USDRUBF|M|12:00")))[0], "blocked"
        )

    def test_no_call(self):
        with patch.dict(agent.TOOLS, ledger=lambda k: self.fail("Неверный вызов")):
            for raw in [
                '{"tool":"ledger","key":"LK-1043"}',
                '{"tool":"ledger","key":"LK-1042","note":"test"}',
                '{"tool":"ledger","key":true}',
                '{"tool":"ledger","key":"LK-1042","key":"LK-1042"}',
                '{"tool":"post","key":"LK-1042"}',
                "[]",
                "NaN",
                "x" * 2048,
            ]:
                with self.subTest(raw=raw[:40]):
                    self.assertEqual(
                        agent.investigate("withdrawal", lambda p: raw)[0], "blocked"
                    )

    def test_stopping(self):
        self.assertEqual(agent.investigate("withdrawal", budget=1)[0], "handoff")
        self.assertEqual(
            agent.investigate("withdrawal", replay(("handoff", "")))[0], "handoff"
        )
        self.assertEqual(
            agent.investigate(
                "withdrawal", replay(("ledger", "LK-1042"), ("ledger", "LK-1042"))
            )[0],
            "blocked",
        )
        with patch.dict(agent.TOOLS, cabinet=lambda key: {"registered_rub": 15000}):
            self.assertEqual(agent.investigate("withdrawal")[0], "handoff")

    def test_model(self):
        with patch.object(tools.rag, "post") as client:
            client.return_value = {
                "done": True,
                "message": {"content": '{"tool":"rate","key":"USDRUBF|H|12:00"}'},
            }
            status, _, _ = agent.investigate(
                "risk", lambda p: agent.model_text("qwen2.5:3b", p, agent.SHAPE)
            )
            self.assertEqual(status, "draft")
            self.assertEqual(client.call_args.args[0], "chat")
            self.assertEqual(client.call_args.args[1]["format"], agent.SHAPE)
            client.return_value["done_reason"] = "length"
            with self.assertRaises(ValueError):
                agent.model_text("qwen2.5:3b", "test", agent.SHAPE)
            with self.assertRaises(ValueError):
                agent.model_text("x:cloud", "test", agent.SHAPE)

    def test_no_overwrite(self):
        with TemporaryDirectory() as folder:
            log = Path(folder) / "проверка.jsonl"
            cmd = [
                sys.executable,
                "-B",
                "-X",
                "utf8",
                str(Path(agent.__file__)),
                "--case",
                "risk",
                "--log",
                str(log),
            ]
            result = subprocess.run(cmd, capture_output=True)
            self.assertEqual(result.returncode, 0)
            original = log.read_bytes()
            self.assertEqual(
                tools.rag.decode_json(original.splitlines()[-1])["status"], "draft"
            )
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            self.assertEqual(log.read_bytes(), original)


class CacheChecks(unittest.TestCase):
    def setUp(self):
        self.path = (
            Path(self.enterContext(TemporaryDirectory())) / "Скрытый путь к кэшу.sqlite"
        )
        with closing(sqlite3.connect(self.path)) as db:
            db.execute(
                "CREATE TABLE rates(session TEXT, asset TEXT, level TEXT, updated TEXT, ppm INTEGER)"
            )

    def prepare(self, rows):
        with closing(sqlite3.connect(self.path)) as db:
            db.executemany("INSERT INTO rates VALUES(?,?,?,?,?)", rows)
            db.commit()

    def test_empty_and_missing(self):
        command = [
            sys.executable,
            "-B",
            "-X",
            "utf8",
            agent.__file__,
            "--case",
            "risk",
            "--cache",
            str(self.path),
        ]
        result = subprocess.run(command, capture_output=True, encoding="utf-8")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Нет записей", result.stderr)
        self.assertIn('"status":"technical"', result.stdout)
        self.assertNotIn("mr1_pct", result.stdout)
        self.path.unlink()
        with self.assertRaisesRegex(ValueError, "Кэш не найден"):
            agent.investigate("risk", cache=self.path)
        self.assertFalse(self.path.exists())
        with self.assertRaisesRegex(ValueError, "--case risk"):
            agent.investigate("withdrawal", cache=self.path)

    def test_last_before_cutoff(self):
        self.prepare(
            [
                ("2025-04-03", "USDRUBTOM", "H", "2025-04-03 09:15:00", 125500),
                ("2025-04-03", "USDRUBTOM", "M", "2025-04-03 11:55:00", 220000),
                ("2025-04-03", "EURRUBTOM", "H", "2025-04-03 11:59:00", 180000),
                ("2025-04-03", "USDRUBTOM", "H", "2025-04-03 12:00:01", 199000),
            ]
        )
        before = self.path.read_bytes()
        events = []
        with patch.object(tools.rag, "post") as model:
            model.return_value = {
                "done": True,
                "message": {"content": '{"tool":"rate","key":"USDRUBF|H|12:00"}'},
            }
            status, text, seen = agent.investigate(
                "risk",
                lambda p: agent.model_text("qwen2.5:3b", p, agent.SHAPE),
                events.append,
                cache=self.path,
            )
            model.assert_called_once()
            self.assertNotIn(self.path.name, str(model.call_args))
            self.assertNotIn("12.55", str(model.call_args))
        self.assertNotIn(self.path.name, str(events))
        self.assertEqual(status, "draft")
        self.assertEqual(seen["rate"]["mr1_pct"], "12.55")
        self.assertIn("MOEX Risks", text)
        self.assertEqual(before, self.path.read_bytes())

    def test_boundary_and_scope(self):
        self.prepare(
            [
                ("2025-04-03", "USDRUBTOM", "H", "2025-04-03 11:59:00", 131000),
                ("2025-04-03", "USDRUBTOM", "H", "2025-04-03 12:00:00", 145000),
            ]
        )
        observation = agent.investigate("risk", cache=self.path)[2]["rate"]
        self.assertEqual(observation["time"], "2025-04-03 12:00:00")
        self.assertEqual(observation["mr1_pct"], "14.5")
        self.assertEqual(agent.investigate("risk")[2]["rate"]["mr1_pct"], "15")
        attempted = (
            lambda p: '{"tool":"rate","key":"USDRUBF|H|12:00","cache":"other.sqlite"}'
        )
        self.assertEqual(
            agent.investigate("risk", attempted, cache=self.path)[0], "blocked"
        )


class WorkflowChecks(unittest.TestCase):
    def test_handoff(self):
        self.assertEqual(workflow.run()["status"], "draft")
        for fault, expected in [
            ("duplicate", ["paid", "ids"]),
            ("identity", ["ids"]),
            ("amount", ["requested"]),
        ]:
            report = workflow.run(fault)
            self.assertEqual(report["status"], "handoff")
            self.assertEqual(report["differences"], expected)
            self.assertEqual(
                report["control"], {"requested": 10000, "paid": 6000, "ids": [11, 12]}
            )

    def test_reviewer(self):
        raw = '{"requested":10000,"paid":3000,"ids":[11]}'
        second, control = workflow.reviewer(lambda p: raw)
        self.assertEqual(workflow.compare(second, second, control)["status"], "handoff")
        with self.assertRaises(ValueError):
            workflow.reviewer(lambda p: raw.replace("3000", "true"))


class AuditChecks(unittest.TestCase):
    def test_losses(self):
        a, b = [audit.score(v) for v in audit.SAMPLES.values()]
        self.assertEqual((a["wrong"], a["miss"], a["loss"]), (3, 0, 15))
        self.assertEqual((b["wrong"], b["miss"], b["loss"]), (0, 2, 2))
        self.assertEqual((a["coverage"], a["risk"]), (0.75, 1 / 3))
        self.assertEqual((b["coverage"], b["risk"]), (5 / 12, 0))
        self.assertEqual(audit.score(audit.KEY)["loss"], 0)
        abstain = audit.score([None] * 12)
        self.assertEqual(
            (abstain["coverage"], abstain["risk"], abstain["miss"]), (0, None, 7)
        )

    def test_invalid(self):
        for invalid in ([None], [None] * 13, [True] * 12, ["null"] * 12, ["50.0"] * 12):
            with self.assertRaises(ValueError):
                audit.score(invalid)
        for bad in (float("inf"), -1, True):
            with self.assertRaises(ValueError):
                audit.score(audit.KEY, bad)
        with self.assertRaises(ValueError):
            audit.answers('{"answers":[],"answers":[]}')

    def test_prompt(self):
        p = audit.prompt()
        self.assertIn("ticket.md#1", p)
        self.assertIn("GET /lab/withdrawals", p)
        self.assertIn("rclimits", p)
        self.assertNotIn(agent.compact(audit.KEY), p)
        self.assertFalse(any(agent.compact(v) in p for v in audit.SAMPLES.values()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
