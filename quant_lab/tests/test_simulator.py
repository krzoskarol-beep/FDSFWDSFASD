import dataclasses

import numpy as np
import pandas as pd

from quant_lab import context
from quant_lab.execution import CostModel, Risk
from quant_lab.simulator import SimState, simulate


def const_w(ctx, sym="BTC", w=0.3):
    W = pd.DataFrame(0.0, index=ctx.index, columns=ctx.symbols)
    W[sym] = w
    # co 100 świec zmiana celu, żeby powstały transakcje
    W.loc[ctx.index[(np.arange(len(ctx.index)) // 100) % 2 == 1], sym] = 0.0
    return W


def test_resume_equals_single_run(ctx):
    W = const_w(ctx)
    c, r = CostModel(10, 2, 0.1), Risk(stop_pct=0.05, trail_pct=0.05)
    full = simulate("x", W, ctx, c, r, start=300)
    k = 1700
    a = simulate("x", W, ctx, c, r, start=300, end=k)
    st = SimState.from_json(a.state.to_json())  # zapis i odczyt stanu jak po restarcie procesu
    b = simulate("x", W, ctx, c, r, start=300, state=st)
    assert b.index[0] == ctx.index[k]
    assert np.isclose(b.equity[-1], full.equity[-1], rtol=1e-9)
    assert np.allclose(np.r_[a.equity, b.equity], full.equity)


def test_stress_costs_lower_equity(ctx):
    r = simulate("x", const_w(ctx), ctx, CostModel(10, 2, 0.1), Risk(), start=300)
    assert r.fills > 10
    assert r.stress_equity[-1] < r.equity[-1]
    assert r.fees > 0 and r.slippage > 0


def test_decisions_execute_next_bar_open(ctx):
    W = const_w(ctx)

    class Rec:
        def __init__(self):
            self.d, self.f = [], []

        def decision(self, sid, ts, pos, sym, action, target, reason):
            self.d.append(ts)
            return f"D{len(self.d)}"

        def fill(self, sid, f, did, stress):
            if not stress and f.reason in ("rebalance", "target_exit"):
                self.f.append((f.ts, did))

        def equity(self, *a):
            pass

        def protection(self, *a):
            pass

    rec = Rec()
    simulate("x", W, ctx, CostModel(), Risk(stop_pct=None), start=300, recorder=rec)
    step = 3600
    by_id = {f"D{i + 1}": t for i, t in enumerate(rec.d)}
    assert rec.f and all(ts >= by_id[did] + step for ts, did in rec.f)  # nigdy na tej samej świecy


def test_defensive_gating_blocks_buys_at_critical_crash_risk(ctx):
    hot = dataclasses.replace(ctx, crash=pd.Series(95.0, index=ctx.index))
    W = const_w(ctx)
    blocked = simulate("x", W, hot, CostModel(), Risk(defensive=True), start=300)
    free = simulate("x", W, hot, CostModel(), Risk(defensive=False), start=300)
    assert blocked.fills == 0 and free.fills > 0


def test_manipulation_risk_rejects_instrument(ctx):
    m = ctx.manip.copy()
    m["BTC"] = 90.0
    risky = dataclasses.replace(ctx, manip=m)
    r = simulate("x", const_w(ctx), risky, CostModel(), Risk(defensive=True), start=300)
    assert r.fills == 0


def gap_ctx():
    n = 400
    idx = pd.Index(1_700_000_000 // 3600 * 3600 + 3600 * np.arange(n), name="ts")
    px = np.r_[np.linspace(100, 120, 300), np.full(100, 80.0)]  # ostra luka w dół na świecy 300
    o = np.r_[px[0], px[:-1]]
    o[300] = 80.0
    f = lambda a, b: pd.DataFrame({"AAA": a, "BBB": b}, index=idx)  # noqa: E731
    flat = np.full(n, 50.0)
    panel = {"open": f(o, flat), "high": f(np.maximum(o, px) * 1.001, flat), "low": f(np.minimum(o, px) * 0.999, flat),
             "close": f(px, flat), "volume": f(np.full(n, 1e6), np.full(n, 1e6)),
             "taker_buy": f(np.full(n, 5e5), np.full(n, 5e5))}
    panel["present"] = panel["close"].notna()
    return context.build(panel)


def test_protection_exit_can_execute_below_threshold_on_gap():
    ctx = gap_ctx()
    W = pd.DataFrame(0.0, index=ctx.index, columns=ctx.symbols)
    W["AAA"] = 1.0
    r = simulate("x", W, ctx, CostModel(0, 0, 0), Risk(max_position=1.0, stop_pct=None, defensive=False),
                 start=10, protection="C", min_profit=0.03)
    ev = [h for h in r.protection_events if h["event"] == "exit"]
    assert ev, r.protection_events
    e = ev[0]
    assert e["shortfall"] > 0 and e["exec_equity"] < e["threshold"]
    act = [h for h in r.protection_events if h["event"] == "activated"][0]
    assert act["equity"] >= 6000 * 1.03


def test_drawdown_halt_records_time_and_blocks_buys(ctx):
    """Po przekroczeniu limitu obsunięcia strategia nie kupuje; moment zatrzymania jest zapisany, żeby
    płaski kapitał po zatrzymaniu nie był liczony jako wynik poza próbą."""
    from quant_lab.simulator import Recorder

    class Fills(Recorder):
        def __init__(self):
            self.f = []

        def fill(self, sid, f, decision_id, stress):
            if not stress:
                self.f.append(f)

    W = const_w(ctx, w=1.0)
    rec = Fills()
    r = simulate("x", W, ctx, CostModel(10, 2, 0.1), Risk(dd_halt=0.0001), start=300, recorder=rec)
    b = r.state.book
    assert b.halted and b.halted_ts is not None and ctx.index[300] <= b.halted_ts <= ctx.index[-1]
    assert any(f.side == "buy" for f in rec.f)
    assert not [f for f in rec.f if f.side == "buy" and f.ts > b.halted_ts + 3600]  # bez nowych zakupów
    st = SimState.from_json(r.state.to_json())
    assert st.book.halted_ts == b.halted_ts
