#!/usr/bin/env python3
"""Przykładowy serwer bota (tylko biblioteka standardowa), zgodny z kontraktem aplikacji.

- przyjmuje POST na dowolnej ścieżce (aplikacja wysyła wszystko na jeden URL),
- sprawdza nagłówek Authorization: Bearer <klucz> (porównanie w stałym czasie),
- każdą wiadomość (ack, location, register) dopisuje jako jedną linię JSON do --log,
- przy "register" zapisuje token do --token-file (z niego korzysta wyslij_push.py),
- odpowiada 200 {"ok":true}.

Nasłuchuje na 127.0.0.1. Aplikacja wysyła tylko HTTPS, więc wystaw go tunelem, np.
    cloudflared tunnel --url http://localhost:8080
i w aplikacji wpisz adres tunelu jako URL bota.

    python3 odbiornik.py --secret '<KLUCZ>'      (albo zmienna GPSNZ_SECRET)
"""
from __future__ import annotations

import argparse
import hmac
import json
import os
import sys
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DEFAULT_DIR = "/workspace/bazy/lokalizacja"
MAX_BODY = 64 * 1024
_lock = threading.Lock()


def append_jsonl(path: str, message: dict) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    line = json.dumps(message, ensure_ascii=False) + "\n"
    with _lock, open(path, "a", encoding="utf-8") as f:
        f.write(line)


def save_token(path: str, message: dict) -> None:
    """Zapis atomowy z uprawnieniami 600 (token pozwala wysyłać pushe na ten telefon)."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    data = {
        "device_id": message.get("device_id"),
        "fcm_token": message.get("fcm_token"),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(tmp, path)


def make_handler(secret: str, log_path: str, token_path: str):
    expected = f"Bearer {secret}".encode()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:  # noqa: N802 (nazwa wymagana przez http.server)
            if not hmac.compare_digest(self.headers.get("Authorization", "").encode(), expected):
                self._reply(401, {"ok": False, "error": "zły klucz"})
                return
            length = int(self.headers.get("Content-Length", "0") or 0)
            if length > MAX_BODY:
                self._reply(413, {"ok": False, "error": "za duże"})
                return
            try:
                message = json.loads(self.rfile.read(length) or b"{}")
            except ValueError:
                self._reply(400, {"ok": False, "error": "to nie jest JSON"})
                return
            if not isinstance(message, dict) or message.get("type") not in ("ack", "location", "register"):
                self._reply(400, {"ok": False, "error": "nieznany type"})
                return
            append_jsonl(log_path, message)
            if message["type"] == "register" and message.get("fcm_token"):
                save_token(token_path, message)
            self._print(message)
            self._reply(200, {"ok": True})

        def _print(self, m: dict) -> None:
            t, rid = m["type"], m.get("request_id", "")
            if t == "location" and m.get("status") == "ok":
                print(f"location [{rid}] {m.get('lat')}, {m.get('lon')} ±{m.get('accuracy_m')} m stale={m.get('stale')}")
            elif t == "location":
                print(f"location [{rid}] BŁĄD: {m.get('error')}")
            elif t == "ack":
                print(f"ack [{rid}] odebrano push {m.get('received_at')}")
            else:
                print(f"register device_id={m.get('device_id')} (token zapisany)")

        def _reply(self, code: int, body: dict) -> None:
            raw = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def log_message(self, fmt: str, *args) -> None:
            pass  # bez logu dostępu (nagłówki zawierają klucz)

    return Handler


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Przykładowy serwer bota GPS na żądanie")
    p.add_argument("--secret", default=os.environ.get("GPSNZ_SECRET"))
    p.add_argument("--port", type=int, default=8080)
    p.add_argument("--log", default=f"{DEFAULT_DIR}/pozycje.jsonl")
    p.add_argument("--token-file", default=f"{DEFAULT_DIR}/fcm_token.json")
    args = p.parse_args(argv)
    if not args.secret:
        print("Błąd: podaj --secret albo ustaw GPSNZ_SECRET", file=sys.stderr)
        return 1
    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(args.secret, args.log, args.token_file))
    print(f"Nasłuch na http://127.0.0.1:{args.port}, log: {args.log} (Ctrl+C kończy)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
