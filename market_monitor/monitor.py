"""Codzienna sesja forward z panelem, raportem i opcjonalnymi alertami."""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from contextlib import closing
from datetime import datetime, timezone

from . import alerts, control_center, forward, modes, sessions
from .forward_ledger import latest


def notification(directory, kind, text):
    """Wysyłka tylko przy --notify. Powtórzenie identycznej wiadomości nie spamuje odbiorcy."""
    modes.load_env()
    modes.install_secret_filter()
    with closing(sqlite3.connect(directory / "notifications.sqlite")) as conn:
        conn.executescript(alerts.SCHEMA)
        last = conn.execute("SELECT text,status FROM alerts ORDER BY id DESC LIMIT 1").fetchone()
        if last == (text, "wysłany"):
            return "bez zmian"
        return alerts.send(conn, kind, text)


def cycle(cfg, offline=False, notify=False, scheduled=False, progress=print):
    paths = forward._paths(cfg)
    folder = paths["state"].parent
    folder.mkdir(parents=True, exist_ok=True)
    if scheduled:
        today = datetime.now(timezone.utc).date()
        if sessions.last_closed().date() != today:
            print("Dziś nie zakończyła się nowa sesja XNYS.")
            return 0
    rc = forward.run_command(cfg, refresh=not offline, progress=progress)
    if rc == 0:
        forward.weekly_report(cfg)
    stream = os.environ.get("FORWARD_AUDIT_STREAM", "").strip()
    output = folder / "panel.html"
    control_center.export(output, folder, stream)
    text = forward.status(cfg)
    kind = "błąd danych" if rc else "raport"
    if not rc:
        state = json.loads(paths["state"].read_text(encoding="utf-8"))
        kind = "stop" if state["stopped"] else "raport"
        text += (f"\n{state['period']['end']} · {state['equity_pln']:.2f} PLN · "
                 f"otwarte pozycje {state['open_positions']}")
        snap = latest(*forward.observation_paths(paths))
        for f in snap["executions"]:
            if f["day"] == state["period"]["end"]:
                side = "Kupno" if f["side"] == "buy" else "Sprzedaż"
                text += f"\n{side} {f['symbol']} × {f['qty']} po {f['price']:.2f} USD"
    print(text, f"\nPanel {output}")
    if notify:
        print("Alert", notification(folder, kind, text))
    return rc


def main(argv=None):
    parser = argparse.ArgumentParser(description="Monitor USA — wyłącznie papier")
    parser.add_argument("--config", default=forward.DEFAULT_CFG)
    parser.add_argument("--offline", action="store_true", help="dane lokalne, bez pobrań i wysyłek")
    parser.add_argument("--notify", action="store_true", help="włącz skonfigurowane kanały e-mail i Telegram")
    parser.add_argument("--scheduled", action="store_true", help="omiń dzień bez zakończonej sesji XNYS")
    parser.add_argument("--serve", action="store_true", help="otwórz panel na tym urządzeniu")
    args = parser.parse_args(argv)
    if args.notify and args.offline:
        parser.error("W trybie offline wysyłka jest wyłączona")
    if args.serve and (args.config != forward.DEFAULT_CFG or os.environ.get("FORWARD_AUDIT_STREAM")):
        parser.error("Panel lokalny wymaga domyślnej konfiguracji")
    cfg = forward.load_frozen(args.config)
    if not args.serve:
        return cycle(cfg, args.offline, args.notify, args.scheduled)

    from concurrent.futures import ThreadPoolExecutor
    import webbrowser
    from http.server import ThreadingHTTPServer

    def progress(text):
        print(text, flush=True)
        server.progress = text

    def run():
        try:
            return cycle(cfg, args.offline, args.notify, args.scheduled, progress)
        except Exception:
            server.progress = "Błąd aktualizacji. Sprawdź komunikat w terminalu."
            raise
        finally:
            if not server.progress.startswith("Błąd"):
                server.progress = ""

    with ThreadingHTTPServer(("127.0.0.1", 8765), control_center.Handler) as server, ThreadPoolExecutor(1) as pool:
        server.progress = "Rozpoczynam aktualizację…"
        job = pool.submit(run)
        webbrowser.open("http://127.0.0.1:8765/")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            if not job.done():
                forward._paths(cfg)["state"].with_name("STOP").touch()
        return job.result()


if __name__ == "__main__":
    sys.exit(main())
