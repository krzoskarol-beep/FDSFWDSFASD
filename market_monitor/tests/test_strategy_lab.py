from copy import deepcopy

import pandas as pd
import pytest

from market_monitor import strategy_lab as lab


def fixture(day):
    cal = lab.sessions.nyse()
    pos = cal.sessions.get_loc(pd.Timestamp(day))
    ds = cal.sessions[pos-100:pos+3]
    prices = {sym: pd.DataFrame({
        "open": [100 + j/10 for j in range(len(ds))],
        "close": [100 + j/10 + (i+1)/10 for j in range(len(ds))],
    }, index=ds) for i, sym in enumerate(lab.SYMBOLS)}
    return cal, prices


def at_close(cal, day):
    return cal.session_close(day) + pd.Timedelta(minutes=30)


def test_freezes_one_new_rule_per_session_and_ignores_future_poison():
    cal, prices = fixture("2026-12-14")
    day = pd.Timestamp("2026-12-14")
    now = at_close(cal, day)
    actual = lab.advance(lab.empty(), prices, now)
    poisoned = {s: p.copy() for s, p in prices.items()}
    for p in poisoned.values():
        p.loc[p.index > day, "close"] *= 10000
    assert actual == lab.advance(lab.empty(), poisoned, now)
    assert len(actual["rules"]) == 1
    assert actual["pending"]["target"] == "2026-12-15"
    assert lab.advance(actual, poisoned, now) == actual
    later = lab.advance(actual, prices, at_close(cal, "2026-12-15"))
    assert len(later["rules"]) == 2
    assert len(later["rules"][0]["scores"]) == 1
    assert later["rules"][1]["scores"] == []


def test_missing_prices_do_not_settle_or_mutate_last_saved_state():
    cal, prices = fixture("2026-12-14")
    prior = lab.advance(lab.empty(), prices, at_close(cal, "2026-12-14"))
    saved = deepcopy(prior)
    prices["SPY"].loc["2026-12-15", "open"] = float("nan")
    with pytest.raises(ValueError, match="SPY"):
        lab.advance(prior, prices, at_close(cal, "2026-12-15"))
    assert prior == saved


def test_does_not_create_a_forecast_after_its_target_opens():
    cal, prices = fixture("2026-12-14")
    now = cal.session_open("2026-12-15") + pd.Timedelta(minutes=1)
    assert not lab.advance(lab.empty(), prices, now)["rules"]


def test_costs_and_two_forward_blocks_are_required():
    assert lab.return_at(100, 100, lab.COST) < 0
    record = lambda r: {"net": r, "stress": r-.003, "spy": .001,
                        "momentum": .002, "trade": True}
    good, bad = record(.009), record(-.009)
    n = lab.BLOCK
    assert lab.verdict("trial", [good] * (n*2-1)) == "trial"
    assert lab.verdict("trial", [good] * (n*2)) == "kept"
    assert lab.verdict("trial", [good]*n + [bad]*n) == "retired"
    assert lab.verdict("kept", [good]*(2*n) + [bad]*n) == "retired"
    assert lab.verdict("retired", [good]*(2*n)) == "retired"


def test_skipped_day_is_not_backfilled_but_pending_gets_settled():
    cal, prices = fixture("2026-12-15")
    old = lab.advance(lab.empty(), prices, at_close(cal, "2026-12-14"))
    new = lab.advance(old, prices, at_close(cal, "2026-12-16"))
    assert len(new["rules"]) == 2
    assert new["rules"][0]["scores"][0]["day"] == "2026-12-15"
    assert new["pending"]["target"] == "2026-12-17"


def test_cli_persists_report_and_does_not_reset_on_provider_failure(tmp_path, monkeypatch):
    import json
    import sys

    cal, prices = fixture("2026-12-14")
    state = tmp_path / "strategy-state.json"
    real_timestamp = pd.Timestamp

    class Clock:
        def now(self, tz):
            return at_close(cal, self.day)

        def __call__(self, *a, **kw):
            return real_timestamp(*a, **kw)

    # Leave pandas and the exchange calendar intact; only replace the CLI clock.
    from types import SimpleNamespace
    clock = Clock()
    clock.day = "2026-12-14"
    monkeypatch.setattr(lab, "pd", SimpleNamespace(Timestamp=clock))
    monkeypatch.setattr(sys, "argv", ["strategy_lab", "--state", str(state)])
    monkeypatch.setattr(lab.datastore, "yahoo_daily", lambda symbols, first: prices)
    lab.main()
    saved = state.read_bytes()
    assert json.loads(state.with_name("strategy-report.json").read_text())["counts"] == {
        "trial": 1, "kept": 0, "retired": 0,
    }

    def unavailable(symbols, first):
        raise RuntimeError("provider unavailable")

    monkeypatch.setattr(lab.datastore, "yahoo_daily", unavailable)
    lab.main()  # Same session: retries must not need fresh data.
    assert state.read_bytes() == saved
    clock.day = "2026-12-15"
    with pytest.raises(RuntimeError, match="provider unavailable"):
        lab.main()
    assert state.read_bytes() == saved


def test_every_rule_in_frozen_space_is_counted_in_trial_registry():
    # Każda z reguł laboratorium to osobna próba na danych spoza próby. Bez wpisu w rejestrze
    # Deflated Sharpe kolejnych badań liczyłby się od zbyt małej liczby prób (zwycięzca z przypadku).
    from market_monitor import proby
    entry = [e for e in proby.load() if e["id"] == lab.REGISTRY_ID]
    assert len(entry) == 1 and entry[0]["konfiguracje"] == len(lab.SPACE) == 405
    assert proby.liczba_prob() >= len(lab.SPACE)


def test_report_marks_kept_rules_as_candidates_not_admitted_strategies():
    out = lab.report(lab.empty())
    assert out["registry"] == {"id": lab.REGISTRY_ID, "trials": len(lab.SPACE)}
    assert "kandydat" in out["kept_means"] and "bramk" in out["kept_means"]
