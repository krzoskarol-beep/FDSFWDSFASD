#!/usr/bin/env python3
"""Minimalny odbiornik raportów do testów (tylko biblioteka standardowa).

Nasłuchuje na http://127.0.0.1:8080. Aplikacja wysyła tylko HTTPS, więc wystaw go tunelem, np.:
    cloudflared tunnel --url http://localhost:8080     (da adres https://….trycloudflare.com)
i w aplikacji wpisz URL bota: https://….trycloudflare.com/location

    python3 odbiornik.py --secret <KLUCZ>
"""
import argparse
import hmac
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SECRET = ""


class Handler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # noqa: N802 (nazwa wymagana przez http.server)
        auth = self.headers.get("Authorization", "")
        if not hmac.compare_digest(auth.encode(), f"Bearer {SECRET}".encode()):
            self._reply(401, {"error": "zły klucz"})
            return
        length = min(int(self.headers.get("Content-Length", "0")), 64 * 1024)
        try:
            data = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self._reply(400, {"error": "to nie jest JSON"})
            return
        print(f"\n=== POST {self.path}")
        print(json.dumps(data, ensure_ascii=False, indent=2))
        if data.get("lat") is not None:
            print(f"Mapa: https://www.openstreetmap.org/?mlat={data['lat']}&mlon={data['lon']}#map=17/{data['lat']}/{data['lon']}")
        self._reply(200, {"ok": True})

    def _reply(self, code: int, body: dict) -> None:
        raw = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, fmt: str, *args) -> None:
        print(f"{self.address_string()} {fmt % args}")


def main() -> None:
    global SECRET
    p = argparse.ArgumentParser(description="Odbiornik raportów GpsNaZadanie")
    p.add_argument("--secret", required=True)
    p.add_argument("--port", type=int, default=8080)
    args = p.parse_args()
    SECRET = args.secret
    print(f"Nasłuch na http://127.0.0.1:{args.port} (Ctrl+C kończy)")
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
