"""Etap 7: 12 × 6000 + 100 × 6000 = 672 000 USD kapitału symulacyjnego, niezależne portfele
(saldo, pozycje, historia, ryzyko, wyniki, pamięć decyzji), brak resetu wyników przy aktualizacji kodu.

Scenariusz obowiązkowy 17: izolacja wszystkich 112 portfeli."""
import json
import re
import sqlite3
import time
from datetime import datetime, timezone

import pandas as pd
import pytest

from quant_lab import auditor, dashboard, db, lab, portfolios
from quant_lab.market_data import MarketDataEngine
from quant_lab.tests.fixtures import synthetic_panel

N = 900          # świece w bazie
FWD = 60         # świece przetwarzane przez krok forward


def _store(conn, panel):
    eng = MarketDataEngine(conn, providers=[])
    for s in panel["close"].columns:
        f = pd.DataFrame({k: panel[k][s] for k in ["open", "high", "low", "close", "volume", "taker_buy"]})
        eng.store(s, "1h", f.reset_index(), "test_fixture")


def _new_lab(path, panel, mutate=None):
    conn = db.connect(path)
    lab.init_population(conn)
    _store(conn, panel)
    ts = datetime.fromtimestamp(time.time() - 3 * FWD * 3600, timezone.utc).isoformat(timespec="seconds")
    conn.execute("UPDATE strategies SET created_at=?", (ts,))  # strategie istnieją dłużej niż okno forward
    db.set_meta(conn, "forward_start_ts", int(panel["close"].index[-FWD]))
    if mutate:
        mutate(conn)
    conn.commit()
    return conn


@pytest.fixture(scope="module")
def panel():
    now = int(time.time()) // 3600 * 3600
    return synthetic_panel(N, seed=7, start=now - N * 3600)


@pytest.fixture(scope="module")
def ran(tmp_path_factory, panel):
    d = tmp_path_factory.mktemp("st7")
    conn = _new_lab(d / "a.sqlite", panel)
    summary = lab.forward_step(conn, with_votes=False)
    return {"conn": conn, "d": d, "summary": summary}


def _snapshot(conn, exclude=()):
    acc = {r["strategy_id"]: (round(r["cash"], 6), round(r["equity"], 6), round(r["fees"], 6), r["halted"])
           for r in conn.execute("SELECT * FROM accounts")}
    fills = {}
    for r in conn.execute("SELECT strategy_id, ts, symbol, side, qty, price, fee FROM fills ORDER BY seq"):
        fills.setdefault(r["strategy_id"], []).append((r["ts"], r["symbol"], r["side"], round(r["qty"], 9),
                                                       round(r["price"], 6), round(r["fee"], 6)))
    eq = {}
    for r in conn.execute("SELECT strategy_id, ts, equity FROM equity ORDER BY ts"):
        eq.setdefault(r["strategy_id"], []).append((r["ts"], round(r["equity"], 6)))
    pos = {}
    for r in conn.execute("SELECT strategy_id, symbol, qty FROM positions ORDER BY symbol"):
        pos.setdefault(r["strategy_id"], []).append((r["symbol"], round(r["qty"], 9)))
    ids = set(acc) - set(exclude)
    return {sid: (acc.get(sid), fills.get(sid, []), eq.get(sid, []), pos.get(sid, [])) for sid in ids}


# ------------------------------------------------------------------ kapitał 672 000 USD (B15)

def _retire_some(conn, n=5, equity=9000.0):
    """Stan prawdziwego laboratorium po ewolucji: wycofane strategie zachowują historię i konto,
    a ich miejsca zajmują nowe wersje z nowym kapitałem 6000 USD."""
    rows = conn.execute("SELECT * FROM strategies WHERE kind='lab' AND status='active' ORDER BY strategy_id LIMIT ?",
                        (n,)).fetchall()
    for r in rows:
        old = r["strategy_id"] + "-old"
        conn.execute("INSERT INTO strategies(strategy_id,slot,family,version,parent_ids,origin,params,risk,created_at,"
                     "status,level,capital,generation,kind) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (old, r["slot"], r["family"], 1, "[]", "seed", r["params"], r["risk"], r["created_at"],
                      "retired", 0, 6000.0, 0, "lab"))
        conn.execute("INSERT INTO accounts VALUES(?,?,?,?,?,?,?,?,?,?)",
                     (old, equity, 6000.0, 0.0, 0.0, equity, equity, 0, 0, equity))
    conn.commit()


def test_dashboard_total_is_672000_active_portfolios_only(tmp_path, panel):
    """B15: pulpit sumował konta wszystkich strategii, także wycofanych (prawdziwe laboratorium:
    185 kont → 1 110 000 $ zamiast 672 000 $)."""
    conn = db.connect(tmp_path / "lab.sqlite")
    lab.init_population(conn)
    _store(conn, panel)
    for sid, cap in conn.execute("SELECT strategy_id, capital FROM strategies").fetchall():
        conn.execute("INSERT INTO accounts VALUES(?,?,?,?,?,?,?,?,?,?)", (sid, cap, cap, 0, 0, cap, cap, 0, 0, cap))
    _retire_some(conn, 5)
    html_ = dashboard.build(conn, tmp_path / "d.html").read_text(encoding="utf-8")
    assert "od startu (672,000 $)" in html_
    assert re.search(r'<div class="big">672,000 \$</div>', html_)


def test_summary_counts_and_capital(tmp_path, panel):
    conn = db.connect(tmp_path / "lab.sqlite")
    lab.init_population(conn)
    _retire_some(conn, 3)
    s = portfolios.summary(conn)
    assert s["active"] == {"main": 12, "lab": 100}
    assert s["initial_total"] == 672_000.0
    assert s["retired"]["count"] == 3 and s["retired"]["initial"] == 18_000.0
    assert s["ok"], s["problems"]


def test_summary_flags_missing_or_wrong_capital(tmp_path):
    conn = db.connect(tmp_path / "lab.sqlite")
    lab.init_population(conn)
    conn.execute("UPDATE strategies SET status='retired' WHERE strategy_id='M03'")
    conn.execute("UPDATE strategies SET capital=7000 WHERE strategy_id=(SELECT strategy_id FROM strategies "
                 "WHERE kind='lab' ORDER BY strategy_id LIMIT 1)")
    s = portfolios.summary(conn)
    assert not s["ok"]
    txt = " ".join(s["problems"])
    assert "main: 11" in txt and "7000" in txt


# ------------------------------------------------------------------ izolacja 112 portfeli (scenariusz 17)

def test_forward_processes_all_112(ran):
    assert ran["summary"]["strategies"] == 112
    assert ran["summary"]["fills"] > 0
    ids = {r[0] for r in ran["conn"].execute("SELECT strategy_id FROM accounts")}
    assert len(ids) == 112


def test_every_account_reconciles_with_its_own_journal(ran):
    """Saldo i pozycje każdego z 112 portfeli wynikają wyłącznie z jego własnych wykonań."""
    conn = ran["conn"]
    for r in conn.execute("SELECT a.*, s.capital FROM accounts a JOIN strategies s USING(strategy_id)").fetchall():
        rep = auditor.replay(conn, r["strategy_id"], r["capital"])
        assert abs(rep["cash"] - r["cash"]) <= 1e-4 + 1e-9 * abs(r["cash"]), r["strategy_id"]
        assert rep["fees"] == pytest.approx(r["fees"], abs=1e-6), r["strategy_id"]
        pos = {p["symbol"]: p["qty"] for p in conn.execute("SELECT * FROM positions WHERE strategy_id=?",
                                                            (r["strategy_id"],))}
        # Tolerancje jak w audytorze (auditor.run): dziennik zapisuje ilość z 12 miejscami po przecinku,
        # więc odtworzenie zamkniętej pozycji zostawia resztę rzędu ±1e-12 jednostki.
        for s in set(pos) | set(rep["units"]):
            assert abs(pos.get(s, 0.0) - rep["units"].get(s, 0.0)) <= 1e-9, (r["strategy_id"], s)


def test_journal_links_never_cross_portfolios(ran):
    """Decyzja → zlecenie → wykonanie zawsze w obrębie tego samego portfela (pamięć decyzji jest osobna)."""
    conn = ran["conn"]
    cross = conn.execute("""SELECT COUNT(*) FROM fills f JOIN orders o USING(order_id)
                            WHERE f.strategy_id != o.strategy_id""").fetchone()[0]
    cross += conn.execute("""SELECT COUNT(*) FROM orders o JOIN decisions d USING(decision_id)
                             WHERE o.strategy_id != d.strategy_id""").fetchone()[0]
    cross += conn.execute("""SELECT COUNT(*) FROM fills f JOIN decisions d USING(decision_id)
                             WHERE f.strategy_id != d.strategy_id""").fetchone()[0]
    assert cross == 0
    assert conn.execute("SELECT COUNT(*) FROM decisions").fetchone()[0] > 0
    orphan = conn.execute("""SELECT COUNT(*) FROM fills WHERE strategy_id NOT IN (SELECT strategy_id FROM strategies)
                          """).fetchone()[0]
    assert orphan == 0


def test_perturbing_one_portfolio_leaves_the_other_111_unchanged(ran, panel):
    """Scenariusz 17. Druga, identyczna baza różni się tylko kapitałem jednego portfela (M05: 1000 USD
    zamiast 6000). Konto, wykonania, krzywa kapitału i pozycje pozostałych portfeli muszą być identyczne.

    Wyjątek jawny: rodzina `copy` z założenia czyta krzywe kapitału liderów laboratorium (kopiowanie
    najlepszych). Zmiana wyniku lidera może zmienić jej decyzje — to przepływ informacji, nie wspólne saldo.
    Dlatego test sprawdza osobno, czy kopie korzystają z krzywej M05 (portfele główne nie są liderami)."""
    target = "M05"
    conn_b = _new_lab(ran["d"] / "b.sqlite", panel,
                      mutate=lambda c: c.execute("UPDATE strategies SET capital=1000 WHERE strategy_id=?", (target,)))
    lab.forward_step(conn_b, with_votes=False)
    a = _snapshot(ran["conn"])
    b = _snapshot(conn_b)
    assert set(a) == set(b) and len(a) == 112
    changed = sorted(s for s in a if a[s] != b[s])
    assert target in changed, "zmiana kapitału musi zmienić ten portfel"
    assert changed == [target], f"zmiana jednego portfela wpłynęła na inne: {changed}"
    acc_b = conn_b.execute("SELECT initial FROM accounts WHERE strategy_id=?", (target,)).fetchone()[0]
    assert acc_b == 1000.0


def test_risk_halt_of_one_portfolio_does_not_halt_others(ran, panel):
    """Blokada ryzyka jednego portfela (limit obsunięcia 0,01% → zatrzymanie przy pierwszej stracie)
    nie wstrzymuje pozostałych i nie zmienia ich wyników (poza jawnym wyjątkiem rodziny `copy`)."""
    conn = ran["conn"]
    victim = conn.execute("SELECT strategy_id FROM strategies WHERE kind='lab' AND family NOT IN ('copy','buyhold') "
                          "ORDER BY strategy_id LIMIT 1").fetchone()[0]
    conn_c = _new_lab(ran["d"] / "c.sqlite", panel, mutate=lambda c: c.execute(
        "UPDATE strategies SET risk=json_set(risk,'$.dd_halt',0.0001) WHERE strategy_id=?", (victim,)))
    lab.forward_step(conn_c, with_votes=False)
    assert conn_c.execute("SELECT halted FROM accounts WHERE strategy_id=?", (victim,)).fetchone()[0] == 1
    a, c = _snapshot(conn), _snapshot(conn_c)
    changed = sorted(s for s in a if a[s] != c[s])
    non_copy = {r[0] for r in conn.execute("SELECT strategy_id FROM strategies WHERE family!='copy'")}
    assert set(changed) & non_copy <= {victim}, changed
    halted_a = {r[0] for r in conn.execute("SELECT strategy_id FROM accounts WHERE halted=1")}
    halted_c = {r[0] for r in conn_c.execute("SELECT strategy_id FROM accounts WHERE halted=1")}
    assert (halted_c - {victim}) & non_copy == (halted_a - {victim}) & non_copy


# ------------------------------------------------------------------ brak resetu wyników przy aktualizacji kodu

def test_code_update_does_not_reset_results(ran):
    """Ponowne uruchomienie migracji schematu, inicjalizacji populacji i kroku forward (bez nowych świec),
    tak jak po wdrożeniu nowej wersji kodu, nie zmienia żadnego wyniku żadnego portfela."""
    path = ran["d"] / "a.sqlite"
    before = _snapshot(ran["conn"])
    n_fills = ran["conn"].execute("SELECT COUNT(*) FROM fills").fetchone()[0]
    conn2 = db.connect(path)
    assert lab.init_population(conn2) == 0
    s = lab.forward_step(conn2, with_votes=False)
    assert s["fills"] == 0
    assert _snapshot(conn2) == before
    assert conn2.execute("SELECT COUNT(*) FROM fills").fetchone()[0] == n_fills
    assert portfolios.summary(conn2)["initial_total"] == 672_000.0


def test_accounts_history_cannot_be_deleted(ran):
    conn = sqlite3.connect(ran["d"] / "a.sqlite")
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("DELETE FROM fills")
    conn.rollback()
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("DELETE FROM equity")
    conn.rollback()
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("UPDATE equity SET equity=equity*2")
    conn.rollback()
    # ponowny zapis tej samej świecy nie może po cichu nadpisać historii (REPLACE omija wyzwalacze)
    sid, ts = conn.execute("SELECT strategy_id, ts FROM equity LIMIT 1").fetchone()
    from quant_lab.lab import DBRecorder
    rec = DBRecorder.__new__(DBRecorder)
    rec.conn = conn
    with pytest.raises(sqlite3.IntegrityError):
        rec.equity(sid, ts, 1.0, 1.0, 0.0, 1.0)
    conn.rollback()
    assert conn.execute("SELECT equity FROM equity WHERE strategy_id=? AND ts=?", (sid, ts)).fetchone()[0] != 1.0
    conn.close()
