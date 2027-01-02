"""Inteligentna alokacja kapitału (rozdz. 32).

Metody: Equal Weight, Risk Parity (równy wkład ryzyka), Inverse Volatility, Minimum Variance,
Hierarchical Risk Parity (López de Prado 2016), ograniczony Fractional Kelly oraz dynamiczna alokacja
oparta na jakości sygnałów. Korelacja jest uwzględniana przez efektywną liczbę zakładów (ENB):
sześć silnie skorelowanych kryptowalut daje ENB bliskie 1, nie 6. Gotówka 0–100%. Realokacja tylko,
gdy oczekiwana poprawa po kosztach przekracza wymaganą przewagę.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import linkage, leaves_list
from scipy.optimize import minimize
from scipy.spatial.distance import squareform

METHODS = ["equal", "risk_parity", "inverse_vol", "min_variance", "hrp", "kelly", "signal"]


def _shrunk_cov(r: pd.DataFrame, shrink: float = 0.2) -> np.ndarray:
    c = np.cov(r.to_numpy().T, ddof=1)
    c = np.atleast_2d(c)
    d = np.diag(np.diag(c))
    return (1 - shrink) * c + shrink * d


def equal(n: int) -> np.ndarray:
    return np.full(n, 1.0 / n)


def inverse_vol(cov: np.ndarray) -> np.ndarray:
    iv = 1 / np.sqrt(np.maximum(np.diag(cov), 1e-18))
    return iv / iv.sum()


def risk_parity(cov: np.ndarray, iters: int = 500, tol: float = 1e-10) -> np.ndarray:
    n = len(cov)
    w = inverse_vol(cov)
    for _ in range(iters):
        mrc = cov @ w
        rc = w * mrc
        target = rc.sum() / n
        w_new = w * (target / np.maximum(rc, 1e-18)) ** 0.5
        w_new /= w_new.sum()
        if np.abs(w_new - w).max() < tol:
            w = w_new
            break
        w = w_new
    return w


def min_variance(cov: np.ndarray, cap: float = 1.0) -> np.ndarray:
    n = len(cov)
    x0 = equal(n)
    res = minimize(lambda w: w @ cov @ w, x0, jac=lambda w: 2 * cov @ w, method="SLSQP",
                   bounds=[(0.0, cap)] * n, constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1}],
                   options={"maxiter": 200, "ftol": 1e-12})
    w = np.clip(res.x if res.success else x0, 0, None)
    return w / w.sum()


def hrp(cov: np.ndarray) -> np.ndarray:
    n = len(cov)
    if n == 1:
        return np.array([1.0])
    sd = np.sqrt(np.maximum(np.diag(cov), 1e-18))
    corr = np.clip(cov / np.outer(sd, sd), -1, 1)
    dist = np.sqrt(np.clip((1 - corr) / 2, 0, None))
    np.fill_diagonal(dist, 0)
    order = leaves_list(linkage(squareform(dist, checks=False), "single"))
    w = np.ones(n)
    clusters = [list(order)]
    while clusters:
        nxt = []
        for c in clusters:
            if len(c) <= 1:
                continue
            half = len(c) // 2
            a, b = c[:half], c[half:]

            def cvar(idx):
                sub = cov[np.ix_(idx, idx)]
                iv = inverse_vol(sub)
                return iv @ sub @ iv

            va, vb = cvar(a), cvar(b)
            alpha = 1 - va / (va + vb)
            w[a] *= alpha
            w[b] *= 1 - alpha
            nxt += [a, b]
        clusters = nxt
    return w / w.sum()


def kelly(mu: np.ndarray, cov: np.ndarray, fraction: float = 0.25, cap_total: float = 1.0) -> np.ndarray:
    """Ograniczony ułamkowy Kelly: f = fraction · Σ⁻¹μ, tylko długie pozycje, suma ≤ cap_total."""
    try:
        f = fraction * np.linalg.solve(cov + np.eye(len(cov)) * 1e-10, mu)
    except np.linalg.LinAlgError:
        return np.zeros(len(mu))
    f = np.clip(f, 0, None)
    s = f.sum()
    return f / s * cap_total if s > cap_total else f


def signal_weighted(quality: np.ndarray, cov: np.ndarray) -> np.ndarray:
    q = np.clip(np.nan_to_num(quality), 0, None)
    if q.sum() <= 0:
        return np.zeros(len(q))
    w = q * inverse_vol(cov)
    return w / w.sum()


def effective_n(corr: np.ndarray) -> float:
    """Efektywna liczba niezależnych aktywów z wartości własnych macierzy korelacji."""
    lam = np.clip(np.linalg.eigvalsh(corr), 0, None)
    return float(lam.sum() ** 2 / (lam ** 2).sum()) if lam.sum() > 0 else 0.0


def effective_bets(w: np.ndarray, cov: np.ndarray) -> float:
    """Efektywna liczba niezależnych zakładów jako kwadrat współczynnika dywersyfikacji (Choueifaty):
    ENB = (Σ w_i σ_i / σ_p)². Dla N niezależnych aktywów o równej zmienności i równych wagach = N,
    dla aktywów doskonale skorelowanych = 1. Sześć silnie skorelowanych kryptowalut daje ENB ≈ 1."""
    w = np.asarray(w, dtype=float)
    v = float(w @ cov @ w)
    if v <= 0:
        return 0.0
    return float((w @ np.sqrt(np.clip(np.diag(cov), 0, None))) ** 2 / v)


def sector_exposure(w: dict[str, float], sectors: dict[str, str]) -> dict[str, float]:
    out: dict[str, float] = {}
    for s, x in w.items():
        out[sectors.get(s, "other")] = out.get(sectors.get(s, "other"), 0.0) + x
    return out


def cap_frame(W: pd.DataFrame, sectors: dict[str, str], sector_cap: float, gross_cap: float = 1.0) -> pd.DataFrame:
    """Limity sektorowe i brutto na całej macierzy wag (wiersz = chwila decyzji)."""
    W = W.copy()
    for sec in {sectors.get(c, "other") for c in W.columns}:
        cols = [c for c in W.columns if sectors.get(c, "other") == sec]
        tot = W[cols].sum(axis=1)
        k = (sector_cap / tot.where(tot > sector_cap)).fillna(1.0)
        W[cols] = W[cols].mul(k, axis=0)
    g = W.sum(axis=1)
    return W.mul((gross_cap / g.where(g > gross_cap)).fillna(1.0), axis=0)


def diversification(weights: dict[str, float], rets: pd.DataFrame, sectors: dict[str, str]) -> dict:
    cols = [s for s, x in weights.items() if x > 0 and s in rets]
    if not cols:
        return {"enb": 0.0, "n_positions": 0, "sectors": {}}
    r = rets[cols].dropna()
    w = np.array([weights[s] for s in cols])
    enb = effective_bets(w, r.cov().to_numpy()) if len(r) > len(cols) + 5 else float("nan")
    return {"enb": enb, "n_positions": len(cols), "sectors": sector_exposure({s: weights[s] for s in cols}, sectors),
            "avg_corr": float(r.corr().to_numpy()[np.triu_indices(len(cols), 1)].mean()) if len(cols) > 1 else 1.0}


def apply_sector_caps(w: dict[str, float], sectors: dict[str, str], cap: float) -> dict[str, float]:
    out = dict(w)
    tot: dict[str, float] = {}
    for s, x in out.items():
        tot[sectors.get(s, "other")] = tot.get(sectors.get(s, "other"), 0) + x
    for sec, t in tot.items():
        if t > cap:
            k = cap / t
            for s in out:
                if sectors.get(s, "other") == sec:
                    out[s] *= k
    return out


def allocate(method: str, rets: pd.DataFrame, quality: pd.Series | None = None, kelly_fraction: float = 0.25,
             max_weight: float = 1.0) -> pd.Series:
    r = rets.dropna(axis=1, how="any")
    cols = list(r.columns)
    if len(cols) == 0 or len(r) < max(10, len(cols) + 2):
        return pd.Series(0.0, index=rets.columns)
    cov = _shrunk_cov(r)
    if method == "equal":
        w = equal(len(cols))
    elif method == "inverse_vol":
        w = inverse_vol(cov)
    elif method == "risk_parity":
        w = risk_parity(cov)
    elif method == "min_variance":
        w = min_variance(cov, cap=max(max_weight, 1.0 / len(cols)))
    elif method == "hrp":
        w = hrp(cov)
    elif method == "kelly":
        mu = r.mean().to_numpy() * 0.5  # skurczenie średniej w stronę zera (niepewność estymacji)
        w = kelly(mu, cov, fraction=kelly_fraction)
    elif method == "signal":
        q = (quality.reindex(cols).to_numpy() if quality is not None else np.zeros(len(cols)))
        w = signal_weighted(q, cov)
    else:
        raise ValueError(method)
    w = np.minimum(w, max_weight)
    return pd.Series(w, index=cols).reindex(rets.columns).fillna(0.0)


def rebalance_decision(cur: pd.Series, new: pd.Series, mu: pd.Series, cov: np.ndarray, cost_bps: float,
                       horizon: int, min_edge_mult: float = 1.5, risk_aversion: float = 2.0) -> tuple[bool, dict]:
    """Realokacja tylko, jeśli oczekiwana poprawa (zwrot + redukcja ryzyka) > koszt × mnożnik przewagi."""
    cur = cur.reindex(new.index).fillna(0.0)
    turnover = float((new - cur).abs().sum())
    cost = turnover * cost_bps / 1e4
    m = mu.reindex(new.index).fillna(0.0).to_numpy()
    a, b = cur.to_numpy(), new.to_numpy()
    gain = float((b - a) @ m) * horizon + risk_aversion * 0.5 * float(a @ cov @ a - b @ cov @ b) * horizon
    ok = turnover > 1e-9 and gain > min_edge_mult * cost
    return ok, {"turnover": turnover, "cost": cost, "expected_gain": gain, "required": min_edge_mult * cost}


def corr_clusters(corr: np.ndarray, threshold: float) -> list[list[int]]:
    """Grupy instrumentów połączonych korelacją ≥ threshold (składowe spójne grafu)."""
    n = len(corr)
    seen, out = set(), []
    for a in range(n):
        if a in seen:
            continue
        stack, comp = [a], []
        seen.add(a)
        while stack:
            x = stack.pop()
            comp.append(x)
            for y in range(n):
                if y not in seen and np.isfinite(corr[x, y]) and corr[x, y] >= threshold:
                    seen.add(y)
                    stack.append(y)
        out.append(sorted(comp))
    return out


def cluster_timeline(rets: pd.DataFrame, threshold: float = 0.7, window: int = 720, every: int = 24) -> list:
    """Dla każdej świecy t: grupy (≥2) instrumentów skorelowanych ≥ threshold, liczone z `window` zamkniętych
    świec < t, przeliczane co `every` świec. None = za mało historii."""
    R = rets.to_numpy(dtype=float)
    out, cur = [], None
    for t in range(len(R)):
        if t >= window and (cur is None or (t - window) % every == 0):
            blk = R[t - window:t]
            ok = np.isfinite(blk).all(axis=0) & (np.nanstd(blk, axis=0) > 0)
            idx = np.nonzero(ok)[0]
            cur = []
            if len(idx) >= 2:
                c = np.corrcoef(blk[:, idx].T)
                cur = [[int(idx[k]) for k in comp] for comp in corr_clusters(c, threshold) if len(comp) >= 2]
        out.append(cur)
    return out


def apply_cluster_cap(W: pd.DataFrame, timeline: list, cap: float) -> pd.DataFrame:
    Wn = W.to_numpy(dtype=float).copy()
    for t, comps in enumerate(timeline[:len(Wn)]):
        for comp in comps or ():
            tot = np.clip(Wn[t, comp], 0, None).sum()
            if tot > cap:
                Wn[t, comp] *= cap / tot
    return pd.DataFrame(Wn, index=W.index, columns=W.columns)


def corr_cluster_cap(W: pd.DataFrame, rets: pd.DataFrame, threshold: float = 0.7, cap: float = 0.6,
                     window: int = 720, every: int = 24) -> pd.DataFrame:
    """Limit łącznej wagi grupy silnie skorelowanych instrumentów (np. kilku kryptowalut poruszających się
    razem nie traktujemy jak niezależnych inwestycji). Korelacja z `window` zamkniętych świec sprzed chwili
    decyzji, przeliczana co `every` świec (bez danych z przyszłości). Za mało historii → bez zmian."""
    tl = cluster_timeline(rets.reindex(index=W.index, columns=W.columns), threshold, window, every)
    return apply_cluster_cap(W, tl, cap)
