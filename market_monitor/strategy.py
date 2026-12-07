"""Strategia wybicia z zakresu otwarcia (ORB) z filtrem VWAP i zarządzaniem ryzykiem."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

import pandas as pd

from .costs import entry_cost_pln, loss_at_stop_pln, max_qty, t1_net_ratio
from .indicators import opening_range, vwap
from .markets import Market

# Minimalna odległość stopu od wejścia, zależna od kosztów rynku.
# GPW: prowizja 0,39% w każdą stronę (ok. 0,78% za wejście i wyjście), więc stop 0,4% dawał
# pierwszy cel mniejszy niż koszty. 1,5% zostawia po kosztach ok. 0,3R zysku na pierwszym celu.
MIN_STOP_PCT = {"US": 0.004, "GPW": 0.015}
# Minimalny zysk netto (po kosztach) przy sprzedaży całej pozycji na pierwszym celu, w R.
MIN_T1_NET_R = 0.25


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
    ale nie bliżej niż minimum rynku (USA 0,4%, GPW 1,5%).
    Plan jest odrzucany, gdy pierwszy cel po kosztach daje mniej niż 0,25 R. Wielkość: tyle akcji, by pełna strata na stopie (poślizg i prowizja
    obu stron, kurs z wejścia) nie przekroczyła ryzyka w PLN. Cele zostają przy 1R i 2R ceny.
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
    min_pct = MIN_STOP_PCT[market.code]
    if stop >= trigger * (1 - min_pct):
        stop = trigger * (1 - min_pct)
    stop = round(stop, 2)
    r = trigger - stop
    qty = max_qty(market, trigger, stop, risk_pln, capital_pln, fx) if r > 0 else 0
    if qty < 1:
        ok = False
        one_cost = entry_cost_pln(market, trigger, 1, fx)
        if one_cost > capital_pln:
            plan.reasons.append("za mały kapitał na 1 akcję przy tym ryzyku")
        else:
            one_loss = loss_at_stop_pln(market, trigger, stop, 1, fx)
            plan.reasons.append(
                f"jedna akcja ryzykuje {one_loss:.2f} zł po kosztach — powyżej limitu {risk_pln:.0f} zł"
            )

    plan.trigger, plan.stop = trigger, stop
    plan.target1, plan.target2 = round(trigger + r, 2), round(trigger + 2 * r, 2)
    if qty >= 1:
        ratio = t1_net_ratio(market, trigger, stop, plan.target1, qty, fx)
        if ratio < MIN_T1_NET_R:
            ok = False
            plan.reasons.append(
                f"pierwszy cel po kosztach daje {ratio:.2f} R (wymagane min. {MIN_T1_NET_R:.2f} R)"
            )
    plan.qty = qty
    plan.risk_pln = round(loss_at_stop_pln(market, trigger, stop, qty, fx), 2) if qty else 0.0
    plan.ok = ok
    return plan
