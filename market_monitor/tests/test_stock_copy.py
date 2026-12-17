from datetime import date, timedelta
import json
import math

import pytest

from market_monitor.stock_copy import (CAPITAL, COST, END, Signal, benchmark, compare, load,
                                       schedule, shift, simulate)
from market_monitor.stock_prices import daily, history
from market_monitor.stock_report import render


def signal(filed="2021-01-01", symbols=("A",), kind="13f", leader="Test"):
    return Signal(filed, kind, leader, symbols, "2021/123" if kind=="house" else "1/0000000001-21-000001", filed)


def fixture(n=170):
    days = [shift("2021-01-01", i) for i in range(n)]
    q = {t: dict.fromkeys(days, 100.) for t in ["SPY", *"ABCDEF"]}
    return days, q


def test_actual_data_scope_and_dates():
    rows = load()
    assert len(rows) == 1283
    assert all(r.reference <= r.filed <= END for r in rows)
    assert len({r.leader for r in rows}) == 12
    assert len({r.document for r in rows if r.leader == "Duquesne Family Office"}) == 41
    assert all(r.owners for r in rows if r.kind == "form4")
    assert all(r.url.startswith(("https://www.sec.gov/", "https://disclosures-clerk.house.gov/")) for r in rows)


def test_after_disclosure_and_extra_sessions():
    days = ["2021-01-01", "2021-01-04", "2021-01-05", "2021-02-01"]
    assert list(schedule([signal()],days)) == [1]
    assert list(schedule([signal()],days,1)) == [2]
    assert list(schedule([signal(kind="house")],days)) == [3]
    assert not schedule([signal(filed=days[-1])],days)


def test_fund_missing_no_redistribution_or_lookahead():
    days, q = fixture()
    q["A"][days[0]] = .001
    q["A"][days[3]] = 200
    r = simulate([signal(symbols=("A","?012345678","B"))], q, days[0], days[3], fee=0)
    assert r["missing"] == 1 and r["attempts"] == 3
    assert r["trades"][0]["entry"] == days[1]
    assert r["value"] == pytest.approx(CAPITAL*4/3)
    assert r["beat_periods"] == 1


def test_expired_report_goes_to_cash():
    days, q = fixture()
    r = simulate([signal()], q, days[4], days[-1])
    assert r["trades"][0]["entry"] == days[4]
    assert r["trades"][0]["exit"] == days[121]
    assert not simulate([signal()], q, days[125], days[-1])["trades"]


def test_renewal_and_both_sides_of_cost():
    days, q = fixture()
    r = simulate([signal(symbols=("A","B","C")),signal(days[50],("A","B","C"))],q,days[0],days[-1])
    assert r["count"] == 6 and r["periods"] == 2
    assert r["value"] == pytest.approx(CAPITAL*((1-COST)/(1+COST))**2)
    assert r["trades"][0]["exit"] == r["trades"][3]["entry"] == days[51]


def test_equity_dip_and_exit_after_63_sessions():
    days, q = fixture()
    q["A"][days[3]] = 50
    q["A"][days[65]] = 300
    r = simulate([signal(kind="form4")],q,days[0],days[-1],fee=0)
    assert r["drawdown"] == pytest.approx(.1)
    assert r["trades"][0]["exit"] == days[64]
    assert r["value"] == CAPITAL


def test_slots_and_duplicate_signals():
    days, q = fixture()
    rows=[signal(symbols=(s,),kind="house") for s in "AABCDEF"]
    r=simulate(rows,q,days[0],days[-1])
    assert r["count"] == 5 and r["skipped"] == 1
    assert r["attempts"] == 6 and r["trades"][0]["entry"] == days[31]
    assert sum(t["cost"] for t in r["trades"]) == pytest.approx(CAPITAL)


@pytest.mark.parametrize("v", [None,0,-2,math.inf,math.nan])
def test_bad_price_fails_closed(v):
    days,q = fixture()
    q["A"][days[2]] = v
    with pytest.raises(ValueError):
        simulate([signal()],q,days[0],days[-1])


def test_future_filing_cannot_change_closed_history():
    days,q = fixture()
    before = simulate([signal()],q,days[0],days[40])
    after = simulate([signal(),signal(days[41],("C",))],q,days[0],days[40])
    assert before == after


def test_benchmark_round_trip():
    days,q = fixture()
    assert benchmark(q, days[0], days[-1])["value"] == pytest.approx(CAPITAL*(1-COST)/(1+COST))


def test_download_validation():
    obj = dict(meta={"symbol":"ABC","currency":"USD"},timestamp=[86400],
               indicators={"adjclose":[{"adjclose":[100]}]})
    raw = {"chart":{"result":[obj]}}
    assert daily(raw,"ABC") == {"1970-01-02":100}
    with pytest.raises(ValueError):
        daily(raw,"XXX")
    obj["timestamp"].append(86400)
    with pytest.raises(ValueError):
        daily(raw,"ABC")


def test_offline_no_download(tmp_path,monkeypatch):
    monkeypatch.setattr("market_monitor.stock_prices._get", lambda *a:pytest.fail("sieć"))
    with pytest.raises(ValueError,match="Brak lokalnej"):
        history([signal()],tmp_path,END,True)


def test_windows_and_escaped_html():
    series = {shift("2016-09-30",i): 100 for i in range(3653)}
    q = dict(SPY=series,A=series)
    r = compare([signal(leader="<script>")],q)
    assert [v["years"] for v in r] == [5,10]
    html = render(r)
    assert "&lt;script&gt;" in html and "<script>" not in html
    json.dumps(r,allow_nan=False)
