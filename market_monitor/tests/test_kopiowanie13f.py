"""Testy bez sieci: strategia v6 — kopiowanie Berkshire z 13F."""
import numpy as np
import pandas as pd

from market_monitor import forward
from market_monitor import kopiowanie13f as k

P = {"top_n": 2, "weighting": "equal", "stop_pct": 0.25, "risk_pct": 0.025, "key": "berkshire_13f"}


def snap(report, accepted, holdings, form="13F-HR"):
    return {"manager": "BERKSHIRE HATHAWAY INC", "cik": "0001067983", "report_date": report, "filing_date": report,
            "acceptance_datetime": accepted, "form": form, "accession": "x", "holdings": holdings}


def h(issuer, cusip, value, put_call=None):
    return {"issuer": issuer, "cusip": cusip, "klasa": "COM", "put_call": put_call, "shares": 1, "value": value}


def test_specyfikacja_zamrozona_i_hash_zgodny():
    spec = forward.load_frozen(k.SPEC)
    p = k.params_from_spec(spec)
    assert p == {"top_n": 10, "weighting": "equal", "stop_pct": 0.25, "risk_pct": 0.025, "key": "berkshire_13f"}
    assert spec["gate"]["min_deflated_sharpe"] == 0.95
    pol = k.policy_for(p)
    assert pol.max_positions == 10 and abs(pol.risk_pct / p["stop_pct"] - 0.10) < 1e-12   # 10% kapitału na spółkę


def test_sesja_wejscia_po_przyjeciu_raportu():
    cal = pd.bdate_range("2026-11-09", "2026-11-20")         # pn 9.11 … pt 20.11
    ts = lambda s: pd.Timestamp(s)
    # 21:00 UTC = 16:00 NY w piątek 13.11 → poniedziałek 16.11
    assert cal[k.entry_index(cal, ts("2026-11-13T21:00:04Z"))] == ts("2026-11-16")
    # 13:00 UTC = 8:00 NY → ta sama sesja
    assert cal[k.entry_index(cal, ts("2026-11-12T13:00:00Z"))] == ts("2026-11-12")
    # 14:31 UTC = 9:31 NY → następna sesja (otwarcie już minęło)
    assert cal[k.entry_index(cal, ts("2026-11-12T14:31:00Z"))] == ts("2026-11-13")
    assert k.entry_index(cal, ts("2026-11-20T22:00:00Z")) is None


def test_migawka_klasy_sumowane_opcje_i_korekty_pominiete():
    f = k.filing_from_snapshot(snap("2026-09-30", "2026-11-14T21:00:00Z", [
        h("ALPHABET INC", "A1", 100), h("ALPHABET INC", "C1", 50), h("APPLE INC", "AP", 120),
        h("APPLE INC", "AP", 999, put_call="Put")]))
    assert list(f.holdings.issuer) == ["ALPHABET INC", "APPLE INC"]
    assert f.holdings.value.tolist() == [150, 120] and f.holdings.cusips[0] == ["A1", "C1"]
    assert k.filing_from_snapshot(snap("2026-09-30", "2026-11-14T21:00:00Z", [h("X", "X", 1)], form="13F-HR/A")) is None


def test_wybor_top_n_brak_tickera_zostawia_gotowke():
    f = k.filing_from_snapshot(snap("2026-09-30", "2026-11-14T21:00:00Z", [
        h("AAA INC", "a", 300), h("BBB INC", "b", 200), h("CCC INC", "c", 100)]))
    chosen, missing = k.picks(f, P, {"a": "AAA", "c": "CCC"})
    assert chosen == [("AAA", 0.5)] and missing == ["BBB INC"]          # CCC (3.) nie wskakuje na miejsce BBB
    chosen_v, _ = k.picks(f, dict(P, weighting="value"), {"a": "AAA", "b": "BBB"})
    assert chosen_v == [("AAA", 0.6), ("BBB", 0.4)]


def universe(cal, paths):
    data = {}
    for s, px in paths.items():
        px = np.asarray(px, float)
        data[s] = pd.DataFrame({"open": px, "high": px * 1.01, "low": px * 0.99, "close": px, "scale": 1.0}, index=cal)
    return {"data": data, "calendar": cal, "closes": {s: d["close"] for s, d in data.items()}, "fx": None}


def test_wejscie_na_otwarciu_wyjscie_przy_nastepnym_raporcie_i_stop():
    cal = pd.bdate_range("2026-01-05", periods=30)
    a = np.full(30, 100.0)
    b = np.full(30, 50.0)
    b[8] = 30.0                                                      # luka pod stop (50·0,75 = 37,5) w sesji 8
    u = universe(cal, {"AAA": a, "BBB": b})
    tick = {"a": "AAA", "b": "BBB"}
    f1 = k.filing_from_snapshot(snap("2025-09-30", "2026-01-06T22:00:00Z", [h("AAA INC", "a", 2), h("BBB INC", "b", 1)]))
    f2 = k.filing_from_snapshot(snap("2025-12-31", "2026-01-20T22:00:00Z", [h("AAA INC", "a", 2)]))
    cands, info = k.candidates(u, [f1, f2], P, tick)
    first = [c for c in cands if c.entry_day == cal[2]]                # 6.01 po sesji → wejście 7.01 (cal[2])
    aaa = next(c for c in first if c.symbol == "AAA")
    bbb = next(c for c in first if c.symbol == "BBB")
    assert aaa.exit_day == cal[12] and aaa.exit_at_open and aaa.reason == "następny raport 13F"   # 20.01 → 21.01
    assert bbb.exit_day == cal[8] and bbb.exit == 30.0 and bbb.reason == "stop (luka na otwarciu)"
    last = [c for c in cands if c.entry_day == cal[12]]
    assert [c.symbol for c in last] == ["AAA"] and last[0].exit is None and info["raporty"] == 2


def test_brak_zagladania_w_przyszlosc_pozniejszy_raport_nie_zmienia_wczesniejszych_wejsc():
    cal = pd.bdate_range("2026-01-05", periods=30)
    u = universe(cal, {"AAA": np.full(30, 100.0), "BBB": np.full(30, 50.0), "CCC": np.full(30, 20.0)})
    tick = {"a": "AAA", "b": "BBB", "c": "CCC"}
    f1 = k.filing_from_snapshot(snap("2025-09-30", "2026-01-06T22:00:00Z", [h("AAA INC", "a", 2), h("BBB INC", "b", 1)]))
    f2a = k.filing_from_snapshot(snap("2025-12-31", "2026-01-20T22:00:00Z", [h("AAA INC", "a", 2)]))
    f2b = k.filing_from_snapshot(snap("2025-12-31", "2026-01-20T22:00:00Z", [h("CCC INC", "c", 9)]))
    c1, _ = k.candidates(u, [f1, f2a], P, tick)
    c2, _ = k.candidates(u, [f1, f2b], P, tick)
    early = lambda cs: sorted((c.symbol, c.entry_day, c.entry) for c in cs if c.entry_day < cal[12])
    assert early(c1) == early(c2) == [("AAA", cal[2], 100.0), ("BBB", cal[2], 50.0)]
    # Nic nie wchodzi przed sesją po przyjęciu raportu.
    assert min(c.entry_day for c in c1) == cal[2]


def test_stop_sprawdzany_od_minimum_dnia_wejscia():
    cal = pd.bdate_range("2026-01-05", periods=30)
    u = universe(cal, {"AAA": np.full(30, 100.0)})
    u["data"]["AAA"].iloc[2, u["data"]["AAA"].columns.get_loc("low")] = 70.0     # dzień wejścia: minimum pod stopem 75
    f1 = k.filing_from_snapshot(snap("2025-09-30", "2026-01-06T22:00:00Z", [h("AAA INC", "a", 2)]))
    cands, _ = k.candidates(u, [f1], P, {"a": "AAA"})
    assert cands[0].entry_day == cal[2] and cands[0].exit_day == cal[2]
    assert cands[0].exit == 75.0 and cands[0].reason == "stop"
