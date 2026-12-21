"""Metryki strategii i statystyka wielokrotnego testowania (rozdz. 24, 37).

Deflated Sharpe Ratio (Bailey, López de Prado 2014) liczony z liczbą wszystkich prób laboratorium.
Wariancję Sharpe'a między próbami bierzemy z danych (przekrój wszystkich strategii), a gdy jest ich za
mało — z założenia hipotezy zerowej 1/(T−1). Minimalna długość próby (MinTRL) i PSR raportowane obok.
"""
from __future__ import annotations

import math
from statistics import NormalDist

import numpy as np
import pandas as pd

_N = NormalDist()
EULER = 0.5772156649015329
HOURS_YEAR = 24 * 365


def _ret(eq: np.ndarray) -> np.ndarray:
    eq = np.asarray(eq, dtype=float)
    return eq[1:] / eq[:-1] - 1 if len(eq) > 1 else np.array([])


def max_drawdown(eq) -> float:
    eq = np.asarray(eq, dtype=float)
    if len(eq) == 0:
        return 0.0
    peak = np.maximum.accumulate(eq)
    return float(np.max(1 - eq / peak))


def sortino(r: np.ndarray, periods: int = HOURS_YEAR) -> float:
    if len(r) < 10:
        return float("nan")
    dn = r[r < 0]
    dd = math.sqrt((dn ** 2).sum() / len(r)) if len(dn) else 0.0
    return float(r.mean() / dd * math.sqrt(periods)) if dd > 0 else (float("inf") if r.mean() > 0 else 0.0)


def sharpe(r: np.ndarray, periods: int = HOURS_YEAR) -> float:
    if len(r) < 10 or r.std(ddof=1) == 0:
        return float("nan")
    return float(r.mean() / r.std(ddof=1) * math.sqrt(periods))


def profit_factor(trades: list[float]) -> float:
    g = sum(t for t in trades if t > 0)
    l_ = -sum(t for t in trades if t < 0)
    return g / l_ if l_ > 0 else (float("inf") if g > 0 else float("nan"))


def stability(eq) -> float:
    """R² dopasowania prostej do logarytmu kapitału (1 = równy wzrost/spadek)."""
    eq = np.asarray(eq, dtype=float)
    if len(eq) < 10 or (eq <= 0).any():
        return float("nan")
    y = np.log(eq)
    x = np.arange(len(y))
    c = np.corrcoef(x, y)[0, 1]
    return float(c * c * np.sign(y[-1] - y[0])) if np.isfinite(c) else 0.0


def expected_max_sr(n_trials: int, var_sr: float) -> float:
    if n_trials <= 1:
        return 0.0
    sd = math.sqrt(max(var_sr, 1e-18))
    return sd * ((1 - EULER) * _N.inv_cdf(1 - 1 / n_trials) + EULER * _N.inv_cdf(1 - 1 / (n_trials * math.e)))


def psr(r: np.ndarray, sr_benchmark: float = 0.0) -> float:
    """Probabilistic Sharpe Ratio (na okres)."""
    t = len(r)
    if t < 30 or r.std(ddof=1) == 0:
        return float("nan")
    sr = r.mean() / r.std(ddof=1)
    c = r - r.mean()
    s0 = r.std(ddof=0)
    skew = (c ** 3).mean() / s0 ** 3
    kurt = (c ** 4).mean() / s0 ** 4
    den = 1 - skew * sr + (kurt - 1) / 4 * sr ** 2
    if den <= 0:
        return float("nan")
    return float(_N.cdf((sr - sr_benchmark) * math.sqrt(t - 1) / math.sqrt(den)))


def deflated_sharpe(r: np.ndarray, n_trials: int, var_sr_trials: float | None = None) -> dict:
    t = len(r)
    if t < 30 or r.std(ddof=1) == 0:
        return {"dsr": float("nan"), "n_trials": n_trials, "t": t}
    var = var_sr_trials if var_sr_trials and var_sr_trials > 0 else 1.0 / (t - 1)
    sr0 = expected_max_sr(n_trials, var)
    return {"dsr": psr(r, sr0), "sr0_period": sr0, "n_trials": n_trials, "t": t,
            "var_source": "przekrój prób" if var_sr_trials else "H0: 1/(T-1)"}


def min_track_record(r: np.ndarray, sr_target: float = 0.0, alpha: float = 0.05) -> float:
    """Minimalna liczba obserwacji, by PSR(sr_target) ≥ 1−alpha (Bailey, López de Prado 2012)."""
    if len(r) < 30 or r.std(ddof=1) == 0:
        return float("nan")
    sr = r.mean() / r.std(ddof=1)
    if sr <= sr_target:
        return float("inf")
    c = r - r.mean()
    s0 = r.std(ddof=0)
    skew = (c ** 3).mean() / s0 ** 3
    kurt = (c ** 4).mean() / s0 ** 4
    z = _N.inv_cdf(1 - alpha)
    return float(1 + (1 - skew * sr + (kurt - 1) / 4 * sr ** 2) * (z / (sr - sr_target)) ** 2)


def summarize(eq: np.ndarray, trades: list[float], stress_eq: np.ndarray | None = None, initial: float = 6000.0,
              fees: float = 0.0, slippage: float = 0.0, periods: int = HOURS_YEAR) -> dict:
    eq = np.asarray(eq, dtype=float)
    r = _ret(eq)
    net = float(eq[-1] / initial - 1) if len(eq) else 0.0
    stress_net = float(stress_eq[-1] / initial - 1) if stress_eq is not None and len(stress_eq) else float("nan")
    wins = [t for t in trades if t > 0]
    out = {
        "net_return": net, "max_drawdown": max_drawdown(eq), "sortino": sortino(r, periods),
        "sharpe": sharpe(r, periods), "profit_factor": profit_factor(trades), "stability": stability(eq),
        "stress_net_return": stress_net,
        "cost_robustness": (stress_net - net) if math.isfinite(stress_net) else float("nan"),
        "n_trades": len(trades), "win_rate": len(wins) / len(trades) if trades else float("nan"),
        "expectancy_usd": float(np.mean(trades)) if trades else float("nan"),
        "fees": fees, "slippage": slippage, "bars": len(eq), "psr": psr(r),
        "min_track_record_bars": min_track_record(r),
        "sr_period": float(r.mean() / r.std(ddof=1)) if len(r) > 10 and r.std(ddof=1) > 0 else float("nan"),
    }
    return out


def normalize(values: pd.Series, higher_better: bool = True) -> pd.Series:
    """Normalizacja rangowa do [0,1] (odporna na wartości skrajne); NaN → 0 (najgorzej)."""
    v = values.replace([np.inf, -np.inf], np.nan)
    if not higher_better:
        v = -v
    r = v.rank(pct=True, method="average")
    return r.fillna(0.0)


def clean(d: dict) -> dict:
    out = {}
    for k, v in d.items():
        if isinstance(v, (float, np.floating)):
            out[k] = None if not math.isfinite(float(v)) else round(float(v), 6)
        elif isinstance(v, (np.integer,)):
            out[k] = int(v)
        else:
            out[k] = v
    return out
