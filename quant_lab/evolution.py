"""System ewolucji strategii (rozdz. 24) — algorytm genetyczny z kontrolą wielokrotnego testowania.

Co tydzień: ranking (wagi w research_config.json, składowe normalizowane rangowo), potem podział
populacji: 20% najlepszych zostaje (kandydaci), 30% kontrolowana optymalizacja (mutacja o jeden krok w
siatce), 30% nowe kombinacje (krzyżowanie z najlepszym w rodzinie), 20% eksploracja nowych hipotez.
Zasady:
- historia słabszych strategii zostaje w bazie (status 'retired', nic nie jest kasowane),
- nowa wersja = nowy identyfikator, start od zera, bez dziedziczenia zysków rodzica,
- każda zmiana parametru zapisana w `param_changes`,
- do rankingu wchodzą tylko strategie z minimalną próbą; wynik jest ściągany do mediany tym mocniej, im
  mniej transakcji (brak promocji po pojedynczym szczęśliwym wyniku),
- status kandydata wymaga Deflated Sharpe ≥ progu przy liczbie prób = wszystkie strategie kiedykolwiek
  utworzone w laboratorium.
"""
from __future__ import annotations

import json
import math
import random
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from . import db, metrics, validation
from . import strategies as S
from .config import load_research_config
from .lab import load_specs, save_spec

COMPONENTS = {  # nazwa w rankingu: (klucz w metrykach, wyższa lepsza)
    "net_return": ("net_return", True),
    "max_drawdown": ("max_drawdown", False),
    "sortino": ("sortino", True),
    "profit_factor": ("profit_factor", True),
    "stability": ("stability", True),
    "cost_robustness": ("cost_robustness", True),
    "oos": ("oos_return", True),
}


def latest_metrics(conn, phase: str = "backtest") -> dict[str, dict]:
    rows = conn.execute("SELECT strategy_id, data FROM metrics m WHERE phase=? AND asof=(SELECT MAX(asof) FROM "
                        "metrics m2 WHERE m2.strategy_id=m.strategy_id AND m2.phase=?)", (phase, phase)).fetchall()
    return {r[0]: json.loads(r[1]) for r in rows}


def forward_returns(conn, sids: list[str]) -> dict[str, dict]:
    out = {}
    for sid in sids:
        e = conn.execute("SELECT MIN(ts), MAX(ts), COUNT(*) FROM equity WHERE strategy_id=?", (sid,)).fetchone()
        if not e or not e[2]:
            continue
        first = conn.execute("SELECT equity FROM equity WHERE strategy_id=? ORDER BY ts LIMIT 1", (sid,)).fetchone()[0]
        last = conn.execute("SELECT equity FROM equity WHERE strategy_id=? ORDER BY ts DESC LIMIT 1", (sid,)).fetchone()[0]
        cap = conn.execute("SELECT capital FROM strategies WHERE strategy_id=?", (sid,)).fetchone()[0]
        out[sid] = {"days": (e[1] - e[0]) / 86400, "return": last / cap - 1, "first": first}
    return out


def rank(conn, specs: list[S.Spec], week: str | None = None, cfg: dict | None = None) -> pd.DataFrame:
    cfg = cfg or load_research_config()
    ev = cfg["evolution"]
    w = cfg["ranking_weights"]
    m = latest_metrics(conn)
    fwd = forward_returns(conn, [s.strategy_id for s in specs])
    n_trials = conn.execute("SELECT COUNT(*) FROM strategies").fetchone()[0]
    rows = []
    for sp in specs:
        x = m.get(sp.strategy_id)
        if not x:
            continue
        r = {"strategy_id": sp.strategy_id, "slot": sp.slot, "family": sp.family}
        for comp, (key, _) in COMPONENTS.items():
            r[comp] = x.get(key)
        f = fwd.get(sp.strategy_id)
        if f and f["days"] >= ev["min_days"]:
            r["oos"] = f["return"]  # prawdziwie poza próbą: wynik forward po utworzeniu wersji
            r["oos_source"] = "forward"
        else:
            r["oos_source"] = "holdout"
        r["n_trades"] = x.get("n_trades", 0)
        r["dsr"] = x.get("dsr")
        bars = x.get("bars", 0)
        r["eligible"] = bool(r["n_trades"] >= ev["min_trades"] and bars >= ev["min_days"] * 24)
        rows.append(r)
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    el = df[df["eligible"]].copy()
    score = pd.Series(0.0, index=el.index)
    for comp, (_, hb) in COMPONENTS.items():
        col = pd.to_numeric(el[comp], errors="coerce").astype(float)
        el[f"n_{comp}"] = metrics.normalize(col, hb)
        score += w[comp] * el[f"n_{comp}"]
    shrink = el["n_trades"] / (el["n_trades"] + ev["shrink_trades"])
    el["raw_score"] = score
    el["score"] = 0.5 + (score - 0.5) * shrink
    df = df.merge(el[["strategy_id", "raw_score", "score"] + [f"n_{c}" for c in COMPONENTS]], on="strategy_id",
                  how="left")
    df = df.sort_values(["eligible", "score"], ascending=[False, False]).reset_index(drop=True)
    df["rank"] = np.where(df["eligible"], np.arange(1, len(df) + 1), np.nan)
    df["n_trials"] = n_trials
    return df


def _neighbor(space: list, value, rng: random.Random):
    if value not in space:
        return rng.choice(space)
    i = space.index(value)
    opts = [space[j] for j in (i - 1, i + 1) if 0 <= j < len(space)]
    return rng.choice(opts) if opts else value


def mutate(sp: S.Spec, rng: random.Random, n_changes: int = 1) -> tuple[dict, dict]:
    p, r = dict(sp.params), dict(sp.risk)
    keys = list(S.SPACE[sp.family])
    for k in rng.sample(keys, min(n_changes, len(keys))):
        p[k] = _neighbor(S.SPACE[sp.family][k], p.get(k), rng)
    if rng.random() < 0.3:
        rk = rng.choice(list(S.RISK_SPACE))
        r[rk] = _neighbor(S.RISK_SPACE[rk], r.get(rk), rng)
    return p, r


def crossover(a: S.Spec, b: S.Spec, rng: random.Random) -> tuple[dict, dict]:
    p = {k: (a.params if rng.random() < 0.5 else b.params).get(k, a.params.get(k)) for k in S.SPACE[a.family]}
    r = {k: (a.risk if rng.random() < 0.5 else b.risk).get(k, a.risk.get(k)) for k in S.RISK_SPACE}
    return p, r


def explore(family: str, rng: random.Random) -> tuple[dict, dict]:
    p = {k: rng.choice(v) for k, v in S.SPACE[family].items()}
    r = {k: rng.choice(v) for k, v in S.RISK_SPACE.items()}
    return p, r


def _valid(family: str, p: dict) -> bool:
    if family == "trend" and p["fast"] >= p["slow"]:
        return False
    if family == "meanrev" and p["entry"] >= p["exit"]:
        return False
    return True


def _child(conn, parent: S.Spec, p: dict, r: dict, origin: str, parents: list[str], reason: str,
           capital: float, rng: random.Random, retry) -> S.Spec:
    canon = lambda a, b: json.dumps(a, sort_keys=True, default=str) + "|" + json.dumps(b, sort_keys=True)  # noqa
    seen = {canon(json.loads(x[0]), json.loads(x[1])) for x in conn.execute(
        "SELECT params, risk FROM strategies WHERE slot=?", (parent.slot,))}
    for _ in range(50):
        key = canon(p, r)
        if _valid(parent.family, p) and key not in seen:
            break
        p, r = retry()
    ver = conn.execute("SELECT MAX(version) FROM strategies WHERE slot=?", (parent.slot,)).fetchone()[0] + 1
    child = S.Spec("", parent.slot, parent.family, ver, p, r, parents, origin, parent.generation + 1)
    child.strategy_id = S.make_id(parent.slot, ver, child.fingerprint())
    save_spec(conn, child, capital, "lab")
    ts = db.now_iso()
    for k in sorted(set(parent.params) | set(p)):
        if parent.params.get(k) != p.get(k):
            conn.execute("INSERT INTO param_changes(ts,strategy_id,parent_id,operation,field,old_value,new_value,"
                         "reason) VALUES(?,?,?,?,?,?,?,?)", (ts, child.strategy_id, parent.strategy_id, origin, k,
                                                            json.dumps(parent.params.get(k), default=str),
                                                            json.dumps(p.get(k), default=str), reason))
    for k in sorted(set(parent.risk) | set(r)):
        if parent.risk.get(k) != r.get(k):
            conn.execute("INSERT INTO param_changes(ts,strategy_id,parent_id,operation,field,old_value,new_value,"
                         "reason) VALUES(?,?,?,?,?,?,?,?)", (ts, child.strategy_id, parent.strategy_id, origin,
                                                            f"risk.{k}", json.dumps(parent.risk.get(k)),
                                                            json.dumps(r.get(k)), reason))
    conn.execute("UPDATE strategies SET status='retired', retired_at=? WHERE strategy_id=?", (ts, parent.strategy_id))
    return child


def evolve(conn, week: str | None = None, seed: int | None = None) -> dict:
    cfg = load_research_config()
    ev = cfg["evolution"]
    week = week or datetime.now(timezone.utc).strftime("%G-W%V")
    if conn.execute("SELECT 1 FROM rankings WHERE week=? LIMIT 1", (week,)).fetchone():
        return {"week": week, "skipped": "ranking tego tygodnia już istnieje"}
    rng = random.Random(seed if seed is not None else hash(week) & 0xFFFFFFFF)
    specs = load_specs(conn, "lab")
    by_id = {s.strategy_id: s for s in specs}
    df = rank(conn, specs, week, cfg)
    if df.empty:
        return {"week": week, "skipped": "brak metryk"}
    el = df[df["eligible"]]
    n = len(el)
    k_keep = int(round(n * ev["keep"]))
    k_opt = int(round(n * ev["optimize"]))
    k_comb = int(round(n * ev["combine"]))
    actions = {}
    ranked = list(el["strategy_id"])
    top = ranked[:k_keep]
    for i, sid in enumerate(ranked):
        if i < k_keep:
            actions[sid] = "keep"
        elif i < k_keep + k_opt:
            actions[sid] = "optimize"
        elif i < k_keep + k_opt + k_comb:
            actions[sid] = "combine"
        else:
            actions[sid] = "explore"
    for sid in df.loc[~df["eligible"], "strategy_id"]:
        actions[sid] = "immature"
    created = []
    cap = cfg["capital_per_strategy"]
    for sid, act in actions.items():
        sp = by_id[sid]
        if act == "optimize":
            p, r = mutate(sp, rng)
            c = _child(conn, sp, p, r, "optimize", [sid], f"ranking {week}: kontrolowana optymalizacja", cap, rng,
                       lambda sp=sp: mutate(sp, rng, 2))
        elif act == "combine":
            same = [t for t in top if by_id[t].family == sp.family and t != sid]
            mate = by_id[same[0]] if same else by_id[top[0]] if top else sp
            if mate.family != sp.family:  # inna rodzina: krzyżujemy tylko zasady ryzyka, parametry mutujemy
                p, _ = mutate(sp, rng)
                r = {k: (sp.risk if rng.random() < 0.5 else mate.risk).get(k) for k in S.RISK_SPACE}
            else:
                p, r = crossover(sp, mate, rng)
            c = _child(conn, sp, p, r, "combine", [sid, mate.strategy_id], f"ranking {week}: krzyżowanie z "
                       f"{mate.strategy_id}", cap, rng, lambda sp=sp: mutate(sp, rng, 2))
        elif act == "explore":
            p, r = explore(sp.family, rng)
            c = _child(conn, sp, p, r, "explore", [sid], f"ranking {week}: nowa hipoteza w rodzinie {sp.family}",
                       cap, rng, lambda sp=sp: explore(sp.family, rng))
            conn.execute("INSERT INTO hypotheses(ts,name,status,evidence) VALUES(?,?,?,?)",
                         (db.now_iso(), f"{c.strategy_id}: {sp.family} {json.dumps(p, default=str)}", "testowana",
                          json.dumps({"week": week, "replaces": sid})))
        else:
            continue
        created.append(c.strategy_id)
    for _, row in df.iterrows():
        comps = {c: (None if pd.isna(row.get(f"n_{c}")) else float(row.get(f"n_{c}"))) for c in COMPONENTS}
        comps["oos_source"] = row.get("oos_source")
        act = actions.get(row["strategy_id"], "immature")
        dsr = row.get("dsr")
        if act == "keep" and dsr is not None and not pd.isna(dsr) and dsr >= ev["candidate_min_dsr"]:
            # etap 5: sam DSR (ani ROI) nie wystarcza — awans wymaga zaliczonej walidacji tej konfiguracji
            if validation.passed(conn, by_id[row["strategy_id"]]):
                act = "candidate"
            else:
                comps["validation"] = "pending"
        conn.execute("INSERT INTO rankings(week,strategy_id,rank,score,components,eligible,action,dsr) "
                     "VALUES(?,?,?,?,?,?,?,?)", (week, row["strategy_id"], None if pd.isna(row["rank"]) else
                                                 int(row["rank"]), None if pd.isna(row.get("score")) else
                                                 float(row["score"]), json.dumps(comps), int(row["eligible"]), act,
                                                 None if dsr is None or pd.isna(dsr) else float(dsr)))
        if act in ("keep", "candidate"):
            conn.execute("UPDATE strategies SET status='active' WHERE strategy_id=?", (row["strategy_id"],))
    conn.commit()
    return {"week": week, "ranked": int(n), "immature": int((~df["eligible"]).sum()), "created": created,
            "actions": {a: sum(1 for v in actions.values() if v == a) for a in set(actions.values())},
            "n_trials": int(df["n_trials"].iloc[0]),
            "active_after": conn.execute("SELECT COUNT(*) FROM strategies WHERE kind='lab' AND status='active'"
                                         ).fetchone()[0]}


def awaiting_validation(conn, week: str) -> list[str]:
    """Strategie z rankingu tygodnia, które spełniają próg DSR, ale czekają na walidację (etap 5)."""
    out = []
    for sid, comps in conn.execute("SELECT strategy_id, components FROM rankings WHERE week=? AND action='keep'",
                                   (week,)):
        try:
            if json.loads(comps or "{}").get("validation") == "pending":
                out.append(sid)
        except ValueError:
            continue
    return out
