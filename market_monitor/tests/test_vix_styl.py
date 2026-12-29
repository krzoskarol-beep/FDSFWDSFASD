"""VIX a styl (strategia v18) — bez sieci, na danych syntetycznych."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from market_monitor import forward
from market_monitor import vix_styl as vs

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v18-vix-styl.yaml"
P = {"sma": 75, "threshold": 0.20, "hold_sessions": 10, "cost_bps_per_side": 10.0}


def test_spec_is_registered_and_hash_checked():
    spec = forward.load_frozen(SPEC)
    assert vs.params_from_spec(spec) == P
    g = spec["gate"]
    assert g["min_deflated_sharpe"] == 0.95 and g["also_in_usd"] and g["must_beat_equal_weight_universe"]


def test_deviation_uses_sma_including_current_close():
    v = pd.Series([10.0] * 4 + [14.0], index=pd.bdate_range("2024-01-01", periods=5))
    d = vs.deviation(v, 5)
    assert abs(d.iloc[-1] - (14.0 - 10.8) / 10.8) < 1e-12 and d.iloc[:4].isna().all()


def test_states_hold_extend_switch_and_return_to_neutral():
    idx = pd.bdate_range("2024-01-01", periods=30)
    dev = pd.Series(0.0, index=idx)
    dev.iloc[2] = 0.25                    # sygnał wartości
    dev.iloc[6] = 0.30                    # przedłużenie
    dev.iloc[20] = -0.25                  # sygnał wzrostu
    st = vs.states(dev, idx, {"threshold": 0.2, "hold_sessions": 10})
    assert list(st.iloc[:2]) == ["N", "N"]
    assert (st.iloc[2:16] == "V").all() and st.iloc[16] == "N"      # 10 sesji od sygnału z dnia 6
    assert (st.iloc[20:30] == "G").all()


def _px(n=40, start="2024-01-01"):
    idx = pd.bdate_range(start, periods=n)
    iwd = pd.Series(100.0 * 1.01 ** np.arange(n), index=idx)
    iwf = pd.Series(100.0 * 0.99 ** np.arange(n), index=idx)
    return iwd, iwf


def test_simulation_costs_weights_and_signal_trade_vs_5050():
    iwd, iwf = _px(8)
    st = pd.Series(["N", "V", "V", "V", "N", "N", "N", "N"], index=iwd.index)
    eq, tr, turn = vs.simulate_usd(iwd, iwf, st, P, iwd.index[0], 1000.0)
    c = 0.001
    e0 = 1000.0 * (1 - c)                                    # zakup 50/50 z gotówki
    e1 = e0 * (0.5 * 1.01 + 0.5 * 0.99)                      # dzień 1 w 50/50
    h_iwf = 0.5 * e0 * 0.99                                  # po dryfie pozycje 50/50 nie są równe
    e1p = e1 - 2 * h_iwf * c                                 # przejście do 100% IWD: sprzedaż IWF + dokupienie IWD
    assert abs(eq.iloc[1] - e1p) < 1e-9
    e4 = e1p * 1.01 ** 3
    e4p = e4 - e4 * c                                        # powrót do 50/50: obrót = cała wartość
    assert abs(eq.iloc[4] - e4p) < 1e-9
    assert len(tr) == 1 and tr[0].symbol == "IWD" and "3 sesji" in tr[0].reason
    bench = e1 * (0.5 * 1.01 ** 3 + 0.5 * 0.99 ** 3)
    assert abs(tr[0].pnl_pln - (e4p - bench)) < 1e-9


def test_neutral_rebalances_on_first_session_of_month():
    idx = pd.bdate_range("2024-01-29", periods=6)             # 29.01 … 05.02
    iwd = pd.Series(100.0 * 1.05 ** np.arange(6), index=idx)
    iwf = pd.Series(100.0, index=idx)
    st = pd.Series("N", index=idx)
    eq, tr, turn = vs.simulate_usd(iwd, iwf, st, {**P, "cost_bps_per_side": 0.0}, idx[0], 1000.0)
    assert 1.0 < turn < 1.2 and not tr                         # zakup startowy (1×) + mały rebalans 01.02


def test_no_look_ahead_future_vix_and_prices_do_not_change_past():
    n = 200
    idx = pd.bdate_range("2023-01-02", periods=n)
    rng = np.random.default_rng(7)
    vix = pd.Series(20 * np.exp(np.cumsum(rng.normal(0, 0.08, n))), index=idx)
    iwd = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.01, n))), index=idx)
    iwf = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.01, n))), index=idx)
    p = {**P, "sma": 20}
    st = vs.states(vs.deviation(vix, 20), idx, p)
    eq, tr, _ = vs.simulate_usd(iwd, iwf, st, p, idx[30], 1000.0)
    cut = idx[120]
    vix2, iwd2, iwf2 = vix.copy(), iwd.copy(), iwf.copy()
    vix2[vix2.index > cut] *= 3.0
    iwd2[iwd2.index > cut] *= 0.5
    iwf2[iwf2.index > cut] *= 1.7
    st2 = vs.states(vs.deviation(vix2, 20), idx, p)
    eq2, tr2, _ = vs.simulate_usd(iwd2, iwf2, st2, p, idx[30], 1000.0)
    assert (st[st.index <= cut] == st2[st2.index <= cut]).all()
    pd.testing.assert_series_equal(eq[eq.index <= cut], eq2[eq2.index <= cut])
    done = [(t.entry_day, t.exit_day, round(t.pnl_pln, 9)) for t in tr if pd.Timestamp(t.exit_day) <= cut]
    done2 = [(t.entry_day, t.exit_day, round(t.pnl_pln, 9)) for t in tr2 if pd.Timestamp(t.exit_day) <= cut]
    assert done == done2 and len(done) > 0
