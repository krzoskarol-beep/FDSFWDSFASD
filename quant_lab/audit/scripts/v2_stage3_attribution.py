"""AUDIT V2 pkt 9–10 na prawdziwych danych: atrybucja wyniku 12 portfeli głównych i ablacje M01.

Użycie: PYTHONPATH=. python quant_lab/audit/scripts/v2_stage3_attribution.py <kopia lab.sqlite> [M01 M02 ...]
Wynik: JSON na stdout (jedna linia na strategię / wariant).
"""
import dataclasses
import json
import sys
import time

from quant_lab import attribution as A, db, guard, lab, ml
from quant_lab import strategies as S

t0 = time.time()
conn = db.connect(sys.argv[1])
ctx = lab.load_context(conn, with_news=True)
cfg, limits = lab.load_research_config(), guard.load_limits()
costs = lab.costs_for(cfg)
kw = dict(min_profit=cfg["protection"]["min_profit_to_activate"], stress_mult=cfg["stress_cost_multiplier"],
          crash_block=limits["crash_block_buys_at"], manip_reject=limits["manipulation_reject_at"])
specs = {s.strategy_id: s for s in lab.load_specs(conn, "main")}
want = sys.argv[2:] or sorted(specs)
print(json.dumps({"dane": {"świece": len(ctx.index), "instrumenty": list(ctx.symbols),
                           "od": int(ctx.index[0]), "do": int(ctx.index[-1])}}), flush=True)
for sid in want:
    sp = specs[sid]
    W = S.weights(sp, ctx, limits)
    prot = "C" if sid != "M12" else None
    r = A.attribute(sid, W, ctx, costs, sp.risk_obj(limits), capital=cfg["capital_per_strategy"], start=300,
                    protection=prot, **kw)
    print(json.dumps({"atrybucja": sid, "rodzina": sp.family, **r}, ensure_ascii=False), flush=True)

# --- ablacje M01 (hybryda: konsensus 12 agentów)
sp = specs["M01"]
risk = sp.risk_obj(limits)


def mk(c):
    return S.weights(sp, c, limits)


def with_ml(c):
    """Prawdziwe prawdopodobieństwa ML poza próbą (walk-forward, regresja logistyczna, horyzont 24 h)."""
    c2 = dataclasses.replace(c)
    c2.cache = {}
    wf = ml.walk_forward(c.close, c.volume, c.taker_buy, kind="logistic", horizon=24)
    c2.cache["ml_proba"] = wf.proba
    return c2


variants = {
    "bazowy (jak w laboratorium)": (None, None, None, {"protection": "C"}),
    "z ML (agent 09 z prawdziwymi prognozami OOS)": (with_ml, None, None, {"protection": "C"}),
    "bez wiadomości": (A.without_news, None, None, {"protection": "C"}),
    "bez śledzenia dużych graczy": (A.without_whale, None, None, {"protection": "C"}),
    "bez filtrów (Crash Risk, manipulacja)": (None, None, None, {"protection": "C", "crash_block": 101,
                                                                   "manip_reject": 101}),
    "bez wyjść (stop, trailing)": (None, None, lambda r: dataclasses.replace(r, stop_pct=None, trail_pct=None),
                                   {"protection": "C"}),
    "bez ochrony zysku": (None, None, None, {"protection": None}),
    "rebalans co 4 h": (None, lambda W: A.sample_every(W, 4), None, {"protection": "C"}),
    "rebalans co 24 h": (None, lambda W: A.sample_every(W, 24), None, {"protection": "C"}),
    "pasmo rebalansu 2× szersze": (None, None, lambda r: dataclasses.replace(r, rebalance_band=2 * r.rebalance_band),
                                   {"protection": "C"}),
}
base_kw = {k: v for k, v in kw.items()}
for name, (cm, wm, rm, km) in variants.items():
    k = dict(base_kw, **km)
    res = A.ablate("M01", mk, ctx, costs, risk, {name: (cm, wm, rm, None)}, capital=cfg["capital_per_strategy"],
                   start=300, **k)
    print(json.dumps({"ablacja": "M01", "wariant": name, **res[name]}, ensure_ascii=False), flush=True)
print(json.dumps({"czas_s": round(time.time() - t0, 1)}), flush=True)
