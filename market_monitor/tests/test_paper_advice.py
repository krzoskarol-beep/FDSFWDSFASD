import json
from datetime import date, timedelta

from market_monitor.paper_advice import NO_CALL, assess, build, markdown

DAY, NEXT = "2026-12-14", "2026-12-15"
TREND = "trend_wybicie_20"
BASE = {"stopped": False, "period": {"end": DAY}}
CONFIRMED = {"session": DAY, "due_outcomes_missing_quotes": 0}


def fixture(n=26, latest=0.02):
    s = {"session": DAY, "events": {}}
    for i in range(n):
        start = date(2025, 1, 2)+timedelta(days=i*8)
        end = start+timedelta(days=7)
        s["events"][str(i)] = {"kind": TREND, "entry": start.isoformat(), "bias": 1,
                              "outcomes": {"5": {"exit": end.isoformat(), "directional_net_spread": latest if i >= n-8 else .02}}}
    s["events"]["today"] = {"symbol": "ABC", "kind": TREND, "entry": NEXT, "bias": 1,
                            "url": "https://finance.yahoo.com/quote/ABC/history/",
                            "first_seen": "2026-12-14T22:00:00Z"}
    return s


def test_strong_evidence_creates_only_paper_watch_condition():
    r = build(BASE, fixture(), CONFIRMED, DAY, NEXT, before_open=True)
    assert r["paper_only"] and not r["strategy_changed"]
    assert r["cards"][0]["action"] == "OBSERWUJ SIŁĘ"
    assert r["cards"][0]["median_net_vs_spy"] == .02
    assert "26/26" in markdown(r)
    assert "kup" not in json.dumps(r).lower()


def test_insufficient_and_deterioration_abstain():
    assert build(BASE, fixture(8), CONFIRMED, DAY, NEXT, before_open=True)["status"] == NO_CALL
    assert build(BASE, fixture(80, latest=-.002), CONFIRMED, DAY, NEXT, before_open=True)["status"] == NO_CALL


def test_stale_data_missing_and_open_gate():
    for base, context, can in (({}, CONFIRMED, True), (BASE, {}, True), (BASE, CONFIRMED, False),
        (BASE, {**CONFIRMED, "due_outcomes_missing_quotes": 1}, True)):
        r = build(base, fixture(), context, DAY, NEXT, before_open=can)
        assert r["status"] == NO_CALL and not r["cards"]


def test_no_duplicate_windows_or_future_labels():
    rows = list(fixture()["events"].values())
    one = rows[0]
    forward = {**one, "entry": NEXT, "outcomes": {"5": {"exit": "2026-12-28", "directional_net_spread": .9}}}
    assert assess([one]*30 + [forward], DAY, TREND)["windows"] == 1


def test_conflicting_hypotheses_abstain_and_reject_untrusted_link():
    s = fixture()
    s["events"]["today"]["url"] = "https://finance.yahoo.com.evil.example/path"
    s["events"]["risk"] = {**s["events"]["today"], "kind": "analitycy_obnizka", "bias": -1}
    r = build(BASE, s, CONFIRMED, DAY, NEXT, before_open=True)
    assert r["cards"][0]["reason"] == "Sygnały o przeciwnym kierunku"
    assert r["cards"][0]["action"] == NO_CALL and r["cards"][0]["source"] is None


def test_ml_overlap_is_information_not_bypass():
    shadow = {"periods": [{"asof": DAY, "model": ["ABC"]}]}
    result = build(BASE, fixture(6), CONFIRMED, DAY, NEXT, before_open=True, shadow=shadow)
    assert result["cards"][0]["in_current_test_basket"]
    assert result["cards"][0]["action"] == NO_CALL
