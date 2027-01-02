"""Scenariusz 15 (etap 10) i błąd B11: wynik symulacji nie może zależeć od procesu.

Kolejność iteracji po zbiorze (set) napisów zależy od PYTHONHASHSEED, losowanego przy każdym starcie Pythona.
Jeśli od tej kolejności zależy przydział gotówki między zlecenia kupna, to ten sam kod na tych samych danych
daje inne wyniki po restarcie. Test uruchamia symulację w osobnych procesach z różnymi ziarnami.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

SCRIPT = r"""
import json
from quant_lab import context, guard, lab, strategies as S
from quant_lab.simulator import simulate
from quant_lab.tests.fixtures import synthetic_panel
ctx = context.build(synthetic_panel(1500, seed=21))
cfg = lab.load_research_config(); lim = guard.load_limits(); costs = lab.costs_for(cfg)
out = {}
for sp in lab_specs:
    W = S.weights(sp, ctx, lim)
    r = simulate(sp.strategy_id, W, ctx, costs, sp.risk_obj(lim), capital=6000, start=300)
    out[sp.strategy_id] = [round(float(r.equity[-1]), 8), r.fills, round(r.fees, 8)]
print(json.dumps(out))
"""

SPECS = r"""
from quant_lab import strategies as S
risk = {"stop_pct": 0.12, "trail_pct": 0.08, "max_position": 0.35, "rebalance_band": 0.05, "defensive": True}
lab_specs = [S.Spec("R1", 1, "momentum", 1, {"lookback": 48, "top_k": 5, "rebalance": 6, "abs_filter": False}, risk),
             S.Spec("R2", 11, "trend", 1, {"fast": 24, "slow": 96, "kind": "ema", "vol_target": 0.0}, risk),
             S.Spec("R3", 81, "dynport", 1, {"method": "equal", "lookback": 168, "rebalance": 24, "cash_rule": "none"},
                    risk)]
"""


def _run(seed: int) -> dict:
    env = {**os.environ, "PYTHONHASHSEED": str(seed), "PYTHONPATH": str(ROOT)}
    p = subprocess.run([sys.executable, "-c", SPECS + SCRIPT], env=env, capture_output=True, text=True, timeout=600,
                       cwd=ROOT)
    assert p.returncode == 0, p.stderr[-2000:]
    return json.loads(p.stdout.strip().splitlines()[-1])


def test_simulation_identical_across_processes_and_hash_seeds():
    runs = [_run(s) for s in (1, 2, 3, 4)]
    for r in runs[1:]:
        assert r == runs[0], (runs[0], r)
