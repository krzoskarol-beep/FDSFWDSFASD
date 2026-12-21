"""Etap 5 na prawdziwych danych: pełna walidacja 12 głównych portfeli i strategii laboratorium z najwyższym DSR.

Użycie: PYTHONPATH=. python quant_lab/audit/scripts/stage5_evidence.py <kopia bazy laboratorium> [top_lab]
Uruchamiać na KOPII bazy: walidacja ustala granicę zamrożonego zbioru i zapisuje dostęp do niego (jednorazowy).
"""
import json
import sys
import time

from quant_lab import db, lab, validation as V

path = sys.argv[1]
top = int(sys.argv[2]) if len(sys.argv) > 2 else 3
conn = db.connect(path)
ctx = lab.load_context(conn)
print("dane:", len(ctx.index), "świec,", len(ctx.symbols), "instrumentów,",
      time.strftime("%Y-%m-%d %H:%M", time.gmtime(int(ctx.index[0]))), "→",
      time.strftime("%Y-%m-%d %H:%M", time.gmtime(int(ctx.index[-1]))), flush=True)
mains = lab.load_specs(conn, "main")
labs = {s.strategy_id: s for s in lab.load_specs(conn, "lab")}
rows = conn.execute("SELECT strategy_id, json_extract(data,'$.dsr') d FROM metrics WHERE phase='backtest' "
                    "AND d IS NOT NULL ORDER BY d DESC").fetchall()
best = [labs[r[0]] for r in rows if r[0] in labs][:top]
for sp in mains + best:
    t0 = time.time()
    try:
        rep = V.validate(conn, sp, ctx)
    except Exception as e:  # noqa: BLE001
        print(json.dumps({"id": sp.strategy_id, "error": f"{type(e).__name__}: {e}"}, ensure_ascii=False), flush=True)
        continue
    fz = rep["frozen"].get("strategy", {})
    bn = rep["frozen"].get("benchmarks", {})
    print(json.dumps({
        "id": sp.strategy_id, "family": sp.family, "s": round(time.time() - t0, 1), "passed": rep["passed"],
        "dev_net": rep["dev"]["net_return"], "dev_sharpe": rep["dev"]["sharpe"], "dsr": rep["dev"]["dsr"],
        "pbo": rep["pbo"].get("pbo"), "wf_pos": rep["walk_forward"]["positive_fraction"],
        "wf_oos_net": rep["walk_forward"]["oos_net"], "cv_sharpe": rep["purged_cv"]["mean_test_sharpe"],
        "mc_p_loss": rep["monte_carlo"].get("p_loss"), "mc_dd95": rep["monte_carlo"].get("maxdd_p95"),
        "boot_sr05": rep["bootstrap"].get("sharpe_p05"),
        "cost": {k: v["net_return"] for k, v in rep["costs"].items() if isinstance(v, dict)},
        "robust": rep["robustness"].get("positive_fraction"),
        "frozen": fz, "frozen_note": rep["frozen"].get("note"), "dev_note": rep["dev"].get("note"), "bench": {k: {"net": v.get("net_return"), "sharpe": v.get("sharpe")} for k, v in bn.items()},
        "failed": rep["failed"], "dev_range": rep["dev_range"], "frozen_range": rep["frozen_range"]},
        ensure_ascii=False, default=str), flush=True)
