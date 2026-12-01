"""Testy wyslij_push.py: makieta FCM (HTTP), podstawiony plik logu i zegar (bez czekania).

    python3 -m unittest discover -s tools -v
"""
import io
import json
import os
import tempfile
import unittest

import wyslij_push as wp

OAUTH = "ya29.TOKEN-OAUTH-NIE-DO-WYPISANIA"
SECRET = "KLUCZ-NIE-DO-WYPISANIA"
FCM_TOKEN = "fcm-token-telefonu-1234567890"
UNREGISTERED = json.dumps({"error": {"code": 404, "status": "NOT_FOUND", "details": [
    {"@type": "type.googleapis.com/google.firebase.fcm.v1.FcmError", "errorCode": "UNREGISTERED"}]}})
INVALID_ARGUMENT = json.dumps({"error": {"code": 400, "status": "INVALID_ARGUMENT", "details": [
    {"@type": "type.googleapis.com/google.firebase.fcm.v1.FcmError", "errorCode": "INVALID_ARGUMENT"}]}})


class Phone:
    """Udaje telefon i serwer: po pushu dopisuje do logu ack/location w zadanych chwilach."""

    def __init__(self, log_path, responses_per_push):
        self.log_path = log_path
        self.responses = list(responses_per_push)  # dla kolejnych pushy: lista (opóźnienie, wiadomość)
        self.now = 0.0
        self.events = []
        self.calls = []

    # zegar
    def clock(self):
        return self.now

    def sleep(self, dt):
        self.now += dt
        due = [e for e in self.events if e[0] <= self.now]
        self.events = [e for e in self.events if e[0] > self.now]
        for _, line in sorted(due, key=lambda e: e[0]):
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(line)

    # makieta FCM HTTP v1
    def http_post(self, url, headers, body, timeout):
        self.calls.append((url, headers, body))
        rid = body["message"]["data"]["request_id"]
        plan = self.responses.pop(0) if self.responses else []
        for delay, msg in plan:
            m = dict(msg, request_id=msg.get("request_id", rid))
            self.events.append((self.now + delay, json.dumps(m) + "\n"))
        return 200, '{"name":"projects/p/messages/1"}'


ACK = {"type": "ack", "device_id": "d", "received_at": "2026-12-01T10:00:00Z"}
LOC = {"type": "location", "device_id": "d", "lat": 52.1, "lon": 21.0, "accuracy_m": 8.0,
       "timestamp": "2026-12-01T10:00:03Z", "stale": False, "battery": 80, "status": "ok", "error": None}


class RunTest(unittest.TestCase):

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.log = os.path.join(self.dir.name, "pozycje.jsonl")
        self.out = []

    def tearDown(self):
        self.dir.cleanup()

    def run_with(self, phone, http_post=None, **cfg):
        fcm = wp.FcmClient("projekt-testowy", lambda: OAUTH, http_post or phone.http_post)
        config = wp.Config(token=FCM_TOKEN, secret=SECRET, log=self.log, **cfg)
        code = wp.run(config, fcm, clock=phone.clock, sleep=phone.sleep, out=self.out.append)
        text = "\n".join(self.out)
        self.assertNotIn(SECRET, text)
        self.assertNotIn(OAUTH, text)
        self.assertNotIn(FCM_TOKEN, text)
        return code, text

    def test_ack_i_location(self):
        phone = Phone(self.log, [[(1.5, ACK), (4.0, LOC)]])
        code, text = self.run_with(phone)
        self.assertEqual(wp.EXIT_OK, code)
        self.assertEqual(1, len(phone.calls))
        self.assertIn("Pozycja: 52.1, 21.0", text)
        url, headers, body = phone.calls[0]
        self.assertEqual("https://fcm.googleapis.com/v1/projects/projekt-testowy/messages:send", url)
        self.assertEqual(f"Bearer {OAUTH}", headers["Authorization"])
        message = body["message"]
        self.assertEqual(FCM_TOKEN, message["token"])
        self.assertEqual("high", message["android"]["priority"])
        self.assertNotIn("notification", message)
        self.assertEqual("get_location", message["data"]["cmd"])
        self.assertEqual(SECRET, message["data"]["secret"])

    def test_brak_ack_trzy_pushe_i_komunikat(self):
        phone = Phone(self.log, [])
        code, text = self.run_with(phone)
        self.assertEqual(wp.EXIT_NO_ACK, code)
        self.assertEqual(3, len(phone.calls))  # pierwszy + 2 ponowienia
        self.assertTrue(text.endswith(wp.MSG_NO_ACK))
        self.assertGreaterEqual(phone.now, 360)  # 3 × 120 s czekania na ack
        ids = {c[2]["message"]["data"]["request_id"] for c in phone.calls}
        self.assertEqual(1, len(ids))  # ponowienia z tym samym request_id

    def test_ack_dopiero_po_ponowieniu(self):
        phone = Phone(self.log, [[], [(2.0, ACK), (5.0, LOC)]])
        code, _ = self.run_with(phone)
        self.assertEqual(wp.EXIT_OK, code)
        self.assertEqual(2, len(phone.calls))

    def test_ack_bez_location(self):
        phone = Phone(self.log, [[(1.0, ACK)]])
        code, text = self.run_with(phone)
        self.assertEqual(wp.EXIT_NO_LOCATION, code)
        self.assertEqual(1, len(phone.calls))
        self.assertTrue(text.endswith(wp.MSG_NO_LOCATION))
        self.assertGreaterEqual(phone.now, 181)  # ack po 1 s + 180 s czekania na location

    def test_token_niewazny_unregistered(self):
        phone = Phone(self.log, [])
        code, text = self.run_with(phone, http_post=lambda *a: (404, UNREGISTERED))
        self.assertEqual(wp.EXIT_TOKEN_INVALID, code)
        self.assertIn(wp.MSG_TOKEN_INVALID, text)

    def test_token_niewazny_invalid_argument(self):
        phone = Phone(self.log, [])
        code, text = self.run_with(phone, http_post=lambda *a: (400, INVALID_ARGUMENT))
        self.assertEqual(wp.EXIT_TOKEN_INVALID, code)
        self.assertIn(wp.MSG_TOKEN_INVALID, text)

    def test_inny_blad_fcm(self):
        phone = Phone(self.log, [])
        code, text = self.run_with(phone, http_post=lambda *a: (503, '{"error":{"status":"UNAVAILABLE"}}'))
        self.assertEqual(wp.EXIT_FCM, code)
        self.assertIn("HTTP 503", text)

    def test_location_bez_ack_tez_konczy_sukcesem(self):
        phone = Phone(self.log, [[(3.0, LOC)]])
        code, _ = self.run_with(phone)
        self.assertEqual(wp.EXIT_OK, code)

    def test_blad_zgloszony_przez_telefon(self):
        err = dict(LOC, status="error", lat=None, lon=None, error="lokalizacja (GPS) wyłączona w telefonie")
        phone = Phone(self.log, [[(1.0, ACK), (2.0, err)]])
        code, text = self.run_with(phone)
        self.assertEqual(wp.EXIT_PHONE_ERROR, code)
        self.assertIn("GPS) wyłączona", text)

    def test_wiadomosci_innych_zadan_i_stare_wpisy_sa_pomijane(self):
        # Stary wpis z tym samym request_id (sprzed wysłania) i nowy ack innego zadania.
        with open(self.log, "w", encoding="utf-8") as f:
            f.write(json.dumps(dict(ACK, request_id="r1")) + "\n")
        phone = Phone(self.log, [[(1.0, dict(ACK, request_id="inne"))]])
        code, _ = self.run_with(phone, request_id="r1", max_retries=0)
        self.assertEqual(wp.EXIT_NO_ACK, code)


    def test_wiadomosc_w_payload(self):
        phone = Phone(self.log, [[(1.0, {"payload": dict(ACK)}), (2.0, {"payload": dict(LOC)})]])
        code, text = self.run_with(phone)
        self.assertEqual(wp.EXIT_OK, code)
        self.assertIn("Pozycja: 52.1, 21.0", text)


class LogWatcherTest(unittest.TestCase):

    def test_niedokonczona_linia_i_zle_linie(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "log.jsonl")
            w = wp.LogWatcher(path)  # plik jeszcze nie istnieje
            self.assertEqual([], w.poll())
            with open(path, "a") as f:
                f.write('{"type":"ack","request_id":"a"}\nśmieci\n{"type":"loc')
            self.assertEqual([{"type": "ack", "request_id": "a"}], w.poll())
            with open(path, "a") as f:
                f.write('ation","request_id":"a"}\n')
            self.assertEqual([{"type": "location", "request_id": "a"}], w.poll())


class TokenTest(unittest.TestCase):

    def test_token_z_argumentu_albo_pliku(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "fcm_token.json")
            self.assertEqual("abc", wp.load_token(" abc ", path))
            with self.assertRaises(wp.ScriptError) as e:
                wp.load_token(None, path)
            self.assertIn("--token", str(e.exception))
            with open(path, "w") as f:
                json.dump({"device_id": "d", "fcm_token": "z-pliku"}, f)
            self.assertEqual("z-pliku", wp.load_token(None, path))

    def test_maskowanie(self):
        self.assertEqual("fcm-to…7890", wp.mask(FCM_TOKEN))


if __name__ == "__main__":
    unittest.main()
