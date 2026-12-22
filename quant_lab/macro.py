"""Global Market Intelligence (rozdz. 29).

Zależności między BTC, ETH, altcoinami, Nasdaq, S&P 500, VIX, dolarem, złotem, ropą, obligacjami i stopami.
Wykrywa zmianę apetytu na ryzyko, rotację BTC → ETH → altcoiny, zmianę korelacji i tryb defensywny.
Zależności z przesunięciem czasowym są testowane testem Grangera (F) z poprawką Bonferroniego na liczbę
par i opóźnień oraz potwierdzane na dwóch rozłącznych połowach próby (ten sam znak, istotność w obu).
"""
from __future__ import annotations

import math
from itertools import permutations

import numpy as np
import pandas as pd
from scipy import stats

RISK_ON = {"SPX": 1, "NDX": 1, "BTC": 1, "ETH": 1, "VIX": -1, "DXY": -1, "GOLD": -0.3, "TLT": -0.3}


def daily(series: dict[str, pd.Series]) -> pd.DataFrame:
    f = pd.DataFrame(series)
    f.index = pd.to_datetime(f.index, unit="s", utc=True).floor("D") if not isinstance(f.index, pd.DatetimeIndex) \
        else f.index
    return f.groupby(level=0).last().ffill(limit=3)


def risk_appetite(px: pd.DataFrame, n: int = 20, z_n: int = 250) -> pd.Series:
    mom = np.log(px).diff(n)
    z = (mom - mom.rolling(z_n, min_periods=60).mean()) / mom.rolling(z_n, min_periods=60).std()
    parts = [z[k] * w for k, w in RISK_ON.items() if k in z]
    wsum = sum(abs(w) for k, w in RISK_ON.items() if k in z)
    return (sum(parts) / wsum) if parts else pd.Series(dtype=float)


def regime(appetite: pd.Series, corr_shift: pd.Series | None = None, crash: pd.Series | None = None) -> pd.Series:
    r = pd.Series("neutral", index=appetite.index)
    r[appetite > 0.5] = "risk_on"
    r[appetite < -0.5] = "risk_off"
    defensive = appetite < -1.0
    if crash is not None:
        defensive |= crash.reindex(appetite.index).ffill() > 60
    r[defensive] = "defensive"
    return r


def rotation(px: pd.DataFrame, n: int = 14, alts: list[str] | None = None) -> pd.DataFrame:
    """Faza rotacji: BTC prowadzi → ETH/BTC rośnie → altcoiny/ETH rosną; ucieczka = wszystko spada."""
    alts = [a for a in (alts or ["SOL", "ADA", "AVAX", "LINK", "DOGE", "XRP", "LTC", "BNB"]) if a in px]
    out = pd.DataFrame(index=px.index)
    if {"BTC", "ETH"} <= set(px):
        out["btc_mom"] = np.log(px["BTC"]).diff(n)
        out["eth_btc"] = np.log(px["ETH"] / px["BTC"]).diff(n)
        if alts:
            alt_idx = np.exp(np.log(px[alts]).diff().mean(axis=1).cumsum())
            out["alt_eth"] = np.log(alt_idx / px["ETH"]).diff(n)
        phase = pd.Series("mixed", index=px.index)
        phase[(out["btc_mom"] > 0) & (out["eth_btc"] <= 0)] = "btc_leads"
        phase[(out["eth_btc"] > 0) & (out.get("alt_eth", 0) <= 0)] = "rotation_to_eth"
        if "alt_eth" in out:
            phase[(out["alt_eth"] > 0) & (out["eth_btc"] > 0)] = "alt_season"
        phase[(out["btc_mom"] < 0) & (out["eth_btc"] < 0)] = "flight_to_cash"
        out["phase"] = phase
    return out


def correlation_shift(rets: pd.DataFrame, a: str, b: str, short: int = 60, long: int = 250) -> pd.Series:
    if a not in rets or b not in rets:
        return pd.Series(dtype=float)
    cs = rets[a].rolling(short, min_periods=30).corr(rets[b])
    cl = rets[a].rolling(long, min_periods=120).corr(rets[b])
    return cs - cl


def granger(x: np.ndarray, y: np.ndarray, lag: int) -> tuple[float, float, float]:
    """Czy x poprawia prognozę y ponad własne opóźnienia y? Zwraca (F, p, znak sumy współczynników x)."""
    n = len(y)
    if n <= 3 * lag + 10:
        return float("nan"), float("nan"), 0.0
    Y = y[lag:]
    ylags = np.column_stack([y[lag - k:n - k] for k in range(1, lag + 1)])
    xlags = np.column_stack([x[lag - k:n - k] for k in range(1, lag + 1)])
    one = np.ones((len(Y), 1))
    Xr = np.hstack([one, ylags])
    Xu = np.hstack([one, ylags, xlags])
    br, *_ = np.linalg.lstsq(Xr, Y, rcond=None)
    bu, *_ = np.linalg.lstsq(Xu, Y, rcond=None)
    rss_r = float(((Y - Xr @ br) ** 2).sum())
    rss_u = float(((Y - Xu @ bu) ** 2).sum())
    df1, df2 = lag, len(Y) - Xu.shape[1]
    if rss_u <= 0 or df2 <= 0:
        return float("nan"), float("nan"), 0.0
    F = ((rss_r - rss_u) / df1) / (rss_u / df2)
    return float(F), float(1 - stats.f.cdf(F, df1, df2)), float(np.sign(bu[-lag:].sum()))


def lead_lag(rets: pd.DataFrame, lags=(1, 2, 3, 5), alpha: float = 0.05, pairs: list | None = None) -> pd.DataFrame:
    """Test wyprzedzania dla par aktywów z potwierdzeniem na dwóch niezależnych połowach próby."""
    r = rets.dropna(how="all")
    pairs = pairs or list(permutations(r.columns, 2))
    n_tests = max(1, len(pairs) * len(lags))
    a_corr = alpha / n_tests
    rows = []
    for a, b in pairs:
        d = r[[a, b]].dropna()
        if len(d) < 120:
            continue
        half = len(d) // 2
        for lag in lags:
            res = []
            for part in (d.iloc[:half], d.iloc[half:]):
                res.append(granger(part[a].to_numpy(), part[b].to_numpy(), lag))
            full = granger(d[a].to_numpy(), d[b].to_numpy(), lag)
            xc = float(d[a].shift(lag).corr(d[b]))
            confirmed = all(np.isfinite(p) and p < a_corr for _, p, _ in res) and res[0][2] == res[1][2] != 0
            rows.append({"leader": a, "follower": b, "lag": lag, "F": full[0], "p": full[1],
                         "p_half1": res[0][1], "p_half2": res[1][1], "sign": full[2], "xcorr": xc,
                         "alpha_bonferroni": a_corr, "confirmed": bool(confirmed), "n": len(d)})
    return pd.DataFrame(rows)


def snapshot(px: pd.DataFrame, crash: pd.Series | None = None) -> dict:
    rets = np.log(px).diff()
    app = risk_appetite(px)
    reg = regime(app, crash=crash)
    rot = rotation(px)
    corr = rets.iloc[-60:].corr()
    corr_long = rets.iloc[-250:].corr()
    shifts = {f"{a}~{b}": round(float(corr.at[a, b] - corr_long.at[a, b]), 3)
              for a in corr for b in corr if a < b and pd.notna(corr.at[a, b]) and pd.notna(corr_long.at[a, b])}
    big = {k: v for k, v in sorted(shifts.items(), key=lambda kv: -abs(kv[1]))[:8]}
    last = lambda s: (None if s is None or len(s.dropna()) == 0 else s.dropna().iloc[-1])  # noqa: E731
    return {
        "risk_appetite": None if last(app) is None else round(float(last(app)), 3),
        "regime": last(reg),
        "rotation_phase": last(rot["phase"]) if "phase" in rot else None,
        "correlation_shifts": big,
        "btc_spx_corr60": None if not {"BTC", "SPX"} <= set(corr) else round(float(corr.at["BTC", "SPX"]), 3),
        "stablecoin_flight": "brak danych o kapitalizacji stablecoinów (proxy: faza flight_to_cash)",
        "global_liquidity": "proxy: DXY i TLT (brak darmowego indeksu płynności globalnej)",
    }
