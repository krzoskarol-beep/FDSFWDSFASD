"""Lokalny panel kontrolny tylko do odczytu (127.0.0.1): stan forward i integralność dziennika obserwacji.
Bez żadnych akcji handlowych ani zapisu — tylko GET; tryb zawsze PAPER, `live_ready` zawsze False."""
import argparse
import json
import math
from contextlib import closing
import sqlite3
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from .audit_ledger import AuditLedger, verify_jsonl, read_jsonl
from .sessions import last_closed

ROOT = Path(__file__).resolve().parents[1]
FORWARD = ROOT / "paper-trading" / "forward"

def _read(path, reader, default=None):
    try:
        return reader(path) if path.exists() else default
    except (OSError, ValueError, sqlite3.Error) as exc:
        return {"ok": False, "blad": str(exc)}


def _state(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Uszkodzony stan forward")
    json.dumps(data, allow_nan=False)
    return data


def _ranking(path):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        rows = db.execute("""SELECT strategy, market, status, metrics FROM research_results WHERE id IN
                             (SELECT MAX(id) FROM research_results GROUP BY strategy,market)""")
        result = []
        for strategy, market, verdict, raw in rows:
            metrics = json.loads(raw)
            cagr = metrics.get("cagr_pct")
            if isinstance(cagr, (int, float)) and math.isfinite(cagr):
                result.append([strategy, market, verdict, cagr])
        return sorted(result, key=lambda row: -row[3])[:10]


def status(forward_dir: Path = FORWARD, stream=""):
    suffix = f"-{stream}" if stream else ""
    state = _read(forward_dir / "state.json", _state, {})
    audit = _read(forward_dir / f"observations{suffix}.sqlite", AuditLedger.verify_file)
    archive = forward_dir / f"obserwacje{suffix}.jsonl"
    arch = _read(archive, verify_jsonl)
    consistent = bool(audit and audit.get("head") and audit == arch)
    snapshot = {}
    if consistent and arch["events"]:
        rows = read_jsonl(archive)
        if rows[-1]["digest"] == arch["head"] and rows[-1]["kind"] == "forward_replay_observation":
            snapshot = json.loads(rows[-1]["payload"])
    error = _read(forward_dir / "last-error.json", _state, {})
    stopped = (forward_dir / "STOP").exists() or state.get("stopped")
    expected = str(last_closed().date())
    if stopped:
        warning = state.get("stop_reason") if state.get("stopped") else "STOP ręczny"
    elif error:
        warning = error.get("message") or "Błąd przebiegu"
    elif state.get("ok") is False or (audit or arch) and not consistent:
        warning = "Niespójny stan lub dziennik. Sprawdź archiwum."
    elif not snapshot or snapshot.get("state") != state or not state.get("quality"):
        warning = "Stan niezweryfikowany. Wymagany pełny przebieg."
    elif state["period"]["end"] != expected:
        warning = f"Dane historyczne. Oczekiwana sesja {expected}."
    else:
        warning = None
    ranking = _read(ROOT / "market_monitor/store/market.db", _ranking, [])
    return {"mode": "PAPER", "live_ready": False, "forward": state, "audit": audit,
            "archiwum": arch, "zgodne_dzienniki": consistent, "warning": warning,
            "daily": snapshot.get("daily", []), "executions": snapshot.get("executions", []),
            "trades": snapshot.get("trades", []), "ranking": ranking if isinstance(ranking, list) else []}


HTML = Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8")


def export(path, forward_dir=FORWARD, stream=""):
    payload = json.dumps(status(forward_dir, stream), ensure_ascii=False, allow_nan=False)
    payload = payload.replace("<", r"\u003c")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(HTML.replace("/*SNAPSHOT*/null", payload), encoding="utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            if self.path == "/":
                body, kind = HTML.encode(), "text/html; charset=utf-8"
            elif self.path == "/api/status":
                current = status()
                if getattr(self.server, "progress", ""):
                    current["warning"] = self.server.progress
                body, kind = json.dumps(current, allow_nan=False).encode(), "application/json"
            else:
                self.send_error(404); return
        except Exception:
            self.send_error(503, "Stan niedostępny"); return
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

def main(argv=None):
    p = argparse.ArgumentParser(description="Lokalny panel kontrolny (tylko odczyt).")
    p.add_argument("--port", type=int, default=8765, help="port na 127.0.0.1 (domyślnie 8765)")
    p.add_argument("--export", type=Path, help="zapisz samodzielny raport HTML")
    p.add_argument("--ci", action="store_true", help="eksport strumienia CI")
    p.add_argument("--open", action="store_true", help="otwórz lokalną przeglądarkę")
    args = p.parse_args(argv)
    if args.export:
        export(args.export, stream="ci" if args.ci else "")
        return
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        print(f"http://127.0.0.1:{args.port}")
        if args.open:
            import webbrowser
            webbrowser.open(f"http://127.0.0.1:{args.port}/")
        server.serve_forever()

if __name__ == "__main__":
    main()
