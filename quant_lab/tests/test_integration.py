"""Pełny przebieg laboratorium na tymczasowej bazie z danymi testowymi (bez sieci):
backtest 112 portfeli → ewolucja → forward z dziennikiem → restart → audyt i manipulacja dziennikiem →
kontrfakty → pamięć decyzji → gotowość → raport → dashboard → kopia zapasowa."""
import sqlite3
import time
from datetime import datetime, timezone

import pandas as pd
import pytest

from quant_lab import auditor, counterfactual, db, evolution, health, lab, memory, readiness, report
from quant_lab import dashboard
from quant_lab.market_data import MarketDataEngine
from quant_lab.tests.fixtures import synthetic_panel

N = 2200
NEW = 30


def store(conn, panel, upto=None):
    eng = MarketDataEngine(conn, providers=[])
    for s in panel["close"].columns:
        f = pd.DataFrame({k: panel[k][s] for k in ["open", "high", "low", "close", "volume", "taker_buy"]})
        if upto is not None:
            f = f.iloc[:upto]
        eng.store(s, "1h", f.reset_index(), "test_fixture")


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    d = tmp_path_factory.mktemp("lab")
    now = int(time.time()) // 3600 * 3600
    panel = synthetic_panel(N + NEW, seed=11, start=now - (N + NEW) * 3600)
    conn = db.connect(d / "lab.sqlite")
    lab.init_population(conn)
    store(conn, panel, upto=N)
    ctx = lab.load_context(conn)
    specs = lab.load_specs(conn, "lab") + lab.load_specs(conn, "main")
    t0 = time.time()
    bts = lab.run_backtest(conn, ctx, specs)
    return {"d": d, "conn": conn, "panel": panel, "ctx": ctx, "specs": specs, "bts": bts, "bt_s": time.time() - t0}


def test_backtest_all_112(world):
    bts = world["bts"]
    assert len(bts) == 112
    errs = {k: v["error"] for k, v in bts.items() if "error" in v}
    assert not errs
    n = world["conn"].execute("SELECT COUNT(DISTINCT strategy_id) FROM metrics").fetchone()[0]
    assert n == 112
    # modele rodziny ML trafiają do rejestru wersji (rozdz. 35/39: trenowanie modeli)
    assert world["conn"].execute("SELECT COUNT(*) FROM models WHERE name LIKE 'ml-%'").fetchone()[0] > 0
    m = next(iter(bts.values()))
    for k in ("net_return", "max_drawdown", "sortino", "profit_factor", "stability", "stress_net_return", "dsr",
              "oos_return", "n_trades"):
        assert k in m


def test_evolution_new_ids_history_kept(world):
    conn = world["conn"]
    before = {r[0] for r in conn.execute("SELECT strategy_id FROM strategies")}
    metrics_before = conn.execute("SELECT COUNT(*) FROM metrics").fetchone()[0]
    res = evolution.evolve(conn, week="2026-W01", seed=1)
    assert res["created"], res
    n = res["ranked"]
    a = res["actions"]
    assert a.get("keep", 0) == round(n * 0.2) and a.get("optimize", 0) == round(n * 0.3)
    assert a.get("combine", 0) == round(n * 0.3)
    for sid in res["created"]:
        assert sid not in before
        row = conn.execute("SELECT * FROM strategies WHERE strategy_id=?", (sid,)).fetchone()
        assert row["version"] >= 2 and row["status"] == "active"
        assert conn.execute("SELECT COUNT(*) FROM param_changes WHERE strategy_id=?", (sid,)).fetchone()[0] >= 1
        # brak odziedziczonych wyników: nowa wersja nie ma metryk, kapitału ani krzywej rodzica
        assert conn.execute("SELECT COUNT(*) FROM metrics WHERE strategy_id=?", (sid,)).fetchone()[0] == 0
        assert row["capital"] == 6000
        parent = conn.execute("SELECT * FROM strategies WHERE strategy_id=?",
                              (__import__("json").loads(row["parent_ids"])[0],)).fetchone()
        assert parent["status"] == "retired"
    # historia słabszych strategii nie jest kasowana
    assert conn.execute("SELECT COUNT(*) FROM strategies").fetchone()[0] == len(before) + len(res["created"])
    assert conn.execute("SELECT COUNT(*) FROM metrics").fetchone()[0] == metrics_before
    # kandydat wyłącznie z DSR ≥ 0.95
    for r in conn.execute("SELECT action, dsr FROM rankings WHERE week='2026-W01'"):
        if r["action"] == "candidate":
            assert r["dsr"] >= 0.95
    assert evolution.evolve(conn, week="2026-W01")["skipped"]
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("UPDATE param_changes SET new_value='x'")
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("DELETE FROM rankings")


def _backdate(conn, hours):
    ts = datetime.fromtimestamp(time.time() - hours * 3600, timezone.utc).isoformat(timespec="seconds")
    conn.execute("UPDATE strategies SET created_at=?", (ts,))  # przygotowanie testu: strategie istnieją od N godzin
    conn.commit()


def test_forward_journal_and_restart(world):
    conn, ctx = world["conn"], world["ctx"]
    _backdate(conn, 400)
    db.set_meta(conn, "forward_start_ts", int(ctx.index[-300]))
    s1 = lab.forward_step(conn, with_votes=False)
    assert s1["strategies"] >= 100 and s1["fills"] > 0 and s1["decisions"] > 0
    fills1 = conn.execute("SELECT COUNT(*) FROM fills").fetchone()[0]
    # restart bez nowych danych: nic nie jest przetwarzane drugi raz
    s2 = lab.forward_step(conn, with_votes=False)
    assert s2["fills"] == 0 and conn.execute("SELECT COUNT(*) FROM fills").fetchone()[0] == fills1
    # nowe świece: przetwarzane są tylko nowe
    store(conn, world["panel"])
    s3 = lab.forward_step(conn, with_votes=False)
    assert s3["last_ts"] == int(world["panel"]["close"].index[-1])
    dup = conn.execute("SELECT COUNT(*) FROM (SELECT strategy_id, ts, symbol, side, reason, COUNT(*) c FROM fills "
                       "GROUP BY 1,2,3,4,5 HAVING c>1)").fetchone()[0]
    assert dup == 0
    eq = conn.execute("SELECT strategy_id, COUNT(*) n, COUNT(DISTINCT ts) d FROM equity GROUP BY 1").fetchall()
    assert all(r["n"] == r["d"] for r in eq)
    assert not auditor.check_chain(conn)


def test_audit_clean_then_tamper_halt_rebuild_resume(world):
    conn = world["conn"]
    r = auditor.run(conn)
    assert r["ok"], r["problems"]
    sid = conn.execute("SELECT strategy_id FROM fills LIMIT 1").fetchone()[0]
    conn.execute("UPDATE accounts SET cash=cash+100 WHERE strategy_id=?", (sid,))
    conn.commit()
    r = auditor.run(conn)
    assert not r["ok"] and r["problems"][0]["kind"] == "audit_portfolio_mismatch"
    kinds = [x[0] for x in conn.execute("SELECT kind FROM incidents")]
    assert "audit_portfolio_mismatch" in kinds and "audit_resume" in kinds
    assert r["after_recovery"]["consistent"] and not r["after_recovery"]["halted"]
    assert auditor.run(conn)["ok"]
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("UPDATE fills SET price=price*2")
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("DELETE FROM decisions")


def test_counterfactual_separate_db_read_only_main(world):
    d, conn = world["d"], world["conn"]
    n_fills = conn.execute("SELECT COUNT(*) FROM fills").fetchone()[0]
    res = counterfactual.run(d / "lab.sqlite", d / "experiments.sqlite")
    assert res["new_base"] == n_fills and res["computed"] > 0
    assert conn.execute("SELECT COUNT(*) FROM fills").fetchone()[0] == n_fills
    exp = counterfactual.connect(d / "experiments.sqlite")
    st = dict(exp.execute("SELECT status, COUNT(*) FROM cf_results GROUP BY 1").fetchall())
    assert st.get("resolution_unavailable", 0) > 0  # brak świec 1m/5m: krótkie horyzonty nie są zmyślane
    with pytest.raises(sqlite3.DatabaseError):
        exp.execute("UPDATE cf_results SET regret=0")
    # Odrzucony UPDATE zostawia otwartą niejawną transakcję (blokada zapisu) — bez rollback kolejny run()
    # czekał 30 s i padał „database is locked”, gdy między wywołaniami dojrzał nowy horyzont (CI 7d94a6b).
    exp.rollback()
    exp.close()
    ro = db.connect(d / "lab.sqlite", readonly=True)
    with pytest.raises(sqlite3.OperationalError):
        ro.execute("INSERT INTO meta VALUES('x','y')")
    assert counterfactual.run(d / "lab.sqlite", d / "experiments.sqlite")["new_base"] == 0
    assert len(counterfactual.error_costs(d / "experiments.sqlite", "1h")) >= 1


def test_decision_memory(world):
    conn = world["conn"]
    did = conn.execute("SELECT decision_id FROM decisions ORDER BY ts DESC LIMIT 1").fetchone()[0]
    e = memory.explain(conn, did)
    assert e["snapshot_integrity"] and e["snapshot"]["last_bars"] and "crash_risk" in e["snapshot"]
    fid = conn.execute("SELECT fill_id FROM fills WHERE decision_id IS NOT NULL LIMIT 1").fetchone()[0]
    assert memory.explain(conn, fid)["decision"] is not None
    sim = memory.similar(world["ctx"], "BTC", len(world["ctx"].index) - 1, k=30)
    assert sim["n"] == 30 and sim["worst_return"] <= sim["median_return_after_costs"]


def test_readiness_levels(world):
    conn = world["conn"]
    specs = world["specs"][:6]
    lv = readiness.evaluate_all(conn, specs, world["bts"], world["ctx"])
    assert all(0 <= v <= 3 for v in lv.values())  # bez ≥30 dni forward nie ma L4/L5
    ev = conn.execute("SELECT evidence FROM readiness LIMIT 1").fetchone()[0]
    assert "nie uruchamia prawdziwego handlu" in ev


def test_report_and_dashboard(world):
    conn, d = world["conn"], world["d"]
    txt = open(report.build(conn, exp_db=d / "experiments.sqlite", base=d), encoding="utf-8").read()
    heads = [ln for ln in txt.splitlines() if ln.startswith("## ")]
    assert len(heads) == 20 and heads[0].startswith("## 1.") and heads[-1].startswith("## 20.")
    assert "KAROL QUANT AI" in txt and "RAPORT DZIENNY" in txt
    day = conn.execute("SELECT day FROM reports").fetchone()[0]
    assert report.due(conn, datetime(2026, 7, 1, 23, 30, tzinfo=timezone.utc)) in (None, "2026-07-01")
    assert report.due(conn, datetime(2026, 7, 1, 20, 0, tzinfo=timezone.utc)) is None  # 15:00 w Chicago
    p = dashboard.build(conn, d / "index.html")
    html = p.read_text()
    assert 'name="viewport"' in html and "@media" in html and "M01" in html
    assert day


def test_backup_verify_restore(world):
    d, conn = world["d"], world["conn"]
    conn.commit()
    man = health.backup(d / "lab.sqlite", d / "backups", "t1")
    gz = d / "backups" / man["file"]
    v = health.verify_backup(gz)
    assert v["ok"] and v["integrity"] == "ok"
    target = d / "restored.sqlite"
    health.restore(gz, target)
    c = sqlite3.connect(target)
    assert c.execute("SELECT COUNT(*) FROM fills").fetchone()[0] == man["counts"]["fills"]
    gz.write_bytes(gz.read_bytes()[:-50])  # uszkodzona kopia nie zostanie odtworzona
    with pytest.raises(Exception):
        health.restore(gz, d / "restored2.sqlite")


def test_hash_chain_tamper_keeps_halt(world):
    conn = world["conn"]
    conn.execute("DROP TRIGGER fills_no_update")  # symulacja zmiany pliku poza aplikacją
    conn.execute("UPDATE fills SET price=price*1.01 WHERE seq=(SELECT MIN(seq) FROM fills)")
    conn.commit()
    r = auditor.run(conn)
    assert not r["ok"] and r["checks"]["hash_chain"] != "ok"
    assert db.get_control(conn, "halt") == "1"
    assert lab.forward_step(conn, with_votes=False)["halted"]


def test_rejected_append_only_update_holds_lock_until_rollback(tmp_path):
    """Regresja CI 7d94a6b: odrzucony przez wyzwalacz UPDATE zostawia otwartą transakcję i blokadę zapisu."""
    p = tmp_path / "e.sqlite"
    a = counterfactual.connect(p)
    a.execute("INSERT INTO cf_results VALUES('f','s','1h',0,0,0,'done',NULL,'x')")
    a.commit()
    with pytest.raises(sqlite3.DatabaseError):
        a.execute("UPDATE cf_results SET regret=0")
    assert a.in_transaction
    b = sqlite3.connect(p, timeout=0.2)
    with pytest.raises(sqlite3.OperationalError, match="locked"):
        b.execute("INSERT INTO cf_results VALUES('g','s','1h',0,0,0,'done',NULL,'x')")
    a.rollback()
    b.execute("INSERT INTO cf_results VALUES('g','s','1h',0,0,0,'done',NULL,'x')")
    b.commit()
    assert b.execute("SELECT COUNT(*) FROM cf_results").fetchone()[0] == 2
