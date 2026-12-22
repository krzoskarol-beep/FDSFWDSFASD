"""Etap 3 na prawdziwych danych: 12 portfeli głównych z ochroną etapu 3 i bez niej; A–H na tych samych danych."""
import dataclasses, json, sys, time
import numpy as np
from quant_lab import db, guard, lab, metrics
from quant_lab import strategies as S
from quant_lab.simulator import compare_protection, simulate

conn = db.connect(sys.argv[1])
t0 = time.time()
ctx = lab.load_context(conn)
cfg = lab.load_research_config(); limits = guard.load_limits(); costs = lab.costs_for(cfg)
print("dane:", len(ctx.index), "świec 1h,", ctx.symbols, "od", ctx.index[0], "do", ctx.index[-1], flush=True)
OLD_KEYS = {"daily_loss_limit", "weekly_loss_limit", "flash_crash_drop", "flash_crash_cooldown_bars", "close_cooldown_bars",
            "data_failure_frac", "max_corr_cluster_weight", "corr_cluster_threshold", "defensive_target_scale"}
old_limits = {k: v for k, v in limits.items() if k not in OLD_KEYS}
rows = []
for sp in lab.load_specs(conn, "main"):
    if sp.family == "copy":
        continue
    out = {"id": sp.strategy_id, "family": sp.family}
    for tag, lim in (("bez_etapu3", old_limits), ("etap3", limits)):
        W = S.weights(sp, ctx, lim)
        risk = sp.risk_obj(lim)
        if tag == "bez_etapu3":     # bez domyślnych parametrów etapu 3
            risk = dataclasses.replace(risk, trail_atr_k=None, breakeven_at=None, take_profit=(), defensive_auto=False,
                                       daily_loss=None, weekly_loss=None, flash_drop=None, close_cooldown=0,
                                       data_fail_frac=None)
        r = simulate(sp.strategy_id, W, ctx, costs, risk, start=300, protection=None,
                     crash_block=limits["crash_block_buys_at"], manip_reject=limits["manipulation_reject_at"])
        m = metrics.summarize(r.equity, r.trades, r.stress_equity)
        out[tag] = {k: round(float(m[k]), 4) for k in ("net_return", "max_drawdown", "sortino", "profit_factor")
                    if k in m and m[k] is not None and np.isfinite(m[k])}
        out[tag]["fills"] = r.fills
        out[tag]["halted"] = bool(r.state.book.halted)
    rows.append(out)
    print(json.dumps(out, ensure_ascii=False), flush=True)
print("czas", round(time.time() - t0), "s", flush=True)
sp = [s for s in lab.load_specs(conn, "main") if s.family != "copy"][0]
W = S.weights(sp, ctx, limits)
res = compare_protection(W, ctx, costs, sp.risk_obj(limits), start=300,
                         min_profit=cfg["protection"]["min_profit_to_activate"])
print("A–H dla", sp.strategy_id, sp.family)
for v, r in res.items():
    m = metrics.summarize(r["equity"], r["trades"], r["stress_equity"])
    print(v, r["data_fingerprint"], "net", round(m["net_return"], 4), "dd", round(m["max_drawdown"], 4),
          "wyjścia", sum(1 for h in r["events"] if h.get("event") == "exit"), "wykonania", r["fills"])
print("czas", round(time.time() - t0), "s")
