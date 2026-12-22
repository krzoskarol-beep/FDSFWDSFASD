"""Dane TESTOWE (syntetyczne) — wyłącznie do testów jednostkowych bez sieci. Nigdy nie trafiają do bazy
laboratorium ani raportów: dowody działania na prawdziwych danych są w paper-trading/quant-lab/dowody/."""
from __future__ import annotations

import numpy as np
import pandas as pd

SYMS = ["BTC", "ETH", "SOL", "BNB", "XRP", "ADA", "DOGE", "AVAX", "LINK", "LTC"]


def synthetic_panel(n: int = 2500, seed: int = 7, syms=SYMS, start: int = 1_700_000_000) -> dict:
    rng = np.random.default_rng(seed)
    idx = pd.Index(start - start % 3600 + 3600 * np.arange(n), name="ts")
    mkt = rng.normal(0.00005, 0.006, n)
    data = {k: {} for k in ["open", "high", "low", "close", "volume", "taker_buy"]}
    for k, s in enumerate(syms):
        beta = 0.8 + 0.05 * k
        r = beta * mkt + rng.normal(0, 0.004 + 0.0005 * k, n)
        # trochę trendu i powrotu do średniej, żeby strategie miały co robić
        r += 0.0003 * np.sin(np.arange(n) / (200 + 30 * k))
        close = 100 * (1 + k) * np.exp(np.cumsum(r))
        open_ = np.r_[close[0], close[:-1]] * (1 + rng.normal(0, 0.0005, n))
        hi = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, 0.002, n)))
        lo = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, 0.002, n)))
        vol = np.exp(rng.normal(8, 0.5, n)) * (1 + 5 * (np.abs(r) > 0.015))
        tb = vol * np.clip(0.5 + 10 * r + rng.normal(0, 0.03, n), 0.05, 0.95)
        for f, v in zip(["open", "high", "low", "close", "volume", "taker_buy"], [open_, hi, lo, close, vol, tb]):
            data[f][s] = v
    panel = {f: pd.DataFrame(v, index=idx) for f, v in data.items()}
    panel["present"] = panel["close"].notna()
    return panel
