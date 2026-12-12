"""Warstwa danych bez sieci: źródła podstawione funkcjami, baza w katalogu tymczasowym."""
import numpy as np
import pandas as pd
import pytest

from market_monitor import datastore as ds

STOOQ_CSV = """Date,Open,High,Low,Close,Volume
2026-12-01,100,102,99,101,1000
2026-12-02,101,103,100,102,1200
2026-12-03,102,104,101,103,900
"""
CHALLENGE = ('<!DOCTYPE html><html><head><meta charset="utf-8"></head><body><noscript>This site requires '
             'JavaScript to verify your browser.</noscript></body></html>')


def frame(days, close=None, adj_factor=1.0, start_close=100.0):
    idx = pd.bdate_range("2026-01-05", periods=days)
    c = np.array(close if close is not None else start_close + np.arange(days) * 0.5, dtype=float)
    return pd.DataFrame({"open": c - 0.2, "high": c + 1.0, "low": c - 1.0, "close": c,
                         "adj_close": c * adj_factor, "volume": 1000.0}, index=idx)


@pytest.fixture
def conn(tmp_path):
    c = ds.connect(tmp_path / "cache.db")
    yield c
    c.close()


# ---------------- źródła

def test_stooq_symbol_mapping():
    assert ds.stooq_symbol("PKO.WA") == "pko"
    assert ds.stooq_symbol("AAPL") == "aapl.us"
    assert ds.stooq_symbol("PLN=X") is None


def test_parse_stooq_csv():
    f = ds.parse_stooq_csv(STOOQ_CSV)
    assert list(f.columns) == ["open", "high", "low", "close", "adj_close", "volume", "split"]
    assert len(f) == 3 and f["close"].iloc[-1] == 103 and (f["adj_close"] == f["close"]).all()


def test_stooq_challenge_page_is_data_error():
    with pytest.raises(ds.DataError, match="weryfikacji"):
        ds.parse_stooq_csv(CHALLENGE)
    with pytest.raises(ds.DataError):
        ds.stooq_daily("PKO.WA", "2026-01-01", get=lambda url: CHALLENGE)


def test_stooq_daily_uses_url_and_filters_start():
    seen = []
    f = ds.stooq_daily("PKO.WA", "2026-12-02", get=lambda url: seen.append(url) or STOOQ_CSV)
    assert "s=pko" in seen[0] and len(f) == 2


# ---------------- aktualizacja

def test_full_then_incremental_update(conn):
    full = frame(30)
    calls = []

    def yahoo(syms, start):
        calls.append((tuple(syms), start))
        return {s: full[full.index >= pd.Timestamp(start)] for s in syms}

    rep = ds.update_daily(conn, ["AAA"], start="2026-01-01", yahoo=yahoo, stooq=None)
    assert rep.full == ["AAA"] and rep.updated["AAA"] == 30
    more = frame(35)
    rep2 = ds.update_daily(conn, ["AAA"], yahoo=lambda syms, start: {s: more[more.index >= pd.Timestamp(start)] for s in syms},
                           stooq=None)
    assert rep2.full == []
    assert len(ds.load(conn, ["AAA"])["AAA"]) == 35


def test_dividend_adjustment_change_forces_full_refetch(conn):
    ds.update_daily(conn, ["AAA"], start="2026-01-01", yahoo=lambda s, st: {"AAA": frame(30)}, stooq=None)
    adjusted = frame(32, adj_factor=0.98)          # nowa dywidenda: cała historia przeliczona
    calls = []

    def yahoo(syms, start):
        calls.append(start)
        return {"AAA": adjusted[adjusted.index >= pd.Timestamp(start)]}

    rep = ds.update_daily(conn, ["AAA"], start="2026-01-01", yahoo=yahoo, stooq=None)
    assert rep.full == ["AAA"] and calls[-1] == "2026-01-01"
    out = ds.load(conn, ["AAA"], adjusted=True)["AAA"]
    assert len(out) == 32 and out["close"].iloc[0] == pytest.approx(100 * 0.98)


def test_raw_price_change_on_overlap_forces_full_refetch(conn):
    ds.update_daily(conn, ["AAA"], start="2026-01-01", yahoo=lambda s, st: {"AAA": frame(30)}, stooq=None)
    split = frame(31, start_close=50.0)            # Yahoo przeliczyło historię po splicie 2:1
    rep = ds.update_daily(conn, ["AAA"], start="2026-01-01",
                          yahoo=lambda syms, st: {"AAA": split[split.index >= pd.Timestamp(st)]}, stooq=None)
    assert rep.full == ["AAA"]
    assert ds.load(conn, ["AAA"], adjusted=False)["AAA"]["close"].iloc[0] == pytest.approx(50.0)


def test_fallback_to_stooq_when_yahoo_empty(conn):
    rep = ds.update_daily(conn, ["PKO.WA"], yahoo=lambda s, st: {}, stooq=lambda s, st: ds.parse_stooq_csv(STOOQ_CSV))
    assert rep.fallback == ["PKO.WA"]
    row = conn.execute("SELECT DISTINCT source FROM daily WHERE symbol='PKO.WA'").fetchone()
    assert row["source"] == "stooq"


def test_both_sources_fail_is_reported(conn):
    def bad_stooq(sym, start):
        raise ds.DataError("Stooq zwrócił stronę weryfikacji przeglądarki zamiast danych")

    rep = ds.update_daily(conn, ["PKO.WA"], yahoo=lambda s, st: {}, stooq=bad_stooq)
    assert "PKO.WA" in rep.failed and "weryfikacji" in rep.failed["PKO.WA"]
    assert ds.load(conn, ["PKO.WA"]) == {}
    log = conn.execute("SELECT status FROM fetch_log WHERE symbol='PKO.WA'").fetchone()
    assert log["status"] == "błąd"


def test_yahoo_exception_does_not_crash(conn):
    def boom(syms, start):
        raise ConnectionError("sieć")

    rep = ds.update_daily(conn, ["AAA"], yahoo=boom, stooq=None)
    assert "AAA" in rep.failed


def test_stooq_series_not_spliced_with_yahoo(conn):
    ds.update_daily(conn, ["PKO.WA"], yahoo=lambda s, st: {}, stooq=lambda s, st: ds.parse_stooq_csv(STOOQ_CSV))
    y = frame(40)
    y.index = pd.bdate_range(end="2026-12-07", periods=40)
    rep = ds.update_daily(conn, ["PKO.WA"], start="2026-01-01",
                          yahoo=lambda syms, st: {"PKO.WA": y[y.index >= pd.Timestamp(st)]}, stooq=None)
    assert rep.full == ["PKO.WA"]
    assert {r["source"] for r in conn.execute("SELECT source FROM daily WHERE symbol='PKO.WA'")} == {"yahoo"}


def test_load_adjusted_scales_ohlc(conn):
    f = frame(5, adj_factor=0.5)
    ds.update_daily(conn, ["AAA"], yahoo=lambda s, st: {"AAA": f}, stooq=None)
    adj = ds.load(conn, ["AAA"], adjusted=True)["AAA"]
    raw = ds.load(conn, ["AAA"], adjusted=False)["AAA"]
    assert adj["high"].iloc[0] == pytest.approx(raw["high"].iloc[0] * 0.5)
    assert list(adj.columns) == ["open", "high", "low", "close", "volume"]


# ---------------- jakość

def test_clean_series_has_no_errors():
    f = frame(300)
    cal = f.index
    assert [i for i in ds.check_daily(f, "AAA", cal) if i.severity == ds.ERROR] == []


def test_bad_bar_recent_is_error_old_is_warning():
    f = frame(400)
    f.iloc[-3, f.columns.get_loc("high")] = f["close"].iloc[-3] - 5      # maksimum pod zamknięciem
    f.iloc[5, f.columns.get_loc("low")] = -1.0
    issues = ds.check_daily(f, "AAA")
    bad = [i for i in issues if i.kind == "zła świeca"]
    assert {i.severity for i in bad} == {ds.ERROR, ds.WARNING}


def test_unadjusted_split_detected():
    c = np.r_[np.full(100, 200.0), np.full(100, 100.0)]
    issues = ds.check_daily(frame(200, close=c), "AAA")
    assert any(i.kind == "split?" and i.severity == ds.ERROR for i in issues)


def test_big_non_split_jump_is_only_warning():
    c = np.r_[np.full(100, 100.0), np.full(100, 237.0)]
    issues = ds.check_daily(frame(200, close=c), "AAA")
    assert [i.kind for i in issues if i.severity == ds.ERROR] == []
    assert any(i.kind == "duży skok" for i in issues)


def test_missing_latest_session_is_error():
    f = frame(100)
    cal = f.index
    issues = ds.check_daily(f.iloc[:-1], "AAA", cal)
    assert any(i.kind == "dziura" and i.severity == ds.ERROR for i in issues)


def test_many_recent_gaps_error_few_warning():
    f = frame(300)
    cal = f.index
    few = f.drop(f.index[[-50, -80]])
    many = f.drop(f.index[[-20, -30, -40, -50, -60]])
    assert not any(i.severity == ds.ERROR for i in ds.check_daily(few, "AAA", cal))
    assert any(i.kind == "dziura" and i.severity == ds.ERROR for i in ds.check_daily(many, "AAA", cal))


def test_empty_is_error():
    assert ds.check_daily(pd.DataFrame(), "AAA")[0].severity == ds.ERROR


def test_market_calendar_and_screen_drop_bad_symbol(conn):
    good = {s: frame(120) for s in ("AAA", "BBB", "CCC")}
    bad = frame(120)
    bad.iloc[-1, bad.columns.get_loc("close")] = np.nan
    data = dict(good, DDD=bad.dropna(subset=["close"]), **{"PLN=X": frame(120)})
    cal = ds.market_calendar(data, "US")
    assert len(cal) == 120
    ok, issues = ds.screen(data, conn)
    assert "DDD" not in ok and set(good) <= set(ok) and "PLN=X" in ok
    assert conn.execute("SELECT COUNT(*) FROM data_issues WHERE symbol='DDD'").fetchone()[0] >= 1


def test_intraday_gaps_and_bad_bars():
    idx = pd.date_range("2026-12-08T14:30Z", periods=12, freq="5min")
    df = pd.DataFrame({"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.5, "volume": 1.0}, index=idx)
    assert ds.check_intraday(df, "AAA") == []
    holes = df.drop(idx[[3, 4, 5]])
    assert ds.check_intraday(holes, "AAA")[0].severity == ds.ERROR
    broken = df.copy()
    broken.iloc[2, broken.columns.get_loc("low")] = 102.0
    assert any(i.kind == "zła świeca" for i in ds.check_intraday(broken, "AAA"))


def test_intraday_store_roundtrip(conn):
    idx = pd.date_range("2026-12-08T14:30Z", periods=3, freq="60min")
    df = pd.DataFrame({"open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5, "volume": 10.0}, index=idx)
    n = ds.update_intraday(conn, ["AAA", "BBB"], "60m", fetch=lambda s, i, p: {"AAA": df})
    assert n == {"AAA": 3}
    assert len(ds.load_intraday(conn, "AAA", "60m")) == 3
    assert conn.execute("SELECT status FROM fetch_log WHERE symbol='BBB'").fetchone()["status"] == "błąd"


def test_real_price_scale_undoes_split_and_dividend_adjustment(conn):
    # split 4:1 trzeciego dnia; ceny Yahoo już podzielone przez 4 przed splitem
    idx = pd.bdate_range("2026-01-05", periods=4)
    f = pd.DataFrame({"open": 25.0, "high": 26.0, "low": 24.0, "close": 25.0,
                      "adj_close": [24.5, 24.5, 25.0, 25.0], "volume": 1.0, "split": [0, 0, 4.0, 0]}, index=idx)
    ds.update_daily(conn, ["AAA"], yahoo=lambda s, st: {"AAA": f}, stooq=None)
    raw = ds.load(conn, ["AAA"], adjusted=False, with_scale=True)["AAA"]
    assert list(raw["scale"]) == [4.0, 4.0, 1.0, 1.0]          # przed splitem notowano po 100 USD
    adj = ds.load(conn, ["AAA"], adjusted=True, with_scale=True)["AAA"]
    real_first = adj["close"].iloc[0] * adj["scale"].iloc[0]
    assert real_first == pytest.approx(100.0)


def test_intraday_period_stays_inside_yahoo_limit(conn):
    """Yahoo przyjmuje 60m tylko dla zakresu krótszego niż 730 dni."""
    asked = {}
    for interval in ("60m", "5m"):
        ds.update_intraday(conn, ["AAA"], interval, fetch=lambda s, i, p: asked.setdefault(i, p) and {})
    assert int(asked["60m"].rstrip("d")) < 730
    assert int(asked["5m"].rstrip("d")) <= 60


def test_yahoo_intraday_asks_by_start_date_not_period(monkeypatch):
    """Przy `period` yfinance liczy od debiutu młodej spółki (ZAB.WA, 8.12.2026: 782 dni) i Yahoo odrzuca zapytanie."""
    from market_monitor import data
    seen = {}

    def fake(symbols, interval="5m", period="1d", start=None, end=None):
        seen.update(period=period, start=start)
        return pd.DataFrame()
    monkeypatch.setattr(data, "fetch_bars", fake)
    ds.yahoo_intraday(["ZAB.WA"], "60m", "729d")
    assert seen["start"] is not None and seen["period"] == "1d"
    age = pd.Timestamp.now(tz="UTC").normalize() - pd.Timestamp(seen["start"], tz="UTC")
    assert 727 <= age.days <= 728                        # z zapasem: start o północy UTC
    ds.yahoo_intraday(["ZAB.WA"], "5m", "60d")
    assert (pd.Timestamp.now(tz="UTC") - pd.Timestamp(seen["start"], tz="UTC")).days < 60


def test_unfinished_last_bar_change_is_not_a_split(conn):
    """Świeca zapisana w trakcie sesji zmienia się po zamknięciu — to nie split (8.12: 21 spółek GPW pobranych od nowa)."""
    partial = frame(30)
    partial.iloc[-1, partial.columns.get_loc("close")] *= 0.97       # kurs w trakcie sesji
    partial.iloc[-1, partial.columns.get_loc("adj_close")] *= 0.97
    ds.update_daily(conn, ["AAA"], start="2026-01-01", yahoo=lambda s, st: {"AAA": partial}, stooq=None)
    final = frame(30)                                                 # ta sama sesja po zamknięciu
    rep = ds.update_daily(conn, ["AAA"], start="2026-01-01",
                          yahoo=lambda s, st: {"AAA": final[final.index >= pd.Timestamp(st)]}, stooq=None)
    assert rep.full == []
    assert ds.load(conn, ["AAA"], adjusted=False)["AAA"]["close"].iloc[-1] == pytest.approx(final["close"].iloc[-1])
    split = frame(31, start_close=50.0)                               # prawdziwy split nadal wykrywany
    rep = ds.update_daily(conn, ["AAA"], start="2026-01-01",
                          yahoo=lambda s, st: {"AAA": split[split.index >= pd.Timestamp(st)]}, stooq=None)
    assert rep.full == ["AAA"]
