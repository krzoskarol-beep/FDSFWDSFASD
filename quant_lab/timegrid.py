"""Regularna siatka czasowa dla etykiet i cech (AUDIT V2 P0-3).

Przesunięcie `shift(-h)` działa na WIERSZACH. Gdy w danych brakuje świec (wspólna luka wszystkich instrumentów),
„24 wiersze dalej” to więcej niż 24 godziny, więc etykieta próbki treningowej może sięgać do okna walidacji
mimo purge liczonego w czasie. Tu wszystkie przesunięcia działają na siatce o stałym kroku: etykieta z chwili t
kończy się dokładnie w t + h·krok, a gdy w tej chwili nie ma ceny — próbka nie ma etykiety (NaN) i odpada.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

BAR = 3600


def grid(df: pd.DataFrame | pd.Series, bar: int = BAR):
    """Ta sama ramka na pełnej siatce [min, max] co `bar` sekund; brakujące chwile jako NaN (bez uzupełniania)."""
    if len(df) == 0:
        return df
    idx = df.index.to_numpy(dtype=np.int64)
    full = pd.Index(np.arange(idx.min(), idx.max() + bar, bar, dtype=np.int64), name=df.index.name)
    if len(full) == len(idx):
        return df
    return df.reindex(full)


def is_regular(index: pd.Index, bar: int = BAR) -> bool:
    d = np.diff(index.to_numpy(dtype=np.int64))
    return bool(len(d) == 0 or (d == bar).all())


def forward_returns(close: pd.DataFrame | pd.Series, horizon: int, bar: int = BAR):
    """Zwrot od t do t + horizon·bar w czasie rzeczywistym, na indeksie wejścia. Brak ceny na końcu → NaN."""
    g = grid(close, bar)
    fwd = g.shift(-horizon) / g - 1
    return fwd.reindex(close.index)


def label_end(index: pd.Index, horizon: int, bar: int = BAR) -> np.ndarray:
    """Rzeczywisty znacznik czasu końca etykiety (chwila, od której wynik jest znany)."""
    return index.to_numpy(dtype=np.int64) + horizon * bar


def forward_min(series: pd.Series, horizon: int, bar: int = BAR) -> pd.Series:
    """Minimum w oknie (t, t + horizon·bar] w czasie rzeczywistym; brakujące chwile pomijane, okno bez danych → NaN."""
    g = grid(series, bar)
    fm = g[::-1].rolling(horizon, min_periods=1).min()[::-1].shift(-1)
    return fm.reindex(series.index)


def on_grid(func, *frames: pd.DataFrame, bar: int = BAR):
    """Wywołuje `func` na ramkach przeniesionych na regularną siatkę i wraca na indeks pierwszej ramki.
    Dla obliczeń opartych na przesunięciach i oknach kroczących (cechy, wagi agentów)."""
    base = frames[0].index
    out = func(*(grid(f, bar) for f in frames))
    if isinstance(out, dict):
        return {k: v.reindex(base) for k, v in out.items()}
    return out.reindex(base)
