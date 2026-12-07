"""Ochrona przed strategią stratną z powodu kosztów (prowizja GPW 0,39% w każdą stronę)."""
import pandas as pd
import pytest

from market_monitor import broker, costs
from market_monitor.markets import MARKETS
from market_monitor.strategy import MIN_STOP_PCT, orb_plan

US = MARKETS["US"]
GPW = MARKETS["GPW"]


def bars(rows, start, step=5):
    idx = pd.date_range(start, periods=len(rows), freq=f"{step}min", tz="UTC")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"], index=idx)


def test_gpw_min_stop_distance_is_wider_than_round_trip_costs():
    # Ciasny zakres otwarcia: dołek i VWAP tuż pod wejściem.
    df = bars([[100, 100.3, 99.9, 100.2, 5000], [100.2, 100.4, 100.1, 100.3, 5000],
               [100.3, 100.4, 100.2, 100.35, 5000]], start="2026-12-08T08:00:00Z")
    p = orb_plan("PKO.WA", df, GPW, df.index[0], prev_close=99, or_minutes=15,
                 risk_pln=100, capital_pln=10_000, fx=1.0)
    dist = (p.trigger - p.stop) / p.trigger
    assert dist >= MIN_STOP_PCT["GPW"] - 1e-4
    assert MIN_STOP_PCT["GPW"] > 2 * 0.0039          # 1R większe niż koszt wejścia i wyjścia


def test_plan_rejected_when_first_target_does_not_cover_costs():
    # Tania akcja w USA: poślizg 0,02 USD na stronę zjada ruch 0,4% do pierwszego celu.
    df = bars([[2.00, 2.01, 1.995, 2.005, 9e5], [2.005, 2.012, 2.0, 2.01, 9e5],
               [2.01, 2.012, 2.005, 2.011, 9e5]], start="2026-12-08T14:30:00Z")
    p = orb_plan("XYZ", df, US, df.index[0], prev_close=1.9, or_minutes=15,
                 risk_pln=100, capital_pln=10_000, fx=4.0)
    assert not p.ok
    assert any("pierwszy cel" in r for r in p.reasons)


def test_t1_net_ratio_positive_for_liquid_us_stock():
    ratio = costs.t1_net_ratio(US, trigger=100.0, stop=99.0, target1=101.0, qty=20, fx=4.0)
    # ruch 1 USD minus poślizg 2 × 0,02 i prowizje ok. 0,20 USD, podzielone przez ryzyko ok. 1,24 USD
    assert ratio == pytest.approx(0.6126, abs=0.002)


def order(**kw):
    base = dict(qty=10, trigger=None, entry=100.0, stop=99.0, target1=100.2, target2=100.4,
                created="2026-12-08T08:45:00Z", expires=None, close_at="2026-12-08T15:45:00Z")
    base.update(kw)
    return base


def test_breakeven_stop_never_above_first_target_fill():
    # Cel 1 bardzo blisko: próg rentowności po kosztach GPW wypadłby nad ceną sprzedaży połowy.
    df = bars([[100, 100.25, 99.8, 100.2, 1], [100.2, 100.3, 100.12, 100.2, 1],
               [100.2, 100.3, 100.15, 100.25, 1]], start="2026-12-08T08:50:00Z")
    res = broker.simulate(order(), df, GPW)
    reasons = [f.reason for f in res.fills]
    assert reasons[:2] == ["entry", "target1"]
    # Kurs nie spadł poniżej ceny wejścia, więc reszta pozycji nadal jest otwarta.
    assert "breakeven" not in reasons
    assert res.status == "open"


def test_breakeven_stop_never_moves_down():
    df = bars([[100, 101.2, 99.5, 101, 1], [101, 101.1, 99.95, 100, 1]], start="2026-12-08T14:50:00Z")
    res = broker.simulate(order(target1=101.0, target2=102.0), df, US)
    sells = [f for f in res.fills if f.side == "sell"]
    assert sells[-1].reason == "breakeven"
    assert sells[-1].price >= 100.0 - 0.02 - 1e-9
