"""Paper-only event journal; never changes a strategy, trading account or orders."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from contextlib import closing
from email.utils import parsedate_to_datetime
from pathlib import Path
from statistics import median
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

import pandas as pd

from . import datastore, sessions, shadow_learning, universe, wieloryby, zrodla
from .kopiowanie13f import load_ticker_map

FEEDS = {
    "bialy_dom": "https://www.whitehouse.gov/news/feed/",
    "fed": "https://www.federalreserve.gov/feeds/press_monetary.xml",
}
HORIZONS = (1, 5, 20)
MIN_GROUPS = 20
COST = 0.003  # 0.30% round trip stress assumption, not actual execution
SAMPLES = 6
MAX_FEED_BYTES = 2_000_000


def iso(ts):
    t = pd.Timestamp(ts)
    return (t.tz_localize("UTC") if t.tz is None else t.tz_convert("UTC")).isoformat()


def event(kind, key, published, title, link, symbol=None, bias=None):
    return {"kind": kind, "id": hashlib.sha256(f"{kind}:{key}".encode()).hexdigest(),
            "published": iso(published), "title": str(title).strip()[:240],
            "url": link, "symbol": symbol, "bias": bias}


def feed_events(raw, kind, *, now):
    if len(raw) > MAX_FEED_BYTES or re.search(rb"<!DOCTYPE|<!ENTITY", raw, re.I):
        raise ValueError("Niedozwolony format kanału")
    feed = ET.fromstring(raw)
    if feed.tag != "rss" or feed.find("channel") is None:
        raise ValueError("Nieprawidłowy RSS")
    host = urlsplit(FEEDS[kind]).hostname
    out = []
    for row in feed.findall("channel/item"):
        link = (row.findtext("link") or "").strip()
        title = row.findtext("title")
        stamp = row.findtext("pubDate")
        url = urlsplit(link)
        if not title or not stamp or url.scheme != "https" or url.netloc != host:
            continue
        try:
            ts = pd.Timestamp(parsedate_to_datetime(stamp))
        except (ValueError, TypeError, OverflowError):
            continue
        if now - pd.Timedelta(days=7) <= ts <= now:
            out.append(event(kind, link, ts, title, link, "SPY"))
    if feed.findall("channel/item") and not out:
        return [], "brak świeżych, poprawnych publikacji"
    return out, "ok"


def fetch_feed(kind, now):
    u = FEEDS[kind]
    with urlopen(Request(u, headers={"User-Agent": "MarketMonitor RSS reader/1.0"}), timeout=8) as res:
        if urlsplit(res.url).hostname != urlsplit(u).hostname:
            raise ValueError("Niespodziewane przekierowanie kanału")
        return feed_events(res.read(MAX_FEED_BYTES + 1), kind, now=now)


def observed_sources(cache, now):
    out = []
    for row in zrodla.load_upgrades(cache).itertuples():
        if row.akcja not in ("up", "down"):
            continue
        # Vendor clocks may be naive: use conservative first-observed time for entry.
        t = pd.Timestamp(iso(row.ts))
        if pd.isna(t) or not now - pd.Timedelta(days=7) <= t <= now:
            continue
        label = "analitycy_podwyzka" if row.akcja == "up" else "analitycy_obnizka"
        out.append(event(label, (row.symbol, iso(t), row.firma), t, f"{row.firma}: {row.z} → {row.na}",
                         f"https://finance.yahoo.com/quote/{row.symbol}/analysis/", row.symbol,
                         1 if row.akcja == "up" else -1))
    for row in zrodla.load_insiders(cache).itertuples():
        t = pd.Timestamp(iso(row.data))
        if (not pd.isna(t) and now - pd.Timedelta(days=14) <= t <= now and
                (row.wartosc or 0) >= 100_000 and zrodla.is_purchase(row.tekst)):
            out.append(event("insider_zakup", (row.symbol, iso(t), row.insider, row.tekst, row.akcje), t,
                "Zakup zaraportowany przez Yahoo/Form 4 (data transakcji, nie data publikacji)",
                f"https://finance.yahoo.com/quote/{row.symbol}/insider-transactions/", row.symbol, 1))
    return out


def holdings_events(now, directory=wieloryby.DIR):
    tickers = load_ticker_map()
    out = []
    for by_date in wieloryby.load_snapshots(directory).values():
        valid = sorted(d for d, s in by_date.items() if s.filing_date < str(now.date()))
        if len(valid) < 2:
            continue
        cur, prev = by_date[valid[-1]], by_date[valid[-2]]
        t = pd.Timestamp(iso(cur.filing_date))
        if (t < now - pd.Timedelta(days=14) or urlsplit(cur.source_url).hostname != "www.sec.gov"
                or urlsplit(prev.source_url).hostname != "www.sec.gov"):
            continue
        # Compare the same security class/CUSIP, not issuer totals or rank in truncated snapshots.
        top_names = {}
        def rows(snap):
            p = Path(directory) / f"13f-{snap.cik}-{snap.report_date}.json"
            data = json.loads(p.read_text(encoding="utf-8"))
            if data.get("form") != "13F-HR":
                return {}
            r = {}
            for h in data["holdings"]:
                if not h.get("put_call"):
                    k = h["cusip"]
                    r[k] = r.get(k, 0) + h["shares"]
                    if snap is cur:
                        top_names.setdefault(k, set()).add(wieloryby.norm_name(h["issuer"]))
            return r
        a, b = rows(prev), rows(cur)
        if not b:
            continue
        # Test disclosed top holdings, not transactions inferred from a change.
        for h in cur.positions.head(5).itertuples():
            sym = next((tickers[k] for k in sorted(b) if k in tickers and
                        h.klucz in top_names.get(k, set())), None)
            if sym:
                out.append(event("13f_top_pozycje", (cur.cik, cur.report_date, sym), t,
                                 f"{cur.manager}: duża pozycja ujawniona w 13F", cur.source_url, sym, 1))
        for cusip in sorted(a.keys() & b.keys() & tickers.keys()):
            if a[cusip] <= 0 or b[cusip] < 1.25 * a[cusip]:
                continue
            title = f"{cur.manager}: liczba akcji w 13F +{(b[cusip]/a[cusip]-1):.0%} kw/kw (możliwy split)"
            # Raw change is kept as context only, not a verified purchase or scored signal.
            out.append(event("13f_zmiana_raportowana", (cur.cik, cur.report_date, cusip), t, title,
                             cur.source_url, tickers[cusip]))
    return out


def trend_events(data, end):
    choices = []
    for sym, df in data.items():
        s = df["close"].loc[:end].tail(21)
        if len(s) == 21 and s.index[-1] == end and s.iloc[-1] > s.iloc[:-1].max():
            choices.append((float(s.iloc[-1] / s.iloc[0] - 1), sym))
    close = sessions.nyse().session_close(end)
    return [event("trend_wybicie_20", (str(end.date()), sym), close, f"Nowe maksimum 20 sesji: {sym}",
                  f"https://finance.yahoo.com/quote/{sym}/history/", sym, 1)
            for _, sym in sorted(choices, key=lambda x: (-x[0], x[1]))[:5]]


def add(state, records, seen, calendar):
    for row in sorted(records, key=lambda r: (r["published"], r["id"])):
        if row["id"] in state["events"] or pd.Timestamp(row["published"]) > seen:
            continue
        opens = calendar.schedule["open"]
        i = opens.searchsorted(seen, side="right")
        if i >= len(opens):
            raise RuntimeError("Kalendarz nie obejmuje następnego otwarcia")
        state["events"][row["id"]] = dict(row, first_seen=iso(seen),
              entry=str(opens.index[i].date()), outcomes={})


def score(state, quotes, calendar, end):
    def ret(sym, entry, exit):
        q = quotes.get(sym)
        if q is None or entry not in q.index or exit not in q.index:
            return None
        op, cl = q.at[entry, "open"], q.at[exit, "close"]
        return float(cl / op - 1) if all(math.isfinite(v) and v > 0 for v in (op, cl)) else None
    missing = 0
    for r in state["events"].values():
        if r["symbol"] is None or r["kind"] == "13f_zmiana_raportowana":
            continue
        entry = pd.Timestamp(r["entry"])
        if entry > end:
            continue
        i = calendar.sessions.get_loc(entry)
        for h in HORIZONS:
            if str(h) in r["outcomes"] or i + h - 1 >= len(calendar.sessions):
                continue
            exit = calendar.sessions[i + h - 1]
            if exit > end:
                continue
            a, b = ret(r["symbol"], entry, exit), ret("SPY", entry, exit)
            if a is None or b is None:
                missing += 1
                continue
            # Downgrade checks direction vs SPY; does not claim short execution.
            spread = None if r["bias"] is None else (a - b) * r["bias"] - COST
            r["outcomes"][str(h)] = {"exit": str(exit.date()), "return": a, "spy": b,
                                       "directional_net_spread": spread}
    return missing


def summarize(state):
    groups = {}
    for r in state["events"].values():
        for h, o in r["outcomes"].items():
            groups.setdefault((r["kind"], h), {}).setdefault(r["entry"], []).append(o)
    result = []
    for (kind, h), days in sorted(groups.items()):
        last = ""
        values, raw = [], []
        for day, group in sorted(days.items()):
            if day <= last:
                continue
            last = max(g["exit"] for g in group)
            raw.append(median(g["return"] for g in group))
            spread = [g["directional_net_spread"] for g in group if g["directional_net_spread"] is not None]
            if spread:
                values.append(median(spread))
        med = median(values) if values else None
        wins = sum(v > 0 for v in values)
        status = ("opis reakcji rynku" if not values else "za mało danych" if len(values) < MIN_GROUPS
                  else "kandydat do dalszej próby" if med > 0 and wins * 2 > len(values)
                  else "brak wykazanej przewagi")
        result.append({"kind": kind, "sessions": int(h), "independent_windows": len(raw),
                       "median_return": median(raw), "median_directional_net_spread": med,
                       "positive_windows": wins if values else None, "status": status})
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description="Dziennik obserwacji rynkowych, wyłącznie papier")
    p.add_argument("--state", type=Path, required=True)
    p.add_argument("--baseline-state", type=Path, required=True)
    p.add_argument("--offline", action="store_true")
    args = p.parse_args(argv)
    baseline = json.loads(args.baseline_state.read_text())
    now = pd.Timestamp.now(tz="UTC")
    if baseline.get("stopped") or baseline.get("period", {}).get("end") != str(sessions.last_closed(now).date()):
        raise ValueError("Brak świeżej, kompletnej sesji papierowej")
    end = pd.Timestamp(baseline["period"]["end"])
    saved = json.loads(args.state.read_text()) if args.state.exists() else {"version": 1, "events": {}}
    if saved.get("version") != 1 or saved.get("session", "") > str(end.date()):
        raise ValueError("Niezgodna wersja lub nieaktualny stan")
    statuses, records = {}, []
    for kind in FEEDS:
        if args.offline:
            statuses[kind] = "offline"
            continue
        try:
            rows, statuses[kind] = fetch_feed(kind, now)
            records += rows
        except (OSError, ValueError, ET.ParseError) as exc:
            statuses[kind] = f"błąd źródła: {type(exc).__name__}"
    with closing(datastore.connect()) as cache:
        members = universe.load_membership(cache, universe.SP500)
        active = sorted(set(members.loc[members["end"].isna(), "symbol"]))
        if active and not args.offline:
            rotation = int(sessions.nyse().sessions.get_loc(end)) * SAMPLES
            pool = [active[i % len(active)] for i in range(rotation, rotation + min(SAMPLES, len(active)))]
            statuses["yahoo_rekomendacje_insiderzy"] = {"tickers": pool, **zrodla.fetch(cache, pool, progress=lambda _: None)}
        else:
            statuses["yahoo_rekomendacje_insiderzy"] = "offline" if args.offline else "brak listy spółek"
        try:
            records += observed_sources(cache, now)
        except (ValueError, TypeError) as exc:
            statuses["yahoo_cache"] = f"błąd danych: {type(exc).__name__}"
        try:
            rows = holdings_events(now)
            statuses["13f"] = {"automatyczny_import_sec": False, "świeże_obserwacje_w_migawkach": len(rows)}
            records += rows
        except (OSError, ValueError, KeyError, TypeError) as exc:
            statuses["13f"] = f"błąd migawki: {type(exc).__name__}"
        q = datastore.load(cache, active + ["SPY"], adjusted=True,
                           start=str((end - pd.Timedelta(days=70)).date()))
        records += trend_events({s: q[s] for s in active if s in q}, end)
        seen = pd.Timestamp.now(tz="UTC")
        add(saved, records, seen, sessions.nyse())
        pending = [r for r in saved["events"].values() if r["symbol"] and r["kind"] != "13f_zmiana_raportowana"
                   and len(r["outcomes"]) < len(HORIZONS)]
        from_date = min([str(end.date())] + [r["entry"] for r in pending])
        q = datastore.load(cache, sorted({"SPY", *(r["symbol"] for r in pending)}), adjusted=True, start=from_date)
        missing = score(saved, q, sessions.nyse(), end)
    saved["session"] = str(end.date())
    shadow_learning._atomic(args.state, saved)
    report = {"session": saved["session"], "only_paper": True, "sources": statuses,
              "observations": len(saved["events"]), "due_outcomes_missing_quotes": missing,
              "results": summarize(saved)}
    shadow_learning._atomic(args.state.with_name("signal-report.json"), report)
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
