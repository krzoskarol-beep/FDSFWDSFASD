"""Fed a sektory (strategia v20) — bez sieci, na danych syntetycznych i zapisanej tabeli stóp."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd

from market_monitor import fed_sektory as fs
from market_monitor import forward

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v20-fed-sektory.yaml"
P = {"delay_sessions": 0, "groups": "three", "cost_bps_per_side": 10.0}

HTML = """
<h4>2024</h4><table><thead><tr><th>Date</th><th>Increase</th><th>Decrease</th><th>Level (%)</th></tr></thead>
<tbody><tr><td scope="row">December 19</td><td>0</td><td>25</td><td>4.25-4.50</td></tr>
<tr class="alt"><td>September 19</td><td>0</td><td>50</td><td>4.75-5.00</td></tr></tbody></table>
<h4>2008</h4><table><tbody><tr><td>December 16</td><td>...</td><td>75-100</td><td>0-0.25</td></tr>
<tr><td>March 18</td><td>...</td><td>75</td><td>2.25</td></tr></tbody></table>
<h4>2004</h4><table><tbody><tr><td>June 30</td><td>25</td><td>...</td><td>1.25</td></tr></tbody></table>
"""


def test_spec_is_registered_and_hash_checked():
    spec = forward.load_frozen(SPEC)
    assert fs.params_from_spec(spec) == P
    g = fs.groups_for(spec, P)
    assert g == {"easing": ["XLY", "XLF", "XLK"], "tightening": ["XLP", "XLU", "XLV"]}
    assert fs.groups_for(spec, {**P, "groups": "nine"}) == fs.NINE


def test_parse_rates_directions_and_ranges():
    r = fs.parse_rates(HTML)
    assert [(x["date"], x["direction"], x["bp"]) for x in r] == [
        ("2004-06-30", 1, 25.0), ("2008-03-18", -1, -75.0), ("2008-12-16", -1, -100.0),
        ("2024-09-19", -1, -50.0), ("2024-12-19", -1, -25.0)]


def test_fetch_without_network_records_source_and_hash():
    d = fs.fetch_rates(get=lambda url: HTML)
    assert d["source"] == fs.URL and len(d["sha256"]) == 64 and len(d["changes"]) == 5


def test_saved_rates_cover_test_period():
    f = fs.load_rates()
    assert f["date"].min() <= pd.Timestamp("2004-01-01") and len(f) >= 50
    assert f.loc[f["date"] == "2004-06-30", "direction"].item() == 1


def test_regime_switches_on_first_session_after_table_date_and_delay():
    sessions = pd.bdate_range("2024-09-16", periods=10)          # 16.09 (pn) … 27.09
    ch = pd.DataFrame({"date": pd.to_datetime(["2023-07-27", "2024-09-19"]), "direction": [1, -1]})
    r = fs.regimes(ch, sessions)
    assert list(r[:4]) == [1, 1, 1, 1]                            # 19.09 (data z tabeli) jeszcze stary reżim
    assert r[pd.Timestamp("2024-09-20")] == -1
    r3 = fs.regimes(ch, sessions, delay=3)
    assert r3[pd.Timestamp("2024-09-24")] == 1 and r3[pd.Timestamp("2024-09-25")] == -1


def _px(syms, n=12, start="2024-01-01"):
    idx = pd.bdate_range(start, periods=n)
    out = {}
    for k, s in enumerate(syms):
        c = 100.0 * (1 + 0.01 * (k + 1)) ** np.arange(n)
        out[s] = pd.DataFrame({"open": c / 1.001, "close": c}, index=idx)
    return out, idx


def test_simulation_costs_switch_at_open_and_trade_pnl():
    g = {"easing": ["A"], "tightening": ["B"]}
    px, idx = _px(["A", "B"], 6)
    reg = pd.Series([-1, -1, -1, 1, 1, 1], index=idx)
    eq, tr = fs.simulate_usd(px, reg, g, P, idx[0], 1000.0)
    c = 0.001
    per = 1000.0 / (1 + c)
    qa = per / px["A"]["open"].iloc[0]
    assert abs(eq.iloc[0] - qa * px["A"]["close"].iloc[0]) < 1e-9
    v = qa * px["A"]["open"].iloc[3]
    assert len(tr) == 1 and tr[0].symbol == "A" and tr[0].exit_day == str(idx[3].date())
    pnl = v - v * c - per - per * c
    assert abs(tr[0].pnl_pln - pnl) < 1e-9
    assert abs(tr[0].risk_pln - per * 0.15 * math.sqrt(3 / 252)) < 1e-12
    cash = v * (1 - c)
    qb = cash / (1 + c) / px["B"]["open"].iloc[3]
    assert abs(eq.iloc[3] - qb * px["B"]["close"].iloc[3]) < 1e-9


def test_no_look_ahead_future_rates_and_prices_do_not_change_past():
    g = {"easing": ["A", "C"], "tightening": ["B"]}
    n = 80
    idx = pd.bdate_range("2023-01-02", periods=n)
    rng = np.random.default_rng(11)
    px = {s: pd.DataFrame({"open": 0.0, "close": 50 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))}, index=idx)
          for s in "ABC"}
    for df in px.values():
        df["open"] = df["close"].shift(1).fillna(df["close"].iloc[0]) * 1.001
    ch = pd.DataFrame({"date": [idx[5], idx[30], idx[60]], "direction": [-1, 1, -1]})
    reg = fs.regimes(ch, idx)
    eq, tr = fs.simulate_usd(px, reg, g, P, idx[0], 1000.0)
    cut = idx[45]
    ch2 = pd.DataFrame({"date": [idx[5], idx[30], idx[46]], "direction": [-1, 1, -1]})   # inna przyszła decyzja
    px2 = {s: df.copy() for s, df in px.items()}
    for df in px2.values():
        df.loc[df.index > cut, ["open", "close"]] *= 1.8
    eq2, tr2 = fs.simulate_usd(px2, fs.regimes(ch2, idx), g, P, idx[0], 1000.0)
    pd.testing.assert_series_equal(eq[eq.index <= cut], eq2[eq2.index <= cut])
    done = [(t.symbol, t.exit_day, round(t.pnl_pln, 9)) for t in tr if pd.Timestamp(t.exit_day) <= cut]
    done2 = [(t.symbol, t.exit_day, round(t.pnl_pln, 9)) for t in tr2 if pd.Timestamp(t.exit_day) <= cut]
    assert done == done2 and len(done) == 2                       # A i C zamknięte przy zmianie na zacieśnianie
