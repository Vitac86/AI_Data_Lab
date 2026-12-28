"""Проверяем клиент и сервер по HTTP, включая расхождения в примерах."""

import json
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO
from urllib.request import build_opener, ProxyHandler
from urllib.parse import urlsplit

import cabinet


class Integration(unittest.TestCase):
    def setUp(self):
        self.port = self.enterContext(cabinet.local_server())

    def send(self, body):
        return cabinet.request(self.port, "POST", cabinet.CHECK, body.encode())

    def test_field_path(self):
        out = [self.send(json.dumps(r)) for r in cabinet.runs()]
        self.assertEqual([r[0] for r in out], [422, 422, 422, 200, 200])
        self.assertEqual(
            [r[1]["field"] for r in out[:3]],
            ["items", "items[0].account_code", "items[0].account_code"],
        )
        self.assertEqual(out[-2], out[-1])
        self.assertFalse(out[-1][1]["saved"])

    def test_read_only(self):
        status = lambda: cabinet.request(self.port, "GET", cabinet.STATUS)
        before = status()
        self.assertEqual(before[1]["amount_rub"], 10000)
        self.assertEqual(before[1]["state"], "registered")
        self.send(json.dumps(list(cabinet.runs())[-1]))
        self.assertEqual(status(), before)
        self.assertEqual(
            cabinet.request(self.port, "GET", cabinet.STATUS + "9")[0], 404
        )

    def test_browser_mode(self):
        out = StringIO()

        def confirm(_):
            address = out.getvalue().splitlines()[0]
            self.assertEqual(urlsplit(address).hostname, "127.0.0.1")
            self.assertEqual(urlsplit(address).path, cabinet.STATUS)
            with build_opener(ProxyHandler({})).open(address, timeout=3) as response:
                self.assertEqual(response.status, 200)
                self.assertEqual(json.load(response)["request_id"], "LK-1042")
            self.assertIn(cabinet.CHECK, out.getvalue())
            return ""

        with patch("sys.argv", ["cabinet.py", "--serve"]), patch(
            "builtins.input", confirm
        ), redirect_stdout(out):
            cabinet.main()

    def test_parse_and_shape(self):
        for text in ('{"items":', '{"items":[],"items":[]}'):
            self.assertEqual(self.send(text)[0], 400)
        for row in (None, 1, {}, [], False, "message"):
            self.assertEqual(self.send(json.dumps({"items": [row]}))[0], 422)


if __name__ == "__main__":
    unittest.main()
