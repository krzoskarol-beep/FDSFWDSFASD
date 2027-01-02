"""AUDIT V2 pkt 11–13 na prawdziwych danych: reżimy, nowe rodziny (różnorodność), NO TRADE.

Użycie: PYTHONPATH=. python quant_lab/audit/scripts/v2_stage3_regimes_families.py <kopia lab.sqlite>
"""
import dataclasses
import json
import sys
import time

import numpy as np
import pandas as pd

from quant_lab import db, guard, lab, metrics, no_trade, regimes
from quant_lab import strategies as S
from quant_lab.strategies.families_v2 import FAMILIES_V2
from quant_lab.simulator import simulate

t0 = time.time()
conn = db.connect(sys.argv[1])
ctx = lab.load_context(conn, with_news=True)
cfg, limits = lab.load_research_config(), guard.load_limits()
costs = lab.costs_for(cfg)
cap = cfg["capital_per_strategy"]
kw = dict(min_profit=cfg["protection"]["min_profit_to_activate"], stress_mult=cfg["stress_cost_multiplier"],
          crash_block=limits["crash_block_buys_at"], manip_reject=limits["manipulation_reject_at"])
START = 300
specs = {s.strategy_id: s for s in lab.load_specs(conn, "main")}
reg = regimes.label(ctx)
print(json.dumps({"rezimy_godziny": {c: int(reg[c].iloc[START:].sum()) for c in reg.columns},
                  "godzin_lacznie": len(reg) - START}, ensure_ascii=False), flush=True)


def run(sid, W, risk, prot):
    r = simulate(sid, W, ctx, costs, risk, capital=cap, start=START, protection=prot, **kw)
    return pd.Series(r.equity, index=r.index), r


def summ(eq, r):
    m = metrics.summarize(r.equity, r.trades, r.stress_equity, cap, r.fees, r.slippage)
    return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in m.items()
            if k in ("net_return", "sharpe", "max_drawdown", "n_trades", "profit_factor", "psr")}


equities = {}
bench = None
for sid, sp in sorted(specs.items()):
    W = S.weights(sp, ctx, limits)
    risk = sp.risk_obj(limits)
    prot = "C" if sid != "M12" else None
    eq, r = run(sid, W, risk, prot)
    equities[sid] = eq
    if sid == "M12":
        bench = eq
    # NO TRADE: koszt w obie strony = 2 × (prowizja + połowa spreadu) modelu kosztów
    rt = 2 * (costs.fee_bps + costs.half_spread_bps) / 1e4
    Wn, st = no_trade.apply(W, ctx.close, rt, horizon=24, min_obs=200)
    eqn, rn = run(sid, Wn, risk, prot)
    print(json.dumps({"no_trade": sid, "bez_filtra": summ(eq, r), "z_filtrem": summ(eqn, rn), **st},
                     ensure_ascii=False), flush=True)

for sid, eq in sorted(equities.items()):
    t = regimes.performance(eq, reg.iloc[START:], bench=bench)
    print(json.dumps({"rezimy": sid, "tabela": t.to_dict(orient="records")}, ensure_ascii=False), flush=True)

# Ten sam pomiar dla samego sygnału: limit obsunięcia 35% wyłączony WYŁĄCZNIE w tym pomiarze badawczym
# (po jego przekroczeniu portfel stoi w gotówce, więc wynik w późniejszych reżimach byłby zerowy).
# Limity ryzyka w konfiguracji i w laboratorium pozostają bez zmian.
for sid, sp in sorted(specs.items()):
    if sid == "M12":
        continue
    W = S.weights(sp, ctx, limits)
    risk_nh = dataclasses.replace(sp.risk_obj(limits), dd_halt=1.0)
    eq, _ = run(sid, W, risk_nh, "C")
    t = regimes.performance(eq, reg.iloc[START:], bench=bench)
    print(json.dumps({"rezimy_sygnal": sid, "tabela": t.to_dict(orient="records")}, ensure_ascii=False), flush=True)

# nowe rodziny: wynik i korelacja dziennych zwrotów z istniejącymi portfelami
risk0 = S.Spec("x", 0, "trend", 1, {}, {"stop_pct": 0.12, "trail_pct": 0.08, "max_position": 0.35,
                                         "rebalance_band": 0.05}).risk_obj(limits)
fam_eq = {}
for name, (f, p) in FAMILIES_V2.items():
    W = S._limit(f(ctx, p).reindex(columns=ctx.symbols).fillna(0.0), limits, ctx)
    eq, r = run(f"V2-{name}", W, risk0, None)
    fam_eq[name] = eq
    # odporność: koszty ×2 oraz osobno pierwsza i druga połowa okresu (parametry ustalone z góry, bez strojenia)
    c2 = dataclasses.replace(costs, multiplier=costs.multiplier * 2)
    r2 = simulate(f"V2-{name}", W, ctx, c2, risk0, capital=cap, start=START, **kw)
    half = (len(ctx.index) + START) // 2
    rh1 = simulate(f"V2-{name}", W, ctx, costs, risk0, capital=cap, start=START, end=half, **kw)
    rh2 = simulate(f"V2-{name}", W, ctx, costs, risk0, capital=cap, start=half, **kw)
    ret = lambda x: round(float(x.equity[-1] / cap - 1), 4)  # noqa: E731
    print(json.dumps({"rodzina": name, "parametry": p, **summ(eq, r), "net_koszty_x2": ret(r2),
                      "net_1_polowa": ret(rh1), "net_2_polowa": ret(rh2)}, ensure_ascii=False), flush=True)
daily = pd.DataFrame({**{k: v for k, v in equities.items()}, **{f"V2-{k}": v for k, v in fam_eq.items()}})
daily.index = pd.to_datetime(daily.index, unit="s")
dr = daily.resample("1D").last().pct_change().dropna(how="all")
corr = dr.corr()
lam = np.linalg.eigvalsh(corr.fillna(0).to_numpy())
eff_all = float(lam.sum() ** 2 / (lam ** 2).sum())
old = [c for c in corr.columns if not c.startswith("V2-")]
lam_old = np.linalg.eigvalsh(corr.loc[old, old].fillna(0).to_numpy())
eff_old = float(lam_old.sum() ** 2 / (lam_old ** 2).sum())
new_max = {c: round(float(corr.loc[c, old].max()), 3) for c in corr.columns if c.startswith("V2-")}
print(json.dumps({"roznorodnosc": {"efektywna_liczba_portfeli_przed": round(eff_old, 2),
                                   "efektywna_liczba_z_nowymi": round(eff_all, 2),
                                   "srednia_korelacja_przed": round(float(corr.loc[old, old].where(
                                       ~np.eye(len(old), dtype=bool)).stack().mean()), 3),
                                   "max_korelacja_nowej_z_istniejacymi": new_max}}, ensure_ascii=False), flush=True)
print(json.dumps({"czas_s": round(time.time() - t0, 1)}), flush=True)
