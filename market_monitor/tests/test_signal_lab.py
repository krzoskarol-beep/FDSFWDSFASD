import json
from datetime import timezone
from email.utils import format_datetime

import pandas as pd
import pytest

from market_monitor import sessions, signal_lab as lab


def test_feed_links_publication_and_first_observed():
    now = pd.Timestamp("2026-12-14T22:00:00Z")
    earlier = pd.Timestamp("2026-12-14T12:00:00Z")
    def item(url, stamp):
        return f"<item><title>context</title><link>{url}</link><pubDate>{format_datetime(stamp.to_pydatetime().astimezone(timezone.utc))}</pubDate></item>"
    a = item("https://www.whitehouse.gov/news/test/", earlier)
    b = item("https://foreign.example/news", earlier)
    c = item("https://www.whitehouse.gov/news/future/", now + pd.Timedelta(days=1))
    events, status = lab.feed_events(f"<rss><channel>{a}{b}{c}</channel></rss>".encode(), "bialy_dom", now=now)
    assert status == "ok" and len(events) == 1 and events[0]["bias"] is None
    state = {"events": {}}
    cal = sessions.nyse()
    lab.add(state, events, now, cal)
    lab.add(state, events, now + pd.Timedelta(days=1), cal)
    saved = next(iter(state["events"].values()))
    assert saved["first_seen"] == lab.iso(now) and saved["entry"] == "2026-12-15" and len(state["events"]) == 1


def test_bad_or_untrusted_feed():
    now = pd.Timestamp("2026-12-14T22:00:00Z")
    for value in (b"<html/>", b"<!DOCTYPE rss><rss><channel/></rss>"):
        with pytest.raises(ValueError):
            lab.feed_events(value, "fed", now=now)


def test_no_future_or_missing_prices_and_frozen_results():
    now = pd.Timestamp("2026-12-14T22:00:00Z")
    state = {"events": {}}
    cal = sessions.nyse()
    event = lab.event("analitycy_podwyzka", "a", now, "kontakt", "https://example.com", "ABC", 1)
    lab.add(state, [event], now, cal)
    row = next(iter(state["events"].values()))
    dates = cal.sessions_in_range("2026-12-15", "2026-12-22")
    def quotes(open_, close):
        return pd.DataFrame({"open": open_, "close": close}, index=dates)
    q = {"ABC": quotes(100., 110.), "SPY": quotes(100., 102.)}
    assert lab.score(state, q, cal, dates[0] - pd.Timedelta(days=1)) == 0
    assert not row["outcomes"]
    assert lab.score(state, {"SPY": q["SPY"]}, cal, dates[0]) == 1
    lab.score(state, q, cal, dates[0])
    assert set(row["outcomes"]) == {"1"}
    assert row["outcomes"]["1"]["directional_net_spread"] == pytest.approx(.077)
    first = json.dumps(row["outcomes"]["1"])
    q["ABC"]["close"] = 90.
    lab.score(state, q, cal, dates[4])
    assert json.dumps(row["outcomes"]["1"]) == first
    assert row["outcomes"]["5"]["directional_net_spread"] < 0


def test_nonoverlap_and_group_duplicates():
    def result(start, end):
        return {"kind": "x", "entry": start, "outcomes": {"5": {"exit": end, "return": .03, "directional_net_spread": .01}}}
    state = {"events": {"1": result("2026-01-01", "2026-01-08"),
                        "2": result("2026-01-01", "2026-01-08"),
                        "3": result("2026-01-04", "2026-01-10"),
                        "4": result("2026-01-12", "2026-01-18")}}
    output = lab.summarize(state)[0]
    assert output["independent_windows"] == 2 and output["status"] == "za mało danych"


def test_rank_with_complete_samples_but_no_automatic_action():
    dates = pd.date_range("2026-01-01", periods=lab.MIN_GROUPS)
    records = {str(d.date()): {"kind": "trends", "entry": str(d.date()), "outcomes":
               {"1": {"exit": str(d.date()), "return": .014, "directional_net_spread": .01}}}
               for d in dates}
    assert lab.summarize({"events": records})[0]["status"] == "kandydat do dalszej próby"
