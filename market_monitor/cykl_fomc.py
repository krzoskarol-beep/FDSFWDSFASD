"""Strategia v17 — parzyste tygodnie cyklu FOMC, SPY / BIL (hipoteza nr 17, profil agresywny, tylko papier).

Specyfikacja zapisana przed kodem i wynikiem: paper-trading/frozen/strategia-v17-cykl-fomc.yaml.
Cieslak, Morse i Vissing-Jorgensen (2019), „Stock Returns over the FOMC Cycle”, Journal of Finance 74(5).

Dzień 0 = dzień komunikatu planowanego posiedzenia FOMC. Czas w dniach roboczych pon.–pt. Tydzień 0 = dni −1…3
(dzień −1 względem następnego posiedzenia), tydzień k ≥ 2 = dni 5k−1…5k+3 względem ostatniego. W sesji z tygodnia
parzystego kapitał zarabia zwrot SPY zamknięcie→zamknięcie, w pozostałych zwrot BIL (albo gotówka). Decyzja zależy
tylko od harmonogramu FOMC publikowanego z góry, nie od cen.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from .research import ClosedTrade

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v17-cykl-fomc.yaml"
DATES = ROOT / "paper-trading" / "dane" / "fomc-posiedzenia.json"
KEY = "cykl_fomc"
FED = "https://www.federalreserve.gov"
R_VOL = 0.15                       # R = wartość pozycji × 15% × √(n/252)

MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct",
                                          "nov", "dec"])}
SKIP = re.compile(r"unscheduled|cancel|notation|conference call", re.I)


# ------------------------------------------------------------------ kalendarz FOMC

def _end_date(text: str, year: int) -> date:
    """Ostatni dzień posiedzenia z napisu typu „April 27-28”, „Jan/Feb 31-1”, „July 31-August 1”, „March 16”."""
    months = [MONTHS[m.lower()[:3]] for m in re.findall(r"[A-Za-z]+", text) if m.lower()[:3] in MONTHS]
    days = [int(x) for x in re.findall(r"\d{1,2}", text)]
    if not months or not days:
        raise ValueError(f"Nie rozpoznano daty posiedzenia: {text!r}")
    return date(year, months[-1], days[-1])


def _text(fragment: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment)).strip()


def parse_historical(raw: str, year: int) -> list[date]:
    """Strona fomchistorical{rok}.htm: nagłówki h5 „April 27-28 Meeting - 2010”. Tylko planowane posiedzenia."""
    out = []
    for m in re.finditer(r"<h5[^>]*>(.*?)</h5>", raw, re.S):
        t = _text(m.group(1))
        if not t.endswith(f"- {year}") or "Meeting" not in t or SKIP.search(t):
            continue
        out.append(_end_date(t.split(" Meeting")[0], year))
    if not out:
        raise ValueError(f"Rocznik FOMC {year} bez planowanych posiedzeń")
    return sorted(set(out))


def parse_calendar(raw: str) -> dict[int, list[date]]:
    """Strona fomccalendars.htm: panele „RRRR FOMC Meetings”, w nich miesiąc i dni. Tylko planowane posiedzenia."""
    out: dict[int, list[date]] = {}
    parts = re.split(r"(\d{4}) FOMC Meetings", raw)
    for y, body in zip(parts[1::2], parts[2::2]):
        year = int(y)
        for m in re.finditer(r'fomc-meeting__month[^>]*>(.*?)</div>\s*<div class="fomc-meeting__date[^>]*>(.*?)</div>',
                             body, re.S):
            month, days = _text(m.group(1)), _text(m.group(2))
            if SKIP.search(days) or SKIP.search(month):
                continue
            out.setdefault(year, []).append(_end_date(f"{month} {days}", year))
    return {y: sorted(set(v)) for y, v in out.items()}


def fetch_dates(first_year: int = 2010, get=None, today: date | None = None) -> dict:
    """Pobiera daty planowanych posiedzeń (dzień komunikatu) z federalreserve.gov. Zwraca zapis do pliku JSON."""
    from . import history_lab

    get = get or history_lab.download
    today = today or date.today()
    meta, by_year = [], {}
    url = f"{FED}/monetarypolicy/fomccalendars.htm"
    raw = get(url)
    meta.append({"url": url, "sha256": hashlib.sha256(raw).hexdigest()})
    cal = parse_calendar(raw.decode("utf-8", "replace"))
    for y in range(first_year, today.year + 2):
        if y in cal:
            by_year[y] = cal[y]
            continue
        if y > today.year:
            continue
        url = f"{FED}/monetarypolicy/fomchistorical{y}.htm"
        raw = get(url)
        meta.append({"url": url, "sha256": hashlib.sha256(raw).hexdigest()})
        by_year[y] = parse_historical(raw.decode("utf-8", "replace"), y)
    dates = sorted(str(d) for v in by_year.values() for d in v)
    return {"zrodlo": "federalreserve.gov — kalendarz FOMC (planowane posiedzenia, dzień komunikatu)",
            "pobrano": str(today), "posiedzenia": dates, "pliki": meta}


def load_dates(path: Path = DATES) -> list[pd.Timestamp]:
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    return [pd.Timestamp(x) for x in d["posiedzenia"]]


# ------------------------------------------------------------------ tygodnie cyklu

def even_mask(sessions: pd.DatetimeIndex, meetings: list[pd.Timestamp], weeks=(0, 2, 4, 6)) -> pd.Series:
    """True dla sesji należących do parzystych tygodni cyklu (zwrot tej sesji zarabia SPY)."""
    m = np.array(sorted(pd.Timestamp(x).normalize() for x in meetings), dtype="datetime64[D]")
    s = sessions.normalize().values.astype("datetime64[D]")
    ranges = []
    for w in weeks:
        ranges.append((0, 3) if w == 0 else (5 * w - 1, 5 * w + 3))
    out = np.zeros(len(s), dtype=bool)
    for i, t in enumerate(s):
        j = np.searchsorted(m, t, side="right")            # m[j-1] ≤ t < m[j]
        if j > 0:
            k = int(np.busday_count(m[j - 1], t))           # dni robocze od ostatniego dnia 0
            if any(lo <= k <= hi for lo, hi in ranges):
                out[i] = True
        if 0 in weeks and j < len(m) and int(np.busday_count(t, m[j])) == 1:
            out[i] = True                                    # dzień −1 przed następnym posiedzeniem
    return pd.Series(out, index=sessions)


# ------------------------------------------------------------------ symulacja

def params_from_spec(spec: dict) -> dict:
    return {"cost_bps_per_side": float(spec["costs"]["cost_bps_per_side"]),
            "even_weeks": [int(x) for x in spec["signal"]["even_weeks"]],
            "off_asset": str(spec["signal"]["off_asset"])}


def simulate_usd(spy: pd.Series, off: pd.Series | None, mask: pd.Series, p: dict, start, capital: float):
    """Krzywa kapitału na zamknięciach i pobyty w SPY. Zmiana pozycji na zamknięciu sesji poprzedzającej."""
    idx = spy.index[spy.index >= pd.Timestamp(start)]
    cash = p["off_asset"] == "cash"
    cost = p["cost_bps_per_side"] / 10_000
    eq = capital
    held = None                                            # "SPY" / "OFF" / None (przed pierwszą decyzją)
    values, trades = [], []
    stint = None
    for k, day in enumerate(idx):
        if k > 0:
            prev = idx[k - 1]
            want = "SPY" if bool(mask.get(day, False)) else "OFF"
            if want != held:
                sides = (0 if held is None or (held == "OFF" and cash) else 1) + (0 if want == "OFF" and cash else 1)
                if held == "SPY" and stint is not None:     # zamknięcie pobytu na zamknięciu prev (po koszcie sprzedaży)
                    out = eq * (1 - cost)
                    _close(trades, stint, prev, spy, out)
                    eq = out
                    sides -= 1
                pre = eq                                   # koszty wejścia obciążają pobyt w SPY
                eq *= (1 - cost) ** max(sides, 0)
                if want == "SPY":
                    stint = {"start": prev, "value": pre, "n": 0}
                held = want
            if held == "SPY":
                eq *= float(spy[day]) / float(spy[prev])
                stint["n"] += 1
            elif not cash and off is not None and day in off.index and prev in off.index:
                eq *= float(off[day]) / float(off[prev])
        values.append(eq)
    if held == "SPY" and stint is not None and stint["n"] > 0:  # pobyt otwarty na końcu danych — wycena bez kosztu
        _close(trades, stint, idx[-1], spy, eq)
    return pd.Series(values, index=idx), trades


def _close(trades: list, stint: dict, day, spy: pd.Series, out: float) -> None:
    v0 = stint["value"]
    n = max(stint["n"], 1)
    r_unit = v0 * R_VOL * math.sqrt(n / 252)
    pnl = out - v0
    trades.append(ClosedTrade(KEY, "SPY", str(stint["start"].date()), str(stint["start"].date()), str(day.date()), 0,
                              float(spy[stint["start"]]), float(spy[day]), r_unit, pnl, pnl / r_unit,
                              f"tydzień parzysty ({n} sesji)"))


def run_variant(spy, off, meetings, p: dict, spec: dict, fx: pd.Series, start):
    from . import momentum, spy_zmiennosc

    k0 = float(fx.sort_index().asof(pd.Timestamp(start)))
    capital = float(spec["portfolio"]["capital_pln"]) / k0
    mask = even_mask(spy.index, meetings, p["even_weeks"])
    eq, trades = simulate_usd(spy, off, mask, p, start, capital)
    a, b = str(eq.index[0].date()), str(eq.index[-1].date())
    spy_usd = spy_zmiennosc.buy_hold(spy, a, b)
    spy_pln = spy_zmiennosc.buy_hold(spy_zmiennosc.to_pln(spy, fx), a, b)
    risk = R_VOL * math.sqrt(5 / 252)
    run = spy_zmiennosc.dual_run(eq, trades, fx, spy, spec, capital, risk,
                                 ew_usd=spy_usd["cagr_pct"] if spy_usd else None,
                                 ew_pln=spy_pln["cagr_pct"] if spy_pln else None)
    run.params = dict(p)
    sess = mask[mask.index >= pd.Timestamp(start)]
    gross = pd.Series([t.exit / t.entry - 1 for t in trades])
    run.info = {"pobyty": len(trades), "udzial_sesji_w_spy": float(sess.mean()) if len(sess) else None,
                "sredni_zwrot_pobytu_brutto_pct": float(gross.mean() * 100) if len(gross) else None,
                "trafnosc_brutto": float((gross > 0).mean()) if len(gross) else None, "equity_usd": eq}
    run.exposure = float(sess.mean()) if len(sess) else None
    run.yearly = momentum.yearly_returns(spy_zmiennosc.to_pln(eq, fx))
    return run


def load_data(cache=None):
    from . import datastore

    own = cache is None
    cache = cache or datastore.connect()
    try:
        d = datastore.load(cache, ["SPY", "BIL"], adjusted=True)
        raw = datastore.load(cache, ["PLN=X"], adjusted=False)
    finally:
        if own:
            cache.close()
    if "SPY" not in d or "BIL" not in d or "PLN=X" not in raw:
        raise RuntimeError("brak notowań SPY, BIL albo kursu USD/PLN — badanie nie rusza bez kompletu danych")
    return d["SPY"]["close"].dropna(), d["BIL"]["close"].dropna(), raw["PLN=X"]["close"]


def _period(eq: pd.Series, spy: pd.Series, a, b) -> dict:
    e = eq[(eq.index >= a) & (eq.index < b)]
    s = spy[(spy.index >= a) & (spy.index < b)]
    if len(e) < 2:
        return {}
    yrs = (e.index[-1] - e.index[0]).days / 365.25
    return {"od": str(e.index[0].date()), "do": str(e.index[-1].date()),
            "cagr_pct": float((e.iloc[-1] / e.iloc[0]) ** (1 / yrs) - 1) * 100,
            "spy_cagr_pct": float((s.iloc[-1] / s.iloc[0]) ** (1 / yrs) - 1) * 100}


def run_study(spec_path: Path | str = SPEC, progress=print, cache=None, data=None, meetings=None):
    from . import forward

    spec = forward.load_frozen(spec_path)
    spy, bil, fx = data if data is not None else load_data(cache)
    meetings = meetings if meetings is not None else load_dates()
    start = pd.Timestamp(spec["period"]["test_start"])
    split = pd.Timestamp(spec["period"]["split"])
    base = params_from_spec(spec)
    progress(f"Wariant główny {base}…")
    main = run_variant(spy, bil, meetings, base, spec, fx, start)
    main.label = "główny (zapisany z góry)"
    rob = []
    for v in spec["robustness"]["variants"]:
        q = dict(base)
        q.update(v)
        progress(f"Odporność {v}…")
        r = run_variant(spy, bil, meetings, q, spec, fx, start)
        r.label = ", ".join(f"{k}={v[k]}" for k in v)
        rob.append(r)
    eq = main.info["equity_usd"]
    used = [m for m in meetings if start - pd.Timedelta(days=60) <= m <= spy.index[-1]]
    cov = {"posiedzen": len(used), "pierwsze": str(used[0].date()) if used else None,
           "ostatnie": str(used[-1].date()) if used else None,
           "w_probie": _period(eq, spy, start, split), "poza_proba": _period(eq, spy, split, spy.index[-1] + pd.Timedelta(days=1))}
    return main, rob, cov
