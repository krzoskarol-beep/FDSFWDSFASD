"""Testy poprawek ryzyka i komend serii. Bez sieci — dane są w pamięci albo w tymczasowej bazie."""
import argparse
import sqlite3
from datetime import date

import pandas as pd
import pytest

from market_monitor import broker, cli, costs, data, db, earnings
from market_monitor.backtest import clamp_intraday_days, run_backtest
from market_monitor.markets import MARKETS, slippage
from market_monitor.report import parse_week, render_weekly, upsert_marked_section
from market_monitor.stats import Trade, format_report, iter_blocks, series_stats
from market_monitor.strategy import orb_plan

US = MARKETS["US"]
GPW = MARKETS["GPW"]

@pytest.fixture(autouse=True)
def _strategies_approved(monkeypatch):
    """Testy mechaniki zakładają strategię dopuszczoną przez bramkę (osobne testy sprawdzają blokadę)."""
    from market_monitor import research

    monkeypatch.setattr(research, "is_approved", lambda conn, strategy, market: True)



def bars(rows, start="2026-12-07T14:30:00Z", step=5):
    idx = pd.date_range(start, periods=len(rows), freq=f"{step}min", tz="UTC")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"], index=idx)


def order(**kw):
    base = dict(
        qty=10, trigger=None, entry=None, stop=99.0, target1=101.0, target2=102.0,
        created="2026-12-07T14:45:00Z", expires="2026-12-07T16:00:00Z", close_at="2026-12-07T20:45:00Z",
    )
    base.update(kw)
    return base


def frame_from(rows):
    idx = [pd.Timestamp(row[0]) for row in rows]
    return pd.DataFrame(
        [(r[1], r[2], r[3], r[4], r[5]) for r in rows],
        columns=["open", "high", "low", "close", "volume"],
        index=idx,
    )


def orb_session():
    return bars([[100, 101, 96, 97, 1000], [97, 102, 96.5, 101.5, 1000], [101.5, 102, 101, 101.8, 100]])


# ---------- 1. filtr indeksu zamyka się, gdy nie ma danych

def test_index_filter_exception_fails_closed(monkeypatch, tmp_path):
    conn = db.connect(tmp_path / "t.db")

    def boom(*_a, **_k):
        raise RuntimeError("yahoo")

    monkeypatch.setattr(cli, "prev_close", boom)
    res = cli.index_filter(conn, "US")
    assert res.ok is False
    assert res.change_pct is None
    assert "brak nowych pozycji" in res.message


def test_index_filter_empty_bars_fail_closed(monkeypatch, tmp_path):
    conn = db.connect(tmp_path / "t.db")
    monkeypatch.setattr(cli, "prev_close", lambda *_a, **_k: 100.0)
    monkeypatch.setattr(cli, "session_day", lambda _symbol: date(2026, 12, 7))
    res = cli.index_filter(conn, "US")
    assert res.ok is False
    assert "brak danych" in res.message


def test_index_filter_no_session_is_neutral_on_weekend(monkeypatch, tmp_path):
    conn = db.connect(tmp_path / "t.db")
    monkeypatch.setattr(cli, "prev_close", lambda *_a, **_k: 100.0)
    monkeypatch.setattr(cli, "session_day", lambda _symbol: date(2026, 12, 5))  # sobota
    db.upsert_bars(conn, pd.DataFrame([
        dict(symbol="QQQ", interval="1d", ts="2026-12-04T00:00:00Z", open=1, high=1, low=1, close=100, volume=1),
    ]))
    res = cli.index_filter(conn, "US")
    assert res.ok is True
    assert res.change_pct == 0.0
    assert "sesji" in res.message


def test_index_filter_weekday_without_today_fails_closed(monkeypatch, tmp_path):
    conn = db.connect(tmp_path / "t.db")
    monkeypatch.setattr(cli, "prev_close", lambda *_a, **_k: 100.0)
    monkeypatch.setattr(cli, "session_day", lambda _symbol: date(2026, 12, 7))  # poniedziałek
    db.upsert_bars(conn, pd.DataFrame([
        dict(symbol="QQQ", interval="1d", ts="2026-12-04T00:00:00Z", open=1, high=1, low=1, close=100, volume=1),
    ]))
    res = cli.index_filter(conn, "US")
    assert res.ok is False
    assert "brak danych" in res.message


def test_index_filter_blocks_drop_including_exact_threshold(monkeypatch, tmp_path):
    conn = db.connect(tmp_path / "t.db")
    monkeypatch.setattr(cli, "prev_close", lambda *_a, **_k: 100.0)
    monkeypatch.setattr(cli, "session_day", lambda _symbol: date(2026, 12, 7))
    db.upsert_bars(conn, pd.DataFrame([
        dict(symbol="QQQ", interval="1d", ts="2026-12-07T00:00:00Z", open=98, high=99, low=98, close=98.5, volume=1),
    ]))
    blocked = cli.index_filter(conn, "US")
    assert blocked.ok is False
    assert blocked.change_pct == -1.5
    assert cli.decide_index_filter(-1.49).ok is True
    assert cli.decide_index_filter(-1.5).ok is False


def test_place_does_not_order_when_index_filter_closed(monkeypatch, tmp_path, capsys):
    conn = db.connect(tmp_path / "t.db")
    monkeypatch.setattr(
        cli, "index_filter",
        lambda *_a, **_k: cli.FilterResult(False, None, "brak danych filtra indeksu — brak nowych pozycji na kupno"),
    )
    called = []
    monkeypatch.setattr(cli, "make_plan", lambda *_a, **_k: called.append(1))
    cli.cmd_place(conn, argparse.Namespace(
        symbols=["DOCU"], or_minutes=15, risk=100, note=None, bez_wynikow=False,
    ))
    assert called == []
    assert conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 0
    assert "brak nowych pozycji" in capsys.readouterr().out


# ---------- 2–4. koszty w wielkości, próg rentowności, poślizg na celach

def test_docu_twelve_shares_lost_more_than_risk_budget():
    """Historyczny DOCU: 12 sztuk, stop 90,65, poślizg i prowizja dały 106,46 zł przy limicie 100."""
    loss = costs.loss_at_stop_pln(US, 92.58, 90.65, 12, 4.12)
    assert loss == pytest.approx(106.46, abs=0.02)
    qty = costs.max_qty(US, 92.58, 90.65, 100, 10_000, 4.12)
    assert qty < 12
    assert round(costs.loss_at_stop_pln(US, 92.58, 90.65, qty, 4.12), 2) <= 100
    assert round(costs.loss_at_stop_pln(US, 92.58, 90.65, qty + 1, 4.12), 2) > 100


def test_sized_stop_in_simulator_stays_within_risk():
    plan = orb_plan("X", orb_session(), US, orb_session().index[0], 99, 15, 100, 10_000, 4.0)
    assert plan.ok and plan.qty >= 1
    df = bars(
        [
            [plan.trigger, plan.trigger + 0.4, plan.stop + 0.05, plan.trigger + 0.1, 10],
            [plan.stop + 0.3, plan.stop + 0.3, plan.stop - 0.1, plan.stop, 10],
        ],
        start="2026-12-07T14:50:00Z",
    )
    res = broker.simulate(
        dict(order(qty=plan.qty, entry=plan.trigger, stop=plan.stop, target1=plan.target1, target2=plan.target2), already_filled=True),
        df, US,
    )
    assert res.fills[-1].reason == "stop"
    assert round(res.pnl_ccy() * 4.0, 2) >= -100


def test_gap_through_stop_can_exceed_planned_risk():
    """Pozycja już kupiona po cenie wyzwalacza; następna świeca otwiera się z luką pod stopem."""
    plan = orb_plan("X", orb_session(), US, orb_session().index[0], 99, 15, 100, 10_000, 4.0)
    df = bars(
        [[plan.stop - 1.0, plan.stop - 0.4, plan.stop - 1.2, plan.stop - 0.8, 10]],
        start="2026-12-07T14:50:00Z",
    )
    res = broker.simulate(
        dict(order(qty=plan.qty, entry=plan.trigger, stop=plan.stop, target1=plan.target1, target2=plan.target2),
             already_filled=True),
        df, US,
    )
    assert res.fills[0].price == plan.trigger            # rzeczywista cena kupna, bez dodatkowego poślizgu
    assert res.fills[-1].reason == "stop"
    assert res.fills[-1].price < plan.stop               # wyjście po otwarciu luki, nie po stopie
    assert round(res.pnl_ccy() * 4.0, 2) < -100


def test_market_entry_waits_for_next_candle_open():
    """Nowe wejście po rynku: cena z otwarcia pierwszej świecy od chwili zlecenia + poślizg, nie cena planu."""
    plan = orb_plan("X", orb_session(), US, orb_session().index[0], 99, 15, 100, 10_000, 4.0)
    df = bars(
        [[plan.stop - 1.0, plan.stop - 0.4, plan.stop - 1.2, plan.stop - 0.8, 10]],
        start="2026-12-07T14:50:00Z",
    )
    res = broker.simulate(
        order(qty=plan.qty, entry=plan.trigger, stop=plan.stop, target1=plan.target1, target2=plan.target2),
        df, US,
    )
    assert res.fills[0].ts == df.index[0]
    assert res.fills[0].price == pytest.approx(plan.stop - 1.0 + slippage(US))


def test_breakeven_after_target_covers_round_trip():
    df = bars([[100, 101.2, 99.5, 101, 1], [101, 101.1, 99.0, 100, 1]], start="2026-12-07T14:50:00Z")
    res = broker.simulate(order(entry=100.0), df, US)
    assert [f.reason for f in res.fills] == ["entry", "target1", "breakeven"]
    entry, _partial, be = res.fills
    allocated = entry.fee * be.qty / entry.qty
    rest = (be.price - entry.price) * be.qty - allocated - be.fee
    assert rest >= -0.05


def test_targets_take_slippage():
    df = bars([[100, 101.2, 99.5, 101, 1], [101, 102.5, 100.5, 102, 1]], start="2026-12-07T14:50:00Z")
    res = broker.simulate(order(entry=100.0), df, US)
    assert [f.reason for f in res.fills] == ["entry", "target1", "target2"]
    assert res.fills[1].price == pytest.approx(100.98)
    assert res.fills[2].price == pytest.approx(101.98)
    assert res.pnl_ccy() > 0


def test_gpw_breakeven_stop_is_not_a_loss():
    stop = costs.breakeven_stop(GPW, entry_price=100.0, entry_fee=5.0, original_qty=2, remaining_qty=1)
    fill = stop  # GPW bez poślizgu
    from market_monitor.markets import commission
    fee_out = commission(GPW, fill * 1)
    pnl = (fill - 100.0) * 1 - 5.0 / 2 - fee_out
    assert pnl >= -0.02


# ---------- 5. wynik USD po kursie z dnia wyjścia

def _closed_stop_order(conn):
    db.upsert_bars(conn, pd.DataFrame([
        dict(symbol="DOCU", interval="5m", ts="2026-12-07T14:50:00Z",
             open=100, high=100.4, low=98.5, close=99, volume=10),
    ]))
    cli.insert_order(
        conn, "DOCU", 10, stop=99, t1=150, t2=160, entry=100, fx=4.0,
        expires="2026-12-07T16:00:00Z", close_at="2026-12-07T20:45:00Z",
        created="2026-12-07T14:45:00Z",
    )


def _pnl_ccy(conn):
    fills = conn.execute("SELECT side, qty, price, fee FROM fills ORDER BY id").fetchall()
    cash = 0.0
    for fill in fills:
        amount = fill["price"] * fill["qty"]
        cash += (-amount if fill["side"] == "buy" else amount) - fill["fee"]
    return cash


def test_settle_uses_exit_fx(monkeypatch, tmp_path, capsys):
    conn = db.connect(tmp_path / "t.db")
    _closed_stop_order(conn)
    monkeypatch.setattr(cli, "refresh", lambda *_a, **_k: None)

    def fake_fx(pair="PLN=X", on=None):
        return 4.0 if on is None else 5.0

    monkeypatch.setattr(data, "fx_rate", fake_fx)
    cli.cmd_settle(conn, None)
    pnl_ccy = _pnl_ccy(conn)
    booked = conn.execute("SELECT amount FROM ledger WHERE order_id IS NOT NULL").fetchone()[0]
    order = conn.execute("SELECT fx, exit_fx, r_multiple, risk_pln FROM orders").fetchone()
    assert order["fx"] == 4.0
    assert order["exit_fx"] == 5.0
    assert booked == pytest.approx(round(pnl_ccy * 5.0, 2))
    assert booked != pytest.approx(round(pnl_ccy * 4.0, 2))
    assert order["r_multiple"] == pytest.approx(booked / order["risk_pln"], abs=1e-4)
    capsys.readouterr()


def test_settle_falls_back_to_entry_fx(monkeypatch, tmp_path, capsys):
    conn = db.connect(tmp_path / "t.db")
    _closed_stop_order(conn)
    monkeypatch.setattr(cli, "refresh", lambda *_a, **_k: None)
    monkeypatch.setattr(data, "fx_rate", lambda pair="PLN=X", on=None: None)
    cli.cmd_settle(conn, None)
    pnl_ccy = _pnl_ccy(conn)
    booked = conn.execute("SELECT amount FROM ledger WHERE order_id IS NOT NULL").fetchone()[0]
    order = conn.execute("SELECT exit_fx FROM orders").fetchone()
    assert order["exit_fx"] == 4.0
    assert booked == pytest.approx(round(pnl_ccy * 4.0, 2))
    assert "kursem z wejścia" in capsys.readouterr().out


def test_fx_on_series_uses_latest_on_or_before_day():
    series = pd.Series(
        [4.0, 4.2, 4.5],
        index=[date(2026, 12, 4), date(2026, 12, 7), date(2026, 12, 8)],
    )
    assert data.fx_on_series(series, date(2026, 12, 6)) == 4.0
    assert data.fx_on_series(series, None) == 4.5
    assert data.fx_on_series(series, date(2026, 12, 20)) is None


# ---------- A. statystyki serii

def _sample_trades():
    # trzy straty, potem zysk, potem trzy straty: seria o długości 3, obsunięcie ze startu 10_000
    pnls = [-100, -100, 50, -100, -100, -100]
    rs = [-1.0, -1.0, 0.5, -1.0, -1.0, -1.0]
    rules = [True, True, False, None, True, False]
    return [
        Trade(pnl_pln=p, r_multiple=r, rules_followed=flag, symbol="X", order_id=i + 1)
        for i, (p, r, flag) in enumerate(zip(pnls, rs, rules))
    ]


def test_series_stats_expectancy_drawdown_and_streak():
    stats = series_stats(_sample_trades(), start_capital=10_000)
    assert stats.n == 6
    assert stats.wins == 1 and stats.losses == 5
    assert stats.win_rate == pytest.approx(1 / 6)
    assert stats.avg_win_r == pytest.approx(0.5)
    assert stats.avg_loss_r == pytest.approx(-1.0)
    assert stats.expectancy_r == pytest.approx((-1 - 1 + 0.5 - 1 - 1 - 1) / 6)
    assert stats.expectancy_pln == pytest.approx((-100 * 5 + 50) / 6)
    assert stats.profit_factor == pytest.approx(50 / 500)
    # kapitał: 9900, 9800, 9850, 9750, 9650, 9550 → obsunięcie 450 od 10_000
    assert stats.max_drawdown_pln == pytest.approx(450)
    assert stats.longest_losing_streak == 3


def test_blocks_of_twenty_and_latest_window():
    trades = [Trade(pnl_pln=1, r_multiple=0.1) for _ in range(25)]
    blocks = iter_blocks(trades, size=20)
    assert [(b.start, b.end, b.kind) for b in blocks] == [(1, 20, "blok"), (21, 25, "blok"), (6, 25, "ostatnie")]
    assert iter_blocks(trades[:10]) == []
    text = format_report(trades)
    assert "Blok 1–20" in text
    assert "Ostatnie 20" in text
    assert "Złamane: brak transakcji" in text
    broken = series_stats([t for t in _sample_trades() if t.rules_followed is False])
    assert broken.n == 2
    assert "Złamane (n=2)" in format_report(_sample_trades())


def test_stats_command_prints_rules_split(tmp_path, capsys):
    conn = db.connect(tmp_path / "t.db")
    _book(conn, "AAA", 40, 0.4, "2026-12-07T18:00:00Z", rules=1)
    _book(conn, "BBB", -20, -0.5, "2026-12-07T19:00:00Z", rules=0, mistake="za wczesny wejście")
    cli.cmd_stats(conn, None)
    out = capsys.readouterr().out
    assert "Trafność" in out
    assert "Oczekiwana wartość" in out
    assert "Przestrzegane (n=1)" in out
    assert "Złamane (n=1)" in out
    assert "Seria krótsza niż 20" in out


# ---------- B. dziennik

def _book(conn, symbol, pnl, r, closed, rules=None, mistake=None, emotion=None, note=None, risk=100.0):
    cur = conn.execute(
        """INSERT INTO orders
           (created, symbol, qty, stop, target1, target2, close_at, fx, risk_pln, r_multiple, status)
           VALUES (?,?,?,?,?,?,?,?,?,?, 'closed')""",
        (closed, symbol, 1, 1, 2, 3, closed, 1, risk, r),
    )
    oid = cur.lastrowid
    conn.execute(
        "INSERT INTO ledger (ts, order_id, amount, note) VALUES (?,?,?,?)",
        (closed, oid, pnl, symbol),
    )
    conn.commit()
    if rules is not None or mistake or emotion or note:
        db.upsert_journal(
            conn, oid,
            **{
                k: v for k, v in {
                    "rules_followed": rules, "mistake": mistake, "emotion": emotion, "note": note,
                }.items() if v is not None
            },
        )
    return oid


def test_journal_edit_keeps_other_fields(tmp_path, capsys):
    conn = db.connect(tmp_path / "t.db")
    oid = _book(conn, "DOCU", -10, -0.2, "2026-12-07T18:00:00Z")
    cli.cmd_journal(conn, argparse.Namespace(
        order_id=oid, rules="tak", emotion="spokój", mistake=None, note="trzymam plan",
        list=False, export=None,
    ))
    cli.cmd_journal(conn, argparse.Namespace(
        order_id=oid, rules="nie", emotion=None, mistake="przesunąłem stop", note=None,
        list=False, export=None,
    ))
    row = conn.execute("SELECT * FROM journal WHERE order_id=?", (oid,)).fetchone()
    assert row["rules_followed"] == 0
    assert row["emotion"] == "spokój"
    assert row["mistake"] == "przesunąłem stop"
    assert row["note"] == "trzymam plan"
    capsys.readouterr()


def test_journal_export_replaces_section(tmp_path):
    conn = db.connect(tmp_path / "t.db")
    _book(conn, "DOCU", -10, -0.2, "2026-12-07T18:00:00Z", rules=0, mistake="pośpiech")
    path = tmp_path / "dziennik.md"
    path.write_text("# Dziennik\n\ntekst właściciela\n", encoding="utf-8")
    args = argparse.Namespace(order_id=None, rules=None, emotion=None, mistake=None, note=None, list=False, export=str(path))
    cli.cmd_journal(conn, args)
    cli.cmd_journal(conn, args)
    text = path.read_text(encoding="utf-8")
    assert text.count("MARKET_MONITOR_JOURNAL:START") == 1
    assert "tekst właściciela" in text
    assert "pośpiech" in text
    assert "DOCU" in text


# ---------- C. backtest

def _us_week():
    stock = [
        ("2026-12-04T20:55:00Z", 100, 100.2, 99.8, 100, 1000),
        # szeroki zakres otwarcia: stop ok. 2,3% pod wejściem, więc plan przechodzi próg 0,8 R netto
        ("2026-12-07T14:30:00Z", 101.0, 101.5, 98.0, 98.5, 6000),
        ("2026-12-07T14:35:00Z", 98.5, 101.8, 98.4, 101.7, 1000),
        ("2026-12-07T14:40:00Z", 101.7, 102.0, 101.6, 101.9, 500),
        ("2026-12-07T14:45:00Z", 102.02, 102.30, 101.70, 102.10, 1000),
        ("2026-12-07T14:50:00Z", 102.10, 102.15, 99.00, 99.50, 1000),
        ("2026-12-08T14:30:00Z", 103.0, 103.5, 102.9, 103.4, 1000),
        ("2026-12-08T14:35:00Z", 103.4, 103.8, 103.3, 103.7, 1000),
        ("2026-12-08T14:40:00Z", 103.7, 104.0, 103.6, 103.9, 1000),
        ("2026-12-08T14:45:00Z", 104.02, 104.30, 103.70, 104.10, 1000),
        ("2026-12-08T14:50:00Z", 104.10, 104.15, 103.40, 103.50, 1000),
    ]
    index = [
        ("2026-12-04T20:55:00Z", 400, 400, 400, 400, 1000),
        ("2026-12-07T14:30:00Z", 400, 401, 400, 400.5, 1000),
        ("2026-12-07T14:40:00Z", 400.5, 401.2, 400.4, 401, 1000),
        ("2026-12-08T14:30:00Z", 401, 401, 392, 392, 1000),
        ("2026-12-08T14:40:00Z", 392, 393, 391, 392, 1000),
    ]
    fx = {date(2026, 12, 4): 4.0, date(2026, 12, 7): 4.0, date(2026, 12, 8): 4.0}
    return frame_from(stock), frame_from(index), fx


def test_backtest_orb_stop_and_index_block():
    stock, index, fx = _us_week()
    result = run_backtest(
        ["AAA"],
        {"AAA": stock},
        {"US": index},
        fx,
        {"AAA": set()},
    )
    assert len(result.trades) == 1
    trade = result.trades[0]
    assert trade.symbol == "AAA"
    assert trade.exit_reason == "stop"
    assert trade.pnl_pln < 0
    assert trade.pnl_pln >= -100
    assert trade.r_multiple is not None
    assert any("BLOKADA" in msg for msg in result.messages)


def test_backtest_earnings_missing_fails_closed():
    stock, index, fx = _us_week()
    result = run_backtest(["AAA"], {"AAA": stock}, {"US": index}, fx, {"AAA": None})
    assert result.trades == []
    assert any("brak dat wyników" in msg for msg in result.messages)


def test_backtest_daily_loss_blocks_later_session():
    stock, index, fx = _us_week()
    gpw = [
        ("2026-12-04T15:00:00Z", 90, 90, 90, 90, 1000),
        # GPW: koszty 0,78% obiegu wymagają stopu ok. 9% pod wejściem, żeby przejść próg 0,8 R netto
        ("2026-12-07T08:00:00Z", 100, 100.5, 88.0, 89.0, 20000),
        ("2026-12-07T08:05:00Z", 89.0, 101.5, 88.5, 101.2, 1000),
        ("2026-12-07T08:10:00Z", 101.2, 102.0, 101.0, 101.8, 300),
        ("2026-12-07T08:15:00Z", 102.02, 102.4, 90.0, 90.5, 1000),
    ]
    wig = [
        ("2026-12-04T15:00:00Z", 2000, 2000, 2000, 2000, 1000),
        ("2026-12-07T08:00:00Z", 2000, 2010, 2000, 2005, 1000),
        ("2026-12-07T08:10:00Z", 2005, 2012, 2004, 2010, 1000),
    ]
    result = run_backtest(
        ["BBB.WA", "AAA"],
        {"BBB.WA": frame_from(gpw), "AAA": stock},
        {"GPW": frame_from(wig), "US": index},
        fx,
        {"BBB.WA": set(), "AAA": set()},
        daily_loss_limit=10,
        risk_pln=1000,
    )
    assert len(result.trades) == 1
    assert result.trades[0].symbol == "BBB.WA"
    assert result.trades[0].pnl_pln < -10
    assert any("dzienny limit straty" in msg for msg in result.messages)


def test_backtest_command_clamps_yahoo_window(monkeypatch, tmp_path, capsys):
    conn = db.connect(tmp_path / "t.db")
    seen = {}

    def fake_refresh(_conn, _symbols, interval="5m", period="1d", start=None, end=None):
        seen["start"] = start
        seen["end"] = end

    monkeypatch.setattr(cli, "refresh", fake_refresh)
    monkeypatch.setattr(cli.data, "fx_series", lambda *_a, **_k: {})
    monkeypatch.setattr(cli.earnings, "fetch_earnings_dates", lambda _s: set())

    def fake_run(*_a, **_k):
        from market_monitor.backtest import BacktestResult
        return BacktestResult()

    monkeypatch.setattr(cli, "run_backtest", fake_run)
    cli.cmd_backtest(conn, argparse.Namespace(
        symbols=["DOCU"], days=90, or_minutes=15, risk=100, bez_wynikow=False,
    ))
    assert (date.fromisoformat(seen["end"]) - date.fromisoformat(seen["start"])).days == 59
    assert "59" in capsys.readouterr().out
    assert clamp_intraday_days(10) == (10, None)


# ---------- D. filtr wyników

def test_earnings_blocks_publication_day_and_previous_weekday():
    monday = date(2026, 12, 7)
    blocked, _msg = earnings.decision(monday, {monday})
    friday, _msg = earnings.decision(date(2026, 12, 4), {monday})
    thursday, _msg = earnings.decision(date(2026, 12, 3), {monday})
    assert blocked is True and friday is True and thursday is False
    closed, message = earnings.decision(monday, None)
    assert closed is True and "filtr zamknięty" in message
    assert earnings.decision(monday, set())[0] is False


def test_earnings_dates_use_exchange_wall_date():
    idx = pd.DatetimeIndex([pd.Timestamp("2026-12-07 20:00", tz="America/New_York")])
    frame = pd.DataFrame({"EPS Estimate": [1.0]}, index=idx)
    assert earnings.dates_from_frame(frame) == {date(2026, 12, 7): earnings.AMC}
    assert earnings.dates_from_frame(None) is None
    assert earnings.dates_from_frame(pd.DataFrame()) is None


def _seed_orb(conn, symbol="X"):
    df = orb_session()
    rows = []
    for ts, row in df.iterrows():
        rows.append(dict(
            symbol=symbol, interval="5m", ts=ts.strftime("%Y-%m-%dT%H:%M:%SZ"),
            open=row.open, high=row.high, low=row.low, close=row.close, volume=row.volume,
        ))
    db.upsert_bars(conn, pd.DataFrame(rows))


def test_place_skips_earnings_day_and_sizes_when_calendar_empty(monkeypatch, tmp_path, capsys):
    def offline(days):
        monkeypatch.setattr(cli, "refresh", lambda *_a, **_k: None)
        monkeypatch.setattr(cli, "prev_close", lambda *_a, **_k: 99.0)
        monkeypatch.setattr(cli, "session_day", lambda _symbol: date(2026, 12, 7))
        monkeypatch.setattr(cli, "index_filter", lambda *_a, **_k: cli.FilterResult(True, 0.2, "handel dozwolony"))
        monkeypatch.setattr(data, "fx_rate", lambda pair="PLN=X", on=None: 4.0)
        monkeypatch.setattr(earnings, "fetch_earnings_dates", lambda _symbol: days)

    conn = db.connect(tmp_path / "earn.db")
    _seed_orb(conn)
    offline({date(2026, 12, 7)})
    cli.cmd_place(conn, argparse.Namespace(symbols=["X"], or_minutes=15, risk=100, note=None, bez_wynikow=False))
    assert conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 0
    assert "wyników" in capsys.readouterr().out

    conn2 = db.connect(tmp_path / "free.db")
    _seed_orb(conn2)
    offline(set())
    cli.cmd_place(conn2, argparse.Namespace(symbols=["X"], or_minutes=15, risk=100, note=None, bez_wynikow=False,
                                            wariant="brak"))
    row = conn2.execute("SELECT risk_pln, qty FROM orders").fetchone()
    assert row is not None
    assert row["qty"] >= 1
    assert row["risk_pln"] <= 100


# ---------- E. raport tygodniowy i migracja

def test_weekly_report_lists_balance_stats_and_rule_break(tmp_path, capsys):
    conn = db.connect(tmp_path / "t.db")
    _book(conn, "DOCU", -40, -0.4, "2026-12-07T18:00:00Z", rules=0, mistake="złamałem stop", emotion="złość")
    _book(conn, "PKO.WA", 15, 0.2, "2026-12-08T12:00:00Z", rules=1)
    path = tmp_path / "raport.md"
    cli.cmd_weekly(conn, argparse.Namespace(week="2026-W50", output=str(path)))
    text = path.read_text(encoding="utf-8")
    assert "2026-W50" in text
    assert "DOCU" in text and "PKO.WA" in text
    assert "Złamane zasady" in text
    assert "złamałem stop" in text
    assert "Saldo na koniec tygodnia" in text
    assert "Trafność" in text
    assert "Zapisano" in capsys.readouterr().out
    start, end, label = parse_week("2026-W50")
    assert (start, end, label) == (date(2026, 12, 7), date(2026, 12, 13), "2026-W50")
    direct = render_weekly(conn, start, end, label)
    assert "złość" in direct


def test_migrate_old_database(tmp_path):
    path = tmp_path / "old.db"
    raw = sqlite3.connect(path)
    raw.execute(
        """CREATE TABLE orders (
            id INTEGER PRIMARY KEY, created TEXT, symbol TEXT, qty INTEGER,
            trigger REAL, entry REAL, stop REAL, target1 REAL, target2 REAL,
            expires TEXT, close_at TEXT, fx REAL, parent_id INTEGER, status TEXT, note TEXT
        )"""
    )
    raw.execute("CREATE TABLE ledger (id INTEGER PRIMARY KEY, ts TEXT, order_id INTEGER, amount REAL, note TEXT)")
    raw.execute("INSERT INTO ledger (ts, amount, note) VALUES ('2026-01-01 00:00:00', 10000, 'kapitał')")
    raw.commit()
    raw.close()
    conn = db.connect(path)
    cols = {row[1] for row in conn.execute("PRAGMA table_info(orders)")}
    assert {"exit_fx", "risk_pln", "r_multiple"} <= cols
    assert conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='journal'").fetchone()
    assert db.balance(conn) == 10_000


def test_marked_section_is_idempotent(tmp_path):
    path = tmp_path / "plik.md"
    path.write_text("wstęp\n", encoding="utf-8")
    upsert_marked_section(path, "pierwsza\n")
    upsert_marked_section(path, "druga\n")
    text = path.read_text(encoding="utf-8")
    assert text.count("MARKET_MONITOR_JOURNAL:START") == 1
    assert "wstęp" in text
    assert "druga" in text
    assert "pierwsza" not in text
