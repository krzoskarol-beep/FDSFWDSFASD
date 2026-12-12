"""Podwyżki rekomendacji (strategia v7) — bez sieci, na danych syntetycznych."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from market_monitor import forward, podwyzki as pw

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v7-podwyzki.yaml"
P = {"hold_sessions": 21, "stop_pct": 0.15, "only_to_buy": False, "max_positions": 10, "risk_pct": 0.015,
     "key": "podwyzki"}


def _universe(days: int = 60, start: str = "2024-01-01") -> dict:
    idx = pd.bdate_range(start, periods=days)
    o = 100.0 + np.arange(days, dtype=float)                 # każda sesja inne otwarcie — łatwo rozpoznać dzień
    df = pd.DataFrame({"open": o, "high": o * 1.01, "low": o * 0.99, "close": o + 0.5, "volume": 1e6,
                       "scale": 1.0}, index=idx)
    return {"data": {"AAA": df}, "allowed": {"AAA": np.ones(days, bool)}, "calendar": idx,
            "closes": {"AAA": df["close"]}, "fx": pd.Series(4.0, index=idx), "bench": df["close"]}


def _rec(rows):
    return pd.DataFrame([{"symbol": "AAA", "ts": pd.Timestamp(ts), "firma": f, "z": "Hold", "na": na, "akcja": a,
                          "cel_akcja": "Raises", "cel": cel, "cel_przed": przed}
                         for ts, f, na, a, cel, przed in rows])


def test_spec_is_registered_and_hash_checked():
    spec = forward.load_frozen(SPEC)
    assert pw.params_from_spec(spec) == P
    assert spec["gate"]["min_deflated_sharpe"] == 0.95 and spec["gate"]["must_beat_equal_weight_universe"]
    assert spec["period"]["test_start"] == "2013-01-01"


def test_wejscie_na_otwarciu_sesji_po_dniu_publikacji_nawet_przed_otwarciem():
    u = _universe()
    df = u["data"]["AAA"]
    # wtorek 2024-01-09 07:00 (przed otwarciem) — mimo to wejście dopiero w środę (data ściśle późniejsza)
    c = pw.candidates(u, pw.events(_rec([("2024-01-09 07:00", "F", "Buy", "up", 110, 100)])), P)
    assert len(c) == 1 and c[0].entry_day == pd.Timestamp("2024-01-10")
    assert c[0].entry == df.loc["2024-01-10", "open"]
    i = df.index.get_loc(c[0].entry_day)
    assert c[0].exit_day == df.index[i + 20] and c[0].exit == df["close"].iloc[i + 20]


def test_publikacja_w_weekend_wejscie_w_poniedzialek():
    u = _universe()
    c = pw.candidates(u, pw.events(_rec([("2024-01-13 15:00", "F", "Buy", "up", 0, 0)])), P)   # sobota
    assert c[0].entry_day == pd.Timestamp("2024-01-15")


def test_tylko_podwyzki_i_wariant_tylko_do_buy():
    rec = _rec([("2024-01-09", "F", "Buy", "down", 90, 100), ("2024-01-10", "G", "Neutral", "up", 0, 0),
                ("2024-01-11", "H", "Hold", "main", 0, 0)])
    ev = pw.events(rec)
    assert list(ev["AAA"]["dzien"]) == [pd.Timestamp("2024-01-10")]
    assert pw.events(rec, only_to_buy=True) == {}


def test_ranking_liczba_podwyzek_potem_wzrost_celu():
    assert pw.rank_value(2, np.nan) > pw.rank_value(1, 5.0)
    assert pw.rank_value(1, 0.3) > pw.rank_value(1, 0.1) > pw.rank_value(1, np.nan)
    ev = pw.events(_rec([("2024-01-09 10:00", "F", "Buy", "up", 120, 100), ("2024-01-09 12:00", "G", "Buy", "up", 0, 0)]))
    r = ev["AAA"].iloc[0]
    assert r["n"] == 2 and abs(r["wzrost"] - 0.2) < 1e-9


def test_stop_od_minimum_dnia_wejscia_i_luka():
    u = _universe()
    df = u["data"]["AAA"]
    df.loc["2024-01-10", "low"] = df.loc["2024-01-10", "open"] * 0.80          # dzień wejścia przebija stop
    c = pw.candidates(u, pw.events(_rec([("2024-01-09", "F", "Buy", "up", 0, 0)])), P)[0]
    assert c.exit_day == pd.Timestamp("2024-01-10") and abs(c.exit - c.entry * 0.85) < 1e-9
    u2 = _universe()
    d2 = u2["data"]["AAA"]
    d2.loc["2024-01-12", "open"] = d2.loc["2024-01-10", "open"] * 0.7          # luka pod stop dwa dni później
    c2 = pw.candidates(u2, pw.events(_rec([("2024-01-09", "F", "Buy", "up", 0, 0)])), P)[0]
    assert c2.exit_day == pd.Timestamp("2024-01-12") and c2.exit_at_open


def test_sklad_indeksu_z_dnia_publikacji():
    u = _universe()
    a = u["allowed"]["AAA"]
    a[:] = True
    a[u["calendar"].get_loc(pd.Timestamp("2024-01-09"))] = False                 # nie w indeksie w dniu publikacji
    assert pw.candidates(u, pw.events(_rec([("2024-01-09 18:00", "F", "Buy", "up", 0, 0)])), P) == []


def test_przyszle_ceny_nie_zmieniaja_wejscia_ani_stopu():
    u1, u2 = _universe(), _universe()
    u2["data"]["AAA"].loc["2024-01-11":, ["open", "high", "low", "close"]] *= 3.0
    ev = pw.events(_rec([("2024-01-09", "F", "Buy", "up", 0, 0)]))
    c1, c2 = pw.candidates(u1, ev, P)[0], pw.candidates(u2, ev, P)[0]
    assert (c1.entry_day, c1.entry, c1.stop) == (c2.entry_day, c2.entry, c2.stop)
