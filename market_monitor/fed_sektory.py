"""Strategia v20 — rotacja sektorów wg kierunku polityki Fed (hipoteza nr 21, papier).

Specyfikacja zapisana przed kodem i wynikiem: paper-trading/frozen/strategia-v20-fed-sektory.yaml.
Conover, Jensen, Johnson i Mercer (2008); Jensen, Mercer i Johnson (1996).

Reżim = kierunek ostatniej zmiany docelowej stopy Fed (tabela ze strony Fed). Zmiana portfela na otwarciu pierwszej
sesji PO dacie z tabeli: do 2008 r. tabela podaje dzień komunikatu (komunikat po południu, po otwarciu), później dzień
wejścia w życie (dzień po komunikacie) — „sesja po dacie” jest w obu przypadkach bez zaglądania w przyszłość
(w drugim kosztem jednego dnia opóźnienia).
"""
from __future__ import annotations

import hashlib
import html
import json
import math
import re
from datetime import date
from pathlib import Path

import pandas as pd

from .research import ClosedTrade

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v20-fed-sektory.yaml"
DATA = ROOT / "paper-trading" / "dane" / "fed-stopy.json"
URL = "https://www.federalreserve.gov/monetarypolicy/openmarket.htm"
KEY = "fed_sektory"
R_VOL = 0.15
NINE = {"easing": ["XLB", "XLE", "XLF", "XLI", "XLK", "XLY"], "tightening": ["XLP", "XLU", "XLV"]}
MONTHS = {m: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August",
                                      "September", "October", "November", "December"], 1)}


def params_from_spec(spec: dict) -> dict:
    return {"delay_sessions": int(spec["signal"]["delay_sessions"]), "groups": spec["signal"]["groups"],
            "cost_bps_per_side": float(spec["costs"]["cost_bps_per_side"])}


def groups_for(spec: dict, p: dict) -> dict[str, list[str]]:
    if p["groups"] == "nine":
        return NINE
    return {"easing": list(spec["universe"]["easing"]), "tightening": list(spec["universe"]["tightening"])}


def _num(cell: str) -> float:
    c = cell.strip()
    if c in ("", "...", "…"):
        return 0.0
    return float(c.split("-")[-1])          # „75-100” → 100 (zakres zmiany)


def parse_rates(raw: str) -> list[dict]:
    """Zmiany stopy z tabel roku (<h4>YYYY</h4> + tabela Date | Increase | Decrease | Level)."""
    out = []
    for m in re.finditer(r"<h4>(\d{4})</h4>(.*?)</table>", raw, flags=re.S):
        year = int(m.group(1))
        for row in re.findall(r"<tr[^>]*>(.*?)</tr>", m.group(2), flags=re.S):
            cells = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip()
                     for c in re.findall(r"<td[^>]*>(.*?)</td>", row, flags=re.S)]
            if len(cells) < 4:
                continue
            d = re.match(r"([A-Z][a-z]+)\s+(\d{1,2})", cells[0])
            if not d or d.group(1) not in MONTHS:
                continue
            inc, dec = _num(cells[1]), _num(cells[2])
            if inc == dec:
                continue
            out.append({"date": date(year, MONTHS[d.group(1)], int(d.group(2))).isoformat(),
                        "direction": 1 if inc > dec else -1, "bp": inc if inc > dec else -dec,
                        "level": cells[3]})
    return sorted(out, key=lambda r: r["date"])


def fetch_rates(get=None) -> dict:
    if get is None:
        import urllib.request

        def get(url: str) -> str:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (market-monitor)"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read().decode("utf-8")
    raw = get(URL)
    return {"source": URL, "sha256": hashlib.sha256(raw.encode("utf-8")).hexdigest(),
            "fetched": date.today().isoformat(), "changes": parse_rates(raw)}


def load_rates(path: Path = DATA) -> pd.DataFrame:
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    f = pd.DataFrame(d["changes"])
    f["date"] = pd.to_datetime(f["date"])
    return f


def regimes(changes: pd.DataFrame, sessions: pd.DatetimeIndex, delay: int = 0) -> pd.Series:
    """Reżim obowiązujący na OTWARCIU każdej sesji: +1 zacieśnianie, −1 łagodzenie (0 = brak danych)."""
    out = pd.Series(0, index=sessions, dtype=int)
    for r in changes.sort_values("date").itertuples():
        k = sessions.searchsorted(r.date, side="right") + delay      # pierwsza sesja PO dacie z tabeli
        if k < len(sessions):
            out.iloc[k:] = int(r.direction)
    return out


def simulate_usd(px: dict[str, pd.DataFrame], reg: pd.Series, groups: dict, p: dict, start, capital: float):
    """Zmiana grupy na otwarciu sesji, w której zmienia się reżim; w reżimie kupuj i trzymaj."""
    cal = reg.index[reg.index >= pd.Timestamp(start)]
    cost = p["cost_bps_per_side"] / 10_000
    hold: dict[str, float] = {}
    cash = capital
    eq, trades, opened = {}, [], {}

    def val(sym, d, col):
        return float(px[sym][col].get(d))

    def r_unit(v0, n):
        return v0 * R_VOL * math.sqrt(max(n, 1) / 252)

    cur = None
    for i, d in enumerate(cal):
        want = "tightening" if reg[d] > 0 else "easing"
        if want != cur:
            for s, q in hold.items():                     # sprzedaż na otwarciu
                v = q * val(s, d, "open")
                c = v * cost
                cash += v - c
                v0, n0, k0, c0 = opened.pop(s)
                n = i - k0
                pnl = v - c - v0 - c0
                trades.append(ClosedTrade(KEY, s, str(cal[k0].date()), str(cal[k0].date()), str(d.date()), 0,
                                          0.0, 0.0, r_unit(v0, n), pnl, pnl / r_unit(v0, n), f"reżim {cur}"))
            hold = {}
            syms = groups[want]
            per = cash / len(syms) / (1 + cost)
            for s in syms:
                o = val(s, d, "open")
                hold[s] = per / o
                opened[s] = (per, 0, i, per * cost)
                cash -= per * (1 + cost)
            cur = want
        eq[d] = cash + sum(q * val(s, d, "close") for s, q in hold.items())
    return pd.Series(eq, dtype=float), trades


def equal_weight_usd(px: dict[str, pd.DataFrame], syms: list[str], cal: pd.DatetimeIndex, p: dict, capital: float):
    cost = p["cost_bps_per_side"] / 10_000
    h = {s: capital / len(syms) * (1 - cost) / float(px[s]["close"][cal[0]]) for s in syms}
    eq = {}
    for k, d in enumerate(cal):
        v = sum(q * float(px[s]["close"][d]) for s, q in h.items())
        if k > 0 and d.month != cal[k - 1].month:
            tgt = v / len(syms)
            turn = sum(abs(q * float(px[s]["close"][d]) - tgt) for s, q in h.items())
            v -= turn * cost
            h = {s: v / len(syms) / float(px[s]["close"][d]) for s in syms}
        eq[d] = v
    return pd.Series(eq, dtype=float)


def run_variant(data, spec: dict, p: dict, start):
    from . import momentum, spy_zmiennosc

    px, changes, fx = data
    k0 = float(fx.sort_index().asof(pd.Timestamp(start)))
    capital = float(spec["portfolio"]["capital_pln"]) / k0
    g = groups_for(spec, p)
    syms = g["easing"] + g["tightening"]
    sessions = px["SPY"].index
    for s in syms:
        sessions = sessions[sessions.isin(px[s].index)]
    reg = regimes(changes, sessions, p["delay_sessions"])
    eq, trades = simulate_usd(px, reg, g, p, start, capital)
    six = list(spec["universe"]["easing"]) + list(spec["universe"]["tightening"])
    ew = equal_weight_usd(px, six, eq.index, p, capital)
    a, b = str(eq.index[0].date()), str(eq.index[-1].date())
    ew_usd = spy_zmiennosc.buy_hold(ew, a, b)
    ew_pln = spy_zmiennosc.buy_hold(spy_zmiennosc.to_pln(ew, fx), a, b)
    run = spy_zmiennosc.dual_run(eq, trades, fx, px["SPY"]["close"], spec, capital, R_VOL / 3,
                                 ew_usd=ew_usd["cagr_pct"] if ew_usd else None,
                                 ew_pln=ew_pln["cagr_pct"] if ew_pln else None)
    run.params = dict(p)
    r = reg[reg.index >= pd.Timestamp(start)]
    run.info = {"zmiany_rezimu": int((r.diff().fillna(0) != 0).sum()), "udzial_zaciesniania": float((r > 0).mean()),
                "ew_cagr_usd": ew_usd["cagr_pct"] if ew_usd else None}
    run.exposure = 1.0
    run.yearly = momentum.yearly_returns(spy_zmiennosc.to_pln(eq, fx))
    return run


def load_data(cache=None):
    from . import datastore

    syms = sorted(set(NINE["easing"] + NINE["tightening"] + ["SPY"]))
    own = cache is None
    cache = cache or datastore.connect()
    try:
        d = datastore.load(cache, syms, adjusted=True)
        raw = datastore.load(cache, ["PLN=X"], adjusted=False)
    finally:
        if own:
            cache.close()
    missing = [s for s in syms if s not in d] + ([] if "PLN=X" in raw else ["PLN=X"])
    if missing:
        raise RuntimeError(f"brak notowań {missing} — badanie nie rusza bez kompletu danych")
    return {s: d[s][["open", "close"]].dropna() for s in syms}, load_rates(), raw["PLN=X"]["close"]


def run_study(spec_path: Path | str = SPEC, progress=print, cache=None, data=None):
    from . import forward

    spec = forward.load_frozen(spec_path)
    data = data if data is not None else load_data(cache)
    start = pd.Timestamp(spec["period"]["test_start"])
    base = params_from_spec(spec)
    progress(f"Wariant główny {base}…")
    main = run_variant(data, spec, base, start)
    main.label = "główny (zapisany z góry)"
    rob = []
    for v in spec["robustness"]["variants"]:
        q = dict(base)
        q.update(v)
        progress(f"Odporność {v}…")
        r = run_variant(data, spec, q, start)
        r.label = ", ".join(f"{k}={v[k]}" for k in v)
        rob.append(r)
    ch = data[1]
    cov = {"zmian_stopy": int((ch["date"] >= start).sum()), "pierwsza": str(ch["date"].min().date()),
           "ostatnia": str(ch["date"].max().date())}
    return main, rob, cov
