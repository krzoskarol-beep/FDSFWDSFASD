"""Strategia wybicia z zakresu otwarcia (ORB) z filtrem VWAP i zarządzaniem ryzykiem."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

import pandas as pd

from .indicators import opening_range, vwap
from .markets import Market

MIN_STOP_PCT = 0.004   # stop nie bliżej niż 0,4% od wejścia


@dataclass
class Plan:
    symbol: str
    ok: bool
    reasons: list[str] = field(default_factory=list)
    last: float | None = None
    vwap: float | None = None
    or_high: float | None = None
    or_low: float | None = None
    trigger: float | None = None
    stop: float | None = None
    target1: float | None = None
    target2: float | None = None
    qty: int = 0
    risk_pln: float = 0.0
    strength: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)


def orb_plan(
    symbol: str,
    bars: pd.DataFrame,
    market: Market,
    session_start: pd.Timestamp,
    prev_close: float,
    or_minutes: int,
    risk_pln: float,
    capital_pln: float,
    fx: float,
) -> Plan:
    """Plan zlecenia kupna stop nad szczytem zakresu otwarcia.

    Warunki: kurs nad VWAP i nad poprzednim zamknięciem. Stop: bliższy z (dołek zakresu, VWAP),
    ale nie bliżej niż 0,4%. Wielkość: ryzyko w PLN / (wejście − stop), ograniczona kapitałem.
    """
    sess = bars[bars.index >= session_start]
    plan = Plan(symbol=symbol, ok=False)
    if sess.empty:
        plan.reasons.append("brak świec z bieżącej sesji")
        return plan
    try:
        plan.or_high, plan.or_low = opening_range(sess, session_start, or_minutes)
    except ValueError as exc:
        plan.reasons.append(str(exc))
        return plan
    vw = vwap(sess)
    plan.vwap = round(float(vw.dropna().iloc[-1]), 4) if vw.notna().any() else None
    plan.last = float(sess["close"].iloc[-1])
    if plan.vwap is None:
        plan.reasons.append("brak wolumenu do VWAP")
        return plan

    plan.strength = round((plan.last / plan.vwap - 1) * 100, 3)
    checks = [
        (plan.last > plan.vwap, f"kurs {plan.last:.2f} {'nad' if plan.last > plan.vwap else 'pod'} VWAP {plan.vwap:.2f}"),
        (plan.last > prev_close, f"kurs {'nad' if plan.last > prev_close else 'pod'} poprzednim zamknięciem {prev_close:.2f}"),
    ]
    plan.reasons += [msg for _, msg in checks]
    ok = all(c for c, _ in checks)

    trigger = round(plan.or_high + 2 * market.tick, 2)
    if plan.last > trigger:          # wybicie już nastąpiło: wejście po bieżącym kursie
        trigger = round(plan.last, 2)
    stop = max(plan.or_low, plan.vwap)
    if stop >= trigger * (1 - MIN_STOP_PCT):
        stop = trigger * (1 - MIN_STOP_PCT)
    stop = round(stop, 2)
    r = trigger - stop
    budget_ccy = risk_pln / fx
    qty = math.floor(budget_ccy / r) if r > 0 else 0
    qty = min(qty, math.floor(capital_pln / fx / trigger))
    if qty < 1:
        ok = False
        plan.reasons.append("za mały kapitał na 1 akcję przy tym ryzyku")

    plan.trigger, plan.stop = trigger, stop
    plan.target1, plan.target2 = round(trigger + r, 2), round(trigger + 2 * r, 2)
    plan.qty = qty
    plan.risk_pln = round(qty * r * fx, 2)
    plan.ok = ok
    return plan
