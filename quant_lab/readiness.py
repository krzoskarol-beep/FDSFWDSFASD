"""System oceny gotowości strategii (rozdz. 37). LEVEL 0–5.

Poziom = najwyższy poziom, którego WSZYSTKIE wcześniejsze warunki są spełnione. Każda ocena zapisuje
dowody. Osiągnięcie poziomu 5 nie uruchamia prawdziwego handlu (laboratorium nie ma kodu brokera)
i nie gwarantuje przyszłej rentowności.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from . import db, guard, metrics
from . import strategies as S
from .config import load_research_config
from .context import Ctx, rebuild_truncated

LEVELS = {0: "nowa hipoteza", 1: "poprawna implementacja i testy", 2: "pozytywny backtest poza próbą",
          3: "pozytywny walk-forward", 4: "pozytywny forward test papierowy",
          5: "niezależnie zweryfikowana strategia w środowisku papierowym"}


def causality_check(sp: S.Spec, ctx: Ctx, cuts=(0.6, 0.85), leaders=None) -> dict:
    """Brak wycieku danych: wagi policzone na danych obciętych do chwili t są identyczne z wagami
    policzonymi na pełnych danych dla wszystkich chwil ≤ t."""
    limits = guard.load_limits()
    full = S.weights(sp, ctx, limits, leaders=leaders)
    diffs = []
    for c in cuts:
        k = int(len(ctx.index) * c)
        key = ("truncated", k)
        if key not in ctx.cache:  # jeden kontekst obcięty na cięcie, wspólny dla wszystkich strategii
            ctx.cache[key] = rebuild_truncated(ctx, k) if "inputs" in ctx.cache else ctx.truncate(k)
        part = S.weights(sp, ctx.cache[key], limits, leaders=leaders)
        a = full.iloc[:k].to_numpy()
        b = part.reindex(full.index[:k]).to_numpy()
        diffs.append(float(np.nanmax(np.abs(a - b))) if a.size else 0.0)
    return {"ok": max(diffs) < 1e-9, "max_abs_diff": max(diffs)}


def forward_stats(conn, sid: str, bench: str = "M12") -> dict | None:
    e = pd.read_sql_query("SELECT ts, equity, stress_equity FROM equity WHERE strategy_id=? ORDER BY ts", conn,
                          params=[sid])
    if len(e) < 2:
        return None
    cap = conn.execute("SELECT capital FROM strategies WHERE strategy_id=?", (sid,)).fetchone()[0]
    eq = e["equity"].to_numpy()
    r = eq[1:] / eq[:-1] - 1
    fills = pd.read_sql_query("SELECT * FROM fills WHERE strategy_id=? ORDER BY seq", conn, params=[sid])
    # wyniki zamkniętych transakcji z dziennika (średnia cena ważona)
    trades, pos = [], {}
    for f in fills.itertuples():
        q, a = pos.get(f.symbol, (0.0, 0.0))
        if f.side == "buy":
            pos[f.symbol] = (q + f.qty, (a * q + f.price * f.qty) / (q + f.qty))
        else:
            trades.append((f.price - a) * f.qty - f.fee)
            pos[f.symbol] = (q - f.qty, a)
    b = pd.read_sql_query("SELECT ts, equity FROM equity WHERE strategy_id=? ORDER BY ts", conn, params=[bench])
    bench_ret = None
    if len(b) > 1:
        bb = b.set_index("ts")["equity"].reindex(e["ts"]).dropna()
        bench_ret = float(bb.iloc[-1] / bb.iloc[0] - 1) if len(bb) > 1 else None
    vol = pd.Series(r).rolling(72, min_periods=24).std()
    terc = pd.qcut(vol.rank(method="first"), 3, labels=False) if vol.notna().sum() >= 30 else None
    regimes = []
    if terc is not None:
        for k in range(3):
            rr = r[(terc == k).to_numpy()]
            regimes.append(float(np.prod(1 + rr) - 1) if len(rr) else 0.0)
    return {"days": float((e["ts"].iloc[-1] - e["ts"].iloc[0]) / 86400), "net_return": float(eq[-1] / cap - 1),
            "stress_net_return": float(e["stress_equity"].iloc[-1] / cap - 1) if e["stress_equity"].notna().any() else None,
            "max_drawdown": metrics.max_drawdown(eq), "n_trades": len(trades),
            "expectancy": float(np.mean(trades)) if trades else None, "profit_factor": metrics.profit_factor(trades),
            "returns": r, "bench_return": bench_ret, "regime_returns": regimes}


def evaluate(conn, sp: S.Spec, bt: dict | None, ctx: Ctx | None = None, leaders=None) -> tuple[int, dict]:
    cfg = load_research_config()["readiness"]
    ev: dict = {}
    level = 0
    # L1: implementacja i testy (przyczynowość, poprawność symulacji)
    if ctx is not None and sp.family != "copy":
        cc = causality_check(sp, ctx, leaders=leaders)
    elif ctx is not None:
        cc = {"ok": True, "note": "copy: przyczynowość zapewniona przez przesunięcie wyników liderów (test jednostkowy)"}
    else:
        cc = {"ok": None, "note": "brak kontekstu"}
    ev["L1_causality"] = cc
    ev["L1_backtest_ok"] = bool(bt) and "error" not in bt
    if cc.get("ok") and ev["L1_backtest_ok"]:
        level = 1
    # L2: pozytywny wynik poza próbą (holdout) po kosztach
    if level >= 1:
        oos = bt.get("oos_return")
        ev["L2"] = {"oos_return": oos, "oos_trades": bt.get("oos_trades")}
        if oos is not None and oos > 0 and (bt.get("oos_trades") or 0) >= cfg["l2_min_oos_trades"]:
            level = 2
    # L3: walk-forward
    if level >= 2:
        seg = bt.get("wf_segments") or []
        frac = float(np.mean([x > 0 for x in seg])) if seg else 0.0
        ev["L3"] = {"segments": seg, "positive_fraction": frac}
        if seg and frac >= cfg["l3_min_positive_windows"] and np.prod([1 + x for x in seg]) > 1:
            level = 3
    # L4 / L5: forward papierowy
    fw = forward_stats(conn, sp.strategy_id)
    if level >= 3 and fw:
        ev["L4"] = {k: v for k, v in fw.items() if k != "returns"}
        if fw["days"] >= cfg["l4_min_days"] and fw["net_return"] > 0:
            level = 4
    if level >= 4 and fw:
        n_trials = conn.execute("SELECT COUNT(*) FROM strategies").fetchone()[0]
        dsr = metrics.deflated_sharpe(fw["returns"], n_trials)["dsr"]
        incidents = conn.execute("SELECT COUNT(*) FROM incidents WHERE kind LIKE 'audit%' AND detail LIKE ?",
                                 (f"%{sp.strategy_id}%",)).fetchone()[0]
        checks = {
            "days>=90": fw["days"] >= cfg["l5_min_days"],
            "trades": fw["n_trades"] >= cfg["l5_min_trades"],
            "expectancy>0": (fw["expectancy"] or 0) > 0,
            "pf>1.3": (fw["profit_factor"] or 0) > cfg["l5_min_pf"],
            "max_dd": fw["max_drawdown"] <= cfg["l5_max_dd"],
            "2x_costs_positive": (fw["stress_net_return"] or -1) > 0,
            "no_accounting_errors": incidents == 0,
            "no_leakage": bool(cc.get("ok")),
            "regime_stability": sum(x > 0 for x in fw["regime_returns"]) >= 2,
            "beats_benchmark": fw["bench_return"] is not None and fw["net_return"] > fw["bench_return"],
            "dsr": dsr == dsr and dsr >= cfg["l5_min_dsr"],
        }
        ev["L5"] = {"checks": checks, "dsr": dsr, "n_trials": n_trials}
        if all(checks.values()):
            level = 5
    ev["note"] = "Poziom 5 nie uruchamia prawdziwego handlu i nie gwarantuje przyszłej rentowności."
    return level, ev


def evaluate_all(conn, specs: list[S.Spec], bts: dict, ctx: Ctx | None) -> dict[str, int]:
    out = {}
    for sp in specs:
        lvl, ev = evaluate(conn, sp, bts.get(sp.strategy_id), ctx)
        conn.execute("INSERT INTO readiness(ts,strategy_id,level,evidence) VALUES(?,?,?,?)",
                     (db.now_iso(), sp.strategy_id, lvl, json.dumps(ev, default=float)))
        conn.execute("UPDATE strategies SET level=? WHERE strategy_id=?", (lvl, sp.strategy_id))
        out[sp.strategy_id] = lvl
    conn.commit()
    return out
