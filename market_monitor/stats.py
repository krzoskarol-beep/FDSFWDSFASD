"""Statystyki serii transakcji. Liczone z zamkniętych wyników, bez pobierania danych z sieci."""
from __future__ import annotations

import math
from dataclasses import dataclass

from .rules import BLOCK_SIZE

_EPS = 0.005  # pół grosza: drobniejsze wyniki traktujemy jak zero


@dataclass
class Trade:
    pnl_pln: float
    r_multiple: float | None
    rules_followed: bool | None = None
    symbol: str = ""
    closed_at: str = ""
    emotion: str | None = None
    mistake: str | None = None
    note: str | None = None
    order_id: int | None = None
    exit_reason: str | None = None


@dataclass
class SeriesStats:
    n: int
    wins: int
    losses: int
    scratches: int
    win_rate: float | None
    avg_win_r: float | None
    avg_loss_r: float | None
    expectancy_r: float | None
    expectancy_pln: float | None
    profit_factor: float | None
    max_drawdown_pln: float
    max_drawdown_pct: float | None
    longest_losing_streak: int


@dataclass
class Block:
    start: int
    end: int
    stats: SeriesStats
    kind: str  # "blok" albo "ostatnie"


def _outcome(pnl: float) -> str:
    if pnl > _EPS:
        return "win"
    if pnl < -_EPS:
        return "loss"
    return "scratch"


def series_stats(trades: list[Trade], start_capital: float = 10_000.0) -> SeriesStats:
    """Trafność, średnie R, oczekiwana wartość, profit factor, obsunięcie i seria strat.

    Trafność liczy wygrane do wszystkich zamknięć (zera są w mianowniku).
    Oczekiwana wartość w R to średnia R tam, gdzie R jest zapisane.
    Obsunięcie idzie po krzywej kapitału od `start_capital`.
    """
    n = len(trades)
    wins = [t for t in trades if _outcome(t.pnl_pln) == "win"]
    losses = [t for t in trades if _outcome(t.pnl_pln) == "loss"]
    scratches = n - len(wins) - len(losses)
    win_rs = [t.r_multiple for t in wins if t.r_multiple is not None]
    loss_rs = [t.r_multiple for t in losses if t.r_multiple is not None]
    all_rs = [t.r_multiple for t in trades if t.r_multiple is not None]
    gross_profit = sum(t.pnl_pln for t in wins)
    gross_loss = sum(t.pnl_pln for t in losses)  # ujemna
    if gross_loss < 0:
        profit_factor: float | None = gross_profit / abs(gross_loss)
    elif gross_profit > 0:
        profit_factor = math.inf
    else:
        profit_factor = None

    equity = float(start_capital)
    peak = equity
    max_dd = 0.0
    streak = best_streak = 0
    for t in trades:
        equity += t.pnl_pln
        peak = max(peak, equity)
        max_dd = max(max_dd, peak - equity)
        if _outcome(t.pnl_pln) == "loss":
            streak += 1
            best_streak = max(best_streak, streak)
        else:
            streak = 0
    return SeriesStats(
        n=n,
        wins=len(wins),
        losses=len(losses),
        scratches=scratches,
        win_rate=(len(wins) / n) if n else None,
        avg_win_r=(sum(win_rs) / len(win_rs)) if win_rs else None,
        avg_loss_r=(sum(loss_rs) / len(loss_rs)) if loss_rs else None,
        expectancy_r=(sum(all_rs) / len(all_rs)) if all_rs else None,
        expectancy_pln=(sum(t.pnl_pln for t in trades) / n) if n else None,
        profit_factor=profit_factor,
        max_drawdown_pln=max_dd,
        max_drawdown_pct=(max_dd / peak) if peak > 0 else None,
        longest_losing_streak=best_streak,
    )


def iter_blocks(
    trades: list[Trade],
    size: int = BLOCK_SIZE,
    start_capital: float = 10_000.0,
) -> list[Block]:
    """Kolejne bloki po `size` transakcji oraz okno ostatnich `size`, gdy nie pokrywa się z blokiem.

    Seria krótsza niż `size` nie dostaje osobnego bloku — jest tylko w statystyce całości.
    """
    if len(trades) < size:
        return []
    blocks: list[Block] = []
    for i in range(0, len(trades), size):
        chunk = trades[i : i + size]
        blocks.append(Block(i + 1, i + len(chunk), series_stats(chunk, start_capital), "blok"))
    latest_start = len(trades) - size + 1
    if not any(b.start == latest_start and b.end == len(trades) and (b.end - b.start + 1) == size for b in blocks):
        chunk = trades[-size:]
        blocks.append(Block(latest_start, len(trades), series_stats(chunk, start_capital), "ostatnie"))
    return blocks


def _fmt_r(value: float | None) -> str:
    return "—" if value is None else f"{value:.2f} R"


def _fmt_pln(value: float | None) -> str:
    return "—" if value is None else f"{value:.2f} zł"


def format_stats(title: str, stats: SeriesStats) -> str:
    if stats.profit_factor is None:
        pf = "—"
    elif math.isinf(stats.profit_factor):
        pf = "∞"
    else:
        pf = f"{stats.profit_factor:.2f}"
    win = "—" if stats.win_rate is None else f"{stats.win_rate * 100:.1f}%"
    dd_pct = "—" if stats.max_drawdown_pct is None else f"{stats.max_drawdown_pct * 100:.1f}%"
    return "\n".join(
        [
            f"=== {title} ===",
            f"Transakcji: {stats.n} (wygrane {stats.wins}, przegrane {stats.losses}, na zero {stats.scratches})",
            f"Trafność: {win}",
            f"Średni zysk: {_fmt_r(stats.avg_win_r)}",
            f"Średnia strata: {_fmt_r(stats.avg_loss_r)}",
            f"Oczekiwana wartość: {_fmt_r(stats.expectancy_r)} / {_fmt_pln(stats.expectancy_pln)}",
            f"Profit factor: {pf}",
            f"Maks. obsunięcie: {stats.max_drawdown_pln:.2f} zł ({dd_pct})",
            f"Najdłuższa seria strat: {stats.longest_losing_streak}",
        ]
    )


def _rule_line(label: str, group: list[Trade], start_capital: float) -> str:
    if not group:
        return f"{label}: brak transakcji"
    stats = series_stats(group, start_capital)
    return (
        f"{label} (n={stats.n}): oczekiwana wartość "
        f"{_fmt_r(stats.expectancy_r)} / {_fmt_pln(stats.expectancy_pln)}"
    )


def rule_break_cost_r(trades: list[Trade]) -> float | None:
    """Różnica średniego R: przestrzegane − złamane (ujemna = złamanie kosztuje).

    Pomysł jak w plainbook (PolyForm — tylko idea): koszt złamanej zasady w R. Własny kod.
    """
    followed = [t.r_multiple for t in trades if t.rules_followed is True and t.r_multiple is not None]
    broken = [t.r_multiple for t in trades if t.rules_followed is False and t.r_multiple is not None]
    if not followed or not broken:
        return None
    return float(sum(followed) / len(followed) - sum(broken) / len(broken))


def format_rules(trades: list[Trade], start_capital: float = 10_000.0) -> str:
    followed = [t for t in trades if t.rules_followed is True]
    broken = [t for t in trades if t.rules_followed is False]
    unknown = [t for t in trades if t.rules_followed is None]
    cost = rule_break_cost_r(trades)
    cost_line = ("Koszt złamania zasady: brak wspólnych R do porównania" if cost is None
                 else f"Koszt złamania zasady: {cost:+.2f} R (średnie R przestrzegane − złamane)")
    return "\n".join(
        [
            "=== Zasady ===",
            _rule_line("Przestrzegane", followed, start_capital),
            _rule_line("Złamane", broken, start_capital),
            f"Bez oceny zasad: {len(unknown)}",
            cost_line,
        ]
    )


def format_report(
    trades: list[Trade],
    start_capital: float = 10_000.0,
    overall_title: str = "Cała seria",
) -> str:
    parts = [format_stats(overall_title, series_stats(trades, start_capital))]
    blocks = iter_blocks(trades, BLOCK_SIZE, start_capital)
    if not blocks:
        parts.append("Seria krótsza niż 20 transakcji — brak osobnego bloku.")
    else:
        for block in blocks:
            if block.kind == "ostatnie":
                title = f"Ostatnie 20 (transakcje {block.start}–{block.end})"
            else:
                title = f"Blok {block.start}–{block.end}"
            parts.append(format_stats(title, block.stats))
    parts.append(format_rules(trades, start_capital))
    return "\n\n".join(parts)
