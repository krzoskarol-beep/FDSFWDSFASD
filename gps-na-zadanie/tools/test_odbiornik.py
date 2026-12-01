"""Test przykładowego serwera: zapis do JSONL, token z register, odrzucenie złego klucza."""
import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import odbiornik


class OdbiornikTest(unittest.TestCase):

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.log = os.path.join(self.dir.name, "pozycje.jsonl")
        self.token = os.path.join(self.dir.name, "fcm_token.json")
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), odbiornik.make_handler("k", self.log, self.token))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/automations/webhook/x"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.dir.cleanup()

    def post(self, body, secret="k"):
        req = urllib.request.Request(self.url, data=json.dumps(body).encode(), method="POST", headers={
            "Content-Type": "application/json", "Authorization": f"Bearer {secret}"})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_trzy_typy_wiadomosci(self):
        self.assertEqual((200, {"ok": True}), self.post({"type": "register", "device_id": "d", "fcm_token": "t1"}))
        self.assertEqual((200, {"ok": True}), self.post({"type": "ack", "device_id": "d", "request_id": "r"}))
        self.assertEqual(200, self.post({"type": "location", "request_id": "r", "status": "ok", "lat": 1, "lon": 2})[0])
        with open(self.log) as f:
            types = [json.loads(line)["type"] for line in f]
        self.assertEqual(["register", "ack", "location"], types)
        with open(self.token) as f:
            self.assertEqual("t1", json.load(f)["fcm_token"])
        self.assertEqual(0o600, os.stat(self.token).st_mode & 0o777)

    def test_zly_klucz_i_zly_typ(self):
        self.assertEqual(401, self.post({"type": "ack"}, secret="zly")[0])
        self.assertEqual(400, self.post({"type": "inne"})[0])
        self.assertFalse(os.path.exists(self.log))


if __name__ == "__main__":
    unittest.main()
