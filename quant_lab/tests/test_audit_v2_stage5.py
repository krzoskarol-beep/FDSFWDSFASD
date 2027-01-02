"""AUDIT V2, etap 5: data zdarzenia ≠ data publikacji (pkt 20) i ranking inwestorów (pkt 21).

Dane w testach to fikstury o strukturze odpowiedzi API — sprawdzają mechanikę, nie są dowodem wyników.
"""
import json
import sqlite3

import pytest

from quant_lab import db, investor_rank as ir, sources
from quant_lab.sources import Obs, SourceUnavailable

DAY = 86400
FORM4 = b"""<?xml version="1.0"?>
<ownershipDocument>
  <periodOfReport>2026-12-16</periodOfReport>
  <nonDerivativeTable>
    <nonDerivativeTransaction><transactionDate><value>2026-12-16</value></transactionDate></nonDerivativeTransaction>
    <nonDerivativeTransaction><transactionDate><value>2026-12-15</value></transactionDate></nonDerivativeTransaction>
  </nonDerivativeTable>
</ownershipDocument>"""
F13 = b"""<?xml version="1.0"?><edgarSubmission xmlns="http://www.sec.gov/edgar/thirteenffiler">
<formData><coverPage><reportCalendarOrQuarter>09-30-2026</reportCalendarOrQuarter></coverPage></formData>
<headerData><filerInfo><periodOfReport>09-30-2026</periodOfReport></filerInfo></headerData></edgarSubmission>"""


@pytest.fixture
def conn(tmp_path):
    c = db.connect(tmp_path / "s.sqlite")
    sources.ensure_schema(c)
    yield c
    c.close()


def _ts(s):
    from datetime import datetime, timezone
    return int(datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())


def test_form4_and_13f_event_dates_parsed_from_documents():
    f4 = sources.parse_form4_xml(FORM4)
    assert f4["event_ts"] == _ts("2026-12-15") and f4["period_of_report"] == _ts("2026-12-16")
    assert f4["transaction_dates"] == [_ts("2026-12-15"), _ts("2026-12-16")]
    assert sources.parse_13f_primary(F13)["event_ts"] == _ts("2026-09-30")


def test_event_date_never_makes_information_available_earlier(conn):
    filed = _ts("2026-12-18") + 22 * 3600
    o = Obs("4:0001050446:acc:Issuer", filed, None, {"form": "4", "url": "https://x/1/acc-index.htm"})

    def get(url, headers=None):
        if url.endswith("index.json"):
            return json.dumps({"directory": {"item": [{"name": "acc-index.htm"}, {"name": "wf-form4.xml"}]}})
        if url.endswith("wf-form4.xml"):
            return FORM4
        raise AssertionError(url)
    sources.edgar_event_dates(get, [o], {})
    sources.store(conn, "sec_form4", [o], fetched_ts=filed + 600)
    ev, pub, av = conn.execute("SELECT event_ts, published_ts, available_ts FROM source_obs").fetchone()
    assert ev == _ts("2026-12-15") and pub == filed and av == filed + 600
    # w chwili transakcji (i aż do pobrania zgłoszenia) informacja nie jest dostępna
    assert sources.as_of(conn, "sec_form4", _ts("2026-12-16")).empty
    assert sources.as_of(conn, "sec_form4", filed + 599).empty
    assert len(sources.as_of(conn, "sec_form4", filed + 600)) == 1
    rep = sources.timing_report(conn).set_index("source")
    assert rep.at["sec_form4", "median_publication_lag_h"] == pytest.approx((filed - _ts("2026-12-15")) / 3600)


def test_unreadable_document_leaves_event_unknown_not_publication(conn):
    o = Obs("4:1:a:Issuer", 1_800_000_000, None, {"form": "4", "url": "https://x/1/a-index.htm"})

    def get(url, headers=None):
        raise SourceUnavailable("HTTP 403")
    sources.edgar_event_dates(get, [o], {})
    sources.store(conn, "sec_form4", [o], fetched_ts=1_800_000_100)
    sources.store(conn, "hyperliquid_market", [Obs("BTC:mark", 1_800_000_000, 1.0)], 1_800_000_000)
    rows = dict(conn.execute("SELECT source, event_ts FROM source_obs").fetchall())
    assert rows["sec_form4"] is None                      # dokument: nieznana — nie zgadujemy
    assert rows["hyperliquid_market"] == 1_800_000_000     # migawka: zdarzenie = publikacja
    rep = sources.timing_report(conn).set_index("source")
    assert rep.at["sec_form4", "event_unknown_share"] == 1.0


def test_event_column_migrates_old_database(tmp_path):
    c = sqlite3.connect(tmp_path / "old.sqlite")
    c.execute("CREATE TABLE source_obs(source TEXT NOT NULL, key TEXT NOT NULL, published_ts INTEGER NOT NULL, "
              "available_ts INTEGER NOT NULL, fetched_ts INTEGER NOT NULL, value REAL, payload TEXT, payload_sha TEXT, "
              "PRIMARY KEY(source, key, published_ts))")
    c.execute("INSERT INTO source_obs VALUES('s','k',1,1,1,1.0,NULL,NULL)")
    c.commit()
    sources.ensure_schema(c)
    assert c.execute("SELECT event_ts FROM source_obs").fetchone()[0] is None
    sources.store(c, "hyperliquid_market", [Obs("x", 5, 2.0)], 5)
    assert c.execute("SELECT event_ts FROM source_obs WHERE key='x'").fetchone()[0] == 5


def test_kraken_liquidations_sample_reports_coverage_window():
    h = {"history": [
        {"time": "2026-12-22T00:33:08.675227083Z", "price": 45000, "size": 0.5, "type": "liquidation"},
        {"time": "2026-12-22T00:30:00.000000000Z", "price": 45100, "size": 1.0, "type": "fill"},
        {"time": "2026-12-22T00:28:08.100Z", "price": 45200, "size": 0.2, "type": "liquidation"}]}
    (o,) = sources.parse_kraken_history(h, "BTC")
    assert o.value == 2 and o.payload["window_s"] == 300 and o.payload["trades"] == 3
    assert o.payload["liq_notional_usd"] == pytest.approx(45000 * 0.5 + 45200 * 0.2)
    with pytest.raises(ValueError):
        sources.parse_kraken_history({"result": "error"}, "BTC")


def test_politicians_source_is_explicitly_unavailable(conn):
    r = sources.collect(conn, only=["us_politicians"], force=True)
    assert r["us_politicians"]["status"] == "unavailable" and "STOCK Act" in r["us_politicians"]["reason"]


# ------------------------------------------------------------------ pkt 21: ranking inwestorów
H = 3600 * 1000
T0 = 1_790_000_000_000 // H * H


def _candles(coin_prices):
    return {c: {T0 + i * H: p for i, p in enumerate(ps)} for c, ps in coin_prices.items()}


def test_copy_delay_groups_partial_fills_and_handles_shorts():
    up = [100 + i for i in range(30)]                                 # +1/h
    fills = [{"coin": "BTC", "px": "100", "sz": "1", "time": T0 + 5, "dir": "Open Long"},
             {"coin": "BTC", "px": "100", "sz": "3", "time": T0 + 9, "dir": "Open Long"},   # to samo zlecenie
             {"coin": "BTC", "px": "112", "sz": "1", "time": T0 + 12 * H, "dir": "Open Short"},
             {"coin": "BTC", "px": "120", "sz": "1", "time": T0 + 20 * H, "dir": "Close Long"}]
    r = ir.copy_delay(fills, _candles({"BTC": up}), delay_h=1, hold_h=10)
    assert r["copy_n"] == 2                                          # 2 decyzje, nie 3 wykonania
    long_lead, long_copy = (110 / 100 - 1) * 1e4, (110 / 101 - 1) * 1e4
    short_lead, short_copy = -(122 / 112 - 1) * 1e4, -(122 / 113 - 1) * 1e4
    assert r["leader_24h_bps"] == pytest.approx((long_lead + short_lead) / 2)
    assert r["copy_24h_bps"] == pytest.approx((long_copy + short_copy) / 2)
    assert r["delay_cost_bps"] == pytest.approx(r["leader_24h_bps"] - r["copy_24h_bps"])


def test_drawdown_from_pnl_not_account_value_and_judge_reasons():
    hist = [[0, "0"], [1, "100"], [2, "40"], [3, "120"]]
    assert ir.max_drawdown_pnl(hist, account_value=1120) == pytest.approx(1 - 1040 / 1100)
    assert ir.stability([[i, str(v)] for i, v in enumerate([0, 1, 2, 1, 3, 4, 5])]) == pytest.approx(5 / 6)
    good = {"pnl_all": 1, "pnl_month": 1, "max_dd": 0.1, "leverage": 2, "concentration": 0.3, "copy_n": 40,
            "copy_24h_bps": 60}
    assert ir.judge(good) == (True, [])
    ok, why = ir.judge({**good, "max_dd": None, "leverage": 9, "copy_24h_bps": 10})
    assert not ok and len(why) == 3


def test_rank_does_not_follow_top_pnl_blindly_and_retries_rate_limit():
    lb = {"leaderboardRows": [
        {"ethAddress": "0xAAA", "accountValue": "5e6", "windowPerformances": [["month", {"pnl": "9e6"}],
                                                                              ["allTime", {"pnl": "2e7"}]]},
        {"ethAddress": "0xBBB", "accountValue": "2e6", "windowPerformances": [["month", {"pnl": "1e5"}],
                                                                              ["allTime", {"pnl": "4e5"}]]},
        {"ethAddress": "0xCCC", "accountValue": "1e5", "windowPerformances": [["month", {"pnl": "1e9"}]]}]}
    prices = [100 * 1.002 ** i for i in range(24 * 40)]               # stały wzrost
    fills_b = [{"coin": "ETH", "px": str(prices[i * 24]), "sz": "1", "time": T0 + i * 24 * H + 1, "dir": "Open Long"}
               for i in range(35)]
    calls = {"n429": 0}

    def post(url, body):
        t, u = body["type"], body.get("user")
        if t == "portfolio":
            if u == "0xaaa" and calls["n429"] == 0:
                calls["n429"] += 1
                raise SourceUnavailable("HTTP 429: null")
            pnl = [[0, "0"], [1, "5e6"], [2, "1e6"]] if u == "0xaaa" else [[0, "0"], [1, "1e5"], [2, "9e4"], [3, "4e5"]]
            return [["allTime", {"pnlHistory": pnl}], ["month", {"pnlHistory": pnl}]]
        if t == "clearinghouseState":
            if u == "0xaaa":
                return {"marginSummary": {"accountValue": "5e6"},
                        "assetPositions": [{"position": {"coin": "ETH", "positionValue": "1e6"}}]}
            return {"marginSummary": {"accountValue": "2e6"},           # 3 pozycje: koncentracja 0,4
                    "assetPositions": [{"position": {"coin": c, "positionValue": v}}
                                       for c, v in (("ETH", "4e5"), ("BTC", "3e5"), ("SOL", "3e5"))]}
        if t == "userFillsByTime":
            return fills_b if u == "0xbbb" else []
        if t == "candleSnapshot":
            return [{"t": T0 + i * H, "c": str(p)} for i, p in enumerate(prices)]
        raise AssertionError(t)
    # V2-D1: kopia oceniana na wykonaniach sprzed okna selekcji (30 dni + 25 h) — „teraz” 72 dni po T0
    out = ir.rank(get=lambda url: lb, post=post, top=5, now_ms=T0 + 72 * 24 * H, pace_s=0)
    by = {c["address"]: c for c in out}
    assert "0xccc" not in by                                         # konto < 1 mln USD pominięte
    assert by["0xaaa"]["rank_pnl"] == 1 and not by["0xaaa"]["eligible"]   # najwyższy PnL, ale DD i brak historii
    assert any("obsunięcie" in w for w in by["0xaaa"]["reasons"])
    assert by["0xbbb"]["eligible"] and by["0xbbb"]["rank_copy"] == 1 and by["0xbbb"]["copy_n"] == 35
    assert calls["n429"] == 1 and "error" not in by["0xaaa"]          # limit zapytań → ponowienie, nie błąd
    c = db.connect(":memory:")
    assert ir.store(c, out, 1) == 2
    with pytest.raises(sqlite3.DatabaseError):
        c.execute("UPDATE investor_rank SET eligible=1")


def test_pipeline_runs_investor_ranking_at_most_daily_even_after_failure(tmp_path):
    from quant_lab import pipeline
    c = db.connect(tmp_path / "p.sqlite")
    calls = []

    def boom():
        calls.append(1)
        raise SourceUnavailable("HTTP 429")
    assert pipeline.investor_rank_daily(c, now=1_000_000, rank=boom)["status"] == "error"
    assert pipeline.investor_rank_daily(c, now=1_000_000 + 3600, rank=boom)["status"] == "skipped"
    ok = pipeline.investor_rank_daily(c, now=1_000_000 + 86400, rank=lambda: [
        {"address": "0x1", "rank_pnl": 1, "eligible": False, "reasons": ["x"]}])
    assert ok == {"status": "ok", "ranked": 1, "eligible": 0} and len(calls) == 1
    assert c.execute("SELECT COUNT(*) FROM investor_rank").fetchone()[0] == 1
