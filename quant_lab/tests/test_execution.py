import math

from quant_lab.execution import Book, CostModel, Position, Risk, check_stop, execute_market, orders_for_targets, \
    update_trailing


def test_fee_and_slippage():
    b = Book(6000, 6000)
    c = CostModel(10, 2, 0)
    f = execute_market(b, "BTC", 1.0, 1000, 1e6, 0.02, c, Risk(), 0, "t")
    assert math.isclose(f.price, 1000 * (1 + 2e-4))
    assert math.isclose(f.fee, f.price * 1.0 * 10 / 1e4)
    assert math.isclose(b.cash, 6000 - f.price - f.fee)


def test_partial_fill_volume_cap():
    b = Book(6000, 6000)
    f = execute_market(b, "X", 50, 10, 100, 0.0, CostModel(), Risk(max_participation=0.1), 0, "t")
    assert f.partial and math.isclose(f.qty, 10)


def test_gap_through_stop_fills_below_stop():
    b = Book(0, 6000)
    b.positions["BTC"] = Position(1.0, 100, stop=95)
    f = check_stop(b, "BTC", 90, 88, 1e6, 0.0, CostModel(10, 0, 0), Risk(), 1)
    assert f.price == 90 and f.price < 95 and f.reason == "stop"


def test_trailing_stop_ratchets_up_only():
    b = Book(0, 6000)
    b.positions["BTC"] = Position(1.0, 100, stop=90, trail_high=100)
    r = Risk(trail_pct=0.1)
    update_trailing(b, "BTC", 120, r)
    assert math.isclose(b.positions["BTC"].stop, 108)
    update_trailing(b, "BTC", 110, r)
    assert math.isclose(b.positions["BTC"].stop, 108)
    f = check_stop(b, "BTC", 109, 107, 1e6, 0.0, CostModel(0, 0, 0), Risk(), 2)
    assert f.reason == "trailing_stop" and f.price == 108


def test_rebalance_band_and_halt():
    b = Book(6000, 6000)
    o = orders_for_targets(b, {"BTC": 0.3}, {"BTC": 100}, Risk(rebalance_band=0.05))
    assert math.isclose(o["BTC"], 18)
    assert orders_for_targets(b, {"BTC": 0.02}, {"BTC": 100}, Risk(rebalance_band=0.05)) == {}
    b.halted = True
    assert orders_for_targets(b, {"BTC": 0.3}, {"BTC": 100}, Risk()) == {}


def test_max_position_cap():
    b = Book(6000, 6000)
    o = orders_for_targets(b, {"BTC": 0.9}, {"BTC": 100}, Risk(max_position=0.35))
    assert math.isclose(o["BTC"], 0.35 * 6000 / 100)


# ------------------------------------------------------------------ płynność, weto, nadsprzedaż (etap 1)
import pytest  # noqa: E402

from quant_lab.execution import FillEvent, block_buys, release_buys, risk_veto  # noqa: E402


@pytest.mark.parametrize("liq", [0.0, -5.0, float("nan"), None])
def test_no_execution_without_liquidity(liq):
    b = Book(6000, 6000)
    assert execute_market(b, "BTC", 1.0, 100, liq, 0.0, CostModel(), Risk(), 0, "t") is None
    assert b.cash == 6000 and not b.positions


def test_stop_without_liquidity_stays_pending_then_partial():
    b = Book(0, 6000)
    b.positions["BTC"] = Position(10.0, 100, stop=95)
    assert check_stop(b, "BTC", 94, 90, 0.0, 0.0, CostModel(0, 0, 0), Risk(), 1) is None
    assert b.pending["BTC"] == -10.0 and b.pending_reason["BTC"] == "stop"
    b.pending.clear()
    f = check_stop(b, "BTC", 94, 90, 50.0, 0.0, CostModel(0, 0, 0), Risk(max_participation=0.1), 2)
    assert f.partial and math.isclose(f.qty, 5.0) and math.isclose(b.pending["BTC"], -5.0)


def test_risk_veto_blocks_buys_not_sells():
    b = Book(6000, 6000)
    b.positions["BTC"] = Position(1.0, 100)
    b.pending = {"ETH": 2.0, "BTC": -1.0}
    cancelled = block_buys(b, "crash_risk", 10)
    assert cancelled == ["ETH"] and b.pending == {"BTC": -1.0}
    assert risk_veto(b, "buy", "SOL", 11) == "crash_risk" and risk_veto(b, "sell", "BTC", 11) is None
    assert execute_market(b, "SOL", 1.0, 100, 1e6, 0.0, CostModel(), Risk(), 11, "t") is None
    assert execute_market(b, "BTC", -1.0, 100, 1e6, 0.0, CostModel(), Risk(), 11, "t") is not None
    release_buys(b, "crash_risk")
    assert risk_veto(b, "buy", "SOL", 12) is None
    b.halted = True
    assert risk_veto(b, "buy", "SOL", 12) == "drawdown_halt"


def test_cannot_sell_more_than_held():
    b = Book(6000, 6000)
    b.apply(FillEvent(0, "BTC", "buy", 1.0, 100, 100, 0.1, 0, False, "t"))
    with pytest.raises(ValueError):
        b.apply(FillEvent(1, "BTC", "sell", 1.5, 100, 100, 0.1, 0, False, "t"))
    with pytest.raises(ValueError):
        b.apply(FillEvent(1, "ETH", "sell", 1.0, 100, 100, 0.1, 0, False, "t"))
    f = execute_market(b, "BTC", -5.0, 100, 1e6, 0.0, CostModel(), Risk(), 2, "t")   # zlecenie przycięte
    assert math.isclose(f.qty, 1.0) and not b.positions


def test_valuation_statuses():
    b = Book(100.0, 200.0)
    b.positions["BTC"] = Position(1.0, 100.0)
    assert b.valuation({"BTC": 110.0}).status == "COMPLETE"
    assert b.valuation({}).status == "INCOMPLETE" and math.isnan(b.valuation({}).value)
    b.mark({"BTC": 105.0}, 1000)
    v = b.valuation({}, 2000, max_age=3600)
    assert v.status == "STALE" and math.isclose(v.value, 205.0)
    assert b.valuation({}, 1000 + 7200, max_age=3600).status == "INCOMPLETE"
    # przy niekompletnej wycenie: tylko sprzedaże instrumentów z bieżącą ceną
    b.positions["ETH"] = Position(1.0, 50.0)
    o = orders_for_targets(b, {"BTC": 0.9, "SOL": 0.3}, {"ETH": 40.0, "SOL": 10.0}, Risk(), equity=200.0)
    assert o == {"ETH": -1.0}


def test_reconciliation_after_many_random_trades():
    import numpy as np
    rng = np.random.default_rng(7)
    b = Book(10_000.0, 10_000.0)
    px = {"A": 100.0, "B": 20.0}
    for t in range(5000):
        s = "A" if rng.random() < 0.5 else "B"
        px[s] *= float(np.exp(rng.normal(0, 0.01)))
        if rng.random() < 0.55 and b.cash > 50:
            q = rng.uniform(0.01, 0.3) * b.cash / px[s] / 1.001
            b.apply(FillEvent(t, s, "buy", q, px[s], px[s], q * px[s] * 0.001, 0, False, "t"))
        elif b.qty(s) > 0:
            q = b.qty(s) * rng.uniform(0.1, 1.0)
            b.apply(FillEvent(t, s, "sell", q, px[s], px[s], q * px[s] * 0.001, 0, False, "t"))
    # saldo = kapitał + zrealizowany + niezrealizowany (po kosztach wejścia)
    assert math.isclose(b.value(px), b.initial + sum(b.realized) + b.unrealized(px), rel_tol=1e-9, abs_tol=1e-6)
    assert math.isclose(b.cash + sum(p.qty * p.avg + p.entry_fees for p in b.positions.values()),
                        b.initial + sum(b.realized), rel_tol=1e-9, abs_tol=1e-6)
