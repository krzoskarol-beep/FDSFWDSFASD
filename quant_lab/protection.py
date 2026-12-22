"""AI Capital Protection — ochrona wypracowanego zysku (rozdz. 25).

    peak_profit      = max(previous_peak_profit, current_equity − initial_capital)
    protected_profit = peak_profit × protection_ratio
    exit_threshold   = initial_capital + protected_profit

Ochrona włącza się dopiero po osiągnięciu minimalnego zysku. Próg nigdy nie spada w trakcie aktywnego
cyklu (zapadka). Sprawdzenie po każdej aktualizacji rynku (każda świeca). Wyjście jest wykonywane jak
zlecenie rynkowe na kolejnej cenie — przy gwałtownym ruchu wykonanie może być PONIŻEJ progu; różnica jest
zapisywana jako `shortfall`. Warianty A–H działają równolegle na tych samych danych.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass

import numpy as np

VARIANTS = {"A": 0.5, "B": 0.6, "C": 0.7, "D": 0.8, "E": 0.9, "F": "atr", "G": "vol", "H": "risk_model"}


@dataclass
class ProtectionState:
    variant: str
    initial: float
    cycle: int = 1
    peak_profit: float = 0.0
    threshold: float | None = None
    active: bool = False
    exited: bool = False
    cooldown: int = 0
    ath_equity: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ProtectionInputs:
    equity: float
    atr_usd: float = 0.0           # suma qty × ATR pozycji (zmienność portfela w USD na świecę)
    vol_annual: float = 0.0        # roczna zmienność portfela
    var99_24h: float = 0.0         # 99% VaR portfela na 24h w USD (model ryzyka)
    liquidity_usd: float = math.inf
    corr: float = 0.0


class CapitalProtection:
    def __init__(self, variant: str, initial: float, min_profit: float = 0.03, atr_k: float = 3.0,
                 vol_c: float = 0.5, cooldown_bars: int = 24):
        if variant not in VARIANTS:
            raise ValueError(variant)
        self.cfg = VARIANTS[variant]
        self.min_profit = min_profit
        self.atr_k = atr_k
        self.vol_c = vol_c
        self.cooldown_bars = cooldown_bars
        self.s = ProtectionState(variant, initial, ath_equity=initial)
        self.history: list[dict] = []

    def ratio(self, x: ProtectionInputs) -> float:
        if isinstance(self.cfg, float):
            return self.cfg
        if self.cfg == "vol":  # wyższa zmienność → więcej miejsca (niższy udział chroniony), w granicach 50–90%
            return float(np.clip(0.9 - self.vol_c * x.vol_annual, 0.5, 0.9))
        return 0.7

    def candidate(self, x: ProtectionInputs) -> float:
        s = self.s
        if self.cfg == "atr":
            return max(s.initial, x.equity - self.atr_k * x.atr_usd) if x.atr_usd > 0 else s.initial + 0.7 * s.peak_profit
        if self.cfg == "risk_model":
            # wyjście, gdy 99% VaR 24h przekracza bufor ponad połową szczytowego zysku
            return s.initial + 0.5 * s.peak_profit
        return s.initial + s.peak_profit * self.ratio(x)

    def update(self, x: ProtectionInputs, ts: int | None = None) -> str | None:
        """Zwraca 'exit', gdy należy zamknąć pozycje, 'activated' przy aktywacji, None w pozostałych."""
        s = self.s
        s.ath_equity = max(s.ath_equity, x.equity)
        if s.exited:
            if s.cooldown > 0:
                s.cooldown -= 1
                return None
            # nowy cykl inwestycyjny od bieżącej wartości
            s.cycle += 1
            s.initial, s.peak_profit, s.threshold, s.active, s.exited = x.equity, 0.0, None, False, False
            self.history.append({"ts": ts, "event": "new_cycle", "equity": x.equity})
            return "new_cycle"
        s.peak_profit = max(s.peak_profit, x.equity - s.initial)
        event = None
        if not s.active and s.peak_profit >= self.min_profit * s.initial:
            s.active = True
            event = "activated"
        if s.active:
            cand = self.candidate(x)
            s.threshold = cand if s.threshold is None else max(s.threshold, cand)  # zapadka: nigdy w dół
            breach = x.equity <= s.threshold
            if self.cfg == "risk_model":
                breach = breach or (x.var99_24h > 0 and x.equity - x.var99_24h < s.threshold)
            if breach:
                s.exited = True
                s.cooldown = self.cooldown_bars
                event = "exit"
        if event:
            self.history.append({"ts": ts, "event": event, "equity": x.equity, "threshold": s.threshold,
                                 "peak_profit": s.peak_profit, "cycle": s.cycle})
        return event

    def record_execution(self, exec_equity: float) -> float:
        """Po wykonaniu wyjścia: różnica między progiem a faktyczną wartością (luka cenowa)."""
        th = self.s.threshold or exec_equity
        shortfall = th - exec_equity
        if self.history:
            self.history[-1]["exec_equity"] = exec_equity
            self.history[-1]["shortfall"] = shortfall
        return shortfall


def monitor(equity_series: np.ndarray, initial: float, state: ProtectionState | None, positions_corr: float,
            market_vol: float, liquidity_usd: float, bars_per_hour: float = 1.0) -> dict:
    """Wszystkie wielkości monitorowane przez moduł (rozdz. 25)."""
    eq = np.asarray(equity_series, dtype=float)
    cur = float(eq[-1]) if len(eq) else initial
    ath = float(eq.max()) if len(eq) else initial
    peak_profit = state.peak_profit if state else max(0.0, ath - initial)
    lookback = eq[-25:] if len(eq) >= 25 else eq
    prof = lookback - initial
    giveback = 0.0
    if len(prof) > 1 and peak_profit > 0:
        giveback = float(max(0.0, prof.max() - prof[-1]) / peak_profit / (len(prof) / bars_per_hour))
    return {"equity": cur, "ath_equity": ath, "cycle_peak_profit": peak_profit,
            "drawdown": 1 - cur / ath if ath > 0 else 0.0, "profit_giveback_per_hour": giveback,
            "market_vol": market_vol, "liquidity_usd": liquidity_usd, "positions_corr": positions_corr,
            "threshold": state.threshold if state else None, "active": state.active if state else False}
