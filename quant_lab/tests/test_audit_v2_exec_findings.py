"""AUDIT V2 pkt 28 — niezależny audyt wykonania (V2-E1…V2-E7). Każdy test odtwarza błąd znaleziony przez
audytora; przed poprawką kończył się niepowodzeniem."""
import dataclasses

import pandas as pd

from quant_lab import context, db, guard, l2, l2_forward
from quant_lab.execution import Book, CostModel, Risk, execute_market, orders_for_targets
from quant_lab.simulator import Recorder, simulate
from quant_lab.tests.fixtures import synthetic_panel
from quant_lab.tests.test_audit_v2_stage2 import _fill

T0 = 1_800_000_000 - 1_800_000_000 % 3600


class _Rec(Recorder):
    def __init__(self):
        self.f, self.ev = [], []

    def fill(self, sid, f, d, stress):
        if not stress:
            self.f.append(f)

    def protection(self, sid, ts, ev, info):
        self.ev.append((ts, ev, info))


def _ctx():
    return context.build(synthetic_panel(1600))


def test_v2e1_manipulation_reject_applies_without_defensive_flag():
    """V2-E1: odrzucenie instrumentu przy ryzyku manipulacji ≥ 70 (GUARDRAILS, risk_limits.json) jest twardym
    limitem symulatora — także dla strategii z defensive=False (45/100 w laboratorium)."""
    ctx = _ctx()
    k = 1200
    manip = ctx.manip.copy()
    manip.loc[:, "BTC"] = 95.0
    crash = ctx.crash.copy()
    crash[:] = 0.0
    cx = dataclasses.replace(ctx, manip=manip, crash=crash)
    cx.cache = {}
    W = pd.DataFrame(0.0, index=ctx.index, columns=ctx.symbols)
    W.iloc[k:, W.columns.get_loc("BTC")] = 0.3
    W.iloc[k:, W.columns.get_loc("ETH")] = 0.3
    for defensive in (True, False):
        rec = _Rec()
        simulate("x", W, cx, CostModel(), Risk(defensive=defensive), start=k - 2, end=k + 10, recorder=rec,
                 manip_reject=guard.load_limits()["manipulation_reject_at"])
        assert not [f for f in rec.f if f.symbol == "BTC" and f.side == "buy"], defensive
        assert [f for f in rec.f if f.symbol == "ETH" and f.side == "buy"], defensive   # inne instrumenty bez zmian


def test_v2e2_take_profit_waits_for_liquidity_instead_of_being_cancelled():
    """V2-E2: zlecenie take-profit bez płynności nie może zostać anulowane jako „decyzja nieaktualna”
    (poziom TP był już zaliczony, więc zysk nigdy nie byłby zrealizowany)."""
    ctx = _ctx()
    j = ctx.symbols.index("BTC")
    k = 1200
    o, h, lo, c, vol = (x.copy() for x in (ctx.open, ctx.high, ctx.low, ctx.close, ctx.volume))
    for fr in (o, h, lo, c):
        fr.iloc[k - 1:, j] *= 1.15
    vol.iloc[k - 1, j] = 0.0
    cx = dataclasses.replace(ctx, open=o, high=h, low=lo, close=c, volume=vol)
    cx.cache = {}
    W = pd.DataFrame(0.0, index=ctx.index, columns=ctx.symbols)
    W.iloc[k - 30:, j] = 0.3
    rec = _Rec()
    r = simulate("x", W, cx, CostModel(), Risk(take_profit=((0.10, 0.25),), stop_pct=None), start=k - 32,
                 end=k + 30, recorder=rec)
    tp = [f for f in rec.f if f.symbol == "BTC" and f.reason == "take_profit"]
    assert tp and tp[0].side == "sell", [(f.side, f.reason) for f in rec.f if f.symbol == "BTC"]
    p = r.state.book.positions["BTC"]
    assert p.qty < p.size0 * 0.8                      # 25% pozycji sprzedane
    assert not [e for e in rec.ev if e[1] == "pending_cancelled" and e[2]["symbol"] == "BTC"]


def test_v2e3_participation_limit_is_shared_by_all_executions_in_a_bar():
    """V2-E3: limit udziału w wolumenie (max_participation × płynność) dotyczy sumy wykonań instrumentu w świecy
    — zlecenie z poprzedniego zamknięcia i stop w tej samej świecy nie mają osobnych limitów."""
    ctx = _ctx()
    j = ctx.symbols.index("BTC")
    k = 1200
    vol, lo = ctx.volume.copy(), ctx.low.copy()
    vol.iloc[:, j] = 100.0
    lo.iloc[k, j] = ctx.open.iloc[k, j] * 0.80
    cx = dataclasses.replace(ctx, volume=vol, low=lo)
    cx.cache = {}
    W = pd.DataFrame(0.0, index=ctx.index, columns=ctx.symbols)
    W.iloc[k - 10:k - 1, j] = 0.3
    rec = _Rec()
    risk = Risk(stop_pct=0.12, trail_pct=None)
    simulate("x", W, cx, CostModel(), risk, start=k - 12, end=k + 1, recorder=rec)
    ts_k = int(ctx.index[k])
    done = sum(f.qty for f in rec.f if f.symbol == "BTC" and f.ts == ts_k)
    assert done > 0
    assert done <= risk.max_participation * 100.0 + 1e-9


def test_v2e4_gross_cap_uses_current_open_prices_for_other_positions():
    """V2-E4: przy kilku zakupach w jednej świecy pozostałe pozycje wyceniane są ceną wykonania (otwarcie t),
    nie zamknięciem t-1 — inaczej luka cenowa przepuszcza ekspozycję brutto ponad max_gross."""
    risk = dataclasses.replace(Risk(), max_gross=0.6)
    b = Book(6000.0, 6000.0)
    b.mark({"BTC": 100.0, "ETH": 100.0}, 0)
    o = orders_for_targets(b, {"BTC": 0.35, "ETH": 0.35}, {"BTC": 100.0, "ETH": 100.0}, risk)
    op = {"BTC": 130.0, "ETH": 100.0}
    b.mark(op, 1)                                        # symulator: wycena otwarciem świecy przed wykonaniami
    for s in sorted(o):
        execute_market(b, s, o[s], op[s], 1e9, 0.0, CostModel(), risk, 1, "rebalance")
    eq = b.cash + sum(p.qty * op[s] for s, p in b.positions.items())
    gross = sum(p.qty * op[s] for s, p in b.positions.items()) / eq
    assert gross <= risk.max_gross + 1e-9


def test_v2e4_simulator_marks_open_before_executing():
    """V2-E4 (symulator): po wykonaniach na otwarciu ekspozycja brutto przy cenach otwarcia ≤ max_gross."""
    ctx = _ctx()
    k = 1200
    jb, je = ctx.symbols.index("BTC"), ctx.symbols.index("ETH")
    o, h = ctx.open.copy(), ctx.high.copy()
    o.iloc[k, jb] *= 1.30
    h.iloc[k, jb] = max(h.iloc[k, jb], o.iloc[k, jb])
    cx = dataclasses.replace(ctx, open=o, high=h)
    cx.cache = {}
    W = pd.DataFrame(0.0, index=ctx.index, columns=ctx.symbols)
    W.iloc[k - 1:, jb] = 0.35
    W.iloc[k - 1:, je] = 0.35
    risk = dataclasses.replace(Risk(stop_pct=None, trail_pct=None), max_gross=0.6)
    r = simulate("x", W, cx, CostModel(), risk, start=k - 1, end=k + 1, keep_equity=False)
    b = r.state.book
    op = {s: o.iloc[k, ctx.symbols.index(s)] for s in b.positions}
    eq = b.cash + sum(p.qty * op[s] for s, p in b.positions.items())
    assert sum(p.qty * op[s] for s, p in b.positions.items()) / eq <= 0.6 + 1e-9


def _fwd_db(tmp_path, cash0=6000.0, eq_rows=((-7200, 6000.0),)):
    conn = db.connect(tmp_path / "f.sqlite")
    l2.ensure_schema(conn)
    conn.execute("INSERT INTO strategies(strategy_id, family, params, capital, status, created_at, kind) "
                 "VALUES('M01','trend','{}',6000,'active',?, 'main')", (db.now_iso(),))
    for dt, e in eq_rows:
        conn.execute("INSERT INTO equity(strategy_id, ts, equity, cash, exposure, stress_equity) "
                     "VALUES('M01',?,?,?,0,?)", (T0 + dt, e, e, e))
    conn.commit()
    l2_forward.start(conn)
    return conn


def test_v2e5_l2_stop_mirror_never_uses_book_from_before_the_trigger(tmp_path):
    """V2-E5: stop wyzwolony przez LOW świecy t nie może być odtworzony na księdze z początku świecy (sprzed
    spadku) — to wykonanie lepsze niż możliwe. Używana jest pierwsza księga, na której bid ≤ poziom stopu,
    a gdy takiej nie ma w świecy — księga po jej zamknięciu."""
    conn = _fwd_db(tmp_path)
    _fill(conn, "B1", 1, "BTC", T0 - 3600, side="buy", qty=10.0, price=100.0, sid="M01")
    conn.commit()
    l2.store_snapshot(conn, "binance", "BTC", [[99.9, 50.0]], [[100.0, 50.0]], ts_ms=(T0 - 3600 + 600) * 1000)
    conn.execute("INSERT INTO fills(fill_id, seq, order_id, decision_id, strategy_id, ts, symbol, side, qty, price, "
                 "ref_price, fee, slippage_cost, partial, reason, prev_hash, hash, created_at, quality) "
                 "VALUES('S1',2,NULL,NULL,'M01',?,'BTC','sell',10,88,88,0.1,0,0,'stop','x','h2',?,'MODEL_HIST')",
                 (T0, db.now_iso()))
    conn.commit()
    l2.store_snapshot(conn, "binance", "BTC", [[99.5, 50.0]], [[99.6, 50.0]], ts_ms=(T0 + 1020) * 1000)
    l2.store_snapshot(conn, "binance", "BTC", [[87.0, 50.0]], [[87.1, 50.0]], ts_ms=(T0 + 2700) * 1000)
    l2_forward.mirror(conn, now_ms=(T0 + 4600) * 1000)
    vwap = conn.execute("SELECT vwap FROM paper_orders WHERE side='sell'").fetchone()[0]
    assert vwap <= 88.0, vwap


def test_v2e5_l2_stop_without_trigger_book_uses_book_after_bar_close(tmp_path):
    conn = _fwd_db(tmp_path)
    _fill(conn, "B1", 1, "BTC", T0 - 3600, side="buy", qty=10.0, price=100.0, sid="M01")
    conn.commit()
    l2.store_snapshot(conn, "binance", "BTC", [[99.9, 50.0]], [[100.0, 50.0]], ts_ms=(T0 - 3600 + 600) * 1000)
    conn.execute("INSERT INTO fills(fill_id, seq, order_id, decision_id, strategy_id, ts, symbol, side, qty, price, "
                 "ref_price, fee, slippage_cost, partial, reason, prev_hash, hash, created_at, quality) "
                 "VALUES('S1',2,NULL,NULL,'M01',?,'BTC','sell',10,88,88,0.1,0,0,'stop','x','h2',?,'MODEL_HIST')",
                 (T0, db.now_iso()))
    conn.commit()
    l2.store_snapshot(conn, "binance", "BTC", [[99.5, 50.0]], [[99.6, 50.0]], ts_ms=(T0 + 1020) * 1000)
    l2.store_snapshot(conn, "binance", "BTC", [[90.0, 50.0]], [[90.1, 50.0]], ts_ms=(T0 + 3700) * 1000)
    l2_forward.mirror(conn, now_ms=(T0 + 3 * 3600) * 1000)
    o = conn.execute("SELECT vwap, decision_ms FROM paper_orders WHERE side='sell'").fetchone()
    assert o["vwap"] == 90.0 and o["decision_ms"] >= (T0 + 3600) * 1000


def test_v2e6_halt_defers_mirroring_instead_of_consuming_idempotency_key(tmp_path):
    """V2-E6: odrzucenie z powodu wyłącznika awaryjnego nie zajmuje klucza idempotencji, więc po zdjęciu
    wyłącznika lustro L2 ponawia wykonania modelu i nie przekracza jego udziału."""
    conn = _fwd_db(tmp_path, eq_rows=[(3600 * t, 6000.0) for t in range(-2, 4)])

    def snap(t):
        l2.store_snapshot(conn, "binance", "BTC", [[99.99, 1000.0]], [[100.0, 1000.0]], ts_ms=(t + 600) * 1000)

    _fill(conn, "A", 1, "BTC", T0, "buy", 20.0, 100.0, "M01")
    conn.commit()
    snap(T0)
    l2_forward.mirror(conn, now_ms=(T0 + 700) * 1000)
    _fill(conn, "B", 2, "BTC", T0 + 3600, "sell", 10.0, 100.0, "M01")
    conn.commit()
    snap(T0 + 3600)
    db.set_control(conn, "halt", "1")
    r = l2_forward.mirror(conn, now_ms=(T0 + 3600 + 700) * 1000)
    assert r["reject_reasons"] == {"emergency_halt": 1}               # zapisane jako dowód
    assert conn.execute("SELECT COUNT(*) FROM paper_orders WHERE idempotency_key='l2fwd-B'").fetchone()[0] == 0
    db.set_control(conn, "halt", "0")
    _fill(conn, "C", 3, "BTC", T0 + 7200, "buy", 10.0, 100.0, "M01")
    conn.commit()
    snap(T0 + 7200)
    l2_forward.mirror(conn, now_ms=(T0 + 7200 + 700) * 1000)
    assert conn.execute("SELECT status FROM paper_orders WHERE idempotency_key='l2fwd-B'").fetchone()[0] != "rejected"
    a = l2.PaperExchange(conn).account("L2-M01")
    q = a["positions"]["BTC"]["qty"]
    eq = a["cash"] + q * 100.0
    assert q * 100.0 / eq <= 0.35


def test_v2e7_mirror_sizing_uses_only_information_known_at_execution(tmp_path):
    """V2-E7: rozmiar lustra L2 liczony kapitałem modelu znanym przed wykonaniem (zamknięcie t-1), nie wyceną
    z zamknięcia świecy wykonania."""
    conn = _fwd_db(tmp_path, eq_rows=[(-3600, 6000.0), (0, 3000.0)])
    _fill(conn, "A", 1, "BTC", T0, "buy", 6.0, 100.0, "M01")
    conn.commit()
    l2.store_snapshot(conn, "binance", "BTC", [[99.99, 1000.0]], [[100.0, 1000.0]], ts_ms=(T0 + 600) * 1000)
    l2_forward.mirror(conn, now_ms=(T0 + 3700) * 1000)
    q = conn.execute("SELECT qty_requested FROM paper_orders").fetchone()[0]
    assert abs(q - 6.0) < 1e-6, q


def test_v2e8_oversell_keeps_requested_qty_and_is_partial(tmp_path):
    """V2-E8 (wykonanie L3 = księgowość L1/L2): sprzedaż większa niż pozycja zachowuje żądaną ilość i ma status
    częściowego wykonania; nigdy nie sprzedaje więcej niż posiadane (także po zaokrągleniu do lotu)."""
    conn = db.connect(tmp_path / "x.sqlite")
    ex = l2.PaperExchange(conn)
    ex.open_account("A", 10000.0)
    l2.store_snapshot(conn, "binance", "BTC", [[99.0, 50.0]], [[100.0, 50.0]], ts_ms=1_000_000)
    ex.submit_market("A", "binance", "BTC", "buy", 1.0, "k1", 1_000_000 - 500, 250)
    ex.submit_market("A", "binance", "BTC", "sell", 5.0, "k2", 1_000_000 - 500, 250)
    o = conn.execute("SELECT qty_requested, qty_filled, status FROM paper_orders WHERE idempotency_key='k2'").fetchone()
    assert o["qty_requested"] == 5.0 and o["qty_filled"] == 1.0 and o["status"] == "partially_filled"
    held = 2.9999999995                                   # ilość tuż poniżej pełnego lotu
    assert l2.sell_qty(3.0, held, 1e-8) <= held
