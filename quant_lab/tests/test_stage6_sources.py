"""Etap 6 audytu: źródła informacji, trzy znaczniki czasu, oznaczanie niedostępności bez danych zastępczych.

Odpowiedzi API poniżej to przykłady formatu z dokumentacji dostawców (Hyperliquid: clearinghouseState,
metaAndAssetCtxs; SEC EDGAR Atom) — służą do sprawdzenia parserów, nie są danymi rynkowymi.
"""
import json
import sqlite3

import numpy as np
import pandas as pd
import pytest

from quant_lab import db, sources as SR

H = 3600
T0 = 1_797_800_400  # pełna godzina

CH_STATE = {
    "assetPositions": [
        {"position": {"coin": "ETH", "entryPx": "2986.3", "positionValue": "100.02765", "szi": "0.0335",
                      "unrealizedPnl": "-0.0134"}, "type": "oneWay"},
        {"position": {"coin": "BTC", "entryPx": "60000", "positionValue": "300.0", "szi": "-0.005",
                      "unrealizedPnl": "1.0"}, "type": "oneWay"}],
    "marginSummary": {"accountValue": "13109.482328", "totalMarginUsed": "4.967826", "totalNtlPos": "100.02765",
                      "totalRawUsd": "13009.454678"},
    "time": 1708622398623, "withdrawable": "13104.514502"}

META = [{"universe": [{"name": "BTC", "szDecimals": 5}, {"name": "ETH", "szDecimals": 4}]},
        [{"funding": "0.0000125", "openInterest": "1000.5", "markPx": "60000.0"},
         {"funding": "-0.00001", "openInterest": "20000", "markPx": "3000.0"}]]

LEADERBOARD = {"leaderboardRows": [
    {"ethAddress": "0xAAA0000000000000000000000000000000000001", "accountValue": "5000000",
     "windowPerformances": [["day", {"pnl": "10", "roi": "0.0", "vlm": "1"}],
                            ["month", {"pnl": "900000", "roi": "0.2", "vlm": "1"}]]},
    {"ethAddress": "0xBBB0000000000000000000000000000000000002", "accountValue": "2500000",
     "windowPerformances": [["month", {"pnl": "1200000", "roi": "0.5", "vlm": "1"}]]},
    {"ethAddress": "0xCCC0000000000000000000000000000000000003", "accountValue": "50000",  # za małe konto
     "windowPerformances": [["month", {"pnl": "5000000", "roi": "9.0", "vlm": "1"}]]}]}

ATOM_FEED = b"""<?xml version="1.0" encoding="ISO-8859-1" ?>
<feed xmlns="http://www.w3.org/2005/Atom">
<title>Latest Filings</title>
<entry><title>4 - Strategy Inc (0001050446) (Issuer)</title>
<link rel="alternate" type="text/html" href="https://www.sec.gov/Archives/edgar/data/1050446/000105044626000123/0001050446-26-000123-index.htm"/>
<updated>2026-12-18T16:05:12-05:00</updated></entry>
<entry><title>4 - Some Bank Corp (0000123456) (Issuer)</title>
<link rel="alternate" type="text/html" href="https://www.sec.gov/Archives/edgar/data/123456/000012345626000001/0000123456-26-000001-index.htm"/>
<updated>2026-12-18T16:06:00-05:00</updated></entry>
</feed>"""


@pytest.fixture()
def conn(tmp_path):
    c = db.connect(tmp_path / "s.sqlite")
    SR.ensure_schema(c)
    return c


def test_hyperliquid_parsers_follow_documented_format():
    m = {o.key: o.value for o in SR.parse_hl_meta(META, T0)}
    assert m["BTC:funding"] == pytest.approx(0.0000125) and m["BTC:oi_usd"] == pytest.approx(1000.5 * 60000)
    assert m["ETH:oi_usd"] == pytest.approx(60_000_000)
    t, pos = SR.parse_hl_positions(CH_STATE, "0xabc")
    assert t == 1708622398
    v = {o.key: o.value for o in pos}
    assert v["0xabc:ETH"] == pytest.approx(100.02765) and v["0xabc:BTC"] == pytest.approx(-300.0)
    assert v["0xabc:account_value"] == pytest.approx(13109.482328)
    with pytest.raises(ValueError):
        SR.parse_hl_meta({"unexpected": 1}, T0)


def test_leaderboard_selection_and_aggregation():
    ld = SR.parse_hl_leaderboard(LEADERBOARD, top=5, min_account=1e6)
    assert [x["address"][:5] for x in ld] == ["0xbbb", "0xaaa"]  # sortowanie po zysku miesiąca, małe konto pominięte
    pos = [SR.Obs("a:BTC", T0, 1000.0), SR.Obs("b:BTC", T0, -500.0), SR.Obs("a:ETH", T0, 200.0),
           SR.Obs("a:account_value", T0, 1e6)]
    agg = {o.key: o for o in SR.aggregate_leaders(pos)}
    assert agg["agg:BTC"].value == pytest.approx(500 / 1500) and agg["agg:BTC"].payload["accounts"] == 2
    assert agg["agg:ETH"].value == pytest.approx(1.0) and "agg:account_value" not in agg


def _fake_net(blocked=(), payloads=None):
    payloads = payloads or {}

    def get(url, headers=None):
        for h in blocked:
            if h in url:
                raise SR.SourceUnavailable("host niedozwolony przez ustawienia sieci środowiska")
        for k, v in payloads.items():
            if k in url:
                return v if isinstance(v, bytes) else json.dumps(v).encode()
        raise SR.SourceUnavailable(f"brak odpowiedzi testowej dla {url}")

    def post(url, body):
        for h in blocked:
            if h in url:
                raise SR.SourceUnavailable("host niedozwolony przez ustawienia sieci środowiska")
        if body["type"] == "metaAndAssetCtxs":
            return META
        if body["type"] == "clearinghouseState":
            return {**CH_STATE, "time": T0 * 1000}
        raise AssertionError(body)
    return get, post


def test_blocked_source_is_marked_unavailable_and_never_substituted(conn, monkeypatch):
    monkeypatch.delenv("QUANT_LAB_SEC_UA", raising=False)
    get, post = _fake_net(blocked=("hyperliquid", "llama.fi"), payloads={"finance.yahoo.com": {"chart": {"result": [
        {"timestamp": [T0 - 86400], "indicators": {"quote": [{"close": [50.0], "volume": [1000]}]}}]}}})
    r = SR.collect(conn, get, post, now=T0, force=True)
    for name in ("hyperliquid_market", "hyperliquid_leaders", "stablecoin_supply", "stablecoin_supply_history",
                 "sec_form4", "sec_13f", "etf_creations", "onchain_whales"):
        assert r[name]["status"] == "unavailable", name
        assert conn.execute("SELECT COUNT(*) FROM source_obs WHERE source=?", (name,)).fetchone()[0] == 0
    assert "QUANT_LAB_SEC_UA" in r["sec_form4"]["reason"]
    assert r["etf_dollar_volume"]["status"] == "ok"  # błąd innych źródeł nie zatrzymuje pozostałych
    st = {s["source"]: s for s in SR.status(conn)}
    assert st["hyperliquid_market"]["status"] == "unavailable" and "sieci" in st["hyperliquid_market"]["reason"]
    assert st["etf_dollar_volume"]["observations"] == 6  # 6 ETF × 1 dzień


def test_format_change_is_reported_not_guessed(conn):
    get, post = _fake_net(payloads={"leaderboard": {"rows": []}})
    r = SR.collect(conn, get, post, now=T0, force=True, only=["hyperliquid_leaders"])
    assert r["hyperliquid_leaders"]["status"] == "format_error"
    assert conn.execute("SELECT COUNT(*) FROM source_obs").fetchone()[0] == 0


def test_copy_trading_collection_and_signal(conn):
    get, post = _fake_net(payloads={"leaderboard": LEADERBOARD})
    r = SR.collect(conn, get, post, now=T0 + 120, force=True, only=["hyperliquid_leaders", "hyperliquid_market"])
    assert r["hyperliquid_leaders"]["status"] == "ok"
    row = conn.execute("SELECT published_ts, available_ts, fetched_ts, value FROM source_obs WHERE key='agg:BTC'"
                       ).fetchone()
    assert row[1] == row[2] == T0 + 120  # pobranie na żywo: dostępne od chwili pobrania
    idx = pd.Index(np.arange(T0 - 3 * H, T0 + 12 * H, H))
    sig = SR.copy_signal(conn, idx, ["BTC", "ETH", "SOL"], max_age_h=6)
    assert sig.loc[: T0 - H].isna().all().all()  # przed pobraniem brak wiedzy — także dla świecy T0 − 1h
    assert sig.loc[T0 + H, "BTC"] == pytest.approx(-1.0)  # obaj liderzy krótko BTC (pozycja z przykładu)
    assert sig.loc[T0 + H, "ETH"] == pytest.approx(1.0)
    assert sig.loc[T0 + 8 * H].isna().all()  # obserwacja starsza niż 6 h nie jest przedłużana
    assert sig["SOL"].isna().all()


def test_available_time_governs_decisions_not_publication_time(conn):
    """Informacja opublikowana o T0, ale pobrana 5 h później, nie może wpłynąć na decyzje sprzed pobrania."""
    SR.store(conn, "stablecoin_supply", [SR.Obs("total:supply_usd", T0, 100.0)], fetched_ts=T0 + 5 * H)
    conn.commit()
    assert SR.as_of(conn, "stablecoin_supply", T0 + 4 * H).empty
    assert len(SR.as_of(conn, "stablecoin_supply", T0 + 5 * H)) == 1
    s = SR.series(conn, "stablecoin_supply", "total:supply_usd", pd.Index(np.arange(T0, T0 + 8 * H, H)))
    # konwencja projektu: świeca t jest decydowana na zamknięciu t + 1h → informacja pobrana o T0 + 5h służy
    # najwcześniej świecy T0 + 4h (decyzja o T0 + 5h)
    assert s.loc[: T0 + 3 * H].isna().all() and s.loc[T0 + 4 * H] == 100.0


def test_backfilled_daily_history_available_after_day_end(conn):
    hist = [{"date": str(T0 - k * 86400 - T0 % 86400), "totalCirculatingUSD": {"peggedUSD": 100e9 + k * 1e9}}
            for k in range(20, -1, -1)]
    get, post = _fake_net(payloads={"stablecoincharts": hist})
    SR.collect(conn, get, post, now=T0, force=True, only=["stablecoin_supply_history"])
    rows = conn.execute("SELECT published_ts, available_ts FROM source_obs").fetchall()
    assert all(a == p + 86400 for p, a in rows)
    idx = pd.Index(np.arange(T0 - 5 * 86400, T0, H))
    flow = SR.stablecoin_flow(conn, idx, days=7)
    assert flow.dropna().lt(0).all()  # podaż w przykładzie maleje z dnia na dzień
    day = T0 - T0 % 86400  # dzień bieżący (k = 0): jego wartość nie może być znana przed końcem dnia
    known = SR.as_of(conn, "stablecoin_supply_history", T0)
    assert day not in set(known["published_ts"]) and (day - 86400) in set(known["published_ts"])


def test_sec_requires_declared_user_agent_and_parses_filings(conn, monkeypatch):
    get, post = _fake_net(payloads={"type=4": ATOM_FEED, "type=13F-HR": ATOM_FEED})
    monkeypatch.delenv("QUANT_LAB_SEC_UA", raising=False)
    assert SR.collect(conn, get, post, now=T0, force=True, only=["sec_form4"])["sec_form4"]["status"] == "unavailable"
    monkeypatch.setenv("QUANT_LAB_SEC_UA", "Projekt Badawczy kontakt@example.org")
    seen = {}

    def get2(url, headers=None):
        seen["ua"] = (headers or {}).get("User-Agent")
        return get(url, headers)
    r = SR.collect(conn, get2, post, now=T0, force=True, only=["sec_form4", "sec_13f"])
    assert seen["ua"] == "Projekt Badawczy kontakt@example.org"
    assert r["sec_form4"]["new"] == 1  # tylko spółka z listy obserwowanych
    assert r["sec_13f"]["new"] == 2
    key, pub, avail, pl = conn.execute("SELECT key, published_ts, available_ts, payload FROM source_obs "
                                       "WHERE source='sec_form4'").fetchone()
    assert key == "4:0001050446:0001050446-26-000123:Issuer"
    assert pub == int(pd.Timestamp("2026-12-18T21:05:12Z").timestamp()) and avail == T0
    assert json.loads(pl)["company"] == "Strategy Inc"


def test_minimum_interval_and_append_only(conn):
    get, post = _fake_net(payloads={"leaderboard": LEADERBOARD})
    SR.collect(conn, get, post, now=T0, only=["hyperliquid_market"])
    r = SR.collect(conn, get, post, now=T0 + 600, only=["hyperliquid_market"])
    assert r["hyperliquid_market"]["status"] == "skipped"
    r = SR.collect(conn, get, post, now=T0 + 3600, only=["hyperliquid_market"])
    assert r["hyperliquid_market"]["status"] == "ok"
    for sql in ("UPDATE source_obs SET value=0", "DELETE FROM source_obs", "DELETE FROM source_checks",
                "UPDATE source_checks SET status='ok'"):
        with pytest.raises(sqlite3.DatabaseError):
            conn.execute(sql)
        conn.rollback()


def test_components_include_copy_signal_only_when_data_exists(conn):
    from quant_lab import live_signals
    idx = pd.Index(np.arange(T0 - 5 * H, T0 + 5 * H, H))
    opp, crash = live_signals.components(conn, idx, ["BTC", "ETH"])
    assert "hl_smart_money" not in opp and "stablecoin_outflow" not in crash  # brak danych → brak składnika
    get, post = _fake_net(payloads={"leaderboard": LEADERBOARD})
    SR.collect(conn, get, post, now=T0, force=True, only=["hyperliquid_leaders"])
    opp, _ = live_signals.components(conn, idx, ["BTC", "ETH"])
    hl = opp["hl_smart_money"]
    # pobrane dokładnie o T0 → znane przy decyzji o T0, czyli na zamknięciu świecy T0 − 1h
    assert hl.loc[: T0 - 2 * H].isna().all().all()
    assert hl.loc[T0 - H, "BTC"] < 0.5 < hl.loc[T0 - H, "ETH"]  # liderzy krótko BTC, długo ETH


def test_hl_copy_strategy_follows_leaders_and_is_cash_without_data():
    from quant_lab import context, strategies as S
    from quant_lab.tests.fixtures import synthetic_panel
    panel = synthetic_panel(300, seed=3)
    idx = panel["close"].index
    hl = pd.DataFrame(np.nan, index=idx, columns=panel["close"].columns)
    hl.loc[idx[200]:, "ETH"] = 0.95   # liderzy mocno długo ETH od świecy 200
    hl.loc[idx[200]:, "BTC"] = 0.05   # i krótko BTC
    ctx = context.build(panel, live=({"hl_smart_money": hl}, {}))
    w = S.SIGNALS["hl_copy"](ctx, {"min_score": 0.7, "top_k": 3, "rebalance": 1})
    assert (w.iloc[:200].abs().sum(axis=1) == 0).all()          # bez danych: gotówka
    assert w.iloc[-1]["ETH"] == pytest.approx(1.0) and w.iloc[-1]["BTC"] == 0.0
    empty = context.build(panel)
    assert S.SIGNALS["hl_copy"](empty, {}).abs().sum().sum() == 0


def test_available_never_before_publication_when_fetch_takes_time(conn):
    """B14: odpowiedź serwera ze znacznikiem późniejszym niż początek zbierania (zbieranie 20 kont trwa ~12 s)
    nie może być „dostępna” przed własną publikacją."""
    get, post0 = _fake_net(payloads={"leaderboard": LEADERBOARD})

    def post(url, body):
        r = post0(url, body)
        if body["type"] == "clearinghouseState":
            r = {**r, "time": (T0 + 13) * 1000}   # serwer odpowiada 13 s po rozpoczęciu zbierania
        return r
    SR.collect(conn, get, post, now=T0, force=True, only=["hyperliquid_leaders"])
    bad = conn.execute("SELECT COUNT(*) FROM source_obs WHERE available_ts < published_ts").fetchone()[0]
    assert bad == 0
