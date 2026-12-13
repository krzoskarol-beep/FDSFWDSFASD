"""Zarządzanie ryzykiem portfela: wielkość ryzyka, limity strat, liczba pozycji, sektory, wyłącznik.

Każda funkcja jest czysta (dane wejściowe → decyzja z powodem), żeby dało się ją przetestować i zalogować.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date

import pandas as pd

from . import config

log = logging.getLogger(__name__)

UNKNOWN_SECTOR = "nieznany"


@dataclass
class Decision:
    ok: bool
    reason: str


def risk_budget_pln(equity: float, market: str, mult: float = 1.0) -> float:
    """Ryzyko na transakcję: % kapitału z konfiguracji (0,5–1%), opcjonalnie zmniejszone przez uczenie."""
    pct = config.RISK_PCT_BY_MARKET.get(market, config.RISK_PCT)
    if not 0.005 <= pct <= 0.01:
        raise ValueError(f"ryzyko {pct:.4f} poza dozwolonym zakresem 0,5–1% kapitału")
    return max(0.0, equity * pct * mult)


def drawdown_pct(equity: pd.Series) -> float:
    if equity is None or len(equity) == 0:
        return 0.0
    return float(max(0.0, -(equity / equity.cummax() - 1).iloc[-1] * 100))


def period_loss_pct(equity: pd.Series, today: date, period: str) -> float:
    """Strata od zamknięcia poprzedniego dnia (`day`) albo poprzedniego tygodnia (`week`), w % (dodatnia = strata)."""
    if equity is None or len(equity) < 2:
        return 0.0
    eq = equity.sort_index()
    ts = pd.Timestamp(today)
    if period == "day":
        base = eq[eq.index < ts]
    else:
        week_start = ts - pd.Timedelta(days=ts.weekday())
        base = eq[eq.index < week_start]
    if base.empty:
        base = eq.iloc[:1]
    ref, cur = float(base.iloc[-1]), float(eq.iloc[-1])
    return max(0.0, (ref - cur) / ref * 100) if ref > 0 else 0.0


def kill_switch(equity: pd.Series) -> Decision:
    dd = drawdown_pct(equity)
    if dd > config.MAX_DD_PCT:
        return Decision(False, f"obsunięcie {dd:.1f}% > {config.MAX_DD_PCT:.0f}% — wyłącznik: tylko tryb papierowy, "
                               f"brak nowych wejść do ręcznego wznowienia")
    return Decision(True, f"obsunięcie {dd:.1f}% (limit {config.MAX_DD_PCT:.0f}%)")


def can_open(symbol: str, sector: str | None, held: dict[str, str], equity: pd.Series, today: date) -> Decision:
    """Czy wolno otworzyć nową pozycję. `held`: symbol → sektor otwartych pozycji (z oczekującymi)."""
    if symbol in held:
        return Decision(False, "spółka już w portfelu")
    if len(held) >= config.MAX_POSITIONS:
        return Decision(False, f"limit pozycji ({config.MAX_POSITIONS})")
    sec = sector or UNKNOWN_SECTOR
    same = sum(1 for s in held.values() if (s or UNKNOWN_SECTOR) == sec)
    if same >= config.MAX_SECTOR_POSITIONS:
        return Decision(False, f"limit ekspozycji na sektor „{sec}” ({config.MAX_SECTOR_POSITIONS} pozycje)")
    day = period_loss_pct(equity, today, "day")
    if day >= config.DAILY_LOSS_LIMIT_PCT:
        return Decision(False, f"dzienny limit straty: −{day:.2f}% (limit {config.DAILY_LOSS_LIMIT_PCT}%)")
    week = period_loss_pct(equity, today, "week")
    if week >= config.WEEKLY_LOSS_LIMIT_PCT:
        return Decision(False, f"tygodniowy limit straty: −{week:.2f}% (limit {config.WEEKLY_LOSS_LIMIT_PCT}%)")
    ks = kill_switch(equity)
    if not ks.ok:
        return ks
    return Decision(True, "w limitach")


def check_books(conn, market, symbol, frames, asof, budget, sector_of):
    """Przed wejściem sprawdź łączne ryzyko aktywnych strategii na tym rynku.
    Korelacja obejmuje tylko zamknięcia sprzed sesji wejścia.
    """
    rows = conn.execute("SELECT symbol, risk_pln FROM book_trades WHERE market=? AND exit_day IS NULL",
                        (market,)).fetchall()
    if any(r["symbol"] == symbol for r in rows):
        return Decision(False, "spółka już w innym portfelu")
    if len(rows) >= config.MAX_POSITIONS:
        return Decision(False, "łączny limit pozycji")
    if sum(r["risk_pln"] for r in rows) + budget > config.CAPITAL * config.BOOK_RISK_LIMIT:
        return Decision(False, "łączny limit ryzyka strategii")
    if rows and sum((sector_of(r["symbol"]) or UNKNOWN_SECTOR) == (sector_of(symbol) or UNKNOWN_SECTOR)
                    for r in rows) >= config.MAX_SECTOR_POSITIONS:
        return Decision(False, "łączny limit sektora")
    for row in rows:
        other = row["symbol"]
        if other not in frames or symbol not in frames:
            return Decision(False, "brak danych do porównania pozycji")
        raw = pd.concat([frames[k]["close"] for k in (symbol, other)], axis=1)
        returns = raw.loc[raw.index < asof].pct_change(fill_method=None).dropna().tail(config.BOOK_CORRELATION_DAYS)
        if len(returns) < config.BOOK_CORRELATION_DAYS or (returns.std() == 0).any():
            return Decision(False, "za mało danych do oceny korelacji")
        rho = returns.iloc[:, 0].corr(returns.iloc[:, 1])
        if pd.isna(rho) or rho >= config.BOOK_CORRELATION_LIMIT:
            return Decision(False, f"wysoka lub nieznana korelacja z {other} ({rho:.2f})")
    return Decision(True, "w limitach")
