"""Wyłącznik bezpieczeństwa: blokuje nowe pozycje po zbyt dużym obsunięciu albo serii strat.

Liczy się tylko historia po ostatnim ręcznym wznowieniu (komenda `resume`), żeby po analizie
i decyzji można było zacząć od nowa, ale nigdy automatycznie.
"""
from __future__ import annotations

from dataclasses import dataclass

from . import db
from .rules import KILL_DRAWDOWN_PCT, KILL_LOSING_STREAK

RESUME_KEY = "resume_after"


@dataclass
class KillState:
    halted: bool
    drawdown_pct: float
    losing_streak: int
    message: str


def evaluate(pnls: list[float], start_capital: float,
             max_dd_pct: float = KILL_DRAWDOWN_PCT, max_streak: int = KILL_LOSING_STREAK) -> KillState:
    """pnls: zrealizowane wyniki transakcji w PLN, w kolejności zamknięcia."""
    equity = peak = start_capital
    max_dd = 0.0
    for pnl in pnls:
        equity += pnl
        peak = max(peak, equity)
        max_dd = max(max_dd, (peak - equity) / peak * 100 if peak > 0 else 0.0)
    current_dd = (peak - equity) / peak * 100 if peak > 0 else 0.0
    streak = 0
    for pnl in reversed(pnls):
        if pnl < -0.005:
            streak += 1
        else:
            break
    reasons = []
    if current_dd >= max_dd_pct:
        reasons.append(f"obsunięcie {current_dd:.1f}% ≥ {max_dd_pct:.1f}%")
    if streak >= max_streak:
        reasons.append(f"{streak} strat z rzędu ≥ {max_streak}")
    halted = bool(reasons)
    msg = ("WYŁĄCZNIK: " + "; ".join(reasons) + ". Nowe pozycje wstrzymane do ręcznego wznowienia (resume)."
           if halted else f"Wyłącznik OK: obsunięcie {current_dd:.1f}%, seria strat {streak}.")
    return KillState(halted, round(current_dd, 2), streak, msg)


def state(conn) -> KillState:
    resume_after = db.get_setting(conn, RESUME_KEY)
    q = "SELECT ts, amount FROM ledger WHERE order_id IS NOT NULL"
    args: tuple = ()
    if resume_after:
        q += " AND ts > ?"
        args = (resume_after,)
    rows = conn.execute(q + " ORDER BY ts, id", args).fetchall()
    base = db.balance(conn) - sum(r[1] for r in rows)
    return evaluate([float(r[1]) for r in rows], base)


def resume(conn, now_iso: str, straz: dict | None = None) -> KillState:
    """Ręczne wznowienie: tylko człowiek przy terminalu (blokada_live.operator). Zwraca stan sprzed wznowienia."""
    from . import blokada_live

    before = state(conn)
    blokada_live.operator("WZNOWIENIE", **(straz or {}))
    db.set_setting(conn, RESUME_KEY, now_iso)
    return before

