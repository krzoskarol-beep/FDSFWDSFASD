import math

from quant_lab.execution import Book, CostModel, Position, Risk, check_stop, execute_market, orders_for_targets, \
    update_trailing


def test_fee_and_slippage():
    b = Book(6000, 6000)
    c = CostModel(10, 2, 0)
    f = execute_market(b, "BTC", 1.0, 1000, 1010, 990, 1e6, c, Risk(), 0, "t")
    assert math.isclose(f.price, 1000 * (1 + 2e-4))
    assert math.isclose(f.fee, f.price * 1.0 * 10 / 1e4)
    assert math.isclose(b.cash, 6000 - f.price - f.fee)


def test_partial_fill_volume_cap():
    b = Book(6000, 6000)
    f = execute_market(b, "X", 50, 10, 10, 10, 100, CostModel(), Risk(max_participation=0.1), 0, "t")
    assert f.partial and math.isclose(f.qty, 10)


def test_gap_through_stop_fills_below_stop():
    b = Book(0, 6000)
    b.positions["BTC"] = Position(1.0, 100, stop=95)
    f = check_stop(b, "BTC", 90, 92, 88, CostModel(10, 0, 0), 1)
    assert f.price == 90 and f.price < 95 and f.reason == "stop"


def test_trailing_stop_ratchets_up_only():
    b = Book(0, 6000)
    b.positions["BTC"] = Position(1.0, 100, stop=90, trail_high=100)
    r = Risk(trail_pct=0.1)
    update_trailing(b, "BTC", 120, r)
    assert math.isclose(b.positions["BTC"].stop, 108)
    update_trailing(b, "BTC", 110, r)
    assert math.isclose(b.positions["BTC"].stop, 108)
    f = check_stop(b, "BTC", 109, 109, 107, CostModel(0, 0, 0), 2)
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
