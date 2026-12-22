"""Kontrola jakości dostawców danych (AUDIT V2 pkt 8).

Wszystkie kontrole tylko CZYTAJĄ dane i raportują; żadna nie poprawia ani nie dosztukowuje cen. Skutek dla
handlu zapewnia istniejąca wycena: świeca nieaktualna (STALE/INCOMPLETE) blokuje zakupy w symulatorze.

- świeżość: wiek ostatniej świecy każdego instrumentu względem `now`,
- spójność między giełdami: rozjazd mid z ksiąg L2 różnych giełd (ta sama chwila ± okno) i zamknięcia świecy,
- anomalie cen: pojedynczy zły tick (skok z powrotem), skok idiosynkratyczny, niespójne OHLC; ruchy całego
  rynku raportowane osobno (`market_moves`), nie jako błąd,
- opóźnienia API: p50/p95 z `fetch_log` dla każdego dostawcy,
- niekompletne odpowiedzi: zapisy `incomplete` w `fetch_log` (mniej świec niż wynika z zakresu),
- awaria wielu dostawców: instrument, dla którego żaden dostawca nie odpowiedział (incydent).
"""
from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd

from . import db

STEP = {"1h": 3600, "1d": 86400, "5m": 300, "1m": 60}


def freshness(conn, symbols, interval: str = "1h", max_age_s: int | None = None, now: int | None = None) -> dict:
    now = int(time.time()) if now is None else now
    step = STEP[interval]
    # ostatnia ZAMKNIĘTA świeca zaczyna się najpóźniej w now − step; dopuszczalne jedno opóźnienie cyklu
    max_age_s = 2 * step + 900 if max_age_s is None else max_age_s
    out = {}
    for s in symbols:
        r = conn.execute("SELECT MAX(ts) FROM bars WHERE symbol=? AND interval=?", (s, interval)).fetchone()[0]
        age = None if r is None else now - int(r)
        out[s] = {"last_ts": r, "age_s": age, "status": "missing" if r is None else
                  ("stale" if age > max_age_s else "fresh")}
    return out


def cross_venue(conn, symbols, window_s: int = 300, max_dev_bps: float = 50.0, bar_close_tol_bps: float = 150.0,
                now_ms: int | None = None) -> dict:
    """Rozjazd cen między giełdami (najnowsze migawki L2 z okna `window_s`) i względem zamknięcia świecy."""
    out = {}
    for s in symbols:
        last = conn.execute("SELECT MAX(ts_ms) FROM l2_snapshots WHERE symbol=?", (s,)).fetchone()[0]
        if last is None:
            out[s] = {"status": "no_books"}
            continue
        mids = {}
        for r in conn.execute("SELECT venue, bids, asks, ts_ms FROM l2_snapshots WHERE symbol=? AND ts_ms>=? "
                              "ORDER BY ts_ms", (s, last - window_s * 1000)):
            b, a = json.loads(r["bids"]), json.loads(r["asks"])
            if b and a:
                mids[r["venue"]] = (b[0][0] + a[0][0]) / 2
        bar = conn.execute("SELECT close, ts FROM bars WHERE symbol=? AND interval='1h' ORDER BY ts DESC LIMIT 1",
                           (s,)).fetchone()
        res = {"venues": {k: round(v, 8) for k, v in mids.items()}, "status": "ok"}
        if len(mids) >= 2:
            v = np.array(list(mids.values()))
            dev = float((v.max() / v.min() - 1) * 1e4)
            res["max_dev_bps"] = round(dev, 2)
            if dev > max_dev_bps:
                res["status"] = "inconsistent"
        else:
            res["status"] = "single_venue"
        if bar and mids:
            med = float(np.median(list(mids.values())))
            res["bar_vs_book_bps"] = round((bar["close"] / med - 1) * 1e4, 2)
            if abs(res["bar_vs_book_bps"]) > bar_close_tol_bps and res["status"] == "ok":
                res["status"] = "bar_book_mismatch"
        out[s] = res
    return out


def anomalies(conn, symbols, interval: str = "1h", lookback: int = 500, k: float = 12.0,
              revert: float = 0.7) -> dict:
    """Podejrzane ceny w ostatnich `lookback` świecach. Tylko raport — dane nie są zmieniane.

    Skok = |zwrot| > k × MAD. Skok jest PODEJRZANY (prawdopodobny błąd danych), gdy:
    - wraca w następnej świecy (≥ `revert` skoku w przeciwną stronę: pojedynczy zły tick), albo
    - jest idiosynkratyczny: mediana zwrotu pozostałych instrumentów w tej świecy < ⅓ skoku.
    Skoki wspólne dla rynku (np. spadek 4–7% wszystkich instrumentów w tej samej godzinie) to ruch rynku:
    raportowane w `market_moves`, nie jako problem. Niespójne OHLC (high < max(open, close) itd.) zawsze."""
    frames = {}
    for s in symbols:
        f = pd.read_sql_query("SELECT ts, open, high, low, close FROM bars WHERE symbol=? AND interval=? "
                              "ORDER BY ts DESC LIMIT ?", conn, params=[s, interval, lookback]).iloc[::-1]
        frames[s] = f.set_index("ts")
    rets = pd.DataFrame({s: np.log(f["close"]).diff() for s, f in frames.items() if len(f)})
    out = {}
    for s, f in frames.items():
        if len(f) < 30:
            out[s] = {"status": "too_short", "n": len(f)}
            continue
        r = rets[s].dropna()
        med = float(np.median(r))
        mad = float(np.median(np.abs(r - med))) or 1e-12
        suspect, market = [], []
        for t in r.index[np.abs(r.to_numpy() - med) > k * mad]:
            x = r.at[t]
            nxt = r.shift(-1).get(t)
            others = rets.drop(columns=[s]).loc[t].dropna() if rets.shape[1] > 1 else pd.Series(dtype=float)
            mkt = float(np.median(others)) if len(others) else None
            if nxt is not None and np.isfinite(nxt) and -nxt * np.sign(x) >= revert * abs(x):
                suspect.append(int(t))
            elif mkt is not None and abs(mkt) < abs(x) / 3:
                suspect.append(int(t))
            else:
                market.append(int(t))
        bad = f[(f["high"] < f[["open", "close"]].max(axis=1)) | (f["low"] > f[["open", "close"]].min(axis=1)) |
                (f[["open", "high", "low", "close"]] <= 0).any(axis=1)].index.tolist()
        out[s] = {"status": "anomaly" if suspect or bad else "ok", "jumps": suspect[-10:], "bad_ohlc": bad[-10:],
                  "market_moves": market[-10:], "mad": round(mad, 6)}
    return out


def api_latency(conn, hours: int = 24) -> dict:
    rows = conn.execute("SELECT provider, latency_ms, status FROM fetch_log WHERE ts >= datetime('now', ?)",
                        (f"-{hours} hours",)).fetchall()
    out: dict = {}
    for p in {r["provider"] for r in rows}:
        lat = np.array([r["latency_ms"] for r in rows if r["provider"] == p and r["latency_ms"] is not None])
        st = [r["status"] for r in rows if r["provider"] == p]
        out[p] = {"n": len(st), "p50_ms": round(float(np.percentile(lat, 50)), 1) if len(lat) else None,
                  "p95_ms": round(float(np.percentile(lat, 95)), 1) if len(lat) else None,
                  "errors": sum(x not in ("ok",) for x in st), "incomplete": st.count("incomplete")}
    return out


def outages(conn, hours: int = 24) -> list[dict]:
    """Instrumenty, dla których w oknie żaden dostawca nie dostarczył danych (wpis health `error`)."""
    rows = conn.execute("SELECT component, ts, detail FROM health WHERE status='error' AND component LIKE 'data:%' "
                        "AND ts >= datetime('now', ?) ORDER BY ts DESC", (f"-{hours} hours",)).fetchall()
    return [{"component": r["component"], "ts": r["ts"], "detail": json.loads(r["detail"] or "{}")} for r in rows]


def report(conn, symbols, now: int | None = None, persist: bool = True) -> dict:
    rep = {"freshness": freshness(conn, symbols, now=now), "cross_venue": cross_venue(conn, symbols),
           "anomalies": anomalies(conn, symbols), "api_latency": api_latency(conn), "outages": outages(conn)}
    problems = [f"{s}: dane {v['status']}" for s, v in rep["freshness"].items() if v["status"] != "fresh"]
    problems += [f"{s}: {v['status']}" for s, v in rep["cross_venue"].items()
                 if v["status"] in ("inconsistent", "bar_book_mismatch")]
    problems += [f"{s}: anomalia ceny" for s, v in rep["anomalies"].items() if v["status"] == "anomaly"]
    problems += [f"{o['component']}: brak odpowiedzi wszystkich dostawców" for o in rep["outages"]]
    rep["problems"] = problems
    rep["status"] = "ok" if not problems else "degraded"
    if persist:
        db.health(conn, "data_quality", rep["status"], {"problems": problems[:50]})
    return rep
