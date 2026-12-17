"""Osobne badanie copy tradingu. Uruchom: python -m market_monitor.crypto_copy"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPException
import json
from pathlib import Path
import re
import sqlite3
import sys
import time

from . import crypto_data as data
from .crypto_data import BAR, DAY, COINS
from .crypto_replay import forward, replay

ROOT = Path(__file__).resolve().parents[1] / "paper-trading"
HOME = ROOT / "crypto-copy"
ERRORS = (ValueError, OSError, HTTPException, KeyError, TypeError, OverflowError)


def clock():
    return time.time_ns() // 1_000_000


def stopped():
    folder = ROOT / "forward"
    state = folder / "state.json"
    return (folder / "STOP").exists() or (state.exists() and
            json.loads(state.read_text(encoding="utf-8")).get("stopped"))


def connect(folder):
    folder.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(folder / "research.sqlite")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS refresh(id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS batch(id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS sample(wallet TEXT, time INTEGER, payload TEXT NOT NULL,
                                          PRIMARY KEY(wallet,time));
    """)
    return db


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False)


def research(wallets, limit, days):
    group = {data.address(w): {} for w in wallets} if wallets else data.discover(limit)
    end = clock() // BAR * BAR
    start = end - days * DAY
    series = data.bars(start, end)

    def evaluate(user):
        try:
            rows = data.info("userFillsByTime", user=user, start=start, end=end)
            return {"history": replay(rows, series, start, end), "fills": len(rows)}
        except ERRORS as exc:
            return {"error": str(exc)}

    with ThreadPoolExecutor(max_workers=3) as pool:
        for user, result in zip(group, pool.map(evaluate, group)):
            group[user].update(result)
    valid = [u for u in group if "history" in group[u]]
    if not valid:
        raise ValueError("Brak kompletnej historii. " + next(iter(group.values()))["error"])
    # Oddzielne konta. Wybór na starcie pozostaje stały, również po stracie.
    active = [u for u in valid if group[u]["history"]["closed"] or group[u]["history"]["open"]]
    watch = valid if wallets else sorted(active, key=lambda u: (
        group[u]["history"]["closed"], group[u]["history"]["pnl"]), reverse=True)[:5]
    return dict(start=start, end=end, created=clock(), group=group, watch=watch,
                mode="PAPER", live_ready=False)


def update(db, batch):
    """Zapis tylko nowych migawek. Brak odczytu nie jest sygnałem zamknięcia."""
    watch = batch["watch"]
    previous = dict(db.execute("SELECT wallet, MAX(time) FROM sample GROUP BY wallet"))
    errors = {}

    def observe(user):
        try:
            return data.longs(user, clock())
        except ERRORS as exc:
            return str(exc)

    started = clock()
    with ThreadPoolExecutor(max_workers=3) as pool:
        states = dict(zip(watch, pool.map(observe, watch)))
    for user, value in states.items():
        if isinstance(value, str):
            errors[user] = value
    if len(errors) == len(watch):
        return errors
    try:
        mids = data.info("allMids")
        quotes = {c: data.price(mids[c]) for c in COINS}
        now = clock()
        if now - started > 120_000:
            raise ValueError("Zbyt długi odczyt, odrzucono migawkę")
    except ERRORS as exc:
        return {u: errors.get(u, f"Brak wiarygodnej wyceny ({exc})") for u in watch}
    if stopped():
        raise ValueError("Aktywna blokada STOP")
    with db:
        for user, active in states.items():
            if user in errors or now <= previous.get(user, 0):
                continue
            db.execute("INSERT INTO sample VALUES(?,?,?)", (user, now, encode([active, quotes])))
    return errors


def report(db, batch, errors):
    result = dict(batch, observations={}, errors=errors, exported=clock())
    for user in batch["watch"]:
        rows = db.execute("SELECT time,payload FROM sample WHERE wallet=? ORDER BY time", (user,))
        samples = [(t, *json.loads(payload)) for t, payload in rows]
        if samples:
            result["observations"][user] = dict(forward(samples), count=len(samples), first=samples[0][0])
    return result


def run(args, folder=HOME):
    if not args.offline and stopped():
        raise ValueError("Aktywna blokada STOP")
    if args.offline and not (folder / "research.sqlite").exists():
        raise ValueError("Brak lokalnego badania")
    with closing(connect(folder)) as db:
        row = db.execute("SELECT payload FROM batch").fetchone()
        if row:
            batch = json.loads(row[0])
            if args.wallet and set(map(data.address, args.wallet)) != set(batch["group"]):
                raise ValueError("Inna lista. Wybierz nową nazwę badania przez --study")
        else:
            if args.offline:
                raise ValueError("Brak lokalnego badania")
            batch = research(args.wallet, args.limit, args.days)
            with db:
                db.execute("INSERT INTO batch VALUES(1,?)", (encode(batch),))
        if args.offline:
            last = db.execute("SELECT payload FROM refresh WHERE id=1").fetchone()
            errors = json.loads(last[0]) if last else {}
        else:
            errors = update(db, batch)
            with db:
                db.execute("INSERT OR REPLACE INTO refresh VALUES(1,?)", (encode(errors),))
        result = report(db, batch, errors)
    from .crypto_report import render
    for name, body in (("report.json", encode(result)), ("panel.html", render(result))):
        tmp = folder / (name + ".tmp")
        tmp.write_text(body, encoding="utf-8")
        tmp.replace(folder / name)
    print(f"PAPER | portfele: {len(batch['group'])} | obserwacja: {len(batch['watch'])} | "
          f"błędy odczytu pozycji: {len(errors)} | {folder / 'panel.html'}", flush=True)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wallet", action="append", help="publiczny adres 0x… (do 10)")
    parser.add_argument("--study", default="start", help="osobny katalog badania, np. grudzien")
    parser.add_argument("--limit", type=int, default=32, help="liczba badanych portfeli (1–40)")
    parser.add_argument("--days", type=int, default=30, help="historia w dniach (1–45)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--watch", action="store_true", help="próbka co 15 min aż do Ctrl+C")
    mode.add_argument("--offline", action="store_true", help="odtwórz raport bez sieci")
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,48}", args.study):
        parser.error("Nieprawidłowa nazwa badania")
    if not 1 <= args.limit <= 40 or not 1 <= args.days <= 45 or len(args.wallet or []) > 10:
        parser.error("Przekroczony zakres parametrów")
    try:
        while True:
            started = time.monotonic()
            result = run(args, HOME / args.study)
            if not args.watch or not result["watch"]:
                return int(bool(result["errors"]) or not result["watch"])
            time.sleep(max(1, BAR / 1000 - (time.monotonic() - started)))
    except KeyboardInterrupt:
        return 0
    except (*ERRORS, sqlite3.Error) as exc:
        print(f"Przerwano badanie: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
