"""Etap 4 na prawdziwych danych: cotygodniowe rundy champion/challenger przez ostatni rok (walk-forward).

Użycie: PYTHONPATH=. python quant_lab/audit/scripts/stage4_evidence.py <baza z danymi> <baza wyników> [tygodnie]
Każda runda używa wyłącznie danych z etykietami znanymi w chwili rundy (purge = horyzont).
"""
import json
import sys
import time

import numpy as np

from quant_lab import db, lab, ml_ops

src, out_db = sys.argv[1], sys.argv[2]
weeks = int(sys.argv[3]) if len(sys.argv) > 3 else 52
t0 = time.time()
ctx = lab.load_context(db.connect(src), with_news=False)
X, y, fwd = ml_ops.build_xy(ctx, 24, 0.0024)
conn = db.connect(out_db)
end = int(ctx.index[-1])
print("dane:", len(ctx.index), "świec,", len(ctx.symbols), "instrumentów; wiersze X:", len(X), flush=True)
for w in range(weeks, -1, -1):
    now = end - w * 168 * 3600
    r = ml_ops.champion_challenger(conn, "cc-h24", X, y, fwd, now, 24, 0.0024, model_dir=None)
    sc = {k: (v.get("auc"), round(v.get("econ", {}).get("mean_net", 0) * 1e4, 1), v.get("econ", {}).get("n"))
          for k, v in (r.get("results") or {}).items() if v.get("status") == "ok"}
    ch = ml_ops.champion(conn, "cc-h24")
    print(json.dumps({"now": time.strftime("%Y-%m-%d", time.gmtime(now)), "decision": r["decision"],
                      "champion": json.loads(ch["metrics"])["kind"] if ch else None,
                      "reason": r.get("reason"), "auc|netto_bps|n": sc}, ensure_ascii=False), flush=True)
dec = conn.execute("SELECT decision, COUNT(*) FROM ml_decisions GROUP BY decision").fetchall()
print("decyzje:", dict(dec))
print("czas", round(time.time() - t0), "s")
