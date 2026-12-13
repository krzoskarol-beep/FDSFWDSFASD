"""Strategia v6 — kopiowanie Berkshire Hathaway z raportów 13F (hipoteza nr 8, profil agresywny, tylko papier).

Specyfikacja zapisana przed kodem, danymi i wynikiem: paper-trading/frozen/strategia-v6-berkshire-13f.yaml.

Bez zaglądania w przyszłość: wejście na otwarciu pierwszej sesji, która zaczyna się po przyjęciu raportu przez EDGAR
(acceptance_datetime, przeliczone na czas Nowego Jorku: przed 9:30 → ta sama sesja, inaczej następna). Skład portfela
pochodzi wyłącznie z raportu przyjętego przed wejściem. Wyjście na otwarciu sesji wejścia z następnego raportu.
Stop sprawdzany od minimum dnia wejścia; luka pod stop → wyjście na otwarciu.

Migawki 13F: paper-trading/wieloryby/13f-<cik>-<kwartał>.json (format `snapshot_from_alexandria`).
Mapowanie emitent → ticker: paper-trading/wieloryby/tickery.json (CUSIP → ticker, sprawdzone ręcznie z nazwami Yahoo).
"""
from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from . import momentum, proby, wieloryby
from .research import PortfolioPolicy, benchmark, metrics, simulate_portfolio
from .strategies import Cand

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v6-berkshire-13f.yaml"
DIR = ROOT / "paper-trading" / "wieloryby"
TICKERS = DIR / "tickery.json"
KEY = "berkshire_13f"
NY = "America/New_York"


# ------------------------------------------------------------------ migawki 13F

def snapshot_from_alexandria(x: dict) -> dict:
    """Wynik `sec-gov/filings/holdings_13f` → zwięzła migawka (pozycje zsumowane po CUSIP i rodzaju opcji)."""
    fl = x["filing"]
    agg: dict = defaultdict(lambda: dict(shares=0, value=0))
    for h in x["holdings"]:
        if h.get("shares_or_principal_type") != "SH":
            continue
        k = (h["cusip"].upper(), h.get("put_call") or "")
        a = agg[k]
        a.update(issuer=h["issuer"], cusip=k[0], klasa=h.get("class"), put_call=h.get("put_call"))
        a["shares"] += h["shares_or_principal"]
        a["value"] += h["value"]
    return dict(manager=x["manager"]["name"], cik=fl["cik"], report_date=fl["report_date"],
                filing_date=fl["filing_date"], acceptance_datetime=fl.get("acceptance_datetime"),
                form=fl.get("form"), accession=fl["accession_number"], source_url=x.get("source_url"),
                value_unit=x.get("value_unit"),
                zrodlo="SEC EDGAR 13F-HR (przez Firecrawl Alexandria, sec-gov/filings/holdings_13f)",
                holdings=sorted(agg.values(), key=lambda a: -a["value"]))


@dataclass
class Filing:
    report_date: str
    accepted: pd.Timestamp            # czas Nowego Jorku
    holdings: pd.DataFrame            # klucz, issuer, cusips, value — po emitencie, malejąco po wartości


def filing_from_snapshot(d: dict) -> Filing | None:
    if not d.get("acceptance_datetime") or (d.get("form") or "13F-HR") != "13F-HR":
        return None
    rows = [h for h in d["holdings"] if not h.get("put_call")]
    df = pd.DataFrame(rows, columns=["issuer", "cusip", "value"])
    df["klucz"] = df["issuer"].map(wieloryby.norm_name)
    g = (df.groupby("klucz", as_index=False)
           .agg(issuer=("issuer", "first"), cusips=("cusip", lambda s: sorted(set(s))), value=("value", "sum"))
           .sort_values("value", ascending=False).reset_index(drop=True))
    t = pd.Timestamp(d["acceptance_datetime"])
    t = (t.tz_localize("UTC") if t.tzinfo is None else t).tz_convert(NY)
    return Filing(d["report_date"], t, g)


def load_filings(cik: str, directory: Path = DIR) -> list[Filing]:
    out = []
    for p in sorted(Path(directory).glob(f"13f-{int(cik)}-*.json")):
        f = filing_from_snapshot(json.loads(p.read_text(encoding="utf-8")))
        if f is not None:
            out.append(f)
    return sorted(out, key=lambda f: f.accepted)


def load_ticker_map(path: Path = TICKERS) -> dict[str, str]:
    return json.loads(path.read_text(encoding="utf-8")) if Path(path).exists() else {}


# ------------------------------------------------------------------ sygnał

def entry_index(sessions: pd.DatetimeIndex, accepted: pd.Timestamp) -> int | None:
    """Pierwsza sesja, której otwarcie (9:30 NY) jest po przyjęciu raportu."""
    t = accepted.tz_convert(NY) if accepted.tzinfo else accepted.tz_localize(NY)
    d = pd.Timestamp(t.date())
    before_open = (t.hour, t.minute) < (9, 30)
    i = sessions.searchsorted(d, side="left" if before_open else "right")
    return int(i) if i < len(sessions) else None


def picks(f: Filing, p: dict, tickers: dict[str, str]) -> tuple[list[tuple[str, float]], list[str]]:
    """(ticker, waga) dla top_n emitentów raportu oraz lista pominiętych (bez tickera).
    Pominięta spółka zajmuje miejsce w top_n — jej część zostaje w gotówce (bez dobierania kolejnej)."""
    top = f.holdings.head(p["top_n"])
    total = top["value"].sum()
    out, missing = [], []
    for r in top.itertuples():
        t = next((tickers[c] for c in r.cusips if c in tickers), None)
        if t is None:
            missing.append(r.issuer)
            continue
        w = r.value / total if p["weighting"] == "value" and total else 1.0 / p["top_n"]
        out.append((t, float(w)))
    return out, missing


def candidates(u: dict, filings: list[Filing], p: dict, tickers: dict[str, str]) -> tuple[list[Cand], dict]:
    cal = u["calendar"]
    info = {"pominiete": defaultdict(int), "brak_notowan": defaultdict(int), "raporty": 0}
    idx = [entry_index(cal, f.accepted) for f in filings]
    out: list[Cand] = []
    for j, f in enumerate(filings):
        i_cal = idx[j]
        if i_cal is None:
            continue
        entry_day = cal[i_cal]
        nxt = idx[j + 1] if j + 1 < len(filings) else None
        exit_day = cal[nxt] if nxt is not None else None
        info["raporty"] += 1
        chosen, missing = picks(f, p, tickers)
        for m in missing:
            info["pominiete"][m] += 1
        for sym, w in chosen:
            df = u["data"].get(sym)
            if df is None or entry_day not in df.index:
                info["brak_notowan"][sym] += 1
                continue
            o, l = df["open"].to_numpy(float), df["low"].to_numpy(float)
            scale = df["scale"].to_numpy(float) if "scale" in df else np.ones(len(df))
            pos = {d: k for k, d in enumerate(df.index)}
            i = pos[entry_day]
            entry = o[i]
            stop = entry * (1 - p["stop_pct"])
            last = pos.get(exit_day) if exit_day is not None else None
            if exit_day is not None and last is None:          # brak notowań w dniu wyjścia: pierwsza sesja po nim
                later = [k for d, k in pos.items() if d > exit_day]
                last = min(later) if later else None
            end = last if last is not None else len(df)
            ex = None
            for k in range(i, end):
                if k > i and o[k] <= stop:
                    ex = (k, o[k], True, "stop (luka na otwarciu)")
                    break
                if l[k] <= stop:
                    ex = (k, stop, False, "stop")
                    break
            if ex is None and last is not None:
                ex = (last, o[last], True, "następny raport 13F")
            params = dict(p, risk_mult=w * p["top_n"])
            if ex is None:
                out.append(Cand(p["key"], sym, entry_day, entry_day, float(entry), float(stop), None, None, False,
                                "otwarta", float(scale[i]), w, params))
            else:
                k, px, at_open, why = ex
                out.append(Cand(p["key"], sym, entry_day, entry_day, float(entry), float(stop), df.index[k],
                                float(px), at_open, why, float(scale[i]), w, params))
    return out, info


# ------------------------------------------------------------------ badanie

def params_from_spec(spec: dict) -> dict:
    s = spec["signal"]
    return {"top_n": int(s["top_n"]), "weighting": s["weighting"], "stop_pct": float(s["stop_pct"]),
            "risk_pct": float(spec["portfolio"]["risk_pct"]), "key": spec.get("strategy_key", KEY)}


def policy_for(p: dict) -> PortfolioPolicy:
    """Po równo: ryzyko risk_pct przy stopie stop_pct = risk_pct/stop_pct kapitału na spółkę (2,5%/25% = 10%).
    Ryzyko skalowane z liczbą pozycji, żeby top 5 i top 20 też inwestowały cały kapitał."""
    rp = p["risk_pct"] * 10 / p["top_n"]
    return PortfolioPolicy(name=p.get("key", KEY), risk_pct=rp, max_positions=p["top_n"])


def exposure(res, calendar: pd.DatetimeIndex, start: pd.Timestamp) -> float | None:
    days = calendar[calendar >= start]
    if not len(days) or not res.trades:
        return None
    held = pd.Series(False, index=days)
    for t in res.trades:
        held[(days >= pd.Timestamp(t.entry_day)) & (days <= pd.Timestamp(t.exit_day))] = True
    return float(held.mean())


def simulate(u: dict, filings: list[Filing], p: dict, spec: dict, tickers: dict, cache=None):
    cands, info = candidates(u, filings, p, tickers)
    cal = u["calendar"]
    start = pd.Timestamp(spec["period"]["test_start"])
    end = cal[-1] + pd.Timedelta(days=1)
    capital = float(spec["portfolio"]["capital_pln"])
    res = simulate_portfolio(cands, u["closes"], cal, u["fx"], start, end, capital=capital, policy=policy_for(p))
    m = metrics(res, capital)
    run = momentum.MomentumRun("", p, m, yearly=momentum.yearly_returns(res.equity))
    if m.get("start"):
        b = benchmark("US", m["start"], m["end"], cache)
        run.spy_cagr = b["cagr_pct"] if b else None
        run.spy_dd = b["max_dd_pct"] if b else None
    run.dsr = proby.dsr_from_equity(res.equity, proby.n_dla(spec.get("id", "")))
    run.status, run.reasons = momentum.apply_aggressive_gate(m, spec["gate"], run.spy_cagr, None, run.dsr)
    run.exposure = exposure(res, cal, start)
    r = np.array([c.exit / c.entry - 1 for c in cands if c.exit is not None and c.entry_day >= start])
    run.gross = {"n": int(len(r)), "mean_pct": float(r.mean() * 100) if len(r) else None,
                 "win_pct": float((r > 0).mean() * 100) if len(r) else None}
    run.info = info
    return run


def brk_cagr(u: dict, start: str, end: str) -> float | None:
    """Porównanie informacyjne: kupno i trzymanie BRK-B w PLN w tym samym okresie."""
    df = u["data"].get("BRK-B")
    fx = u["fx"]
    if df is None or fx is None:
        return None
    c = df["close"].loc[start:end]
    f = fx.reindex(c.index).ffill().bfill()
    if len(c) < 2:
        return None
    v = c * f
    years = (c.index[-1] - c.index[0]).days / 365.25
    return float((v.iloc[-1] / v.iloc[0]) ** (1 / years) - 1) * 100


def run_study(spec_path: Path | str = SPEC, progress=print, cache=None):
    from . import datastore, forward

    spec = forward.load_frozen(spec_path)
    filings = load_filings(spec["universe"]["cik"])
    tickers = load_ticker_map()
    syms = sorted(set(tickers.values()) | {"BRK-B"})
    own = cache is None
    cache = cache or datastore.connect()
    try:
        progress(f"Raporty 13F: {len(filings)}; tickery: {len(syms)} — ładowanie notowań…")
        u = momentum.etf_universe(cache, syms)
        base = params_from_spec(spec)
        progress(f"Wariant główny {base}…")
        main = simulate(u, filings, base, spec, tickers, cache)
        main.label = "główny (zapisany z góry)"
        rob = []
        for v in spec["robustness"]["variants"]:
            q = dict(base)
            q.update(v)
            progress(f"Odporność {v}…")
            r = simulate(u, filings, q, spec, tickers, cache)
            r.label = ", ".join(f"{k}={v[k]}" for k in v)
            rob.append(r)
        m = main.metrics
        cov = {"raporty": len(filings),
               "pierwszy": filings[0].report_date if filings else None,
               "ostatni": filings[-1].report_date if filings else None,
               "brk_cagr": brk_cagr(u, m.get("start"), m.get("end")) if m.get("start") else None}
    finally:
        if own:
            cache.close()
    return main, rob, cov
