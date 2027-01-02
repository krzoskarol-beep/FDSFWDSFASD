"""Badanie portfeli bez połączeń sieciowych."""
from argparse import Namespace
from contextlib import closing
import json
from urllib.error import HTTPError

import pytest

from market_monitor import crypto_copy as app, crypto_data as data
from market_monitor.crypto_replay import BAR, COINS, DELAY, forward, replay, signals

USER = "0x" + "a" * 40
OTHER = "0x" + "b" * 40


def fill(t=1, before=0, size=1, side="B", tid=1, coin="BTC"):
    return dict(time=t, tid=tid, startPosition=str(before), sz=str(size), side=side, coin=coin)


def candles(*prices):
    return {c: {i * BAR: (px, px) for i, px in enumerate(prices)} for c in COINS}


def test_public_queries_only(monkeypatch):
    sent = []
    monkeypatch.setattr(data, "_read", sent.append)
    data.info("allMids")
    data.info("clearinghouseState", user=USER)
    data.info("userFillsByTime", user=USER, start=1, end=99)
    data.info("candleSnapshot", coin="BTC", start=2, end=88)
    assert all(r.full_url == "https://api.hyperliquid.xyz/info" and r.get_method() == "POST"
               and r.header_items() == [("Content-type", "application/json")] for r in sent)
    assert [json.loads(r.data) for r in sent] == [
        {"type": "allMids"}, {"type": "clearinghouseState", "user": USER},
        {"type": "userFillsByTime", "user": USER, "startTime": 1, "endTime": 98},
        {"type": "candleSnapshot", "req": {"coin": "BTC", "interval": "15m", "startTime": 2, "endTime": 87}}]
    for kind, args in [("order", {}), ("exchange", {}), ("clearinghouseState", {"user": "0x"+"9"*64}),
                       ("candleSnapshot", dict(coin="bad", start=1, end=10))]:
        with pytest.raises(ValueError):
            data.info(kind, **args)
    with pytest.raises(ValueError):
        data.NoRedirect().redirect_request()
    assert len(sent) == 4


def test_transient_http_retries_are_bounded(monkeypatch):
    attempts = []
    class Fail:
        def open(self, request, timeout):
            attempts.append(request)
            raise HTTPError("url", 503, "unavailable", {}, None)
    monkeypatch.setattr(data, "build_opener", lambda _: Fail())
    monkeypatch.setattr(data.time, "sleep", lambda _: None)
    with pytest.raises(HTTPError):
        data.info("allMids")
    assert len(attempts) == 3


def test_discovery_deduplicates_and_filters():
    def row(user, roi):
        periods = [[k, dict(pnl=1000, roi=roi, vlm="50000")] for k in ("week", "month", "allTime")]
        return dict(ethAddress=user, accountValue="20000", windowPerformances=periods)
    a, b = row(USER, .2), row(OTHER, .1)
    assert list(data.candidates([b, a, a, {}, row("bad", 8)], 2)) == [USER, OTHER]
    with pytest.raises(ValueError):
        data.candidates([row(USER, "NaN"), row(OTHER, -.01)], 1)


def test_causal_costs_and_partial_close():
    rows = [fill(), fill(BAR+1, 1, .2, "A", 2), fill(2*BAR+1, .8, .8, "A", 3)]
    x = replay(rows + [rows[0]], candles(1, 100, 90, 110), 0, 4*BAR)
    expected = (20 * 110 * .999**2 / (100 * 1.001**2) - 20) * .9
    assert x["closed"] == x["wins"] == 1
    assert x["pnl"] == pytest.approx(expected)
    assert x["trades"][0]["time"] == BAR
    assert x["drawdown"] > .02
    assert not x["open"]
    y = replay(rows, candles(1, 100, 90, 110, 2000), 0, 5*BAR)
    assert x["trades"] == y["trades"]


def test_delay_nets_intrabucket_and_no_old_entry():
    assert not signals([fill(), fill(2, 1, 1, "A", 2)], 0, 2*BAR)
    assert signals([fill(BAR-DELAY+1)], 0, 3*BAR) == {(2*BAR, "BTC"): True}
    assert not signals([fill(BAR-DELAY+1)], 0, 2*BAR)
    assert not signals([fill(before=1)], 0, 2*BAR)
    assert not signals([fill(side="A")], 0, 2*BAR)
    assert signals([fill(before=-1, size=2)], 0, 2*BAR) == {(BAR, "BTC"): True}


@pytest.mark.parametrize("rows", [[fill()] * 2000, [fill(), fill(tid=2)],
                                  [fill(size="NaN")], [fill(), fill(t=2)], [fill(t=-1)]])
def test_bad_history_rejected(rows):
    with pytest.raises(ValueError):
        signals(rows, 0, 3*BAR)


def test_mark_open_no_phantom_profit():
    x = replay([fill()], candles(1, 100, 80), 0, 3*BAR)
    assert x["pnl"] < -4 and x["closed"] == 0 and list(x["open"]) == ["BTC"]


def test_price_feed_validity(monkeypatch):
    monkeypatch.setattr(data, "info", lambda *a, **k: [])
    with pytest.raises(ValueError, match="niepełne"):
        data.bars(0, BAR)
    monkeypatch.setattr(data, "info", lambda *a, **k: {"time": 1, "assetPositions": []})
    with pytest.raises(ValueError, match="Nieświeże"):
        data.longs(USER, BAR)
    for value in (float("nan"), 0, -1, "inf"):
        with pytest.raises(ValueError):
            data.price(value)


def test_forward_baseline_gaps_and_idempotent_positions():
    sample = lambda i, active: (i*BAR, ["BTC"] if active else [], {c: 100 for c in COINS})
    x = forward([sample(1, True), sample(2, False), sample(5, True)])
    assert not x["open"] and not x["closed"] and x["gaps"] == 1
    x = forward([sample(1, False), sample(2, True), sample(3, True), sample(4, False)])
    assert x["closed"] == 1 and x["pnl"] < 0 and x["trades"][0]["profit_share"] == 0


def test_roundtrip_and_outage(tmp_path, monkeypatch):
    args = Namespace(wallet=[USER], days=1, limit=1, offline=False)
    now = [100 * BAR]
    monkeypatch.setattr(app, "clock", lambda: now[0])
    monkeypatch.setattr(app, "stopped", lambda: False)
    monkeypatch.setattr(data, "bars", lambda *a: {})
    monkeypatch.setattr(data, "info", lambda kind, **kw: [] if kind == "userFillsByTime"
                        else {c: 100 for c in COINS})
    monkeypatch.setattr(data, "longs", lambda *a: [])
    first = app.run(args, tmp_path)
    assert first["live_ready"] is False
    monkeypatch.setattr(app, "research", lambda *a: pytest.fail("ponowny dobór"))
    now[0] += BAR
    monkeypatch.setattr(data, "longs", lambda *a: ["BTC"])
    app.run(args, tmp_path)
    assert app.run(args, tmp_path)["observations"][USER]["count"] == 2
    now[0] += BAR
    def offline(*a):
        raise OSError("<script>")
    monkeypatch.setattr(data, "longs", offline)
    assert USER in app.run(args, tmp_path)["errors"]
    page = (tmp_path / "panel.html").read_text(encoding="utf8")
    assert "&lt;script&gt;" in page and "<script>" not in page
    args.offline = True
    monkeypatch.setattr(data, "longs", lambda *a: pytest.fail("sieć"))
    restored = app.run(args, tmp_path)
    assert USER in restored["errors"]
    x = restored["observations"][USER]
    assert x["open"]["BTC"] and x["count"] == 2
    args.offline = False
    monkeypatch.setattr(app, "stopped", lambda: True)
    with pytest.raises(ValueError, match="STOP"):
        app.run(args, tmp_path)


def test_no_write_on_bad_quotes(tmp_path, monkeypatch):
    monkeypatch.setattr(data, "longs", lambda *a: [])
    monkeypatch.setattr(data, "info", lambda *a: {c: 0 for c in COINS})
    with closing(app.connect(tmp_path)) as db:
        assert USER in app.update(db, {"watch": [USER]})
        assert not db.execute("SELECT * FROM sample").fetchall()
