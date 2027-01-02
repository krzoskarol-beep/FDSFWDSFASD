import pytest

from quant_lab import db, market_data as md
from quant_lab.config import BY_SYMBOL


def kl(ts0, n, step=3600, price=100.0):
    return [[(ts0 + i * step) * 1000, str(price), str(price * 1.01), str(price * 0.99), str(price), "10", 0,
             "1000", 5, "6", "600", "0"] for i in range(n)]


def test_parsers_and_schema_change():
    rows = md.BinanceProvider.parse(kl(3600, 2))
    assert rows[0][0] == 3600 and rows[0][-1] == "6"
    with pytest.raises(md.SchemaChanged):
        md.BinanceProvider.parse([{"open": 1}])
    with pytest.raises(md.SchemaChanged):
        md.CoinbaseProvider.parse([[1, 2, 3]])
    with pytest.raises(md.SchemaChanged):
        md.YahooProvider.parse({"chart": {"result": [{"timestamp": [1]}]}})
    y = {"chart": {"result": [{"timestamp": [3600, 7200], "indicators": {"quote": [
        {"open": [1, None], "high": [2, 2], "low": [0.5, 1], "close": [1.5, 1], "volume": [10, 0]}]}}]}}
    assert len(md.YahooProvider.parse(y)) == 1  # świeca z brakami odrzucona, nie dorabiana


def test_validate_ohlc_drops_bad_bars():
    f = md._frame([(1, 10, 9, 11, 10, 1, 0), (2, 10, 12, 9, 11, 1, 0), (3, -1, 1, 1, 1, 1, 0)])
    assert list(md.validate_ohlc(f)["ts"]) == [2]


class FakeProv(md.Provider):
    def __init__(self, name, frames=None, exc=None):
        super().__init__(name)
        self.frames, self.exc, self.calls = frames or {}, exc, 0

    def supports(self, asset, interval):
        return True

    def bars(self, asset, interval, start, end):
        self.calls += 1
        if self.exc:
            raise self.exc
        f = self.frames.get(asset.symbol, md._frame([]))
        return f[(f["ts"] >= start) & (f["ts"] <= end)].reset_index(drop=True)


def frame(ts):
    return md._frame([(t, 100, 101, 99, 100, 1, 0.5) for t in ts])


def test_failover_on_schema_change_and_gap_fill(tmp_path):
    conn = db.connect(tmp_path / "d.sqlite")
    now = 3600 * 1000
    full = list(range(now - 50 * 3600, now - 3600 + 1, 3600))
    gapped = [t for t in full if not (now - 30 * 3600 <= t <= now - 25 * 3600)]
    bad = FakeProv("bad", exc=md.SchemaChanged("format"))
    a = FakeProv("a", {"BTC": frame(gapped)})
    b = FakeProv("b", {"BTC": frame(full)})
    eng = md.MarketDataEngine(conn, [bad, a, b])
    r = eng.sync("BTC", "1h", 50 * 3600, now=now)
    assert r.provider == "a" and r.gaps_before == 1 and r.gaps_after == 0
    assert conn.execute("SELECT COUNT(*) FROM incidents WHERE kind='api_schema_changed'").fetchone()[0] == 1
    src = dict(conn.execute("SELECT source, COUNT(*) FROM bars GROUP BY source").fetchall())
    assert src["b"] == 6  # tylko brakujące świece z drugiego źródła, istniejące nie są nadpisywane
    assert "bad" in eng.disabled


def test_single_fetch_shared_by_all_strategies(tmp_path):
    conn = db.connect(tmp_path / "d.sqlite")
    import time
    now = int(time.time()) // 3600 * 3600
    p = FakeProv("a", {s: frame(range(now - 10 * 3600, now, 3600)) for s in ("BTC", "ETH")})
    eng = md.MarketDataEngine(conn, [p])
    eng.sync_all(["BTC", "ETH"], "1h", 10 * 3600)
    calls = p.calls
    panels = [eng.panel(["BTC", "ETH"], "1h") for _ in range(100)]  # 100 strategii czyta ten sam panel
    assert p.calls == calls == 2
    assert all(x is panels[0] for x in panels)
    assert eng.fetch_count == {("BTC", "1h"): 1, ("ETH", "1h"): 1}


def test_ws_parsing_and_ordering():
    msgs = [{"type": "match", "product_id": "BTC-USD", "time": "2026-01-01T00:00:30Z", "price": "101", "size": "1",
             "side": "sell"},
            {"type": "match", "product_id": "BTC-USD", "time": "2026-01-01T00:00:10Z", "price": "100", "size": "2",
             "side": "buy"}]
    trades = [t for m in msgs for t in md.parse_ws_trade("coinbase", m)]
    bars = md.trades_to_bars(trades)
    b = bars["BTC"].iloc[0]
    assert b["open"] == 100 and b["close"] == 101 and b["volume"] == 3  # kolejność odtworzona po czasie
    assert b["taker_buy"] == 1  # agresor kupujący przy side=sell zlecenia oczekującego
    bn = md.parse_ws_trade("binance", {"stream": "x", "data": {"e": "trade", "s": "ETHUSDT", "T": 1, "p": "2",
                                                               "q": "3", "m": True}})
    assert bn == [("ETH", 1, 2.0, 3.0, "sell")]


def test_book_summary():
    b = md.book_summary([["100", "1"], ["99.5", "2"]], [["100.1", "1"], ["101.5", "3"]])
    assert b["bid"] == 100 and b["ask"] == 100.1 and b["spread_bps"] > 0 and b["bid_depth_usd"] > 0
