"""Etap 1 audytu: testy odtwarzające pięć zgłoszonych błędów wykonania i księgowania.

Każdy test opisuje błąd tak, jak go zgłoszono; napisane przed poprawką i uruchomione na starym kodzie
(wynik w TEST_RESULTS.md), potem na poprawionym.
"""
import dataclasses
import math

import numpy as np
import pandas as pd

from quant_lab.execution import Book, CostModel, FillEvent, Position, Risk
from quant_lab.simulator import Recorder, SimState, simulate


class Fills(Recorder):
    def __init__(self):
        self.f = []

    def fill(self, sid, f, decision_id, stress):
        if not stress:
            self.f.append(f)


def hold(ctx, sym="BTC", w=0.3):
    W = pd.DataFrame(0.0, index=ctx.index, columns=ctx.symbols)
    W[sym] = w
    return W


def with_frames(ctx, **frames):
    c = dataclasses.replace(ctx, **frames)
    c.cache = {}
    return c


# ------------------------------------------------------------------ 1. zerowa płynność
def test_zero_liquidity_blocks_entry(ctx):
    vol = ctx.volume.copy()
    vol["BTC"] = 0.0
    rec = Fills()
    simulate("x", hold(ctx), with_frames(ctx, volume=vol), CostModel(), Risk(), start=300, recorder=rec)
    assert not [f for f in rec.f if f.symbol == "BTC"], "kupno przy zerowym wolumenie"


def test_zero_liquidity_blocks_stop_loss_and_keeps_it_pending(ctx):
    k, crash = 1500, 1600
    vol, o, h, lo, c = (x.copy() for x in (ctx.volume, ctx.open, ctx.high, ctx.low, ctx.close))
    vol.iloc[k:, vol.columns.get_loc("BTC")] = 0.0
    for fr in (o, h, lo, c):
        fr.iloc[crash:, fr.columns.get_loc("BTC")] *= 0.5            # luka w dół przez stop
    cx = with_frames(ctx, volume=vol, open=o, high=h, low=lo, close=c)
    rec = Fills()
    r = simulate("x", hold(ctx), cx, CostModel(), Risk(stop_pct=0.1), start=300, end=crash + 10, recorder=rec)
    late = [f for f in rec.f if f.symbol == "BTC" and f.ts > int(ctx.index[k])]
    assert not late, "wykonanie (w tym stop-loss) bez płynności"
    assert r.state.book.qty("BTC") > 0                                 # pozycja nadal otwarta


# ------------------------------------------------------------------ 2. zaglądanie w przyszłość
def test_open_execution_ignores_same_bar_high_low_volume(ctx):
    rec = Fills()
    W = hold(ctx)
    W.iloc[::50] = 0.0                                                 # regularne wejścia i wyjścia
    simulate("x", W, ctx, CostModel(), Risk(stop_pct=None), start=300, end=1400, recorder=rec)
    opens = [f for f in rec.f if f.reason not in ("stop", "trailing_stop")]
    k_ts = opens[len(opens) // 2].ts
    k = int(np.searchsorted(ctx.index.to_numpy(), k_ts))
    h, lo, v = ctx.high.copy(), ctx.low.copy(), ctx.volume.copy()
    h.iloc[k:] *= 1.5                                                  # zmiana świecy wykonania i późniejszych
    lo.iloc[k:] *= 0.6
    v.iloc[k:] *= 0.01
    rec2 = Fills()
    simulate("x", W, with_frames(ctx, high=h, low=lo, volume=v), CostModel(), Risk(stop_pct=None), start=300,
             end=1400, recorder=rec2)
    before = lambda fs: [(f.ts, f.symbol, f.side, round(f.qty, 10), round(f.price, 8)) for f in fs  # noqa: E731
                         if f.ts < k_ts or (f.ts == k_ts and f.reason not in ("stop", "trailing_stop"))]
    assert before(rec.f) == before(rec2.f), "realizacja na otwarciu zależy od HIGH/LOW/wolumenu tej samej świecy"


# ------------------------------------------------------------------ 3. wycena po cenie zakupu
def test_missing_price_is_not_valued_at_cost():
    b = Book(0.0, 100.0)
    b.positions["BTC"] = Position(qty=1.0, avg=100.0)
    v = b.value({})
    assert not (math.isfinite(v) and abs(v - 100.0) < 1e-9), "brak ceny wyceniony po średniej cenie zakupu"


def test_peak_equity_not_updated_from_incomplete_valuation(ctx):
    o, h, lo, c = (x.copy() for x in (ctx.open, ctx.high, ctx.low, ctx.close))
    present = ctx.present.copy()
    k = 1200
    for fr in (o, h, lo, c):
        fr.iloc[k:k + 30, fr.columns.get_loc("BTC")] = np.nan          # awaria źródła ceny BTC
    present.iloc[k:k + 30, present.columns.get_loc("BTC")] = False
    cx = with_frames(ctx, open=o, high=h, low=lo, close=c, present=present)
    r = simulate("x", hold(ctx, w=0.35), cx, CostModel(), Risk(stop_pct=None), start=300, end=k + 20)
    full = simulate("x", hold(ctx, w=0.35), cx, CostModel(), Risk(stop_pct=None), start=300, end=k)
    assert r.state.book.peak_equity == full.state.book.peak_equity, "rekord kapitału z niekompletnej wyceny"


# ------------------------------------------------------------------ 4. księgowanie prowizji
def _fill(side, qty, price, fee, ts=0):
    return FillEvent(ts, "BTC", side, qty, price, price, fee, 0.0, False, "test")


def test_round_trip_realized_includes_entry_and_exit_fee():
    b = Book(1000.0, 1000.0)
    b.apply(_fill("buy", 1.0, 100.0, 0.10))
    b.apply(_fill("sell", 1.0, 100.0, 0.10))
    assert abs(b.cash - 999.80) < 1e-9
    assert abs(sum(b.realized) - (-0.20)) < 1e-9, f"zrealizowany wynik {sum(b.realized):.2f} zamiast -0.20"


def test_partial_sells_allocate_entry_fee_proportionally():
    b = Book(1000.0, 1000.0)
    b.apply(_fill("buy", 2.0, 100.0, 0.20))
    b.apply(_fill("sell", 0.5, 110.0, 0.055))
    assert abs(b.realized[-1] - (5.0 - 0.05 - 0.055)) < 1e-9          # 1/4 prowizji wejścia
    b.apply(_fill("sell", 1.5, 90.0, 0.135))
    assert abs(b.realized[-1] - (-15.0 - 0.15 - 0.135)) < 1e-9
    assert abs(sum(b.realized) - (b.cash - b.initial)) < 1e-9          # pozycja zamknięta: realized = zmiana salda


# ------------------------------------------------------------------ 5. blokada ryzyka
def test_no_buy_executes_after_risk_halt(ctx):
    rec = Fills()
    W = hold(ctx, w=1.0)
    vol = ctx.volume.copy() * 0.02                                     # małe wolumeny → częściowe realizacje
    r = simulate("x", W, with_frames(ctx, volume=vol), CostModel(), Risk(dd_halt=0.0001), start=300, recorder=rec)
    b = r.state.book
    assert b.halted and b.halted_ts is not None
    late = [f for f in rec.f if f.side == "buy" and f.ts > b.halted_ts]
    assert not late, f"{len(late)} zakupów po aktywacji blokady (pierwszy {late[0].ts if late else None})"


def test_halt_survives_restart(ctx):
    r = simulate("x", hold(ctx, w=1.0), ctx, CostModel(), Risk(dd_halt=0.0001), start=300, end=900)
    st = SimState.from_json(r.state.to_json())
    assert st.book.halted and st.book.halted_ts == r.state.book.halted_ts
    rec = Fills()
    simulate("x", hold(ctx, w=1.0), ctx, CostModel(), Risk(dd_halt=0.0001), start=300, state=st, recorder=rec)
    assert not [f for f in rec.f if f.side == "buy"]


def test_indicators_and_context_ignore_future_bars(panel):
    """Audyt przyczynowości wskaźników i serii pochodnych: zmiana świec od k (OHLCV) nie zmienia wartości < k."""
    from quant_lab import context
    from quant_lab import indicators as ind
    k = 1800
    c, h, lo, v = (panel[x] for x in ("close", "high", "low", "volume"))
    bad = {x: panel[x].copy() for x in panel}
    for x in ("open", "high", "low", "close"):
        bad[x].iloc[k:] *= 1.7
    bad["volume"].iloc[k:] *= 50
    bad["taker_buy"].iloc[k:] *= 50
    funcs = {
        "returns": lambda p: ind.returns(p["close"], 24), "sma": lambda p: ind.sma(p["close"], 50),
        "ema": lambda p: ind.ema(p["close"], 50), "rsi": lambda p: ind.rsi(p["close"], 14),
        "atr": lambda p: ind.atr(p["high"], p["low"], p["close"], 14), "vol": lambda p: ind.vol(p["close"], 24),
        "zscore": lambda p: ind.zscore(p["volume"], 168),
    }
    for name, fn in funcs.items():
        a, b = fn(panel).iloc[:k], fn(bad).iloc[:k]
        assert np.allclose(a.to_numpy(), b.to_numpy(), equal_nan=True), name
    ca, cb = context.build(panel), context.build(bad)
    for name in ("crash", "opp", "manip", "regime"):
        a, b = getattr(ca, name).iloc[:k], getattr(cb, name).iloc[:k]
        assert np.allclose(np.asarray(a, dtype=float), np.asarray(b, dtype=float), equal_nan=True), name
