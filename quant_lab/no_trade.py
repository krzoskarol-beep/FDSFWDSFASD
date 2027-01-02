"""Mechanizm NO TRADE (AUDIT V2 pkt 13): pozostań w gotówce, gdy oczekiwana przewaga po kosztach jest za mała.

Przewaga sygnału instrumentu w chwili t = średni zrealizowany zwrot z `horizon` godzin po wcześniejszych chwilach,
w których strategia trzymała ten instrument — tylko z próbek, których etykieta skończyła się przed t (koniec
etykiety = chwila sygnału + horyzont, w czasie rzeczywistym — timegrid). Pozycja zostaje, gdy przewaga >
koszt w obie strony + margines; w przeciwnym razie waga 0. Przy zbyt małej liczbie próbek (< `min_obs`):
domyślnie gotówka (zasada ostrożności), chyba że `cold_start="trade"`.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .timegrid import forward_returns, grid


def edge(W: pd.DataFrame, close: pd.DataFrame, horizon: int = 24) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(przewaga znana w t, liczba próbek znana w t) dla każdego instrumentu."""
    base = W.index
    Wg, Cg = grid(W.reindex(columns=close.columns)), grid(close)
    fr = forward_returns(Cg, horizon)
    active = Wg.fillna(0) > 0
    x = fr.where(active)
    s = x.fillna(0.0).cumsum().shift(horizon)            # wynik sygnału z t znany dopiero w t + horyzont
    n = x.notna().astype(float).cumsum().shift(horizon)
    e = (s / n.replace(0, np.nan))
    return e.reindex(base), n.reindex(base).fillna(0.0)


def apply(W: pd.DataFrame, close: pd.DataFrame, cost_roundtrip: float, horizon: int = 24, margin: float = 0.0,
          min_obs: int = 200, cold_start: str = "cash") -> tuple[pd.DataFrame, dict]:
    e, n = edge(W, close, horizon)
    ok = e > cost_roundtrip + margin
    if cold_start == "trade":
        ok = ok | (n < min_obs)
    else:
        ok = ok & (n >= min_obs)
    W2 = W.where(ok.reindex(columns=W.columns).fillna(False), 0.0)
    held = (W.sum(axis=1) > 0)
    stats = {"hours_signal": int(held.sum()), "hours_after_filter": int((W2.sum(axis=1) > 0).sum()),
             "blocked_share": round(float(1 - (W2.sum(axis=1) > 0).sum() / max(held.sum(), 1)), 3)}
    return W2, stats
