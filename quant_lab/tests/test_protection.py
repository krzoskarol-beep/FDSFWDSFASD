import math

import pytest

from quant_lab.protection import VARIANTS, CapitalProtection, ProtectionInputs, monitor


def X(eq, **k):
    return ProtectionInputs(eq, **k)


def test_formula_and_activation():
    p = CapitalProtection("C", 6000, min_profit=0.03)
    assert p.update(X(6100)) is None and p.s.threshold is None and not p.s.active  # zysk 1,7% < 3%
    assert p.update(X(6600)) == "activated"
    assert math.isclose(p.s.peak_profit, 600) and math.isclose(p.s.threshold, 6000 + 600 * 0.7)


@pytest.mark.parametrize("v,ratio", [("A", .5), ("B", .6), ("C", .7), ("D", .8), ("E", .9)])
def test_fixed_ratios(v, ratio):
    p = CapitalProtection(v, 6000)
    p.update(X(7000))
    assert math.isclose(p.s.threshold, 6000 + 1000 * ratio)


def test_threshold_never_lowered_in_active_cycle():
    p = CapitalProtection("G", 6000)  # próg zależny od zmienności: wyższa zmienność → niższy kandydat
    p.update(X(7000, vol_annual=0.0))
    th = p.s.threshold
    for eq, vol in [(6995, 0.8), (6990, 0.8), (6992, 0.6)]:
        p.update(X(eq, vol_annual=vol))
        assert p.s.threshold >= th
        th = p.s.threshold


def test_exit_shortfall_and_new_cycle():
    p = CapitalProtection("C", 6000, cooldown_bars=2)
    p.update(X(7000))
    assert p.update(X(6650)) == "exit"
    sf = p.record_execution(6500)  # luka: wykonanie poniżej progu 6700
    assert math.isclose(sf, 200)
    assert p.update(X(6500)) is None and p.update(X(6500)) is None
    assert p.update(X(6500)) == "new_cycle"
    assert p.s.cycle == 2 and p.s.initial == 6500 and p.s.threshold is None


def test_atr_and_risk_model_variants():
    f = CapitalProtection("F", 6000)
    f.update(X(7000, atr_usd=50))
    assert math.isclose(f.s.threshold, 7000 - 150)
    h = CapitalProtection("H", 6000)
    h.update(X(7000, var99_24h=100))
    assert h.s.threshold == 6500 and not h.s.exited
    assert h.update(X(6900, var99_24h=600)) == "exit"  # VaR przebija bufor ponad progiem


def test_all_variants_defined_and_monitor():
    assert set(VARIANTS) == set("ABCDEFGH")
    with pytest.raises(ValueError):
        CapitalProtection("Z", 6000)
    p = CapitalProtection("C", 6000)
    p.update(X(6600))
    m = monitor([6000, 6600, 6500], 6000, p.s, 0.8, 0.5, 1e6)
    assert m["ath_equity"] == 6600 and math.isclose(m["drawdown"], 1 - 6500 / 6600)
    for k in ("cycle_peak_profit", "profit_giveback_per_hour", "liquidity_usd", "positions_corr", "market_vol"):
        assert k in m
