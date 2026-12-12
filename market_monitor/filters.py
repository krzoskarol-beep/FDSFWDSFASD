"""Filtry jakości sygnału ORB, wspólne dla handlu papierowego i backtestu.

Każdy filtr jest opcjonalny i włączany konfiguracją (SignalConfig). Dzięki temu backtest
może porównać warianty, a handel używa dokładnie tej samej logiki co test.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import pandas as pd

from .indicators import vwap


@dataclass(frozen=True)
class SignalConfig:
    name: str = "bazowa"
    or_minutes: int = 15
    regime: bool = False              # indeks nad swoim VWAP z bieżącej sesji
    rs_min: float | None = None       # przewaga zmiany spółki nad zmianą indeksu (pkt proc.)
    relvol_min: float | None = None   # wolumen zakresu otwarcia / średnia z poprzednich sesji
    partial: bool = True              # połowa przy 1R; False = cała pozycja do 2R

    def to_dict(self) -> dict:
        return asdict(self)


RELVOL_LOOKBACK = 10
RELVOL_MIN_HISTORY = 5


def change_pct(bars: pd.DataFrame, prev_close: float | None) -> float | None:
    if bars is None or bars.empty or not prev_close:
        return None
    return (float(bars["close"].iloc[-1]) / prev_close - 1) * 100


def opening_volume_ratio(today_or_volume: float, history: list[float]) -> float | None:
    """Wolumen dzisiejszego zakresu otwarcia względem średniej z ostatnich sesji."""
    hist = [v for v in history[-RELVOL_LOOKBACK:] if v and v > 0]
    if len(hist) < RELVOL_MIN_HISTORY:
        return None
    return today_or_volume / (sum(hist) / len(hist))


def check(
    cfg: SignalConfig,
    *,
    stock_bars: pd.DataFrame,
    stock_prev: float | None,
    index_bars: pd.DataFrame | None,
    index_prev: float | None,
    or_volume_history: list[float],
) -> tuple[bool, list[str]]:
    """Zwraca (czy przepuścić sygnał, powody). Brak danych przy włączonym filtrze blokuje."""
    reasons: list[str] = []
    ok = True

    if cfg.regime:
        if index_bars is None or index_bars.empty:
            return False, ["filtr rynku: brak świec indeksu"]
        idx_last = float(index_bars["close"].iloc[-1])
        if float(index_bars["volume"].fillna(0).sum()) > 0:
            ref = vwap(index_bars).dropna()
            label = "VWAP"
        else:
            # Yahoo podaje WIG20 bez wolumenu: zamiast VWAP średnia ceny typowej (TWAP).
            ref = ((index_bars["high"] + index_bars["low"] + index_bars["close"]) / 3).expanding().mean()
            label = "średnią sesji (TWAP)"
        if ref.empty:
            return False, ["filtr rynku: brak świec indeksu"]
        above = idx_last > float(ref.iloc[-1])
        reasons.append(f"indeks {'nad' if above else 'pod'} {label}")
        ok &= above

    if cfg.rs_min is not None:
        s_chg = change_pct(stock_bars, stock_prev)
        i_chg = change_pct(index_bars, index_prev) if index_bars is not None else None
        if s_chg is None or i_chg is None:
            return False, reasons + ["siła względna: brak danych"]
        edge = s_chg - i_chg
        reasons.append(f"siła względna {edge:+.2f} pkt proc. (min. {cfg.rs_min:+.2f})")
        ok &= edge >= cfg.rs_min

    if cfg.relvol_min is not None:
        today = float(stock_bars["volume"].sum()) if not stock_bars.empty else 0.0
        ratio = opening_volume_ratio(today, or_volume_history)
        if ratio is None:
            return False, reasons + ["wolumen względny: za krótka historia"]
        reasons.append(f"wolumen otwarcia {ratio:.2f}× średniej (min. {cfg.relvol_min:.2f})")
        ok &= ratio >= cfg.relvol_min

    return bool(ok), reasons


# Warianty porównywane w backteście. Mała, z góry ustalona lista ogranicza dopasowanie do historii.
VARIANTS: list[SignalConfig] = [
    SignalConfig("bazowa"),
    SignalConfig("bez-połowy", partial=False),
    SignalConfig("rynek", regime=True),
    SignalConfig("siła", rs_min=0.5),
    SignalConfig("wolumen", relvol_min=1.5),
    SignalConfig("rynek+siła", regime=True, rs_min=0.5),
    SignalConfig("rynek+siła+wolumen", regime=True, rs_min=0.5, relvol_min=1.5),
    SignalConfig("rynek+siła+wolumen bez-połowy", regime=True, rs_min=0.5, relvol_min=1.5, partial=False),
    SignalConfig("ORB30 rynek+siła", or_minutes=30, regime=True, rs_min=0.5),
]


def variant(name: str) -> SignalConfig:
    for cfg in VARIANTS:
        if cfg.name == name:
            return cfg
    raise ValueError(f"nieznany wariant: {name}. Dostępne: {', '.join(c.name for c in VARIANTS)}")
