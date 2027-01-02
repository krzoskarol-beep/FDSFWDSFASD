"""AUDIT V2 pkt 22, 23, 25: pełny backtest i walidacja 12 głównych portfeli na kodzie PO poprawkach P0.

Użycie (na KOPII bazy — walidacja zapisuje dostęp do starego zbioru zamrożonego):
  PYTHONPATH=. python quant_lab/audit/scripts/v2_stage6_validation.py <kopia lab.sqlite>

Dla każdego portfela: walk-forward, purged K-fold z embargiem, Monte Carlo 10 000, bootstrap blokowy 10 000,
DSR, PBO, koszty ×1/×2/×3/×5, odporność parametrów (validation.validate — kryteria bez zmian), a do tego
pięć punktów odniesienia przez ten sam symulator i koszty: BTC, ETH, koszyk, portfel zrównoważony, prosty
trend, plus gotówka. Stary zbiór zamrożony był już oglądany — raportowany jako „stary zamrożony (oglądany)”.
"""
import json
import sys
import time

from quant_lab import db, lab, validation as V
from quant_lab.execution import CostModel

conn = db.connect(sys.argv[1])
ctx = lab.load_context(conn)
cfg = lab.load_research_config()
costs = lab.costs_for(cfg)
print("dane:", len(ctx.index), "świec,", len(ctx.symbols), "instrumentów,",
      time.strftime("%Y-%m-%d %H:%M", time.gmtime(int(ctx.index[0]))), "→",
      time.strftime("%Y-%m-%d %H:%M", time.gmtime(int(ctx.index[-1]))), flush=True)
bench_done = False
for sp in lab.load_specs(conn, "main"):
    t0 = time.time()
    try:
        rep = V.validate(conn, sp, ctx, n_mc=10_000, n_boot=10_000, cost_mults=(1.0, 2.0, 3.0, 5.0))
    except Exception as e:  # noqa: BLE001
        print(json.dumps({"id": sp.strategy_id, "error": f"{type(e).__name__}: {e}"}, ensure_ascii=False), flush=True)
        continue
    if not bench_done:
        idx = ctx.index.to_numpy()
        a = int((idx < rep["dev_range"][0]).sum())
        d = int((idx <= rep["dev_range"][1]).sum())
        for name, (x, y) in {"dev": (a, d), "stary_zamrozony": (d, len(idx)), "calosc": (a, len(idx))}.items():
            for m in (1.0, 2.0, 3.0, 5.0):
                cm = CostModel(costs.fee_bps, costs.half_spread_bps, costs.impact_k, m)
                b = V.benchmarks_v2(ctx, x, y, cm, cfg["capital_per_strategy"])
                print(json.dumps({"benchmarks": name, "cost_mult": m, **{k: {kk: v.get(kk) for kk in
                      ("net_return", "sharpe", "max_drawdown", "fees")} for k, v in b.items()}},
                      ensure_ascii=False, default=str), flush=True)
        bench_done = True
    fz = rep["frozen"].get("strategy", {})
    print(json.dumps({
        "id": sp.strategy_id, "family": sp.family, "s": round(time.time() - t0, 1), "passed": rep["passed"],
        "dev_net": rep["dev"]["net_return"], "dev_sharpe": rep["dev"]["sharpe"], "dev_mdd": rep["dev"].get("max_drawdown"),
        "dsr": rep["dev"]["dsr"], "n_trials": rep["dev"].get("n_trials"),
        "pbo": rep["pbo"].get("pbo"), "wf_pos": rep["walk_forward"]["positive_fraction"],
        "wf_oos_net": rep["walk_forward"]["oos_net"], "cv_sharpe": rep["purged_cv"]["mean_test_sharpe"],
        "mc_p_loss": rep["monte_carlo"].get("p_loss"), "mc_dd95": rep["monte_carlo"].get("maxdd_p95"),
        "boot_sr05": rep["bootstrap"].get("sharpe_p05"),
        "cost": {k: v["net_return"] for k, v in rep["costs"].items() if isinstance(v, dict)},
        "robust": rep["robustness"].get("positive_fraction"),
        "old_frozen": fz, "frozen_note": rep["frozen"].get("note"), "dev_note": rep["dev"].get("note"),
        "failed": rep["failed"], "dev_range": rep["dev_range"], "frozen_range": rep["frozen_range"]},
        ensure_ascii=False, default=str), flush=True)
