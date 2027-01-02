"""Reżimy rynku i wyniki strategii w każdym z nich (AUDIT V2 pkt 11).

Etykieta reżimu w chwili t używa wyłącznie danych do t (okna wsteczne, percentyle rozszerzające się tylko na
przeszłość). Reżimy mogą się nakładać (np. bessa + wysoka zmienność + panika).

Rynek = równoważony indeks krypto (średni zwrot logarytmiczny instrumentów).
- hossa / bessa / boczny: zwrot indeksu z 30 dni > +10% / < −10% / pomiędzy,
- wysoka / niska zmienność: zmienność 7 dni powyżej 80. / poniżej 20. percentyla historii znanej do t,
- panika: spadek indeksu > 8% w 24 h albo > 15% od szczytu 7 dni przy wysokiej zmienności,
- akumulacja: rynek boczny po spadku > 10% w poprzednich 30 dniach, wolumen 7 d > 1,1 × wolumen 30 d,
- dystrybucja: rynek boczny po wzroście > 10% w poprzednich 30 dniach, wolumen 7 d > 1,1 × wolumen 30 d,
- kryzys płynności: wolumen 24 h poniżej 10. percentyla i zakres świec 24 h powyżej 90. percentyla (historia do t),
- przejście: 48 h po zmianie reżimu trendu (hossa/bessa/boczny).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

D = 24


def _pct_rank_past(x: pd.Series, min_periods: int = 24 * 60) -> pd.Series:
    """Percentyl wartości w chwili t wśród wartości do t (bez przyszłości)."""
    v = x.to_numpy(dtype=float)
    out = np.full(len(v), np.nan)
    hist = []
    import bisect
    for i, a in enumerate(v):
        if np.isfinite(a):
            if len(hist) >= min_periods:
                out[i] = bisect.bisect_left(hist, a) / len(hist)
            bisect.insort(hist, a)
    return pd.Series(out, index=x.index)


def label(ctx) -> pd.DataFrame:
    r = np.log(ctx.close).diff().mean(axis=1).fillna(0.0)
    idx = np.exp(r.cumsum())
    ret30 = idx / idx.shift(30 * D) - 1
    prev30 = ret30.shift(30 * D)
    vol7 = r.rolling(7 * D, min_periods=3 * D).std()
    vrank = _pct_rank_past(vol7.iloc[::6]).reindex(r.index).ffill()      # co 6 h: wystarczająca rozdzielczość
    volu = ctx.volume.mul(ctx.close).sum(axis=1)
    v7, v30 = volu.rolling(7 * D).mean(), volu.rolling(30 * D).mean()
    v24 = volu.rolling(D).sum()
    rng = ((ctx.high - ctx.low) / ctx.close).mean(axis=1).rolling(D).mean()
    lrank = _pct_rank_past(v24.iloc[::6]).reindex(r.index).ffill()
    rrank = _pct_rank_past(rng.iloc[::6]).reindex(r.index).ffill()
    bull, bear = ret30 > 0.10, ret30 < -0.10
    side = ret30.between(-0.10, 0.10)
    high_vol, low_vol = vrank > 0.8, vrank < 0.2
    dd7 = idx / idx.rolling(7 * D).max() - 1
    panic = (idx / idx.shift(D) - 1 < -0.08) | ((dd7 < -0.15) & high_vol)
    rising_vol = v7 > 1.1 * v30
    accum = side & (prev30 < -0.10) & rising_vol
    distr = side & (prev30 > 0.10) & rising_vol
    liq = (lrank < 0.10) & (rrank > 0.90)
    trend = pd.Series(np.select([bull, bear, side], ["bull", "bear", "side"], default="na"), index=r.index)
    change = (trend != trend.shift(1)) & trend.shift(1).ne("na") & trend.ne("na")
    trans = change.astype(float).rolling(48, min_periods=1).max().astype(bool)
    return pd.DataFrame({"hossa": bull, "bessa": bear, "boczny": side, "wysoka_zmiennosc": high_vol,
                         "niska_zmiennosc": low_vol, "panika": panic, "akumulacja": accum, "dystrybucja": distr,
                         "kryzys_plynnosci": liq, "przejscie": trans}, index=r.index).fillna(False)


def performance(equity: pd.Series, regimes: pd.DataFrame, bench: pd.Series | None = None) -> pd.DataFrame:
    """Wynik strategii w każdym reżimie: liczba godzin, łączny zwrot (suma log), zwrot roczny, odsetek
    godzin z zyskiem; opcjonalnie to samo dla benchmarku."""
    r = np.log(equity).diff().reindex(regimes.index).fillna(0.0)
    rows = []
    for c in regimes.columns:
        m = regimes[c].to_numpy(dtype=bool)
        n = int(m.sum())
        x = r[m]
        row = {"rezim": c, "godziny": n, "zwrot_lacznie_pct": round(100 * (np.exp(x.sum()) - 1), 2) if n else None,
               "zwrot_roczny_pct": round(100 * (np.exp(x.mean() * 8760) - 1), 1) if n else None,
               "godziny_z_zyskiem": round(float((x > 0).sum() / max((x != 0).sum(), 1)), 3) if n else None}
        if bench is not None:
            b = np.log(bench).diff().reindex(regimes.index).fillna(0.0)[m]
            row["benchmark_zwrot_lacznie_pct"] = round(100 * (np.exp(b.sum()) - 1), 2) if n else None
        rows.append(row)
    return pd.DataFrame(rows)
