"""Kalibracja prawdopodobieństw (AUDIT V2 pkt 18): Brier, LogLoss, ECE, diagram niezawodności, przedziały
pewności. Zawsze z porównaniem do prognozy naiwnej (stała = częstość bazowa z okresu treningowego lub, gdy jej
brak, z próby — wtedy oznaczone), bo sam Brier bez punktu odniesienia nic nie mówi."""
from __future__ import annotations

import numpy as np
import pandas as pd

EPS = 1e-12


def brier(p, y) -> float:
    p, y = np.asarray(p, float), np.asarray(y, float)
    return float(np.mean((p - y) ** 2))


def logloss(p, y) -> float:
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def reliability(p, y, bins: int = 10) -> pd.DataFrame:
    """Diagram niezawodności: przedziały równej szerokości; dla każdego średnia prognoza, częstość zdarzeń,
    liczność i 95% przedział (Wilson) częstości."""
    p, y = np.asarray(p, float), np.asarray(y, float)
    edges = np.linspace(0, 1, bins + 1)
    k = np.clip(np.digitize(p, edges[1:-1]), 0, bins - 1)
    rows = []
    for b in range(bins):
        m = k == b
        n = int(m.sum())
        if n == 0:
            rows.append({"bin": f"{edges[b]:.1f}–{edges[b + 1]:.1f}", "n": 0, "mean_p": None, "freq": None,
                         "ci_low": None, "ci_high": None})
            continue
        f = float(y[m].mean())
        z = 1.96
        den = 1 + z * z / n
        c = (f + z * z / (2 * n)) / den
        h = z * np.sqrt(f * (1 - f) / n + z * z / (4 * n * n)) / den
        rows.append({"bin": f"{edges[b]:.1f}–{edges[b + 1]:.1f}", "n": n, "mean_p": round(float(p[m].mean()), 4),
                     "freq": round(f, 4), "ci_low": round(c - h, 4), "ci_high": round(c + h, 4)})
    return pd.DataFrame(rows)


def ece(p, y, bins: int = 10) -> float:
    r = reliability(p, y, bins)
    r = r[r["n"] > 0]
    return float((r["n"] * (r["mean_p"] - r["freq"]).abs()).sum() / r["n"].sum())


def report(p, y, base_rate=None, bins: int = 10) -> dict:
    """`base_rate`: liczba albo tablica (częstość bazowa znana w chwili każdej prognozy)."""
    p, y = np.asarray(p, float), np.asarray(y, float)
    m = np.isfinite(p) & np.isfinite(y)
    p, y = p[m], y[m]
    naive_src = "znana przed prognozą" if base_rate is not None else "próba (optymistyczne dla prognozy naiwnej)"
    if base_rate is None:
        q = np.full_like(p, float(y.mean()))
    else:
        q = np.broadcast_to(np.asarray(base_rate, float), m.shape)[m].copy()
    br = float(np.mean(q))
    out = {"n": int(len(p)), "base_rate": round(br, 4), "naive_source": naive_src,
           "brier": round(brier(p, y), 5), "brier_naive": round(brier(q, y), 5),
           "logloss": round(logloss(p, y), 5), "logloss_naive": round(logloss(q, y), 5),
           "ece": round(ece(p, y, bins), 4), "reliability": reliability(p, y, bins).to_dict(orient="records")}
    out["brier_skill"] = round(1 - out["brier"] / out["brier_naive"], 4) if out["brier_naive"] > 0 else None
    out["well_calibrated"] = bool(out["ece"] < 0.02)
    out["beats_naive"] = bool(out["brier"] < out["brier_naive"] and out["logloss"] < out["logloss_naive"])
    return out
