"""Cykl FOMC (strategia v17) — bez sieci, na danych syntetycznych i wycinkach stron Fed."""
from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from market_monitor import cykl_fomc as cf
from market_monitor import forward

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v17-cykl-fomc.yaml"
P = {"cost_bps_per_side": 10.0, "even_weeks": [0, 2, 4, 6], "off_asset": "BIL"}

HIST = """<h5>January 26-27 Meeting - 2010</h5><h5>March 16 Meeting - 2010</h5>
<h5>May 9 Conference Call - 2010</h5><h5>Jul/Aug 31-1 Meeting - 2010</h5>
<h5>October 16 (unscheduled) - 2010</h5><h5>March 17-18 (cancelled) Meeting - 2010</h5>
<h5>July 31-August 1 Meeting - 2010</h5>"""
CAL = """<h4><a id="1">2026 FOMC Meetings</a></h4>
<div class="fomc-meeting__month col"><strong>January</strong></div>
<div class="fomc-meeting__date col">27-28</div>
<div class="fomc-meeting__month col"><strong>Apr/May</strong></div>
<div class="fomc-meeting__date col">30-1*</div>
<div class="fomc-meeting__month col"><strong>August</strong></div>
<div class="fomc-meeting__date col">22 (notation vote)</div>
<h4><a id="2">2025 FOMC Meetings</a></h4>
<div class="fomc-meeting__month col"><strong>December</strong></div>
<div class="fomc-meeting__date col">9-10*</div>"""


def test_spec_is_registered_and_hash_checked():
    spec = forward.load_frozen(SPEC)
    assert cf.params_from_spec(spec) == P
    g = spec["gate"]
    assert g["min_deflated_sharpe"] == 0.95 and g["also_in_usd"] and g["must_beat_equal_weight_universe"]


def test_parsers_keep_only_scheduled_meetings_and_statement_day():
    assert cf.parse_historical(HIST, 2010) == [date(2010, 1, 27), date(2010, 3, 16), date(2010, 8, 1)]
    cal = cf.parse_calendar(CAL)
    assert cal == {2026: [date(2026, 1, 28), date(2026, 5, 1)], 2025: [date(2025, 12, 10)]}


def test_fetch_dates_uses_calendar_then_history_without_network():
    pages = {"fomccalendars": CAL.encode(), "fomchistorical2024": HIST.replace("2010", "2024").encode()}

    def get(url):
        for k, v in pages.items():
            if k in url:
                return v
        raise AssertionError(url)

    d = cf.fetch_dates(2024, get=get, today=date(2026, 6, 1))
    assert d["posiedzenia"] == ["2024-01-27", "2024-03-16", "2024-08-01", "2025-12-10", "2026-01-28", "2026-05-01"]
    assert len(d["pliki"]) == 2 and all(len(f["sha256"]) == 64 for f in d["pliki"])


def test_even_weeks_from_paper_definition():
    m = [pd.Timestamp("2024-01-03"), pd.Timestamp("2024-03-01")]   # środa, piątek
    s = pd.bdate_range("2024-01-02", "2024-03-01")
    mask = cf.even_mask(s, m)
    k = {d: int(np.busday_count(np.datetime64("2024-01-03"), np.datetime64(d.date()))) for d in s if d >= m[0]}
    for d, kk in k.items():
        if d >= m[1] - pd.offsets.BDay(1):
            continue
        assert mask[d] == any(lo <= kk <= hi for lo, hi in [(0, 3), (9, 13), (19, 23), (29, 33)]), (d, kk)
    assert mask[pd.Timestamp("2024-01-02")]           # dzień −1
    assert mask[pd.Timestamp("2024-02-29")]           # dzień −1 przed następnym posiedzeniem
    assert not mask[pd.Timestamp("2024-02-23")]       # k = 37 — poza tygodniami
    only0 = cf.even_mask(s, m, [0])
    assert only0.sum() == 4 + 1 + 1 + 1               # dni 0…3, −1 przed pierwszym, −1 i 0 przed/przy drugim


def _px(n=60, start="2024-01-01"):
    idx = pd.bdate_range(start, periods=n)
    spy = pd.Series(100.0 * 1.01 ** np.arange(n), index=idx)
    bil = pd.Series(50.0 * 1.0001 ** np.arange(n), index=idx)
    return spy, bil


def test_simulation_earns_spy_only_on_even_days_with_switch_costs():
    spy, bil = _px(8)
    mask = pd.Series([False, False, True, True, False, False, False, False], index=spy.index)
    eq, tr = cf.simulate_usd(spy, bil, mask, P, spy.index[0], 1000.0)
    c = 0.001
    exp = 1000.0 * (1 - c) * 1.0001                    # dzień 1: kupno BIL, zwrot BIL
    exp *= (1 - c) ** 2 * 1.01 * 1.01                  # dni 2–3: BIL→SPY, zwrot SPY
    exp *= (1 - c) ** 2 * 1.0001                       # dzień 4: SPY→BIL
    assert abs(eq.iloc[4] - exp) < 1e-9
    assert len(tr) == 1 and tr[0].entry_day == str(spy.index[1].date()) and tr[0].exit_day == str(spy.index[3].date())
    assert "2 sesji" in tr[0].reason
    v0 = 1000.0 * (1 - c) * 1.0001                     # wartość przed kosztami wejścia do SPY
    assert abs(tr[0].pnl_pln - (v0 * (1 - c) ** 2 * 1.01 * 1.01 * (1 - c) - v0)) < 1e-9


def test_cash_off_asset_earns_nothing_and_pays_one_side():
    spy, bil = _px(6)
    mask = pd.Series([False, False, True, False, False, False], index=spy.index)
    q = dict(P, off_asset="cash")
    eq, tr = cf.simulate_usd(spy, bil, mask, q, spy.index[0], 1000.0)
    assert eq.iloc[1] == 1000.0
    assert abs(eq.iloc[2] - 1000.0 * 0.999 * 1.01) < 1e-9
    assert abs(eq.iloc[3] - 1000.0 * 0.999 * 1.01 * 0.999) < 1e-9


def test_no_look_ahead_future_prices_do_not_change_past_equity_or_decisions():
    spy, bil = _px(60)
    m = [pd.Timestamp("2024-01-10"), pd.Timestamp("2024-02-28")]
    mask = cf.even_mask(spy.index, m)
    eq, tr = cf.simulate_usd(spy, bil, mask, P, spy.index[0], 1000.0)
    cut = spy.index[30]
    spy2 = spy.copy()
    spy2[spy2.index > cut] *= 1.5
    bil2 = bil.copy()
    bil2[bil2.index > cut] *= 0.5
    mask2 = cf.even_mask(spy2.index, m)
    eq2, tr2 = cf.simulate_usd(spy2, bil2, mask2, P, spy.index[0], 1000.0)
    assert (mask == mask2).all()
    pd.testing.assert_series_equal(eq[eq.index <= cut], eq2[eq2.index <= cut])
    done = [t for t in tr if pd.Timestamp(t.exit_day) <= cut]
    done2 = [t for t in tr2 if pd.Timestamp(t.exit_day) <= cut]
    assert [(t.entry_day, t.exit_day, round(t.pnl_pln, 9)) for t in done] == \
           [(t.entry_day, t.exit_day, round(t.pnl_pln, 9)) for t in done2]


def test_saved_meeting_dates_are_scheduled_and_eight_per_year():
    d = cf.load_dates()
    years = pd.Series([x.year for x in d]).value_counts()
    assert all(years[y] == 8 for y in range(2011, 2027) if y != 2020) and years[2020] == 7
    assert pd.Timestamp("2020-03-15") not in d and pd.Timestamp("2026-12-09") in d
