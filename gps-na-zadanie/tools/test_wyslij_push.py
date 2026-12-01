#!/usr/bin/env python3
"""Testy wyslij_push.py: log podstawiony plikiem, FCM podstawione funkcją."""
from __future__ import annotations

import importlib.util
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

_PATH = Path(__file__).with_name("wyslij_push.py")
_SPEC = importlib.util.spec_from_file_location("wyslij_push", _PATH)
assert _SPEC and _SPEC.loader
push = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(push)


class Clock:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t

    def sleep(self, seconds: float) -> None:
        self.t += seconds


class PushScriptTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.log = Path(self.tmp.name) / "pozycje.jsonl"
        self.secret = "sekret-uzytkownika-XYZ"
        self.token = "fcm-token-nie-wypisywac"
        self.oauth = "ya29.oauth-TOKEN-NIE-WYPISYWAC"
        self.private = "-----BEGIN PRIVATE KEY-----\nSUPERSECRETKEY"

    def _run(self, send, request_id="req-1"):
        clock = Clock()
        return push.execute(
            request_id=request_id,
            secret=self.secret,
            token=self.token,
            log_path=self.log,
            send=send,
            clock=clock,
            sleep=clock.sleep,
        )

    def _write(self, events: list[dict]) -> None:
        lines = [json.dumps(event, ensure_ascii=False) for event in events]
        self.log.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def test_ack_i_location(self) -> None:
        self._write([
            {"type": "ack", "request_id": "inny", "device_id": "d"},
            {"type": "ack", "request_id": "req-1", "device_id": "d", "received_at": "t"},
            {"type": "location", "request_id": "req-1", "status": "ok", "stale": False},
        ])
        calls = []

        def send(body):
            calls.append(body)
            return 200, json.dumps({"name": "projects/p/messages/1", "echo": self.oauth})

        code, message = self._run(send)
        self.assertEqual(0, code)
        self.assertIn("ok request_id=req-1", message)
        self.assertEqual(1, len(calls))
        self.assertEqual("high", calls[0]["message"]["android"]["priority"])
        self.assertEqual("get_location", calls[0]["message"]["data"]["cmd"])
        self.assertNotIn(self.secret, message)
        self.assertNotIn(self.oauth, message)
        self.assertNotIn(self.token, message)
        self.assertNotIn("PRIVATE KEY", message)

    def test_brak_ack_ponawia_i_konczy(self) -> None:
        calls = []

        def send(body):
            calls.append(body)
            return 200, "{}"

        code, message = self._run(send)
        self.assertEqual(1, code)
        self.assertEqual(push.MSG_PUSH_MISSED, message)
        self.assertEqual(1 + push.MAX_PUSH_RETRIES, len(calls))
        self.assertNotIn(self.secret, message)

    def test_ack_bez_location(self) -> None:
        self._write([{"type": "ack", "request_id": "req-1", "device_id": "d"}])
        calls = []

        def send(body):
            calls.append(body)
            return 200, self.oauth

        code, message = self._run(send)
        self.assertEqual(2, code)
        self.assertEqual(push.MSG_NO_LOCATION, message)
        self.assertEqual(1, len(calls))
        self.assertNotIn(self.oauth, message)

    def test_token_niewazny_unregistered_i_invalid_argument(self) -> None:
        cases = [
            (404, {"error": {"status": "NOT_FOUND", "details": [{"errorCode": "UNREGISTERED"}]}}),
            (400, {"error": {"status": "INVALID_ARGUMENT", "details": [{"errorCode": "INVALID_ARGUMENT"}]}}),
        ]
        for status, body in cases:
            with self.subTest(status=status):
                calls = []

                def send(message, status=status, body=body):
                    calls.append(message)
                    return status, json.dumps(body)

                code, message = self._run(send)
                self.assertEqual(3, code)
                self.assertEqual(push.MSG_BAD_TOKEN, message)
                self.assertEqual(1, len(calls))
                self.assertNotIn(self.private, message)

    def test_brak_pliku_konta_uslugi_bez_traceback(self) -> None:
        err = io.StringIO()
        with redirect_stderr(err):
            code = push.main([
                "--sa", str(Path(self.tmp.name) / "firebase-sa.json"),
                "--token", self.token,
                "--secret", self.secret,
                "--log", str(self.log),
            ])
        text = err.getvalue()
        self.assertEqual(2, code)
        self.assertIn("Brak pliku konta usługi", text)
        self.assertNotIn("Traceback", text)
        self.assertNotIn(self.secret, text)
        self.assertNotIn(self.token, text)
        self.assertNotIn(self.private, text)

    def test_plik_bez_project_id_nie_ujawnia_klucza(self) -> None:
        path = Path(self.tmp.name) / "firebase-sa.json"
        path.write_text(json.dumps({"private_key": self.private, "type": "service_account"}), encoding="utf-8")
        with self.assertRaises(push.UserError) as caught:
            push.read_project_id(path)
        self.assertIn("project_id", str(caught.exception))
        self.assertNotIn("SUPERSECRETKEY", str(caught.exception))
        self.assertNotIn("PRIVATE KEY", str(caught.exception))

    def test_token_z_pliku_json(self) -> None:
        path = Path(self.tmp.name) / "fcm_token.json"
        path.write_text(json.dumps({"fcm_token": "z-pliku"}), encoding="utf-8")
        self.assertEqual("z-pliku", push.load_fcm_token(None, path))
        self.assertEqual("z-argumentu", push.load_fcm_token("z-argumentu", path))


if __name__ == "__main__":
    unittest.main()
