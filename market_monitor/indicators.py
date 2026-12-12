"""Wskaźniki techniczne liczone na świecach (DataFrame z kolumnami open/high/low/close/volume)."""
from __future__ import annotations

import numpy as np
import pandas as pd


def vwap(df: pd.DataFrame) -> pd.Series:
    """Narastający VWAP z ceny typowej (H+L+C)/3. Świece bez wolumenu są pomijane."""
    tp = (df["high"] + df["low"] + df["close"]) / 3
    vol = df["volume"].fillna(0)
    cum_v = vol.cumsum()
    return (tp * vol).cumsum() / cum_v.replace(0, np.nan)


def opening_range(df: pd.DataFrame, session_start: pd.Timestamp, minutes: int) -> tuple[float, float]:
    """Szczyt i dołek pierwszych `minutes` minut sesji."""
    end = session_start + pd.Timedelta(minutes=minutes)
    window = df[(df.index >= session_start) & (df.index < end)]
    if window.empty:
        raise ValueError("brak świec w zakresie otwarcia")
    return float(window["high"].max()), float(window["low"].min())


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    """RSI Wildera."""
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    rs = gain / loss
    out = 100 - 100 / (1 + rs)
    return out.where(loss != 0, 100.0)


def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    prev = df["close"].shift()
    tr = pd.concat(
        [df["high"] - df["low"], (df["high"] - prev).abs(), (df["low"] - prev).abs()], axis=1
    ).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def sma(close: pd.Series, n: int) -> pd.Series:
    return close.rolling(n).mean()
