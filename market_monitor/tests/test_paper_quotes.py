import pandas as pd
import pytest

from market_monitor import paper_quotes as q

DAY = pd.Timestamp("2026-12-15")
SYMS = ("SPY", "XLK")
GOOD = {s: pd.DataFrame({"open": [100.], "high": [103.], "low": [98.], "close": [102.]},
                        index=[DAY]) for s in SYMS}


def test_incomplete_primary_uses_whole_backup():
    calls = []
    def backup(symbols, days):
        calls.append((symbols, days))
        return GOOD
    actual, source = q.choose(SYMS, (DAY,), lambda *x: {"SPY": GOOD["SPY"]}, backup)
    assert source == "Massive" and actual is GOOD and len(calls) == 1


def test_complete_primary_never_calls_backup():
    def backup(*a):
        pytest.fail("Niepotrzebny fallback")
    assert q.choose(SYMS, (DAY,), lambda *x: GOOD, backup)[1] == "Yahoo"


def test_provider_limit_and_missing_secret_fail_closed():
    def limit(*a):
        raise RuntimeError("private response: 429")
    with pytest.raises(q.Unavailable, match="limit 429.*brak klucza") as err:
        q.choose(SYMS, (DAY,), limit, None)
    assert "private response" not in str(err.value)


def test_massive_parses_grouped_days_and_paces_requests():
    days = (DAY-pd.Timedelta(days=1), DAY)
    requests = []
    pauses = []
    def get(day, key):
        requests.append(day)
        return {"status":"OK", "results":[dict(T=s,o=100,h=103,l=98,c=102,t=day.tz_localize(
            "America/New_York").value//1_000_000) for s in SYMS]}
    result = q.massive_daily(SYMS, days, "secret", request=get, pause=pauses.append)
    assert list(result["SPY"].index) == list(days)
    assert requests == list(reversed(days))
    assert pauses == [13]


def test_wrong_day_or_conflicting_ohlc_is_not_sample():
    with pytest.raises(q.Unavailable, match="innej sesji"):
        q.massive_daily(SYMS, (DAY,), "secret", request=lambda *x: {
            "status":"OK","results":[dict(T="SPY",o=100,h=103,l=98,c=102,t=0)]})
    bad = {s: f.assign(close=200) for s,f in GOOD.items()}
    with pytest.raises(q.Unavailable, match="obu źródeł"):
        q.choose(SYMS, (DAY,), lambda *x: bad, lambda *x: bad)


def test_http_limit_switches_to_backup():
    from urllib.error import HTTPError
    def limited(*_):
        raise HTTPError("https://example.invalid", 429, "rate limited", {}, None)
    assert q.choose(SYMS, (DAY,), limited, lambda *_: GOOD)[1] == "Massive"
