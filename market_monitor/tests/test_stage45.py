"""Etap 4–7: bramka w zleceniach, ryzyko, portfel papierowy, tryby, alerty, dziennik — bez sieci."""
import io
import argparse
import logging
from datetime import date, datetime, timezone

import numpy as np
import pandas as pd
import pytest

from market_monitor.blokada_live import BlokadaLive

from market_monitor import alerts, cli, config, db, modes, paper, research, risk, swing_live
from market_monitor.strategies import STRATEGIES, Cand
from market_monitor.swing import in_time

UTC = timezone.utc


@pytest.fixture
def conn(tmp_path):
    c = db.connect(tmp_path / "m.db")
    yield c
    c.close()


# ---------------------------------------------------------------- bramka w zleceniach

def test_place_refuses_strategy_without_gate_approval(conn, capsys, monkeypatch):
    called = []
    monkeypatch.setattr(cli, "make_plan", lambda *a, **k: called.append(1))
    cli.cmd_place(conn, argparse.Namespace(symbols=["DOCU", "PKO.WA"], or_minutes=15, risk=100, note=None,
                                           bez_wynikow=False))
    assert called == [] and conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 0
    assert "nie jest dopuszczona" in capsys.readouterr().out


def test_gate_approval_is_per_market(conn):
    ok = research.apply_gate(research.WalkForwardResult(
        "orb", "US", [{"params": {"a": 1}}], research.PortfolioResult([], pd.Series(dtype=float)),
        {"trades": 200, "profit_factor": 1.6, "expectancy_r": 0.2, "expectancy_pln": 15, "max_dd_pct": 9,
         "mc_dd": {}, "skipped": {}}))
    research.save(conn, [ok])
    assert cli.gate_allows(conn, "orb", "US") and not cli.gate_allows(conn, "orb", "GPW")


def test_sensitivity_runs_never_approve(conn):
    r = research.apply_gate(research.WalkForwardResult(
        "trend", "GPW", [{"params": {"a": 1}}], research.PortfolioResult([], pd.Series(dtype=float)),
        {"trades": 200, "profit_factor": 2.0, "expectancy_r": 0.4, "expectancy_pln": 15, "max_dd_pct": 9,
         "mc_dd": {}, "skipped": {}}))
    r.label = "wrażliwość"
    assert research.save(conn, [r]) == {}


# ---------------------------------------------------------------- ryzyko

def eq(values, start="2026-11-23"):
    return pd.Series(values, index=pd.bdate_range(start, periods=len(values)), dtype=float)


def test_risk_budget_in_allowed_range(monkeypatch):
    assert risk.risk_budget_pln(10_000, "US") == pytest.approx(10_000 * config.RISK_PCT_BY_MARKET["US"])
    assert risk.risk_budget_pln(10_000, "US", 0.5) == pytest.approx(10_000 * config.RISK_PCT_BY_MARKET["US"] / 2)
    monkeypatch.setitem(config.RISK_PCT_BY_MARKET, "US", 0.02)
    with pytest.raises(ValueError):
        risk.risk_budget_pln(10_000, "US")


def test_can_open_limits():
    flat = eq([10_000] * 10)
    assert risk.can_open("A", "Tech", {}, flat, date(2026, 12, 4)).ok
    full = {f"S{i}": f"sec{i}" for i in range(config.MAX_POSITIONS)}
    assert "limit pozycji" in risk.can_open("A", "Tech", full, flat, date(2026, 12, 4)).reason
    sec = {"B": "Tech", "C": "Tech"}
    assert "sektor" in risk.can_open("A", "Tech", sec, flat, date(2026, 12, 4)).reason
    assert "już w portfelu" in risk.can_open("B", "Tech", sec, flat, date(2026, 12, 4)).reason


def test_daily_and_weekly_loss_limits():
    day_loss = eq([10_000] * 9 + [9_790])                       # −2,1% dziś
    assert "dzienny" in risk.can_open("A", None, {}, day_loss, day_loss.index[-1].date()).reason
    week = pd.Series([10_000, 9_900, 9_800, 9_700, 9_590],
                     index=pd.to_datetime(["2026-11-27", "2026-11-30", "2026-12-01", "2026-12-02", "2026-12-03"]))
    d = risk.can_open("A", None, {}, week, date(2026, 12, 3))
    assert "tygodniowy" in d.reason and not d.ok


def test_kill_switch_on_max_drawdown():
    curve = eq([10_000, 11_000, 9_000, 9_200])                   # 18% od szczytu
    assert not risk.kill_switch(curve).ok
    assert "wyłącznik" in risk.can_open("A", None, {}, curve, date(2026, 12, 30)).reason


# ---------------------------------------------------------------- portfel papierowy

SIG = pd.Timestamp("2026-12-01")


class FakeStrategy:
    key, name, hold, grid = "fake", "testowa", "dni", [{}]

    def candidates(self, sym, df, p, allowed, pending=False):
        if SIG not in df.index:
            return []
        i = df.index.get_loc(SIG)
        if i + 1 >= len(df):
            return [Cand("fake", sym, SIG, None, df["close"].iloc[i], df["close"].iloc[i] * 0.9, None, None, False,
                         "kupno po otwarciu", 1.0, 1.0, {})] if pending else []
        e_day, entry = df.index[i + 1], df["open"].iloc[i + 1]
        x_day = df.index[i + 3] if len(df) > i + 3 else None
        x = df["open"].iloc[i + 3] if x_day is not None else None
        return [Cand("fake", sym, SIG, e_day, entry, entry * 0.9, x_day, x, True,
                     "limit czasu" if x_day is not None else "otwarta", 1.0, 1.0, {})]


def frame(end, price=100.0):
    idx = pd.bdate_range(end=end, periods=300)
    c = np.full(len(idx), price)
    df = pd.DataFrame({"open": c, "high": c * 1.01, "low": c * 0.99, "close": c, "volume": 1e6, "scale": 1.0},
                      index=idx)
    return df


def run_book(conn, df, now, mode="paper"):
    fx = pd.Series(4.0, index=pd.bdate_range("2026-01-01", "2026-12-31"))
    return paper.run(conn, "fake", "US", {}, {"AAA": df}, fx, now, swing_live.session_complete,
                     swing_live.next_session_not_started, in_time, sectors={"AAA": "Tech"}, mode=mode)


@pytest.fixture
def fake(monkeypatch):
    monkeypatch.setitem(STRATEGIES, "fake", FakeStrategy())


def test_paper_book_full_cycle(conn, fake):
    # 1) po sesji 1.12: sygnał → zlecenie z czasem decyzji
    r1 = run_book(conn, frame("2026-12-01"), datetime(2026, 12, 1, 22, 0, tzinfo=UTC))
    assert any("SYGNAŁ AAA" in e for e in r1.events) and ("sygnał" in [k for k, _ in r1.alerts])
    assert conn.execute("SELECT status FROM book_orders").fetchone()["status"] == "oczekuje"
    # 2) po sesji 2.12: wejście po otwarciu
    df2 = frame("2026-12-02")
    df2.loc["2026-12-02", "open"] = 101.0
    r2 = run_book(conn, df2, datetime(2026, 12, 2, 22, 0, tzinfo=UTC))
    t = dict(conn.execute("SELECT * FROM book_trades").fetchone())
    assert t["entry"] == pytest.approx(101.02) and t["exit_day"] is None and t["decided_at"] == "2026-12-01T22:00:00Z"
    assert t["risk_pln"] <= 10_000 * config.RISK_PCT_BY_MARKET["US"] + 1e-6
    assert any(k == "wejście" for k, _ in r2.alerts)
    # 3) po 4.12: wyjście po otwarciu z kosztami
    df3 = frame("2026-12-04")
    df3.loc["2026-12-02", "open"] = 101.0
    df3.loc["2026-12-04", "open"] = 110.0
    r3 = run_book(conn, df3, datetime(2026, 12, 4, 22, 0, tzinfo=UTC))
    t = dict(conn.execute("SELECT * FROM book_trades").fetchone())
    q = t["qty"]
    exp = ((109.98 * q - 109.98 * q * 0.001) - (101.02 * q + 101.02 * q * 0.001)) * 4.0
    assert t["pnl_pln"] == pytest.approx(exp) and t["r"] == pytest.approx(exp / t["risk_pln"])
    assert any(k == "wyjście" for k, _ in r3.alerts)
    st = paper.load_state(conn, "fake", "US")
    assert st["cash"] == pytest.approx(10_000 + exp)


def test_decision_after_session_start_is_not_filled(conn, fake):
    run_book(conn, frame("2026-12-01"), datetime(2026, 12, 1, 22, 0, tzinfo=UTC))
    conn.execute("UPDATE book_orders SET decided_at='2026-12-02T15:00:00Z'")   # po otwarciu 2.12 (14:30 UTC)
    run_book(conn, frame("2026-12-02"), datetime(2026, 12, 2, 22, 0, tzinfo=UTC))
    assert conn.execute("SELECT COUNT(*) FROM book_trades").fetchone()[0] == 0
    assert conn.execute("SELECT status FROM book_orders").fetchone()["status"] == "wygasło"


def test_no_signal_when_next_session_already_started(conn, fake):
    run_book(conn, frame("2026-12-01"), datetime(2026, 12, 2, 15, 0, tzinfo=UTC))
    assert conn.execute("SELECT COUNT(*) FROM book_orders").fetchone()[0] == 0


def test_live_mode_requires_confirmation(conn, fake):
    run_book(conn, frame("2026-12-01"), datetime(2026, 12, 1, 22, 0, tzinfo=UTC), mode="live")
    o = conn.execute("SELECT * FROM book_orders").fetchone()
    assert o["status"] == "do potwierdzenia"
    run_book(conn, frame("2026-12-02"), datetime(2026, 12, 2, 22, 0, tzinfo=UTC), mode="live")
    assert conn.execute("SELECT COUNT(*) FROM book_trades").fetchone()[0] == 0
    assert conn.execute("SELECT status FROM book_orders").fetchone()["status"] == "wygasło"


def test_kill_switch_stops_new_orders(conn, fake):
    paper.ensure_schema(conn)
    for d, v in (("2026-11-25", 10_000), ("2026-11-26", 12_000), ("2026-11-27", 9_000)):
        conn.execute("INSERT INTO book_equity VALUES ('fake','US',?,?,?,0)", (d, v, v))
    paper.save_state(conn, "fake", "US", {"cash": 9_000, "last_mark": "2026-11-27"})
    r = run_book(conn, frame("2026-12-01"), datetime(2026, 12, 1, 22, 0, tzinfo=UTC))
    assert r.halted and conn.execute("SELECT COUNT(*) FROM book_orders").fetchone()[0] == 0
    assert any(k == "limit" for k, _ in r.alerts)


def test_missing_data_expires_order(conn, fake):
    run_book(conn, frame("2026-12-01"), datetime(2026, 12, 1, 22, 0, tzinfo=UTC))
    fx = pd.Series(4.0, index=pd.bdate_range("2026-01-01", "2026-12-31"))
    paper.run(conn, "fake", "US", {}, {"BBB": frame("2026-12-02")}, fx, datetime(2026, 12, 2, 22, tzinfo=UTC),
              swing_live.session_complete, swing_live.next_session_not_started, in_time)
    row = conn.execute("SELECT status, note FROM book_orders WHERE symbol='AAA'").fetchone()
    assert row["status"] == "wygasło" and "brak danych" in row["note"]


def test_journal_and_rules_stats(conn, fake):
    run_book(conn, frame("2026-12-01"), datetime(2026, 12, 1, 22, 0, tzinfo=UTC))
    df3 = frame("2026-12-04")
    df3.loc["2026-12-04", "open"] = 90.0
    run_book(conn, frame("2026-12-02"), datetime(2026, 12, 2, 22, 0, tzinfo=UTC))
    run_book(conn, df3, datetime(2026, 12, 4, 22, 0, tzinfo=UTC))
    tid = conn.execute("SELECT id FROM book_trades").fetchone()["id"]
    paper.journal(conn, tid, rules_followed=False, emotion="strach", mistake="przesunięty stop")
    st = paper.rules_stats(conn)
    assert st["zasady złamane"]["n"] == 1 and st["zasady przestrzegane"]["n"] == 0
    assert st["zasady złamane"]["pnl_pln"] < 0
    with pytest.raises(ValueError):
        paper.journal(conn, 999, rules_followed=True)


# ---------------------------------------------------------------- tryby

class TTY(io.StringIO):
    def isatty(self):
        return True


def czlowiek(akcja):
    """Człowiek przy terminalu, który wpisuje poprawną frazę (bez zmiennych automatu)."""
    return {"env": {}, "stdin": TTY(), "ask": lambda _prompt: f"TAK {akcja}"}


def test_live_refused_without_gate_and_paper_history(conn):
    el = modes.set_mode(conn, "trend", "US", "live")
    assert not el.ok and any("bramkę" in r for r in el.reasons) and any("dni handlu" in r for r in el.reasons)
    assert modes.get_mode(conn, "trend", "US") == "paper"


def test_live_allowed_only_when_all_conditions_met(conn):
    ok = research.apply_gate(research.WalkForwardResult(
        "trend", "US", [{"params": {}}], research.PortfolioResult([], pd.Series(dtype=float)),
        {"trades": 200, "profit_factor": 1.6, "expectancy_r": 0.2, "expectancy_pln": 15, "max_dd_pct": 9,
         "mc_dd": {}, "skipped": {}}))
    research.save(conn, [ok])
    paper.ensure_schema(conn)
    for i, d in enumerate(pd.bdate_range("2026-10-01", periods=35)):
        conn.execute("INSERT INTO book_equity VALUES ('trend','US',?,?,?,0)", (str(d.date()), 10_000 + i, 10_000))
    for r in [0.5, -0.2, 0.4, 0.1, -0.1, 0.6, 0.0, 0.3, -0.3, 0.7]:
        conn.execute("INSERT INTO book_trades (strategy, market, symbol, signal_day, decided_at, entry_day, entry,"
                     " entry_ref, scale, qty, stop, risk_pln, cost_pln, fx_entry, exit_day, r) VALUES "
                     "('trend','US','A','d','d','d',1,1,1,1,1,1,1,1,'d',?)", (r,))
    with pytest.raises(BlokadaLive):                        # warunki spełnione, ale automat nie włączy live
        modes.set_mode(conn, "trend", "US", "live", straz={"env": {"CLAUDECODE": "1"}, "stdin": TTY()})
    assert modes.get_mode(conn, "trend", "US") == "paper"
    assert modes.set_mode(conn, "trend", "US", "live", straz=czlowiek("LIVE trend US")).ok
    assert modes.get_mode(conn, "trend", "US") == "live"


def test_paper_vs_backtest_deviation_blocks_live(conn):
    ok = research.apply_gate(research.WalkForwardResult(
        "trend", "US", [{"params": {}}], research.PortfolioResult([], pd.Series(dtype=float)),
        {"trades": 200, "profit_factor": 1.6, "expectancy_r": 0.5, "expectancy_pln": 15, "max_dd_pct": 9,
         "mc_dd": {}, "skipped": {}}))
    research.save(conn, [ok])
    paper.ensure_schema(conn)
    for d in pd.bdate_range("2026-10-01", periods=35):
        conn.execute("INSERT INTO book_equity VALUES ('trend','US',?,10000,10000,0)", (str(d.date()),))
    for _ in range(12):
        conn.execute("INSERT INTO book_trades (strategy, market, symbol, signal_day, decided_at, entry_day, entry,"
                     " entry_ref, scale, qty, stop, risk_pln, cost_pln, fx_entry, exit_day, r) VALUES "
                     "('trend','US','A','d','d','d',1,1,1,1,1,1,1,1,'d',-0.4)")
    el = modes.live_eligibility(conn, "trend", "US")
    assert not el.ok and any("odbiega" in r for r in el.reasons)


def test_kill_switch_forces_paper(conn):
    db.set_setting(conn, "mode:trend:US", "live")
    paper.ensure_schema(conn)
    for d, v in (("2026-11-25", 10_000), ("2026-11-26", 12_000), ("2026-11-27", 9_000)):
        conn.execute("INSERT INTO book_equity VALUES ('trend','US',?,?,?,0)", (d, v, v))
    msg = modes.enforce_kill_switch(conn, "trend", "US")
    assert msg and modes.get_mode(conn, "trend", "US") == "paper"


def test_confirm_only_live_orders_and_writes_ticket(conn, tmp_path):
    paper.ensure_schema(conn)
    conn.execute("INSERT INTO book_orders (strategy, market, symbol, signal_day, decided_at, how, ref_price, stop_est,"
                 " status, mode) VALUES ('trend','US','AAA','2026-12-01','x','kupno',100,95,'do potwierdzenia','live')")
    oid = conn.execute("SELECT id FROM book_orders").fetchone()["id"]
    with pytest.raises(ValueError):                         # tryb pary nie jest live
        modes.confirm(conn, oid, tickets_dir=tmp_path)
    db.set_setting(conn, "mode:trend:US", "live")
    with pytest.raises(BlokadaLive):                        # bez człowieka przy terminalu — bez biletu
        modes.confirm(conn, oid, tickets_dir=tmp_path, straz={"env": {}, "stdin": io.StringIO()})
    assert not list(tmp_path.glob("zlecenie-*.txt"))
    assert conn.execute("SELECT status FROM book_orders").fetchone()["status"] == "do potwierdzenia"
    path = modes.confirm(conn, oid, tickets_dir=tmp_path, straz=czlowiek(f"POTWIERDZ {oid}"))
    assert path.exists() and "POTWIERDZONE" in path.read_text(encoding="utf-8")
    assert conn.execute("SELECT status FROM book_orders").fetchone()["status"] == "potwierdzone"
    with pytest.raises(ValueError):                         # drugi raz nie
        modes.confirm(conn, oid, tickets_dir=tmp_path, straz=czlowiek(f"POTWIERDZ {oid}"))


def test_env_loaded_and_secrets_masked_in_logs(tmp_path, monkeypatch, caplog):
    env = tmp_path / ".env"
    env.write_text("TELEGRAM_BOT_TOKEN=123456:ABCDEFsecretvalue\nTELEGRAM_CHAT_ID=42\n", encoding="utf-8")
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    vals = modes.load_env(env)
    assert vals["TELEGRAM_CHAT_ID"] == "42"
    logger = logging.getLogger("test.secret")
    logger.addFilter(modes.SecretFilter())
    with caplog.at_level(logging.INFO, logger="test.secret"):
        logger.info("token to %s", "123456:ABCDEFsecretvalue")
    assert "ABCDEFsecretvalue" not in caplog.text and "***" in caplog.text
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)


def test_env_file_is_gitignored():
    from pathlib import Path

    gi = (Path(__file__).resolve().parents[2] / ".gitignore").read_text()
    assert ".env" in gi.split()


# ---------------------------------------------------------------- alerty

def test_alert_without_channel_is_stored(conn):
    st = alerts.send(conn, "sygnał", "AAA kupno", env={})
    assert "brak skonfigurowanego kanału" in st
    assert conn.execute("SELECT kind FROM alerts").fetchone()["kind"] == "sygnał"


def test_telegram_alert_and_token_never_stored(conn):
    sent = []
    env = {"TELEGRAM_BOT_TOKEN": "999:TOKENsecret12345", "TELEGRAM_CHAT_ID": "1"}
    st = alerts.send(conn, "wejście", "AAA 10 szt.", env=env, telegram_post=lambda u, b: sent.append((u, b)) or 200)
    assert st == "wysłany" and b"AAA" in sent[0][1]

    def boom(u, b):
        raise OSError(f"connection to {u} refused")

    st2 = alerts.send(conn, "stop", "AAA stop", env=env, telegram_post=boom)
    assert st2.startswith("błąd") and "TOKENsecret" not in st2
    assert all("TOKENsecret" not in r["status"] for r in conn.execute("SELECT status FROM alerts"))


def test_email_alert(conn):
    calls = {}

    class FakeSMTP:
        def __init__(self, host, port, timeout):
            calls["host"] = (host, port)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def starttls(self):
            calls["tls"] = True

        def login(self, u, p):
            calls["login"] = u

        def send_message(self, msg):
            calls["msg"] = msg

    env = {"SMTP_HOST": "smtp.example.org", "SMTP_USER": "u", "SMTP_PASSWORD": "p", "ALERT_EMAIL_TO": "a@example.org"}
    assert alerts.send(conn, "limit", "dzienny limit", env=env, smtp_factory=FakeSMTP) == "wysłany"
    assert calls["tls"] and calls["host"] == ("smtp.example.org", 587) and "limit" in calls["msg"]["Subject"]


def test_unknown_alert_kind_rejected(conn):
    with pytest.raises(ValueError):
        alerts.send(conn, "plotka", "x", env={})


# ---------------------------------------------------------------- cykl dnia i raporty

def test_phase_by_warsaw_time():
    from market_monitor import daily

    assert daily.phase(datetime(2026, 12, 8, 7, 30, tzinfo=UTC)) == "przed sesją GPW"      # 8:30 PL
    assert daily.phase(datetime(2026, 12, 8, 13, 50, tzinfo=UTC)) == "przed sesją USA"     # 14:50 PL
    assert daily.phase(datetime(2026, 12, 8, 21, 30, tzinfo=UTC)) == "po sesjach"          # 22:30 PL
    assert daily.phase(datetime(2026, 12, 13, 12, 0, tzinfo=UTC)) == "weekend"


def test_cycle_without_approved_strategy_places_nothing(conn, tmp_path):
    from market_monitor import daily, datastore

    cache = datastore.connect(tmp_path / "c.db")
    rep = daily.run_cycle(conn, datetime(2026, 12, 8, 7, 30, tzinfo=UTC), send=lambda *a, **k: "x", cache=cache,
                          update=False)
    assert rep.books == [] and "Żadna strategia" in rep.notes[0]


def test_cycle_runs_approved_book_and_sends_alerts(conn, tmp_path, fake, monkeypatch):
    from market_monitor import daily, datastore

    cache = datastore.connect(tmp_path / "c.db")
    df = frame("2026-12-01")
    df["adj_close"], df["split"] = df["close"], 0.0
    datastore._write(cache, "AAA", df.drop(columns=["scale"]), "yahoo", replace=True)
    fxdf = frame("2026-12-01", 4.0)
    fxdf["adj_close"], fxdf["split"] = fxdf["close"], 0.0
    datastore._write(cache, "PLN=X", fxdf.drop(columns=["scale"]), "yahoo", replace=True)
    cache.commit()
    monkeypatch.setattr(daily, "_universe", lambda m, c: ["AAA"])
    monkeypatch.setattr(research, "approved", lambda c: {"fake": {"US": {"params": {}}}})
    sent = []
    rep = daily.run_cycle(conn, datetime(2026, 12, 1, 22, 0, tzinfo=UTC),
                          send=lambda c, kind, text: sent.append(kind) or "wysłany", cache=cache, update=False)
    assert len(rep.books) == 1 and "sygnał" in sent
    paths = daily.write_reports(conn, datetime(2026, 12, 6, 18, 0, tzinfo=UTC), rep, out_dir=tmp_path)
    names = sorted(p.name for p in paths)
    assert names == ["dzien-2026-12-06.md", "tydzien-2026-12-06.md"]
    text = (tmp_path / "tydzien-2026-12-06.md").read_text(encoding="utf-8")
    assert "Dziennik psychologiczny" in text and "zasady przestrzegane" in text


def test_sector_lookup_caches_and_survives_errors(tmp_path):
    from market_monitor import datastore

    cache = datastore.connect(tmp_path / "c.db")
    calls = []
    get = datastore.sector_lookup(cache, fetch=lambda s: calls.append(s) or "Technology")
    assert get("AAA") == "Technology" and get("AAA") == "Technology" and calls == ["AAA"]

    def boom(s):
        raise OSError("sieć")

    assert datastore.sector_lookup(cache, fetch=boom)("BBB") is None


def test_shared_book_limits_and_correlation(conn, fake):
    run_book(conn, frame("2026-12-01"), datetime(2026, 12, 1, 22, tzinfo=UTC))
    run_book(conn, frame("2026-12-02"), datetime(2026, 12, 2, 22, tzinfo=UTC))
    df = frame("2026-12-03")
    df["close"] += np.sin(np.arange(len(df)))
    def check(symbol, budget):
        return risk.check_books(conn, "US", symbol, {"AAA": df, "BBB": df}, pd.Timestamp("2026-12-03"),
                                budget, lambda _: "Tech")
    assert "innym portfelu" in check("AAA", 50).reason
    assert "korelacja" in check("BBB", 50).reason
    assert "limit ryzyka" in check("BBB", 240).reason


def test_missing_open_price_preserves_cash_and_position(conn, fake):
    run_book(conn, frame("2026-12-01"), datetime(2026, 12, 1, 22, tzinfo=UTC))
    run_book(conn, frame("2026-12-02"), datetime(2026, 12, 2, 22, tzinfo=UTC))
    before = paper.load_state(conn, "fake", "US")
    with pytest.raises(RuntimeError, match="otwartej pozycji"):
        paper.run(conn, "fake", "US", {}, {"BBB": frame("2026-12-03")},
                  pd.Series([4], index=[pd.Timestamp("2026-12-03")]), datetime(2026,12,3,22,tzinfo=UTC),
                  swing_live.session_complete, swing_live.next_session_not_started, in_time)
    assert before == paper.load_state(conn, "fake", "US")
    assert len(paper.open_trades(conn, "fake", "US")) == 1
