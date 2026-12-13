"""Testy zamrożonej strategii i silnika forward — bez sieci."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from market_monitor import forward, research
from market_monitor.strategies import Cand


ROOT = Path(__file__).resolve().parents[2]
FROZEN = ROOT / "paper-trading" / "frozen" / "strategia-v1.yaml"


def test_frozen_yaml_loads_and_hash_matches():
    cfg = forward.load_frozen(FROZEN)
    assert cfg["id"] == "strategia-v1"
    assert cfg["freeze_date"] == "2026-12-07"
    assert cfg["portfolio"]["risk_pct"] == 0.005
    assert cfg["portfolio"]["cooldown_after_losses"] == 3
    assert cfg["portfolio"]["cooldown_days"] == 5
    assert cfg["candle"]["base"] == 20
    assert cfg["candle"]["exit_ma"] == 50
    assert cfg["candle"]["stop_atr"] == 3.5
    assert cfg["forward_stop"]["max_dd_pct"] == 15.0
    assert cfg["_digest"]
    assert cfg["content_hash"].endswith(cfg["_digest"])


def test_frozen_hash_detects_tamper(tmp_path):
    text = FROZEN.read_text(encoding="utf-8")
    bad = tmp_path / "bad.yaml"
    bad.write_text(text.replace("risk_pct: 0.005", "risk_pct: 0.009"), encoding="utf-8")
    with pytest.raises(ValueError, match="Niespójny content_hash"):
        forward.load_frozen(bad)


def test_policy_and_stop_rules():
    cfg = forward.load_frozen(FROZEN)
    pol = forward.policy_from_cfg(cfg)
    assert pol.risk_pct == 0.005
    assert pol.cooldown_after_losses == 3
    ok, msg = forward.check_stop(cfg, {"trades": 5, "profit_factor": 0.5, "max_dd_pct": 5.0})
    assert ok is False
    stop, msg = forward.check_stop(cfg, {"trades": 25, "profit_factor": 0.8, "max_dd_pct": 5.0})
    assert stop is True and "PF" in msg
    stop2, msg2 = forward.check_stop(cfg, {"trades": 5, "profit_factor": 2.0, "max_dd_pct": 16.0})
    assert stop2 is True and "obsunięcie" in msg2


def test_journal_sync_and_weekly(tmp_path, monkeypatch):
    cfg = forward.load_frozen(FROZEN)
    # przekieruj ścieżki do tmp
    cfg = dict(cfg)
    cfg["paths"] = {
        "journal_db": str(tmp_path / "j.sqlite"),
        "state_json": str(tmp_path / "s.json"),
        "weekly_dir": str(tmp_path),
    }
    days = pd.bdate_range("2026-12-08", periods=10)
    trades = [
        research.ClosedTrade("trend", "AAA", "2026-12-07", "2026-12-08", "2026-12-10",
                             10, 100.0, 105.0, 50.0, 40.0, 0.8, "cel"),
        research.ClosedTrade("trend", "BBB", "2026-12-08", "2026-12-09", "2026-12-11",
                             5, 50.0, 45.0, 40.0, -30.0, -0.75, "stop"),
    ]
    eq = pd.Series([10000.0, 10040.0, 10010.0], index=days[:3])
    res = research.PortfolioResult(trades, eq)
    spy = pd.Series([10000.0, 10020.0, 10050.0], index=days[:3])
    conn = forward.connect_journal(Path(cfg["paths"]["journal_db"]))
    forward._sync_journal(conn, cfg, res, 10_000.0, spy)
    n = conn.execute("SELECT COUNT(*) FROM trades").fetchone()[0]
    assert n == 2
    conn.close()
    text = forward.weekly_report(cfg, out_path=tmp_path / "tydzien-test.md")
    assert "Raport tygodniowy" in text
    assert "Forward" in text and "Badanie" in text
    assert "STOP" in text or "kontynuuj" in text
    assert (tmp_path / "tydzien-test.md").exists()


def test_forward_only_after_freeze_date():
    """Kandydaci z entry_day ≤ freeze_date nie wchodzą do forward."""
    freeze = pd.Timestamp("2026-12-07")
    cands = [
        Cand("trend", "A", freeze, freeze, 10, 9, freeze + pd.Timedelta(days=2), 11, False, "x", 1.0, 0, {}),
        Cand("trend", "B", freeze, freeze + pd.Timedelta(days=1), 10, 9,
             freeze + pd.Timedelta(days=3), 11, False, "x", 1.0, 0, {}),
    ]
    fwd = [c for c in cands if c.entry_day is not None and c.entry_day > freeze]
    assert len(fwd) == 1 and fwd[0].symbol == "B"


def test_frozen_without_hash_is_refused(tmp_path):
    """Pusty content_hash nie może po cichu wyłączać kontroli zamrożenia."""
    text = FROZEN.read_text(encoding="utf-8")
    import re
    bad = tmp_path / "nohash.yaml"
    bad.write_text(re.sub(r'^content_hash:.*$', 'content_hash: ""', text, count=1, flags=re.M), encoding="utf-8")
    with pytest.raises(ValueError, match="Brak content_hash"):
        forward.load_frozen(bad)


def test_refresh_updates_all_current_members_with_full_history(monkeypatch):
    """Forward aktualizuje cały obecny skład S&P 500 (nie tylko SPY) i nie skraca historii badania."""
    monkeypatch.setattr(forward, "MIN_INDEX_SIZE", 2)
    members = pd.DataFrame({"symbol": ["AAA", "BBB", "OLD"],
                            "start": pd.to_datetime(["2000-01-01"] * 3),
                            "end": pd.to_datetime([None, None, "2015-01-01"])})
    monkeypatch.setattr(forward.universe, "fetch_sp500", lambda: members)
    monkeypatch.setattr(research, "ensure_sp500", lambda *_: pytest.fail("podwójne pobranie danych"))
    calls = []

    def fake_update(cache, symbols, **kw):
        calls.append((list(symbols), kw))
        return forward.datastore.UpdateReport()

    monkeypatch.setattr(forward.datastore, "update_daily", fake_update)
    with forward.datastore.connect(":memory:") as cache:
        forward.refresh_data(cache, progress=lambda *_: None, since="2026-12-07")
    assert sum(len(syms) for syms, _ in calls) == 4
    requested = {s for syms, _ in calls for s in syms}
    assert requested == {"AAA", "BBB", "SPY", "PLN=X"}
    assert all("start" not in kw for _, kw in calls)   # pełne pobranie od FULL_START, nie od freeze − 2 lata


def test_last_complete_session_ignores_partial_updates():
    """Gdy nową sesję ma tylko garstka spółek, forward kończy na ostatniej sesji pełnego rynku."""
    old = pd.bdate_range("2026-11-02", "2026-12-07")
    new = pd.bdate_range("2026-11-02", "2026-12-09")
    data = {f"S{i}": pd.DataFrame({"close": 1.0}, index=new if i < 5 else old) for i in range(50)}
    syms = list(data)
    assert forward.last_complete_session(data, syms) == pd.Timestamp("2026-12-07")
    data_ok = {s: pd.DataFrame({"close": 1.0}, index=new if i < 46 else old) for i, s in enumerate(syms)}
    assert forward.last_complete_session(data_ok, syms) == pd.Timestamp("2026-12-09")
    assert forward.last_complete_session({}, syms) is None


def test_frozen_costs_match_engine():
    """Koszty w YAML to dokumentacja — silnik bierze je z config.py. Zmiana config.py bez nowej wersji
    strategii zmieniłaby po cichu zamrożony test forward, więc wartości muszą być równe."""
    from market_monitor import config

    cfg = forward.load_frozen(FROZEN)
    c = cfg["costs"]
    assert c["us_commission_pct"] == config.US_COMMISSION
    assert c["us_slippage_usd"] == config.US_SLIPPAGE
    assert c["fx_fallback"] == config.FX_FALLBACK
    assert c["min_net_r_at_1r"] == config.MIN_NET_R_AT_1R
    assert c["min_stop_pct_us"] == config.MIN_STOP_PCT["US"]
