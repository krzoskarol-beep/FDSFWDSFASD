"""AUDIT V2, etap 1: testy odtwarzające pięć błędów P0 zgłoszonych przez niezależny audyt (wersja bf7661f).

Każdy test napisany przed poprawką i uruchomiony na bf7661f (wynik w quant_lab/audit/v2/BUG_TRACKER_V2.md).
"""
import dataclasses
import math
import threading

import numpy as np
import pandas as pd
import pytest

from quant_lab import context, db, l2, lab, ml, ml_ops
from quant_lab.execution import Book, CostModel, FillEvent, Risk, execute_market, orders_for_targets
from quant_lab.simulator import Recorder, simulate
from quant_lab.tests.fixtures import synthetic_panel


# ------------------------------------------------------------------ P0-1: limit ekspozycji przy wykonaniu
def _exposure(b: Book, px: dict) -> dict:
    eq = b.value(px)
    return {s: p.qty * px[s] / eq for s, p in b.positions.items()}


def test_p0_1_position_limit_enforced_at_execution_price():
    """Kapitał 6000, limit 35%, decyzja przy 100, wykonanie przy 120: przed poprawką 21 jednostek = 42,02%."""
    b = Book(6000.0, 6000.0)
    risk = Risk()                                                   # max_position 0,35
    o = orders_for_targets(b, {"BTC": 0.35}, {"BTC": 100.0}, risk)
    assert math.isclose(o["BTC"], 21.0)
    f = execute_market(b, "BTC", o["BTC"], 120.0, 1e9, 0.0, CostModel(), risk, 1, "rebalance")
    assert f is not None
    exp = _exposure(b, {"BTC": 120.0})["BTC"]
    assert exp <= risk.max_position + 1e-9, f"ekspozycja {exp:.4%} > {risk.max_position:.0%}"
    assert exp > risk.max_position - 0.01                           # limit wykorzystany, nie zablokowany


def test_p0_1_gross_limit_and_existing_positions_at_execution():
    """Istniejące pozycje + łączny limit brutto: zakup nie może podnieść ekspozycji brutto ponad max_gross."""
    risk = dataclasses.replace(Risk(), max_gross=0.6)
    b = Book(6000.0, 6000.0)
    execute_market(b, "ETH", 15.0, 100.0, 1e9, 0.0, CostModel(), risk, 0, "t")   # ≈ 25%
    b.mark({"ETH": 100.0}, 0)
    o = orders_for_targets(b, {"ETH": 0.25, "BTC": 0.35}, {"ETH": 100.0, "BTC": 100.0}, risk)
    f = execute_market(b, "BTC", o["BTC"], 130.0, 1e9, 0.0, CostModel(), risk, 1, "rebalance")
    assert f is not None
    exp = _exposure(b, {"ETH": 100.0, "BTC": 130.0})
    assert exp["BTC"] <= risk.max_position + 1e-9
    assert sum(exp.values()) <= risk.max_gross + 1e-9, exp


def test_p0_1_simulator_never_exceeds_position_limit_after_gap_up(ctx):
    """W symulacji: luka cenowa w górę między zamknięciem (decyzja) a otwarciem (wykonanie)."""
    o, h, lo, c = ctx.open.copy(), ctx.high.copy(), ctx.low.copy(), ctx.close.copy()
    j = o.columns.get_loc("BTC")
    k = 1000
    for fr in (o, h, lo, c):
        fr.iloc[k:, j] *= 1.2                                       # otwarcie k: +20% względem zamknięcia k-1
    cx = dataclasses.replace(ctx, open=o, high=h, low=lo, close=c)
    cx.cache = {}
    W = pd.DataFrame(0.0, index=ctx.index, columns=ctx.symbols)
    W.iloc[k - 1:, W.columns.get_loc("BTC")] = 1.0                  # sygnał na zamknięciu k-1

    class R(Recorder):
        def __init__(self):
            self.exp = []

        def equity(self, sid, ts, eq, cash, exposure, stress_eq, status="COMPLETE"):
            self.exp.append(exposure)

        def fill(self, sid, f, decision_id, stress):
            if not stress:
                self.f.append(f)

    rec = R()
    rec.f = []
    r = simulate("x", W, cx, CostModel(), Risk(), start=k - 2, end=k + 1, recorder=rec)
    buy = [f for f in rec.f if f.side == "buy" and f.symbol == "BTC"]
    assert len(buy) == 1                                            # zakup rzeczywiście nastąpił
    # ekspozycja w chwili wykonania (cena otwarcia), jak w zgłoszeniu audytu; późniejszy ruch ceny w świecy
    # to dryf rynkowy, korygowany pasmem rebalansu, a nie przekroczenie limitu przy zakupie
    book = r.state.book
    at_exec = buy[0].qty * buy[0].ref_price / (book.cash + buy[0].qty * buy[0].ref_price)
    assert at_exec <= Risk().max_position + 1e-9, at_exec
    assert max(rec.exp) < 0.36, rec.exp                             # przed poprawką 0,4207 przy zamknięciu


# ------------------------------------------------------------------ P0-2: nieaktualne zlecenia oczekujące
def test_p0_2_stale_pending_buy_cancelled_when_target_drops_to_zero(ctx):
    """BUY bez płynności → strategia zmienia cel na 0% → płynność wraca → przed poprawką: kupno i sprzedaż."""
    k = 1200
    vol = ctx.volume.copy()
    j = vol.columns.get_loc("BTC")
    vol.iloc[k - 1:k + 3, j] = 0.0                                  # brak płynności przez 4 świece
    cx = dataclasses.replace(ctx, volume=vol)
    cx.cache = {}
    W = pd.DataFrame(0.0, index=ctx.index, columns=ctx.symbols)
    W.iloc[k:k + 2, W.columns.get_loc("BTC")] = 0.3                 # BUY na zamknięciu k, potem cel 0%

    class R(Recorder):
        def __init__(self):
            self.f = []

        def fill(self, sid, f, decision_id, stress):
            if not stress:
                self.f.append(f)

    rec = R()
    simulate("x", W, cx, CostModel(), Risk(), start=k - 5, end=k + 20, recorder=rec)
    btc = [(f.side, f.reason) for f in rec.f if f.symbol == "BTC"]
    assert btc == [], f"wykonania wbrew aktualnej decyzji (cel 0%): {btc}"


def test_p0_2_protective_exit_keeps_priority_over_new_decision(ctx):
    """Oczekujący stop (brak płynności) nie może zostać anulowany ani nadpisany nową decyzją kupna."""
    k = 1500
    W = pd.DataFrame(0.0, index=ctx.index, columns=ctx.symbols)
    W.iloc[300:, W.columns.get_loc("BTC")] = 0.3
    vol, o, h, lo, c = (x.copy() for x in (ctx.volume, ctx.open, ctx.high, ctx.low, ctx.close))
    j = vol.columns.get_loc("BTC")
    for fr in (o, h, lo, c):
        fr.iloc[k:, j] *= 0.5                                       # luka przez stop
    vol.iloc[k - 1:k + 2, j] = 0.0                                  # stop czeka na płynność
    cx = dataclasses.replace(ctx, volume=vol, open=o, high=h, low=lo, close=c)
    cx.cache = {}

    class R(Recorder):
        def __init__(self):
            self.f = []

        def fill(self, sid, f, decision_id, stress):
            if not stress:
                self.f.append(f)

    rec = R()
    simulate("x", W, cx, CostModel(), Risk(stop_pct=0.1), start=300, end=k + 6, recorder=rec)
    after = [f for f in rec.f if f.symbol == "BTC" and f.ts >= int(ctx.index[k])]
    assert after and after[0].side == "sell" and after[0].reason == "stop", [(f.side, f.reason) for f in after]


# ------------------------------------------------------------------ P0-3: wyciek przy wspólnej luce czasowej
def _xy(panel):
    ctx = context.build(panel)
    return ml_ops.build_xy(ctx, horizon=24)


def test_p0_3_common_gap_before_validation_does_not_leak_into_training_labels():
    """synthetic_panel(4000), BTC/ETH/SOL, horyzont 24 h, okno walidacji 720 h; usunięte 12 h wszystkich
    instrumentów tuż przed początkiem walidacji; zamknięcia pierwszych 12 h walidacji × 5. Etykiety i cechy
    treningu (purge = horyzont przed oknem) nie mogą się zmienić."""
    full = synthetic_panel(4000)
    syms = ["BTC", "ETH", "SOL"]
    panel = {k: (v[syms] if isinstance(v, pd.DataFrame) else v) for k, v in full.items()}
    idx = panel["close"].index
    now = int(idx[-1])
    horizon, H = 24, 3600
    ws = now - horizon * H - 720 * H                                # początek ostatniego okna walidacji
    gap = (idx >= ws - 12 * H) & (idx < ws)
    base = {k: v.loc[~gap] for k, v in panel.items()}
    tampered = {k: v.copy() for k, v in base.items()}
    first12 = (tampered["close"].index >= ws) & (tampered["close"].index < ws + 12 * H)
    tampered["close"].loc[first12] *= 5
    X0, y0, f0 = _xy(base)
    X1, y1, f1 = _xy(tampered)
    t = X0.index.get_level_values(0).to_numpy()
    te = ws - horizon * H                                           # koniec treningu (purge)
    train = (t >= te - 2160 * H) & (t < te)
    changed = int(((y0[train] != y1[train]) & y0[train].notna()).sum() + (y0[train].isna() != y1[train].isna()).sum())
    assert changed == 0, f"zmienione etykiety treningowe: {changed} z {int(train.sum())}"
    pd.testing.assert_frame_equal(X0[train], X1[train])
    assert (f0[train].dropna() == f1[train].dropna()).all()


def test_p0_3_label_end_is_real_time_not_row_count():
    """Etykieta próbki z chwili t to zwrot do t + horyzont w czasie rzeczywistym; gdy cena w t + horyzont nie
    istnieje (luka), próbka nie ma etykiety — nie bierze ceny z „24 wierszy później”."""
    panel = synthetic_panel(600)
    idx = panel["close"].index
    drop = (idx >= idx[300]) & (idx < idx[310])
    p = {k: v.loc[~drop] for k, v in panel.items()}
    X, y, fwd = _xy(p)
    H = 3600
    close = p["close"]
    for t in [int(idx[280]), int(idx[290]), int(idx[260])]:
        for s in ["BTC"]:
            end = t + 24 * H
            val = fwd.loc[(t, s)]
            if end in close.index:
                assert math.isclose(val, close.at[end, s] / close.at[t, s] - 1)
            else:
                assert np.isnan(val), f"{t}: etykieta z ceny spoza t + 24 h"


def test_p0_3_walk_forward_labels_are_time_based_too():
    panel = synthetic_panel(600)
    idx = panel["close"].index
    drop = (idx >= idx[300]) & (idx < idx[310])
    close = panel["close"].loc[~drop]
    fwd = ml.forward_returns(close, 24)
    t = int(idx[280])
    assert np.isnan(fwd.at[t, "BTC"])                              # t + 24 h = idx[304] wypada w luce
    t2 = int(idx[290])                                              # t + 24 h = idx[314]: po luce, cena istnieje
    assert math.isclose(fwd.at[t2, "BTC"], close.at[int(idx[314]), "BTC"] / close.at[t2, "BTC"] - 1)


# ------------------------------------------------------------------ P0-4: globalny wyłącznik awaryjny
KRAKEN = {"error": [], "result": {"XXBTZUSD": {"asks": [["100.0", "1.0", 1], ["101.0", "2.0", 1]],
                                               "bids": [["99.0", "1.5", 1], ["98.0", "3.0", 1]]}}}


@pytest.fixture()
def ex(tmp_path):
    conn = db.connect(tmp_path / "p.sqlite")
    e = l2.PaperExchange(conn)
    e.open_account("A", 1000.0)
    e.open_account("B", 1000.0)
    bids, asks, _ = l2.parse_book("kraken", KRAKEN)
    l2.store_snapshot(conn, "kraken", "BTC", bids, asks, ts_ms=10_000)
    return e, tmp_path / "p.sqlite"


def test_p0_4_global_halt_blocks_l2_paper_execution(ex):
    e, _ = ex
    db.set_control(e.conn, "halt", "1")
    assert lab.forward_step(e.conn).get("halted") is True
    r = e.submit_market("A", "kraken", "BTC", "buy", 0.5, "k-halt", decision_ms=9_000)
    assert r["status"] == "rejected" and r["reject_reason"] == "emergency_halt", r
    assert "BTC" not in e.account("A")["positions"]


def test_p0_4_halt_persists_across_restart_and_unreadable_state_fails_closed(ex):
    e, path = ex
    db.set_control(e.conn, "halt", "1")
    e.conn.close()
    e2 = l2.PaperExchange(l2.open_connection(path))                 # „restart” procesu
    r = e2.submit_market("A", "kraken", "BTC", "buy", 0.5, "k-restart", decision_ms=9_000)
    assert r["status"] == "rejected" and r["reject_reason"] == "emergency_halt"
    db.set_control(e2.conn, "halt", "garbage")                      # uszkodzony stan bezpieczeństwa
    r = e2.submit_market("A", "kraken", "BTC", "buy", 0.5, "k-bad", decision_ms=9_000)
    assert r["status"] == "rejected" and r["reject_reason"] == "emergency_halt"
    assert db.trading_halt(e2.conn)[0] is True
    db.set_control(e2.conn, "halt", "0")
    r = e2.submit_market("A", "kraken", "BTC", "buy", 0.5, "k-ok", decision_ms=9_000)
    assert r["status"] == "filled"


def test_p0_4_unreadable_control_table_fails_closed(tmp_path):
    conn = db.connect(tmp_path / "x.sqlite")
    conn.execute("DROP TABLE control")
    halted, reason = db.trading_halt(conn)
    assert halted is True and "nieczytelny" in reason


# ------------------------------------------------------------------ P0-5: podwójne zużycie płynności L2
def test_p0_5_two_orders_cannot_both_take_the_same_level(ex):
    """Jedna migawka, 1 BTC na najlepszym poziomie: dwa zlecenia (różne klucze) nie mogą kupić 2 × 1 BTC
    po 100. Drugie zjada dalsze poziomy albo dostaje częściowe wykonanie."""
    e, _ = ex
    r1 = e.submit_market("A", "kraken", "BTC", "buy", 1.0, "o1", decision_ms=9_000)
    r2 = e.submit_market("B", "kraken", "BTC", "buy", 1.0, "o2", decision_ms=9_000)
    assert math.isclose(r1["vwap"], 100.0)
    assert r2["vwap"] > 100.0 + 1e-9, "drugie zlecenie wykonane na już zużytym poziomie"
    used = e.conn.execute("SELECT SUM(qty) FROM paper_fills WHERE price=100.0").fetchone()[0]
    assert used <= 1.0 + 1e-12
    total_avail = 1.0 + 2.0
    r3 = e.submit_market("A", "kraken", "BTC", "buy", 5.0, "o3", decision_ms=9_000)
    filled = r1["qty_filled"] + r2["qty_filled"] + r3.get("qty_filled", 0.0)
    assert filled <= total_avail + 1e-12


def test_p0_5_independent_experiments_each_see_full_book(ex):
    """Niezależne eksperymenty portfelowe (oddzielne pule płynności) nie konkurują o tę samą płynność."""
    e, _ = ex
    e.open_account("X1", 1000.0, pool="exp-1")
    e.open_account("X2", 1000.0, pool="exp-2")
    a = e.submit_market("X1", "kraken", "BTC", "buy", 1.0, "x1", decision_ms=9_000)
    b = e.submit_market("X2", "kraken", "BTC", "buy", 1.0, "x2", decision_ms=9_000)
    assert math.isclose(a["vwap"], 100.0) and math.isclose(b["vwap"], 100.0)


def test_p0_5_concurrent_orders_and_restart_respect_consumed_liquidity(ex):
    e, path = ex
    for k in range(6):
        e.open_account(f"C{k}", 1000.0)
    out, errors = [], []

    def worker(k):
        try:
            conn = l2.open_connection(path)
            out.append(l2.PaperExchange(conn).submit_market(f"C{k}", "kraken", "BTC", "buy", 1.0, f"c{k}",
                                                            decision_ms=9_000))
            conn.close()
        except Exception as exc:  # noqa: BLE001
            errors.append(repr(exc))

    ts = [threading.Thread(target=worker, args=(k,)) for k in range(6)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert not errors, errors
    filled = sum(r.get("qty_filled", 0.0) for r in out)
    assert filled <= 3.0 + 1e-12, filled                            # cała migawka: 1 + 2 BTC
    e2 = l2.PaperExchange(l2.open_connection(path))                 # restart: zużycie zapisane trwale
    r = e2.submit_market("A", "kraken", "BTC", "buy", 1.0, "after-restart", decision_ms=9_000)
    assert r.get("qty_filled", 0.0) <= 3.0 - filled + 1e-12


def test_p0_4_halt_set_during_forward_cycle_rolls_back_without_partial_fills(tmp_path, monkeypatch):
    """Wyłącznik włączony w trakcie cyklu forward: transakcja wycofana, brak częściowych wykonań."""
    import time

    from quant_lab.tests.test_stage7_portfolios import _new_lab
    now = int(time.time()) // 3600 * 3600
    panel = synthetic_panel(900, seed=7, start=now - 900 * 3600)
    conn = _new_lab(tmp_path / "h.sqlite", panel)
    calls = {"n": 0}
    real = db.trading_halt

    def flaky(c):
        calls["n"] += 1
        return (True, "test: wyłącznik w trakcie") if calls["n"] > 3 else real(c)

    monkeypatch.setattr(db, "trading_halt", flaky)
    out = lab.forward_step(conn, with_votes=False)
    assert out["halted"] is True and calls["n"] > 3
    # strategia przerwana w trakcie nie zostawia żadnego wykonania; zapisane są tylko strategie zakończone w całości
    with_fills = {r[0] for r in conn.execute("SELECT DISTINCT strategy_id FROM fills")}
    with_state = {r[0][len("state:"):] for r in conn.execute("SELECT key FROM meta WHERE key LIKE 'state:%'")}
    assert with_fills <= with_state, with_fills - with_state
    assert len(with_state) < len(lab.load_specs(conn, "lab")) + len(lab.load_specs(conn, "main"))
    monkeypatch.setattr(db, "trading_halt", real)
    from quant_lab import auditor
    assert auditor.check_chain(conn) == []


def test_p0_5_exact_audit_scenario_one_btc_two_order_ids(tmp_path):
    """Zgłoszenie audytu dosłownie: migawka z 1 BTC, dwa identyfikatory po 1 BTC → łącznie najwyżej 1 BTC."""
    conn = db.connect(tmp_path / "one.sqlite")
    e = l2.PaperExchange(conn)
    e.open_account("A", 1000.0)
    l2.store_snapshot(conn, "kraken", "BTC", [[99.0, 5.0]], [[100.0, 1.0]], ts_ms=10_000)
    r1 = e.submit_market("A", "kraken", "BTC", "buy", 1.0, "id-1", decision_ms=9_000)
    r2 = e.submit_market("A", "kraken", "BTC", "buy", 1.0, "id-2", decision_ms=9_000)
    total = conn.execute("SELECT SUM(qty) FROM paper_fills").fetchone()[0]
    assert r1["status"] == "filled" and math.isclose(total, 1.0)
    assert r2["status"] == "rejected" and r2["reject_reason"] == "liquidity_consumed"
    assert e.reconcile("A")["ok"]
