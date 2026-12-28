"""Тесты соединений без внешнего сервера, секретов и доступа к рабочим данным."""

from contextlib import closing, redirect_stdout
from datetime import date
from decimal import Decimal
from io import StringIO
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch, MagicMock
from urllib.parse import urlsplit, parse_qs

from basics import cabinet_read as lk
from data_labs import market, database

ROOT = Path(__file__).resolve().parent


class Connections(unittest.TestCase):
    def setUp(self):
        self.folder = (
            Path(self.enterContext(tempfile.TemporaryDirectory())) / "Рабочие файлы"
        )
        self.folder.mkdir()
        self.db = self.folder / "sample.sqlite"
        self.day = date(2025, 4, 3)
        self.at = market.risk.clock("12:00")
        self.enterContext(redirect_stdout(StringIO()))

    def test_sqlite(self):
        database.initialize(self.db)
        with self.assertRaises(FileExistsError):
            database.initialize(self.db)
        self.assertEqual(
            database.execute(self.db, database.SAMPLE, ("LK-1042",))[1],
            [("LK-1042", 10000, 6000)],
        )
        self.assertEqual(
            database.execute(self.db, database.SAMPLE, ("LK-1043",))[1],
            [("LK-1043", 4000, 4000)],
        )
        with self.assertRaises(sqlite3.Error):
            database.execute(self.db, "DELETE FROM orders")

    def test_odbc(self):
        with self.assertRaises(ValueError):
            database.connection_string("test;other", "base")
        with self.assertRaises(ValueError):
            database.lookup("bad view")
        self.assertIn("external_id=?", database.lookup("lab.orders"))
        driver = MagicMock()
        con = driver.connect.return_value
        cur = con.cursor.return_value
        cur.execute.return_value.fetchone.return_value = (1,)
        cur.execute.return_value.fetchmany.return_value = [("done", 10, 10)]
        with patch.dict("sys.modules", {"pyodbc": driver}), patch(
            "builtins.input", side_effect=["lab", "report", "lab.views", "ABC"]
        ):
            database.server(True)
        self.assertIn("TrustServerCertificate=no", driver.connect.call_args.args[0])
        cur.execute.assert_called_with(database.lookup("lab.views"), "ABC")
        con.rollback.assert_called_once()
        con.close.assert_called_once()

    def test_spec(self):
        spec = lk.load_spec(ROOT / "basics/openapi.json")
        template = lk.contract(spec)
        self.assertEqual(
            lk.target("https://lab.invalid", template, "123"),
            ("lab.invalid", 443, "/example/requests/123"),
        )
        for origin in (
            "http://lab.invalid",
            "https://user@host",
            "https://lab.invalid/x",
            "https://lab.invalid?other",
        ):
            with self.assertRaises(ValueError):
                lk.target(origin, template, "123")
        spec["security"] = []
        with self.assertRaises(ValueError):
            lk.contract(spec)

    def test_redacted(self):
        row = lk.extract(
            b'{"claim":{"id":71,"status":"in_progress","name":"private","partially_completed":false}}',
            "71",
        )
        self.assertEqual(row, {"status": "in_progress", "partially_completed": False})
        for raw in (
            b'{"claim":{"id":1,"status":"done"}}',
            b'{"claim":{"id":71,"status":"ok","status":"bad"}}',
            b'{"claim":{"id":71,"status":"ok","partially_completed":"false"}}',
        ):
            with self.assertRaises(ValueError):
                lk.extract(raw, "71")

    def test_do_not_follow(self):
        with patch.object(lk, "HTTPSConnection") as transport:
            con = transport.return_value
            con.getresponse.return_value.status = 302
            with self.assertRaises(ValueError):
                lk.read_one(("lab.invalid", 443, "/x/71"), "71", "test", "dummy")
            self.assertEqual(con.request.call_count, 1)
            self.assertEqual(con.request.call_args.args, ("GET", "/x/71"))
            con.close.assert_called_once()

    def test_params(self):
        for name in ["limits", "rclimits"]:
            opts = parse_qs(urlsplit(market.address(self.day, name, 40)).query)
            self.assertEqual(opts["start"], ["40"])
            self.assertEqual(opts["iss.only"], [name + "," + name + ".cursor"])
            self.assertEqual(
                "level" in opts[name + ".columns"][0].split(","), name == "rclimits"
            )
        self.assertTrue(callable(market.connection(True)))

    def test_archive(self):
        p = self.folder / "daily.csv"
        p.write_text(
            "Дата;Расчётная цена, ₽;MR1, %\n03.04.2025;80,25;17,125\n",
            encoding="utf-8-sig",
        )
        price, percent = market.daily(p, self.day)
        self.assertEqual((price, percent), (Decimal("80.25"), Decimal("17.125")))
        with self.assertRaises(ValueError):
            market.daily(p, date(2025, 4, 4))

    def test_moex_cache(self):
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("CREATE TABLE rates(session,asset,level,updated,ppm)")
            db.executemany(
                "INSERT INTO rates VALUES(?,?,?,?,?)",
                [
                    ("2025-04-03", "USDRUBTOM", "H", "2025-04-02 18:00:00", 151000),
                    ("2025-04-03", "USDRUBTOM", "H", "2025-04-03 12:00:01", 171000),
                    ("2025-04-03", "USDRUBTOM", "M", "2025-04-03 11:00:00", 211000),
                    ("2025-03-31", "USDRUBTOM", "BASE", "2025-03-31 11:00:00", 191000),
                ],
            )
            db.commit()
        before = self.db.read_bytes()
        self.assertEqual(
            market.from_cache(self.db, self.day, self.at, "H")[1], Decimal("0.151")
        )
        self.assertEqual(
            market.from_cache(self.db, date(2025, 3, 31), self.at, None)[1],
            Decimal("0.191"),
        )
        self.assertEqual(self.db.read_bytes(), before)
        with self.assertRaises(ValueError):
            market.from_cache(self.db, self.day, self.at, "E")

    def test_download_and_replay(self):
        pages = json.loads(market.risk.FIXTURE.read_text(encoding="utf-8"))["rclimits"]

        def fetch(req, timeout):
            resp = MagicMock()
            resp.__enter__.return_value = resp
            resp.status = 200
            resp.geturl.return_value = req.full_url
            start = parse_qs(urlsplit(req.full_url).query)["start"][0]
            resp.read.return_value = json.dumps(pages[start]).encode()
            return resp

        folder = self.folder / "test"
        with patch.object(market.time, "sleep"):
            rows = market.collect(self.day, "rclimits", save=folder, opener=fetch)
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows, market.collect(self.day, "rclimits", replay=folder))
        self.assertEqual(
            market.risk.select(rows, self.day, self.at, "H")[1], Decimal("0.15")
        )
        with self.assertRaises(FileExistsError):
            market.collect(self.day, "rclimits", save=folder, opener=fetch)


if __name__ == "__main__":
    unittest.main()
