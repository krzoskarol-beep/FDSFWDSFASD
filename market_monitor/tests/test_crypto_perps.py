import json
import pytest

from market_monitor import crypto_data as data, crypto_study as study
from market_monitor.crypto_perps import (HOUR, FEE, INITIAL, MODES, compare,
                                        evaluate, rates, simulate, vote)
from market_monitor.crypto_replay import BAR, COINS, signals
from market_monitor.crypto_stream import Stream, subscriptions

U = "0x" + "a"*40


def fill(t=1, pos=0, delta=1):
    return dict(time=t, startPosition=str(pos), sz=str(abs(delta)), side="B" if delta > 0 else "A",
                coin="BTC", tid=t)


def market(values, rate=0.):
    return ({c: {i*BAR: (v, v) for i, v in enumerate(values)} for c in COINS},
            {c: {t: rate for t in range(0, len(values)*BAR, HOUR)} for c in COINS})


def test_funding_query(monkeypatch):
    batch = []
    monkeypatch.setattr(data, "_read", lambda r: batch.append(json.loads(r.data)))
    data.info("fundingHistory", coin="BTC", start=0, end=123)
    data.info("userFillsByTime", user=U, start=0, end=123, aggregate=True)
    assert batch[0] == dict(type="fundingHistory", coin="BTC", startTime=0, endTime=122)
    assert batch[1]["aggregateByTime"] is True
    for coin in ("btc", "USD", None):
        with pytest.raises(ValueError):
            data.info("fundingHistory", coin=coin, start=0, end=1)


def test_rates_hourly_no_gap():
    row = dict(time=HOUR+31, coin="SOL", fundingRate="0.00012")
    assert rates([row], "SOL", BAR, 2*HOUR) == {HOUR: 0.00012}
    for rows in ([], [row, row], [dict(row, coin="BTC")], [dict(row, fundingRate="nan")]):
        with pytest.raises(ValueError):
            rates(rows, "SOL", BAR, 2*HOUR)


def test_signals_flip_net_delay_and_continuity():
    rows = [fill(delta=-1), fill(BAR+1, -1, 2), fill(2*BAR+1, 1, -1)]
    assert signals(rows, 0, 4*BAR, signed=True) == {
        (BAR, "BTC"): -1, (2*BAR, "BTC"): 1, (3*BAR, "BTC"): 0}
    assert signals(rows, 0, 4*BAR, signed=True, delay=BAR+60000) == {
        (2*BAR, "BTC"): -1, (3*BAR, "BTC"): 1}
    assert not signals([fill(), fill(2, 1, -1)], 0, 3*BAR, signed=True)
    assert not signals([fill(pos=-2, delta=1)], 0, 3*BAR, signed=True)
    with pytest.raises(ValueError):
        signals([fill(), fill(2, -1, 1)], 0, 3*BAR, signed=True)


@pytest.mark.parametrize("side", [1, -1])
def test_cash_reconciliation_and_funding_sign(side):
    bars, funding = market([100]*4+[90, 80], .001)
    b = simulate({U: {(BAR, "BTC"): side}}, bars, funding, 0, 6*BAR, slip=0.)
    tr = b.trades[0]
    assert tr["forced"] and tr["funding"] == pytest.approx(-side*1.8)
    assert tr["net"] == pytest.approx(-side*401.8 - 3600*FEE)
    assert b.equity == pytest.approx(INITIAL+tr["net"])
    assert not b.positions


def test_no_backfill_and_no_single_lucky_win():
    bars, f = market([10, 10, 20, 10, 21])
    x = evaluate(U, [fill()], bars, f, 0, 5*BAR)
    assert x["pnl"] > 0 and not x["eligible"]
    y = evaluate(U, [fill(), fill(BAR+1, 1, -1), fill(2*BAR+1)], bars, f, 0, 5*BAR)
    assert y["eligible"] and y["robust"] > 0
    assert evaluate(U, [fill(pos=1, delta=-1)], bars, f, 0, 5*BAR) is None


def test_portfolios_and_vote():
    assert vote([1]*5+[-1]*5) == 0
    assert vote([-1]*5+[1]*4) == -1
    assert vote([1]*4) == 0
    raw = {str(i): [fill(), fill(BAR+1, 1, -1)] for i in range(5)}
    bars, f = market([200, 100, 102, 80])
    a, b, c = compare(raw, bars, f, 0, 4*BAR)
    assert a.equity == pytest.approx(c.equity)
    assert b.summary()["pnl"] == pytest.approx(a.summary()["pnl"]/2)
    for book in (a, b, c):
        assert book.equity == pytest.approx(INITIAL+sum(t["net"] for t in book.trades))
        assert book.trades[0]["start"] == BAR
        assert book.trades[0]["end"] == 2*BAR


def test_subscriptions_and_conservative_restart():
    subs = list(map(json.loads, subscriptions([U])))
    assert len(subs) == 4 and all(p["method"] == "subscribe" for p in subs)
    with pytest.raises(ValueError):
        subscriptions([U, U])
    with pytest.raises(ValueError):
        subscriptions(["0x"+format(i, "040x") for i in range(11)])
    s = Stream([U], 0)

    def pos(t, value):
        state = dict(time=t, assetPositions=[dict(position=dict(coin="BTC", szi=value))])
        s.receive(dict(channel="clearinghouseState",
                       data=dict(user=U, dex="", clearinghouseState=state)), t)

    def mid(t):
        for c in COINS:
            s.receive(dict(channel="bbo", data=dict(coin=c, time=t,
                           bbo=[dict(px=99), dict(px=101)])), t)

    pos(10, 1)
    mid(10)
    assert s.tick(10, None) and not s.books[0].positions
    pos(100, -1)
    mid(2099)
    s.tick(2101, None)
    assert not s.books[0].positions
    mid(2102)
    s.tick(2102, None)
    assert s.books[0].positions[U, "BTC"]["side"] == -1
    assert not s.tick(30000, None)
    s.reset()
    pos(31000, 1)
    mid(31001)
    s.tick(31001, None)
    assert s.gaps == 1 and not s.books[0].positions
    assert s.books[0].trades[0]["end"] == 31001


def test_selection_does_not_rank_current_roi():
    def row(roi):
        return dict(ethAddress=U, accountValue=2000, windowPerformances=[
            ["month", dict(vlm=50000, roi=roi)]])
    assert study.sample([row(-1), row(1), {}]) == [U]


def test_pagination_and_offline(tmp_path, monkeypatch):
    cache = study.Cache(tmp_path, True)
    with pytest.raises(ValueError, match="Brak danych"):
        cache.read("absent", lambda: pytest.fail("sieć"))
    def page(cache, key, user, a, b):
        return [fill(t) for t in range(a, min(a+2000, b))]
    # Tylko pierwsze 1001 wykonania na każdą z dwóch stron.
    def split(cache, key, user, a, b):
        return page(cache, key, user, a, min(b, a+(2000 if key.startswith("agtest") else 1001)))
    monkeypatch.setattr(study, "fills", split)
    result = study.holdout(cache, U, 0, 2*BAR)
    assert len(result) == 2002 and result[1001]["time"] == BAR


def test_stop_blocks_network(tmp_path, monkeypatch):
    monkeypatch.setattr(study, "stopped", lambda: True)
    with pytest.raises(ValueError, match="STOP"):
        study.Cache(tmp_path, False).read("x", lambda: pytest.fail("sieć"))

def test_regrouping_keeps_the_selected_address(monkeypatch):
    seen = []
    def data_for(cache, user, start, end, prefix=""):
        seen.append((user, start, end, prefix))
        return [fill(), fill(2, 1 if prefix else 0, -1)]
    monkeypatch.setattr(study, "holdout", data_for)
    assert study.validated(None, U, 0, 3*BAR)[1]["startPosition"] == "1"
    assert seen == [(U, 0, 3*BAR, ""), (U, 0, 3*BAR, "raw-")]


def test_full_replay_from_disk_keeps_selection(tmp_path, monkeypatch):
    from market_monitor.crypto_data import DAY
    end = 30*DAY
    split = 20*DAY
    study.save(tmp_path / "manifest.json", dict(total=1, pool=1, users=[U], end=end))
    study.save(tmp_path / "selection.json", [U])
    study.save(tmp_path / f"{U}.json", [fill(), fill(BAR+1, 1, -1), fill(2*BAR+1)])
    study.save(tmp_path / f"agtest-{U}.json", [fill(split+1, 0, -1)])
    values = [10, 10, 20, 10] + [22]*(end//BAR-4)
    monkeypatch.setattr(study, "market", lambda *a: market(values))
    monkeypatch.setattr(data, "info", lambda *a, **k: pytest.fail("sieć"))
    report = study.study(tmp_path, offline=True)
    assert report["results"][0]["count"] == 1 and report["results"][0]["pnl"] < 0
    assert report["ranking"][0]["pnl"] > 0
    assert report["results"][2]["count"] == 0
    assert "Wkład każdego" in (tmp_path / "panel.html").read_text(encoding="utf8")
    study.save(tmp_path / "selection.json", [])
    with pytest.raises(ValueError, match="Zmiana"):
        study.study(tmp_path, offline=True)
