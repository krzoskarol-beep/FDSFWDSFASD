import argparse
import io
from datetime import date

import pandas as pd
import pytest

from market_monitor import cli, db, filters, killswitch
from market_monitor.filters import SignalConfig, check, opening_volume_ratio

@pytest.fixture(autouse=True)
def _strategies_approved(monkeypatch):
    """Testy mechaniki zakładają strategię dopuszczoną przez bramkę (osobne testy sprawdzają blokadę)."""
    from market_monitor import research

    monkeypatch.setattr(research, "is_approved", lambda conn, strategy, market: True)



def bars(rows, start="2026-12-08T14:30:00Z"):
    idx = pd.date_range(start, periods=len(rows), freq="5min", tz="UTC")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"], index=idx)


UP = bars([[100, 101, 99.8, 100.8, 1000], [100.8, 101.5, 100.6, 101.4, 1000], [101.4, 102, 101.2, 101.9, 1000]])
DOWN = bars([[100, 100.2, 99, 99.2, 1000], [99.2, 99.4, 98.6, 98.7, 1000], [98.7, 98.9, 98.2, 98.3, 1000]])


def test_regime_passes_when_index_above_vwap():
    ok, why = check(SignalConfig(regime=True), stock_bars=UP, stock_prev=100, index_bars=UP,
                    index_prev=100, or_volume_history=[])
    assert ok and "nad" in why[0]


def test_regime_blocks_when_index_below_vwap():
    ok, _ = check(SignalConfig(regime=True), stock_bars=UP, stock_prev=100, index_bars=DOWN,
                  index_prev=100, or_volume_history=[])
    assert not ok


def test_regime_uses_twap_when_index_has_no_volume():
    no_vol = UP.assign(volume=0.0)
    ok, why = check(SignalConfig(regime=True), stock_bars=UP, stock_prev=100, index_bars=no_vol,
                    index_prev=100, or_volume_history=[])
    assert ok and "TWAP" in why[0]


def test_regime_blocks_without_index_data():
    ok, why = check(SignalConfig(regime=True), stock_bars=UP, stock_prev=100, index_bars=None,
                    index_prev=None, or_volume_history=[])
    assert not ok and "brak" in why[0]


def test_relative_strength_threshold():
    # spółka +1,9%, indeks −1,7% → przewaga 3,6 pkt proc.
    ok, _ = check(SignalConfig(rs_min=0.5), stock_bars=UP, stock_prev=100, index_bars=DOWN,
                  index_prev=100, or_volume_history=[])
    assert ok
    ok, _ = check(SignalConfig(rs_min=0.5), stock_bars=DOWN, stock_prev=100, index_bars=UP,
                  index_prev=100, or_volume_history=[])
    assert not ok


def test_opening_volume_ratio_needs_history():
    assert opening_volume_ratio(3000, [1000] * 4) is None
    assert opening_volume_ratio(3000, [1000] * 10) == pytest.approx(3.0)
    ok, _ = check(SignalConfig(relvol_min=1.5), stock_bars=UP, stock_prev=100, index_bars=UP,
                  index_prev=100, or_volume_history=[1000] * 10)
    assert ok        # 3000 / 1000 = 3,0×


def test_variant_lookup():
    assert filters.variant("rynek+siła").regime is True
    with pytest.raises(ValueError):
        filters.variant("nie-ma")


def test_killswitch_drawdown_and_streak():
    assert not killswitch.evaluate([-100, 50, -100], 10_000).halted
    st = killswitch.evaluate([-100] * 6, 10_000)
    assert st.halted and st.losing_streak == 6
    st = killswitch.evaluate([500, -400, -400, 100, -200], 10_000, max_dd_pct=8.0, max_streak=99)
    assert st.halted              # szczyt 10 500, teraz 9 600: obsunięcie 8,57% ≥ 8%
    assert st.drawdown_pct == pytest.approx((10_500 - 9_600) / 10_500 * 100, abs=0.01)


def test_killswitch_blocks_place_until_resume(tmp_path, capsys):
    conn = db.connect(tmp_path / "k.db")
    for i in range(6):
        conn.execute("INSERT INTO ledger (ts, order_id, amount, note) VALUES (?,?,?,?)",
                     (f"2026-12-0{i + 1}T15:00:00Z", 100 + i, -100.0, "strata"))
    conn.commit()
    cli.cmd_place(conn, argparse.Namespace(symbols=["X"], or_minutes=15, risk=100, note=None,
                                           bez_wynikow=True, wariant="brak"))
    assert "WYŁĄCZNIK" in capsys.readouterr().out
    assert cli.cmd_resume(conn, argparse.Namespace()) == 2      # automat (CI/sesja Claude) albo brak terminala
    assert killswitch.state(conn).halted
    human = {"env": {}, "stdin": _TTY(), "ask": lambda _p: "TAK WZNOWIENIE"}
    cli.cmd_resume(conn, argparse.Namespace(straz=human))
    assert not killswitch.state(conn).halted


class _TTY(io.StringIO):
    def isatty(self):
        return True


def test_default_variant_blocks_place_without_index_data(monkeypatch, tmp_path, capsys):
    from market_monitor.tests.test_pro import _seed_orb
    from market_monitor import data, earnings

    conn = db.connect(tmp_path / "v.db")
    _seed_orb(conn)
    monkeypatch.setattr(cli, "refresh", lambda *_a, **_k: None)
    monkeypatch.setattr(cli, "prev_close", lambda *_a, **_k: 99.0)
    monkeypatch.setattr(cli, "session_day", lambda _s: date(2026, 12, 7))
    monkeypatch.setattr(cli, "index_filter", lambda *_a, **_k: cli.FilterResult(True, 0.2, "ok"))
    monkeypatch.setattr(data, "fx_rate", lambda pair="PLN=X", on=None: 4.0)
    monkeypatch.setattr(earnings, "fetch_earnings_dates", lambda _s: set())
    cli.cmd_place(conn, argparse.Namespace(symbols=["X"], or_minutes=15, risk=100, note=None, bez_wynikow=False))
    assert conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 0
    assert "filtry wariantu" in capsys.readouterr().out
