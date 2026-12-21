"""Etap 3 audytu: rozbudowa ochrony kapitału.

Dane syntetyczne służą tu wyłącznie do sprawdzenia mechaniki (np. krach o 30%), nie są dowodem rentowności.
"""
import json
import math

import numpy as np
import pandas as pd
import pytest

from quant_lab import allocation, guard
from quant_lab.execution import (Book, CostModel, FillEvent, Position, Risk, breakeven_stop, check_stop,
                                 loss_limit_triggers, on_position_closed, risk_veto, take_profit_orders,
                                 update_trailing)
from quant_lab.simulator import Recorder, compare_protection, simulate
from quant_lab.tests.test_stage1_bugs import Fills, hold, with_frames

H = 3600


class Events(Fills):
    def __init__(self):
        super().__init__()
        self.ev = []

    def protection(self, sid, ts, event, info):
        self.ev.append((ts, event, info))


def book_with(sym="X", qty=1.0, avg=100.0, **kw):
    b = Book(10_000.0, 10_000.0)
    b.positions[sym] = Position(qty=qty, avg=avg, size0=qty, **kw)
    return b


# --------------------------------------------------------------------------- dynamiczny trailing ATR
def test_atr_trailing_stop_ratchets_up_only():
    b = book_with()
    r = Risk(trail_pct=None, trail_atr_k=2.0)
    update_trailing(b, "X", 110.0, r, atr=3.0)
    assert math.isclose(b.positions["X"].stop, 104.0)
    update_trailing(b, "X", 108.0, r, atr=5.0)                 # szersze ATR nie obniża stopu
    assert math.isclose(b.positions["X"].stop, 104.0)
    update_trailing(b, "X", 120.0, r, atr=float("nan"))        # brak ATR → bez zmiany
    assert math.isclose(b.positions["X"].stop, 104.0)
    update_trailing(b, "X", 120.0, r, atr=2.0)
    assert math.isclose(b.positions["X"].stop, 116.0)


# --------------------------------------------------------------------------- break-even z kosztami
def test_breakeven_stop_covers_round_trip_costs():
    c = CostModel(fee_bps=10, half_spread_bps=2, impact_k=0.0)
    b = Book(1000.0, 1000.0)
    b.apply(FillEvent(0, "X", "buy", 1.0, 100.02, 100.0, c.fee(100.02), 0.02, False, "t"))
    r = Risk(stop_pct=0.1, breakeven_at=0.05)
    breakeven_stop(b, "X", 104.0, r, c)
    assert b.positions["X"].stop is None                            # jeszcze nie aktywny (zysk < 5%)
    breakeven_stop(b, "X", 105.5, r, c)
    st = b.positions["X"].stop
    assert st > b.positions["X"].avg * 1.002                        # próg uwzględnia koszty obu stron
    f = check_stop(b, "X", st, st - 0.01, 1e9, 0.0, c, r, 3600)    # wyjście dokładnie na stopie
    assert f is not None and b.realized[-1] >= 0.0                  # po prowizjach i spreadzie bez straty


# --------------------------------------------------------------------------- częściowa realizacja zysku
def test_staged_take_profit_sells_each_level_once():
    b = book_with(qty=4.0)
    r = Risk(take_profit=((0.10, 0.25), (0.20, 0.25)))
    assert take_profit_orders(b, {"X": 105.0}, r) == {}
    assert take_profit_orders(b, {"X": 111.0}, r) == {"X": -1.0}
    assert take_profit_orders(b, {"X": 112.0}, r) == {}             # poziom 1 już zrealizowany
    o = take_profit_orders(b, {"X": 125.0}, r)
    assert o == {"X": -1.0} and b.positions["X"].tp_done == 2
    b.positions["X"].qty = 0.5                                      # nigdy więcej niż posiadane
    b.positions["X"].tp_done = 1
    assert take_profit_orders(b, {"X": 125.0}, r) == {"X": -0.5}


def test_no_rebuy_after_partial_take_profit_in_simulation(ctx):
    c = ctx.close.copy()
    o, h, lo = ctx.open.copy(), ctx.high.copy(), ctx.low.copy()
    k = 700
    ramp = np.linspace(1.0, 1.5, len(c) - k)                       # wzrost +50% → oba poziomy TP
    for fr in (o, h, lo, c):
        fr.iloc[k:, fr.columns.get_loc("BTC")] = fr.iloc[k, fr.columns.get_loc("BTC")] * ramp
    rec = Fills()
    simulate("x", hold(ctx), with_frames(ctx, open=o, high=h, low=lo, close=c), CostModel(),
             Risk(stop_pct=None, take_profit=((0.10, 0.25), (0.20, 0.25))), start=300, recorder=rec)
    tp = [f for f in rec.f if f.reason == "take_profit"]
    assert len(tp) >= 2
    after = [f for f in rec.f if f.symbol == "BTC" and f.side == "buy" and f.ts > tp[0].ts]
    assert not after, "dokupienie po częściowej realizacji zysku"


# --------------------------------------------------------------------------- karencja po zamknięciu
def test_cooldown_after_close_blocks_rebuy_of_that_symbol():
    b = book_with()
    r = Risk(close_cooldown=6)
    b.apply(FillEvent(10 * H, "X", "sell", 1.0, 99.0, 99.0, 0.0, 0.0, False, "stop"))
    on_position_closed(b, "X", 10 * H, r)
    assert risk_veto(b, "buy", "X", 11 * H) == "close_cooldown"
    assert risk_veto(b, "buy", "Y", 11 * H) is None                 # inne instrumenty bez blokady
    assert risk_veto(b, "sell", "X", 11 * H) is None
    assert risk_veto(b, "buy", "X", 16 * H) is None                 # po 6 świecach


# --------------------------------------------------------------------------- limity strat
def test_daily_and_weekly_loss_limits_block_buys_until_next_period():
    r = Risk(daily_loss=0.05, weekly_loss=0.10)
    b = Book(1000.0, 1000.0)
    day0 = 20_000 * 86400                                           # poniedziałek? — liczymy tylko granice
    assert loss_limit_triggers(b, 1000.0, day0 + H, r) == []
    assert loss_limit_triggers(b, 960.0, day0 + 5 * H, r) == []
    assert loss_limit_triggers(b, 949.0, day0 + 6 * H, r) == ["daily_loss"]
    assert "daily_loss" in b.blocks and risk_veto(b, "buy", "X", day0 + 7 * H) == "daily_loss"
    assert loss_limit_triggers(b, 949.0, day0 + 86400 + H, r) == []     # nowy dzień: punkt odniesienia od nowa
    assert "daily_loss" not in b.blocks
    trig = loss_limit_triggers(b, 890.0, day0 + 86400 + 5 * H, r)
    assert "weekly_loss" in trig and "weekly_loss" in b.blocks
    assert loss_limit_triggers(b, 890.0, day0 + 2 * 86400 + H, r) == [] or "weekly_loss" in b.blocks
    assert "weekly_loss" in b.blocks                                # tydzień trwa → blokada trwa
    assert loss_limit_triggers(b, 890.0, day0 + 8 * 86400, r) == []
    assert "weekly_loss" not in b.blocks


# --------------------------------------------------------------------------- krach 30%
def flash_ctx(ctx, k, drop=0.30, sym="BTC"):
    o, h, lo, c = (x.copy() for x in (ctx.open, ctx.high, ctx.low, ctx.close))
    for fr in (o, h, lo, c):
        fr.iloc[k:, fr.columns.get_loc(sym)] *= (1 - drop)
    return with_frames(ctx, open=o, high=h, low=lo, close=c)


def test_flash_crash_30pct_exits_and_blocks_buying_the_knife(ctx):
    k = 1200
    rec = Events()
    r = simulate("x", hold(ctx, w=0.3), flash_ctx(ctx, k), CostModel(),
                 Risk(stop_pct=0.12, flash_drop=0.10, flash_cooldown=24, defensive_auto=True,
                      defensive_calm_bars=24), start=300, end=k + 120, recorder=rec)
    tk = int(ctx.index[k])
    stop = [f for f in rec.f if f.symbol == "BTC" and f.side == "sell" and f.ts == tk]
    assert stop and stop[0].reason == "stop" and stop[0].price < stop[0].ref_price * 1.0001
    assert stop[0].ref_price < 0.75 * ctx.open["BTC"].iloc[k - 1]   # luka: wykonanie po otwarciu, poniżej stopu
    buys = [f for f in rec.f if f.symbol == "BTC" and f.side == "buy" and tk <= f.ts <= tk + 24 * H]
    assert not buys, "kupowanie spadającego noża w trakcie krachu"
    evs = [e for _, e, _ in rec.ev]
    assert "flash_crash" in evs and "defensive_on" in evs and "defensive_off" in evs
    back = [f.ts for f in rec.f if f.symbol == "BTC" and f.side == "buy" and f.ts > tk]
    assert back and back[0] > tk + 24 * H                           # powrót po 24 spokojnych świecach
    assert r.state.book.cash > 0


def test_portfolio_flash_crash_triggers_defensive_and_scales_down(ctx):
    k = 1200
    cx = ctx
    for s in ctx.symbols:
        cx = flash_ctx(cx, k, drop=0.30, sym=s)
    W = pd.DataFrame(0.15, index=ctx.index, columns=ctx.symbols)
    rec = Events()
    simulate("x", W, cx, CostModel(), Risk(stop_pct=None, flash_drop=0.10, defensive_auto=True,
                                            defensive_scale=0.5), start=300, end=k + 10, recorder=rec)
    on = [(ts, info) for ts, e, info in rec.ev if e == "defensive_on"]
    assert on and on[0][0] == int(ctx.index[k])
    assert set(on[0][1]["triggers"]) >= {"flash_crash"}
    sells = [f for f in rec.f if f.side == "sell" and f.ts == int(ctx.index[k + 1])]
    assert sells, "tryb defensywny nie zmniejszył ekspozycji"


# --------------------------------------------------------------------------- awaria źródła danych
def test_data_source_failure_blocks_buys(ctx):
    k = 1000
    pr = ctx.present.copy()
    pr.iloc[k:k + 6, : int(len(ctx.symbols) * 0.7)] = False          # 70% instrumentów bez nowych świec
    rec = Events()
    W = pd.DataFrame(0.08, index=ctx.index, columns=ctx.symbols)
    W.iloc[k:] = 0.12                                                # sygnał zakupu dokładnie w trakcie awarii
    simulate("x", W, with_frames(ctx, present=pr), CostModel(), Risk(stop_pct=None, data_fail_frac=0.5,
                                                                       defensive_auto=True), start=300,
             end=k + 40, recorder=rec)
    evs = [(ts, e) for ts, e, _ in rec.ev]
    assert (int(ctx.index[k]), "data_failure") in evs
    buys = [f for f in rec.f if f.side == "buy" and int(ctx.index[k]) <= f.ts <= int(ctx.index[k + 6])]
    assert not buys


# --------------------------------------------------------------------------- korelacja
def test_correlated_cluster_weight_is_capped_and_causal():
    rng = np.random.default_rng(1)
    n = 2000
    idx = pd.RangeIndex(n) * 3600
    base = rng.normal(0, 0.01, n)
    rets = pd.DataFrame({"A": base + rng.normal(0, 0.002, n), "B": base + rng.normal(0, 0.002, n),
                         "C": base + rng.normal(0, 0.002, n), "D": rng.normal(0, 0.01, n)}, index=idx)
    W = pd.DataFrame({"A": 0.3, "B": 0.3, "C": 0.3, "D": 0.1}, index=idx)
    out = allocation.corr_cluster_cap(W, rets, threshold=0.7, cap=0.6, window=720, every=24)
    late = out.iloc[-1]
    assert late[["A", "B", "C"]].sum() <= 0.6 + 1e-9 and math.isclose(late["D"], 0.1)
    assert (out.iloc[:720] == W.iloc[:720]).all().all()             # za mało historii → bez zmian
    r2 = rets.copy()
    r2.iloc[1500:] = rng.normal(0, 0.01, (n - 1500, 4))             # zmiana przyszłości nie zmienia przeszłości
    out2 = allocation.corr_cluster_cap(W, r2, threshold=0.7, cap=0.6, window=720, every=24)
    pd.testing.assert_frame_equal(out.iloc[:1500], out2.iloc[:1500])


# --------------------------------------------------------------------------- A–H na tych samych danych
def test_protection_variants_compared_on_identical_data_with_independent_states(ctx):
    W = hold(ctx, w=0.3)
    kw = dict(costs=CostModel(), risk=Risk(stop_pct=0.12), start=300, end=1500)
    a = compare_protection(W, ctx, variants=["A", "C", "H"], **kw)
    b = compare_protection(W, ctx, variants=["H", "C", "A"], **kw)  # kolejność nie wpływa na wynik
    assert set(a) == {"none", "A", "C", "H"}
    for v in a:
        assert a[v]["data_fingerprint"] == a["none"]["data_fingerprint"]
        assert a[v]["final_equity"] == b[v]["final_equity"] and a[v]["fills"] == b[v]["fills"]
    assert len({id(x["state"].book) for x in a.values()}) == len(a)


# --------------------------------------------------------------------------- strażnik
def test_new_protection_limits_cannot_be_loosened(tmp_path):
    lim = json.loads(guard.LIMITS_FILE.read_text(encoding="utf-8"))
    for key, (base, d) in guard.BASELINE.items():
        assert key in lim
    for key, val in (("daily_loss_limit", 0.2), ("weekly_loss_limit", 0.5), ("flash_crash_drop", 0.5),
                     ("close_cooldown_bars", 0), ("max_corr_cluster_weight", 1.0), ("data_failure_frac", 0.99)):
        bad = dict(lim, **{key: val})
        p = tmp_path / "l.json"
        p.write_text(json.dumps(bad))
        with pytest.raises(guard.GuardViolation):
            guard.load_limits(p, tmp_path / "none.json")
