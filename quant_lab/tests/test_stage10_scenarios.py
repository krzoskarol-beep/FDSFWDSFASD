"""Etap 10: scenariusze obowiązkowe 5 (nieaktualna cena) i 14 (zgodność salda po 100 000 transakcji) oraz mapa
wszystkich 17 scenariuszy na konkretne testy w zestawie — test pilnuje, żeby żaden scenariusz nie został bez testu."""
import ast
import dataclasses
import math
import pathlib

import numpy as np
import pandas as pd
import pytest

from quant_lab import auditor, db
from quant_lab.execution import (COMPLETE, INCOMPLETE, STALE, Book, CostModel, FillEvent, Risk, execute_market)
from quant_lab.lab import DBRecorder
from quant_lab.simulator import Recorder, simulate

TESTS = pathlib.Path(__file__).parent


class Rec(Recorder):
    def __init__(self):
        self.fills, self.eq = [], []

    def fill(self, sid, f, decision_id, stress):
        if not stress:
            self.fills.append(f)

    def equity(self, sid, ts, eq, cash, exposure, stress_eq, status=COMPLETE):
        self.eq.append((ts, eq, status))


def _gap(ctx, sym, a, b):
    """Świece [a, b) instrumentu `sym` nie dotarły (cena przestaje się aktualizować)."""
    frames = {k: getattr(ctx, k).copy() for k in ("open", "high", "low", "close", "volume", "present")}
    for k, fr in frames.items():
        j = fr.columns.get_loc(sym)
        fr.iloc[a:b, j] = False if k == "present" else np.nan
    c = dataclasses.replace(ctx, **frames)
    c.cache = {}
    return c


# ------------------------------------------------------------------ scenariusz 5: nieaktualna cena
def test_stale_price_blocks_buys_and_never_marks_equity_from_old_price(ctx):
    """Cena BTC przestaje się aktualizować na 10 h. Przez pierwsze 6 h (Risk.price_max_age) wycena ma status STALE,
    potem INCOMPLETE; w obu stanach żadnych zakupów i kapitał nie jest liczony z nieaktualnej ceny (zostaje ostatnia
    pełna wycena). Po powrocie danych — COMPLETE i normalna praca."""
    a, gap = 1200, 10
    W = pd.DataFrame(0.0, index=ctx.index, columns=ctx.symbols)
    W["BTC"], W["ETH"] = 0.3, 0.2
    W.iloc[a + 1:a + gap + 5, W.columns.get_loc("ETH")] = 0.6            # sygnał kupna ETH w trakcie luki i 5 h po
    rec = Rec()
    r = simulate("x", W, _gap(ctx, "BTC", a, a + gap), CostModel(), Risk(), start=300, end=a + gap + 30, recorder=rec)
    by_ts = {ts: (eq, st) for ts, eq, st in rec.eq}
    ts = [int(t) for t in ctx.index[a:a + gap]]
    statuses = [by_ts[t][1] for t in ts]
    assert statuses[:6] == [STALE] * 6 and statuses[6:] == [INCOMPLETE] * (gap - 6)
    last_complete = by_ts[int(ctx.index[a - 1])][0]
    assert all(by_ts[t][0] == last_complete for t in ts), "kapitał policzony z nieaktualnej ceny"
    # zakupy wstrzymane od pierwszej świecy bez ceny do pierwszej pełnej wyceny po powrocie danych
    blocked = [f for f in rec.fills if f.side == "buy" and ts[0] < f.ts <= int(ctx.index[a + gap])]
    assert not blocked, blocked
    assert by_ts[int(ctx.index[a + gap])][1] == COMPLETE
    # wznowienie: zakup ETH na pierwszym otwarciu po pierwszej pełnej wycenie (decyzja na zamknięciu a+gap)
    first_buy = min(f.ts for f in rec.fills if f.side == "buy" and f.ts > int(ctx.index[a + gap]))
    assert first_buy == int(ctx.index[a + gap + 1])
    assert r.state.book.qty("BTC") > 0


def test_stale_mark_older_than_limit_is_not_used():
    b = Book(1000.0, 1000.0)
    b.apply(FillEvent(0, "BTC", "buy", 1.0, 100.0, 100.0, 0.1, 0, False, "t"))
    b.mark({"BTC": 120.0}, 0)
    risk = Risk()
    assert b.valuation({}, risk.price_max_age, risk.price_max_age).status == STALE
    v = b.valuation({}, risk.price_max_age + 1, risk.price_max_age)
    assert v.status == INCOMPLETE and math.isnan(v.value) and v.missing == ["BTC"]


# ------------------------------------------------------------------ scenariusz 14: 100 000 transakcji
N_TRADES = 100_000


def test_balance_consistent_after_100k_simulated_trades(tmp_path):
    """100 000 wykonań przez prawdziwą ścieżkę (execute_market: koszty, poślizg, weto, przycięcie sprzedaży)
    w 4 portfelach i 3 instrumentach, zapis do dziennika z łańcuchem skrótów. Na końcu:
    - tożsamość księgowa każdej księgi: wartość = kapitał + zrealizowany + niezrealizowany,
    - gotówka + koszt pozycji = kapitał + zrealizowany,
    - stan odtworzony wyłącznie z dziennika (auditor.replay) = stan księgi,
    - suma prowizji z dziennika = suma prowizji ksiąg, łańcuch skrótów nienaruszony, audyt bez rozbieżności."""
    conn = db.connect(tmp_path / "lab.sqlite")
    rec = DBRecorder(conn, None, {})
    rng = np.random.default_rng(14)
    syms = ["A", "B", "C"]
    px = {"A": 100.0, "B": 20.0, "C": 0.5}
    books = {f"P{i}": Book(6000.0, 6000.0) for i in range(4)}
    for sid in books:
        conn.execute("INSERT INTO strategies(strategy_id, family, params, capital, status, created_at) "
                     "VALUES(?,?,?,?,?,?)", (sid, "test", "{}", 6000.0, "active", db.now_iso()))
        conn.execute("INSERT INTO accounts(strategy_id, initial, cash, fees, equity) VALUES(?,?,?,?,?)",
                     (sid, 6000.0, 6000.0, 0.0, 6000.0))
    costs, risk = CostModel(), dataclasses.replace(Risk(), min_notional=0.0)
    done, t, sids = 0, 0, list(books)
    while done < N_TRADES:
        t += 1
        s = syms[t % 3]
        px[s] *= float(np.exp(rng.normal(0, 0.01)))
        sid = sids[int(rng.integers(4))]
        b = books[sid]
        if rng.random() < 0.5:
            q = rng.uniform(0.02, 0.4) * b.cash / px[s]
        else:
            q = -b.qty(s) * rng.uniform(0.1, 1.2)                        # czasem próba sprzedaży ponad stan
        f = execute_market(b, s, q, px[s], 1e9, 0.002, costs, risk, t, "test")
        if f is None:
            continue
        rec.fill(sid, f, None, False)
        done += 1
        if done % 20_000 == 0:
            conn.commit()
    conn.commit()
    assert db.last_fill(conn)[0] == N_TRADES
    assert auditor.check_chain(conn) == []
    for sid, b in books.items():
        assert all(p.qty >= 0 for p in b.positions.values())
        assert b.value(px) == pytest.approx(b.initial + sum(b.realized) + b.unrealized(px), rel=1e-9, abs=1e-6)
        assert b.cash + sum(p.qty * p.avg + p.entry_fees for p in b.positions.values()) == pytest.approx(
            b.initial + sum(b.realized), rel=1e-9, abs=1e-6)
        rp = auditor.replay(conn, sid, 6000.0)
        assert rp["cash"] == pytest.approx(b.cash, abs=1e-4 + 1e-9 * abs(b.cash))
        assert rp["fees"] == pytest.approx(b.fees, abs=1e-4)
        for s in syms:
            assert rp["units"].get(s, 0.0) == pytest.approx(b.qty(s), abs=1e-9)
    n = conn.execute("SELECT COUNT(*), COUNT(DISTINCT fill_id) FROM fills").fetchone()
    assert tuple(n) == (N_TRADES, N_TRADES)


# ------------------------------------------------------------------ mapa 17 scenariuszy → testy
SCENARIOS = {
    1: ("Sto równoległych prób wykonania tej samej decyzji",
        ["test_l2.py::test_hundred_parallel_submissions_same_key_execute_once"]),
    2: ("Sprzedaż większej liczby jednostek niż posiadana", ["test_execution.py::test_cannot_sell_more_than_held"]),
    3: ("Zerowa płynność", ["test_stage1_bugs.py::test_zero_liquidity_blocks_entry",
                           "test_stage1_bugs.py::test_zero_liquidity_blocks_stop_loss_and_keeps_it_pending"]),
    4: ("Brak ceny", ["test_stage1_bugs.py::test_missing_price_is_not_valued_at_cost",
                     "test_stage1_bugs.py::test_peak_equity_not_updated_from_incomplete_valuation"]),
    5: ("Nieaktualna cena", ["test_stage10_scenarios.py::test_stale_price_blocks_buys_and_never_marks_equity_from_old_price",
                            "test_execution.py::test_valuation_statuses"]),
    6: ("Awaria giełdy", ["test_stage8_service.py::test_exchange_outage_falls_back_to_next_provider",
                         "test_stage8_service.py::test_total_outage_stores_nothing_and_reports_gap"]),
    7: ("Zerwanie połączenia WebSocket", ["test_stage8_service.py::test_websocket_disconnect_reconnects_and_keeps_messages",
                                         "test_stage8_service.py::test_websocket_permanently_down_is_reported_not_crashing"]),
    8: ("Restart podczas księgowania", ["test_stage8_service.py::test_restart_during_booking_gives_identical_books"]),
    9: ("Luka cenowa przez stop-loss", ["test_execution.py::test_gap_through_stop_fills_below_stop",
                                       "test_simulator.py::test_protection_exit_can_execute_below_threshold_on_gap"]),
    10: ("Flash crash o 30%", ["test_stage3_protection.py::test_flash_crash_30pct_exits_and_blocks_buying_the_knife",
                              "test_stage3_protection.py::test_portfolio_flash_crash_triggers_defensive_and_scales_down"]),
    11: ("Podwójne naliczenie prowizji", ["test_stage1_bugs.py::test_round_trip_realized_includes_entry_and_exit_fee",
                                         "test_stage1_bugs.py::test_partial_sells_allocate_entry_fee_proportionally"]),
    12: ("Oczekujący zakup przy aktywnej blokadzie ryzyka", ["test_stage1_bugs.py::test_no_buy_executes_after_risk_halt",
                                                            "test_stage1_bugs.py::test_halt_survives_restart"]),
    13: ("Manipulacja przyszłymi danymi świecy", ["test_stage1_bugs.py::test_open_execution_ignores_same_bar_high_low_volume",
                                                 "test_stage1_bugs.py::test_indicators_and_context_ignore_future_bars"]),
    14: ("Zgodność salda po 100 000 transakcji",
         ["test_stage10_scenarios.py::test_balance_consistent_after_100k_simulated_trades"]),
    15: ("Zgodność wyników przed restartem i po restarcie",
         ["test_reproducibility.py::test_simulation_identical_across_processes_and_hash_seeds",
          "test_stage8_service.py::test_restart_during_booking_gives_identical_books"]),
    16: ("Odzyskanie całego systemu z backupu", ["test_stage8_service.py::test_full_recovery_from_backup_after_corruption",
                                                "test_stage8_service.py::test_recovery_skips_backup_that_fails_verification"]),
    17: ("Izolacja wszystkich 112 portfeli",
         ["test_stage7_portfolios.py::test_perturbing_one_portfolio_leaves_the_other_111_unchanged",
          "test_stage7_portfolios.py::test_journal_links_never_cross_portfolios",
          "test_stage7_portfolios.py::test_risk_halt_of_one_portfolio_does_not_halt_others"]),
}


def _test_names(fname):
    tree = ast.parse((TESTS / fname).read_text(encoding="utf-8"))
    return {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")}


@pytest.mark.parametrize("n", sorted(SCENARIOS))
def test_every_mandatory_scenario_has_a_test(n):
    title, refs = SCENARIOS[n]
    for ref in refs:
        fname, name = ref.split("::")
        assert name in _test_names(fname), f"scenariusz {n} ({title}): brak {ref}"


def test_scenario_map_is_complete():
    assert sorted(SCENARIOS) == list(range(1, 18))
