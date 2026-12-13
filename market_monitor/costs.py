"""Wielkość pozycji i próg rentowności z prowizją oraz poślizgiem.

Zaplanowane 1R to pełna strata przy stopie bez luki: wejście z poślizgiem, wyjście stop minus
poślizg, prowizja obu stron, przeliczenie kursem z wejścia. Luka może przekroczyć to 1R.
"""
from __future__ import annotations

import math

from .markets import (
    GPW_COMMISSION,
    Market,
    US_COMMISSION,
    commission,
    slippage,
)


def initial_risk_pln(
    market: Market,
    entry_price: float,
    entry_fee: float,
    stop: float,
    qty: int,
    fx: float,
    rate: float | None = None,
    minimum: float | None = None,
) -> float:
    """Strata w PLN, gdy sprzedaż idzie po cenie stop minus poślizg.

    `entry_price` jest już ceną wypełnienia (z poślizgiem wejścia), `entry_fee` prowizją od tego wypełnienia.
    """
    if qty <= 0 or fx <= 0:
        return 0.0
    exit_px = float(stop) - slippage(market)
    fee_out = commission(market, max(exit_px, 0.0) * qty, rate, minimum)
    loss_ccy = (float(entry_price) - exit_px) * qty + float(entry_fee) + fee_out
    if loss_ccy <= 0:
        return 0.0
    return loss_ccy * fx


def loss_at_stop_pln(market: Market, trigger: float, stop: float, qty: int, fx: float,
                     rate: float | None = None, minimum: float | None = None) -> float:
    """Strata w PLN dla planowanego wejścia po `trigger` (poślizg doliczany tutaj)."""
    if qty <= 0 or fx <= 0:
        return 0.0
    entry_px = float(trigger) + slippage(market)
    fee_in = commission(market, entry_px * qty, rate, minimum)
    return initial_risk_pln(market, entry_px, fee_in, stop, qty, fx, rate, minimum)


def t1_net_ratio(market: Market, trigger: float, stop: float, target1: float, qty: int, fx: float,
                 rate: float | None = None, minimum: float | None = None) -> float:
    """Wynik netto sprzedaży całej pozycji na pierwszym celu, jako wielokrotność ryzyka (R).

    Liczymy pesymistycznie: wejście z poślizgiem, sprzedaż po celu minus poślizg, prowizje obu stron.
    Wartość ujemna lub bliska zera oznacza, że koszty zjadają ruch do pierwszego celu.
    """
    risk = loss_at_stop_pln(market, trigger, stop, qty, fx, rate, minimum)
    if qty <= 0 or fx <= 0 or risk <= 0:
        return 0.0
    entry_px = float(trigger) + slippage(market)
    exit_px = float(target1) - slippage(market)
    net_ccy = ((exit_px - entry_px) * qty
               - commission(market, entry_px * qty, rate, minimum)
               - commission(market, max(exit_px, 0.0) * qty, rate, minimum))
    return net_ccy * fx / risk


def entry_cost_pln(market: Market, trigger: float, qty: int, fx: float,
                   rate: float | None = None, minimum: float | None = None) -> float:
    """Koszt otwarcia w PLN: notowanie z poślizgiem plus prowizja kupna."""
    if qty <= 0 or fx <= 0:
        return 0.0
    entry_px = float(trigger) + slippage(market)
    fee = commission(market, entry_px * qty, rate, minimum)
    return (entry_px * qty + fee) * fx


def max_qty(
    market: Market,
    trigger: float,
    stop: float,
    risk_pln: float,
    capital_pln: float,
    fx: float,
) -> int:
    """Największa liczba akcji, przy której strata na stopie (z kosztami) nie przekracza ryzyka.

    Jednocześnie koszt otwarcia mieści się w kapitale. Prowizja GPW ma minimum, więc strata
    nie jest idealnie liniowa — szukamy największej sztuki, która jeszcze się mieści.
    """
    if fx <= 0 or trigger <= 0 or risk_pln <= 0 or capital_pln <= 0:
        return 0
    entry_px = float(trigger) + slippage(market)
    if entry_px <= 0:
        return 0
    hi = math.floor(capital_pln / (fx * entry_px))
    if hi < 1:
        return 0
    best = 0
    left, right = 1, hi
    while left <= right:
        mid = (left + right) // 2
        loss = loss_at_stop_pln(market, trigger, stop, mid, fx)
        cost = entry_cost_pln(market, trigger, mid, fx)
        if round(loss, 2) <= risk_pln + 1e-9 and cost <= capital_pln + 1e-6:
            best = mid
            left = mid + 1
        else:
            right = mid - 1
    return best


def breakeven_stop(
    market: Market,
    entry_price: float,
    entry_fee: float,
    original_qty: int,
    remaining_qty: int,
) -> float:
    """Stop po pierwszym celu: sprzedaż reszty po (stop − poślizg) wychodzi na zero po prowizjach.

    Prowizja wejścia jest dzielona na sztukę (`entry_fee / original_qty`). Poziom zaokrąglamy
    w górę do ticka, więc po kosztach zostaje co najwyżej drobny zysk, a nie strata.
    """
    if original_qty <= 0 or remaining_qty <= 0:
        return float(entry_price)
    slip = slippage(market)
    entry_fee_ps = float(entry_fee) / original_qty

    def pnl_at(fill: float) -> float:
        fee_out = commission(market, max(fill, 0.0) * remaining_qty)
        return (fill - entry_price) * remaining_qty - entry_fee_ps * remaining_qty - fee_out

    if market.code == "US":
        fill = (float(entry_price) + entry_fee_ps) / (1 - US_COMMISSION)
    else:
        fill = (float(entry_price) + entry_fee_ps) / (1 - GPW_COMMISSION)
        for _ in range(6):
            gap = pnl_at(fill)
            fill -= gap / remaining_qty
            if abs(gap) < 0.001:
                break
    raw = fill + slip
    ticks = math.ceil(raw / market.tick - 1e-9)
    return round(ticks * market.tick, 4)
