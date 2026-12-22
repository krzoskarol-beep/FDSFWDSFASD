"""Historyczna pamięć systemu (rozdz. 36).

- `explain(decision_id | fill_id)`: dokładny zapis informacji, które system posiadał w chwili decyzji
  (migawka z sumą kontrolną, wersja strategii, głosy agentów, zlecenie, wykonanie, zmiany parametrów).
- `similar(ctx, symbol, pos)`: wyszukiwanie podobnych sytuacji rynkowych w historii (k najbliższych sąsiadów
  w znormalizowanej przestrzeni cech), wyłącznie z chwil, których wynik był już znany przed zapytaniem.
"""
from __future__ import annotations

import hashlib
import json

import numpy as np
import pandas as pd

from . import indicators as ind
from .context import Ctx


def explain(conn, ref: str) -> dict:
    d = conn.execute("SELECT * FROM decisions WHERE decision_id=?", (ref,)).fetchone()
    if d is None:
        f = conn.execute("SELECT * FROM fills WHERE fill_id=?", (ref,)).fetchone()
        if f is None:
            raise KeyError(f"brak decyzji ani wykonania {ref}")
        d = conn.execute("SELECT * FROM decisions WHERE decision_id=?", (f["decision_id"],)).fetchone()
        if d is None:
            return {"fill": dict(f), "decision": None, "note": "wykonanie bez decyzji (np. stop)"}
    snap = d["snapshot"]
    ok = hashlib.sha256(snap.encode()).hexdigest() == d["snapshot_sha256"]
    fills = [dict(r) for r in conn.execute("SELECT * FROM fills WHERE decision_id=? ORDER BY seq", (d["decision_id"],))]
    orders = [dict(r) for r in conn.execute("SELECT * FROM orders WHERE decision_id=?", (d["decision_id"],))]
    strat = conn.execute("SELECT * FROM strategies WHERE strategy_id=?", (d["strategy_id"],)).fetchone()
    changes = [dict(r) for r in conn.execute("SELECT * FROM param_changes WHERE strategy_id=?", (d["strategy_id"],))]
    return {"decision": {k: d[k] for k in d.keys() if k != "snapshot"}, "snapshot": json.loads(snap),
            "snapshot_integrity": ok, "orders": orders, "fills": fills,
            "strategy": dict(strat) if strat else None, "param_changes": changes}


FEATS = ["r24", "r168", "vol24", "rsi14", "volz", "opp", "manip", "crash", "regime"]


def feature_frame(ctx: Ctx) -> dict[str, pd.DataFrame]:
    if "mem_feats" in ctx.cache:
        return ctx.cache["mem_feats"]
    c = ctx.close
    f = {"r24": ind.returns(c, 24), "r168": ind.returns(c, 168), "vol24": ind.vol(c, 24),
         "rsi14": ind.rsi(c, 14), "volz": ind.zscore(np.log1p(c * ctx.volume), 168),
         "opp": ctx.opp, "manip": ctx.manip, "crash": pd.DataFrame({s: ctx.crash for s in c.columns}),
         "regime": pd.DataFrame({s: ctx.regime for s in c.columns})}
    ctx.cache["mem_feats"] = f
    return f


def similar(ctx: Ctx, symbol: str, pos: int, horizon: int = 24, k: int = 50, cost: float = 0.0024,
            all_symbols: bool = True) -> dict:
    f = feature_frame(ctx)
    cols = list(ctx.symbols) if all_symbols else [symbol]
    X = pd.concat({n: f[n][cols].stack(future_stack=True) for n in FEATS}, axis=1)
    q = pd.Series({n: f[n][symbol].iloc[pos] for n in FEATS})
    if q.isna().any():
        return {"n": 0, "note": "brak kompletnych cech w chwili zapytania"}
    t_q = ctx.index[pos]
    # tylko sytuacje, których wynik (t + horyzont) był znany przed chwilą zapytania
    known = X.index.get_level_values(0) <= ctx.index[max(0, pos - horizon)]
    X = X[known].dropna()
    if len(X) < k:
        return {"n": 0, "note": "za mało historii"}
    mu, sd = X.mean(), X.std().replace(0, 1)
    d = (((X - mu) / sd - (q - mu) / sd) ** 2).sum(axis=1) ** 0.5
    nn = d.nsmallest(k)
    c = ctx.close
    lo = ctx.low
    outs, mdds = [], []
    pos_of = {t: i for i, t in enumerate(ctx.index)}
    for (t, s) in nn.index:
        i = pos_of[t]
        e = c[s].iloc[i]
        x = c[s].iloc[i + horizon] if i + horizon < len(c) else np.nan
        outs.append(x / e - 1 - cost)
        mdds.append(lo[s].iloc[i + 1:i + horizon + 1].min() / e - 1)
    outs, mdds = np.array(outs), np.array(mdds)
    return {"query": {"symbol": symbol, "ts": int(t_q), **{n: round(float(q[n]), 4) for n in FEATS}},
            "n": int(np.isfinite(outs).sum()), "horizon_h": horizon,
            "median_return_after_costs": float(np.nanmedian(outs)), "worst_return": float(np.nanmin(outs)),
            "avg_max_drawdown": float(np.nanmean(mdds)), "worst_drawdown": float(np.nanmin(mdds)),
            "hit_rate_after_costs": float(np.nanmean(outs > 0)), "mean_distance": float(nn.mean()),
            "examples": [{"ts": int(t), "symbol": s, "distance": round(float(v), 3)} for (t, s), v in nn.head(5).items()]}
