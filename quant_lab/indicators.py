"""Wskaźniki liczone wyłącznie z danych do bieżącej świecy włącznie (bez zaglądania w przyszłość)."""
from __future__ import annotations

import numpy as np
import pandas as pd


def returns(close: pd.DataFrame, n: int = 1) -> pd.DataFrame:
    return close / close.shift(n) - 1


def sma(x: pd.DataFrame, n: int) -> pd.DataFrame:
    return x.rolling(n, min_periods=n).mean()


def ema(x: pd.DataFrame, n: int) -> pd.DataFrame:
    return x.ewm(span=n, adjust=False, min_periods=n).mean()


def rsi(close: pd.DataFrame, n: int = 14) -> pd.DataFrame:
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    rs = up / dn.replace(0, np.nan)
    return 100 - 100 / (1 + rs)


def atr(high: pd.DataFrame, low: pd.DataFrame, close: pd.DataFrame, n: int = 14) -> pd.DataFrame:
    pc = close.shift(1)
    tr = np.maximum(high - low, np.maximum((high - pc).abs(), (low - pc).abs()))
    return pd.DataFrame(tr, index=close.index, columns=close.columns).ewm(alpha=1 / n, adjust=False,
                                                                          min_periods=n).mean()


def vol(close: pd.DataFrame, n: int = 24) -> pd.DataFrame:
    return np.log(close).diff().rolling(n, min_periods=max(5, n // 2)).std()


def zscore(x: pd.DataFrame, n: int) -> pd.DataFrame:
    m = x.rolling(n, min_periods=max(5, n // 2)).mean()
    s = x.rolling(n, min_periods=max(5, n // 2)).std()
    return (x - m) / s.replace(0, np.nan)


def hold_state(entry: pd.DataFrame, exit_: pd.DataFrame) -> pd.DataFrame:
    """Stan pozycji z sygnałów wejścia/wyjścia: 1 od wejścia do wyjścia (wyjście ma pierwszeństwo)."""
    s = pd.DataFrame(np.nan, index=entry.index, columns=entry.columns)
    s[entry.fillna(False).astype(bool)] = 1.0
    s[exit_.fillna(False).astype(bool)] = 0.0
    return s.ffill().fillna(0.0)


def hold_for(entry: pd.DataFrame, bars: int) -> pd.DataFrame:
    """Pozycja utrzymywana przez `bars` świec od sygnału."""
    e = entry.fillna(False).astype(float)
    return (e.rolling(bars, min_periods=1).max() > 0).astype(float)


def normalize_weights(raw: pd.DataFrame, max_w: float = 1.0, gross: float = 1.0) -> pd.DataFrame:
    w = raw.clip(lower=0).fillna(0.0)
    s = w.sum(axis=1)
    w = w.div(s.where(s > gross, gross), axis=0) * gross
    return w.clip(upper=max_w)


def every(index: pd.Index, n: int) -> np.ndarray:
    return (np.arange(len(index)) % max(1, n)) == 0


def sample_and_hold(w: pd.DataFrame, n: int) -> pd.DataFrame:
    """Przelicza wagi co n świec i trzyma je pomiędzy (rebalans okresowy)."""
    if n <= 1:
        return w
    m = every(w.index, n)
    out = w.copy()
    out.loc[~m] = np.nan
    return out.ffill().fillna(0.0)
