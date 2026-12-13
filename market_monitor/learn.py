"""Uczenie się systemu z kontrolą dopasowania do przeszłości.

Co system zmienia sam, i tylko tak:
1. Wariant (z małej, stałej listy) — raz w tygodniu, na danych do dziś (walk-forward), z progiem zmiany
   (histereza), żeby nie przeskakiwać przy szumie. Każda zmiana trafia do learning_log z liczbami.
2. Wielkość ryzyka — z wyników handlu papierowego (do przodu, nie z backtestu): seria słaba → połowa ryzyka,
   po poprawie wraca pełne. Za mało transakcji → pełne ryzyko i brak wniosków.
Nie zmienia: reguł wejścia, stopów, limitów strat ani wyłącznika. Tego nie da się „wyuczyć” bez ryzyka
dopasowania do kilkudziesięciu transakcji.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

import pandas as pd

from . import db

LOG_SCHEMA = """
CREATE TABLE IF NOT EXISTS learning_log (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    ts       TEXT NOT NULL,
    strategy TEXT NOT NULL,          -- swing / orb
    kind     TEXT NOT NULL,          -- variant / risk
    old      TEXT,
    new      TEXT,
    changed  INTEGER NOT NULL,
    reason   TEXT NOT NULL,
    details  TEXT                    -- JSON z liczbami, na których oparto decyzję
);
"""

ORB_VARIANT_KEY = "orb_variant"
ORB_RISK_KEY = "orb_risk_mult"
SWING_RISK_KEY = "swing_risk_mult"

# Progi uczenia (stałe, jawne)
RISK_MIN_TRADES = 10          # mniej transakcji → brak wniosków, pełne ryzyko
RISK_WINDOW = 20              # ostatnie N transakcji
RISK_CUT_EV_R = -0.25         # średnia R w oknie poniżej → połowa ryzyka
RISK_CUT_MULT = 0.5
SWING_LOOKBACK_YEARS = 3
SWING_MIN_TRADES = 30
SWING_MAR_MARGIN = 1.15       # nowy wariant musi mieć CAGR/obsunięcie ≥ 115% obecnego
ORB_MIN_TRADES = 15
ORB_EV_MARGIN = 0.05          # nowy wariant musi mieć EV wyższe o ≥ 0,05 R
LEARN_EVERY_DAYS = 6


def ensure_schema(conn) -> None:
    conn.executescript(LOG_SCHEMA)
    conn.commit()


def _iso(now: datetime) -> str:
    return now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log(conn, now: datetime, strategy: str, kind: str, old, new, reason: str, details: dict) -> None:
    ensure_schema(conn)
    conn.execute(
        "INSERT INTO learning_log (ts, strategy, kind, old, new, changed, reason, details) VALUES (?,?,?,?,?,?,?,?)",
        (_iso(now), strategy, kind, str(old), str(new), int(str(old) != str(new)), reason,
         json.dumps(details, ensure_ascii=False, default=float)),
    )
    conn.commit()


def due(conn, strategy: str, now: datetime, force: bool = False) -> bool:
    """Wybór wariantu najwyżej raz na LEARN_EVERY_DAYS dni."""
    if force:
        return True
    ensure_schema(conn)
    row = conn.execute(
        "SELECT ts FROM learning_log WHERE strategy=? AND kind='variant' ORDER BY id DESC LIMIT 1", (strategy,)
    ).fetchone()
    if row is None:
        return True
    last = datetime.strptime(row["ts"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return now - last >= timedelta(days=LEARN_EVERY_DAYS)


# ---------------------------------------------------------------- ryzyko z wyników do przodu

@dataclass
class RiskDecision:
    mult: float
    reason: str
    n: int
    window_ev_r: float | None


def risk_multiplier(r_values: list[float]) -> RiskDecision:
    rs = [r for r in r_values if r is not None]
    n = len(rs)
    if n < RISK_MIN_TRADES:
        return RiskDecision(1.0, f"{n} transakcji do przodu — za mało na wnioski (min. {RISK_MIN_TRADES}), "
                                 f"pełne ryzyko", n, None)
    window = rs[-RISK_WINDOW:]
    ev = sum(window) / len(window)
    if ev < RISK_CUT_EV_R:
        return RiskDecision(RISK_CUT_MULT, f"średnio {ev:+.2f} R w ostatnich {len(window)} transakcjach "
                                           f"(próg {RISK_CUT_EV_R:+.2f} R) — połowa ryzyka", n, ev)
    return RiskDecision(1.0, f"średnio {ev:+.2f} R w ostatnich {len(window)} transakcjach — pełne ryzyko", n, ev)


# ---------------------------------------------------------------- swing: wybór wariantu

@dataclass
class VariantScore:
    name: str
    cagr_pct: float | None
    max_dd_pct: float
    trades: int
    expectancy_r: float | None

    @property
    def mar(self) -> float:
        return (self.cagr_pct if self.cagr_pct is not None else -99.0) / max(self.max_dd_pct, 1.0)


def score_swing_variants(data: dict[str, pd.DataFrame], fx: pd.Series | None, end: date,
                         years: int = SWING_LOOKBACK_YEARS) -> list[VariantScore]:
    from .swing import SWING_VARIANTS, period_stats, simulate_swing

    start = end - timedelta(days=int(365.25 * years))
    out = []
    for cfg in SWING_VARIANTS:
        res = simulate_swing(data, cfg, fx=fx, start=start, end=end)
        ps = period_stats(res, start, end)
        out.append(VariantScore(cfg.name, ps.cagr_pct, ps.max_dd_pct, ps.trades, ps.expectancy_r))
    return out


def pick_swing(scores: list[VariantScore], current: str) -> tuple[str, str]:
    by = {s.name: s for s in scores}
    eligible = [s for s in scores if s.trades >= SWING_MIN_TRADES]
    if not eligible:
        return current, f"żaden wariant nie ma {SWING_MIN_TRADES} transakcji w oknie — bez zmian"
    best = max(eligible, key=lambda s: s.mar)
    cur = by.get(current)
    if best.name == current:
        return current, f"obecny wariant nadal najlepszy (CAGR/obsunięcie {best.mar:.2f})"
    if cur is None or best.mar >= cur.mar * SWING_MAR_MARGIN and best.mar > cur.mar + 0.05:
        return best.name, (f"{best.name}: CAGR/obsunięcie {best.mar:.2f} wobec {cur.mar if cur else float('nan'):.2f} "
                           f"obecnego — powyżej progu {SWING_MAR_MARGIN:.2f}×, zmiana")
    return current, (f"{best.name} lepszy ({best.mar:.2f} wobec {cur.mar:.2f}), ale poniżej progu "
                     f"{SWING_MAR_MARGIN:.2f}× — bez zmian")


# ---------------------------------------------------------------- ORB: wybór wariantu

@dataclass
class OrbScore:
    name: str
    n: int
    expectancy_r: float | None


def pick_orb(scores: list[OrbScore], current: str) -> tuple[str, str]:
    by = {s.name: s for s in scores}
    eligible = [s for s in scores if s.n >= ORB_MIN_TRADES and s.expectancy_r is not None]
    if not eligible:
        return current, f"żaden wariant nie ma {ORB_MIN_TRADES} transakcji w oknie — bez zmian"
    best = max(eligible, key=lambda s: s.expectancy_r)
    cur = by.get(current)
    cur_ev = cur.expectancy_r if cur and cur.expectancy_r is not None else None
    note = "" if best.expectancy_r > 0 else " Uwaga: nawet najlepszy wariant nie ma dodatniego EV — brak przewagi."
    if best.name == current:
        return current, f"obecny wariant nadal najlepszy (EV {best.expectancy_r:+.2f} R).{note}"
    if cur_ev is None or best.expectancy_r >= cur_ev + ORB_EV_MARGIN or \
            (cur.n < ORB_MIN_TRADES and best.expectancy_r > cur_ev):
        return best.name, (f"{best.name}: EV {best.expectancy_r:+.2f} R ({best.n} transakcji) wobec "
                           f"{'—' if cur_ev is None else f'{cur_ev:+.2f} R'} obecnego — zmiana.{note}")
    return current, (f"{best.name} lepszy o mniej niż {ORB_EV_MARGIN:.2f} R "
                     f"({best.expectancy_r:+.2f} wobec {cur_ev:+.2f}) — bez zmian.{note}")


ORB_ENABLED_KEY = "orb_enabled"
ORB_PAUSE_EV_R = -0.10        # każdy wariant (z min. próbą) poniżej → wstrzymanie nowych pozycji ORB
ORB_RESUME_EV_R = 0.0         # którykolwiek wariant z min. próbą na zero lub wyżej → wznowienie


def orb_enabled_decision(scores: list[OrbScore], enabled: bool) -> tuple[bool, str]:
    """Wstrzymanie gry jednodniowej, gdy na ostatnich ~59 dniach żaden wariant nie ma szans na plus."""
    eligible = [s for s in scores if s.n >= ORB_MIN_TRADES and s.expectancy_r is not None]
    if not eligible:
        return enabled, "za mało transakcji w oknie — stan bez zmian"
    best = max(s.expectancy_r for s in eligible)
    if enabled and best < ORB_PAUSE_EV_R:
        return False, (f"najlepszy wariant ma EV {best:+.2f} R (próg wstrzymania {ORB_PAUSE_EV_R:+.2f} R) — "
                       f"nowe pozycje ORB wstrzymane do poprawy")
    if not enabled and best >= ORB_RESUME_EV_R:
        return True, f"najlepszy wariant ma EV {best:+.2f} R — gra jednodniowa wznowiona"
    return enabled, f"najlepszy wariant ma EV {best:+.2f} R — {'gra aktywna' if enabled else 'nadal wstrzymana'}"


def orb_forward_r(conn) -> list[float]:
    rows = conn.execute(
        """SELECT o.id, o.r_multiple, o.risk_pln,
                  (SELECT COALESCE(SUM(amount),0) FROM ledger l WHERE l.order_id=o.id) AS pnl
           FROM orders o WHERE o.status='closed' ORDER BY o.id"""
    ).fetchall()
    out = []
    for r in rows:
        if r["r_multiple"] is not None:
            out.append(float(r["r_multiple"]))
        else:
            out.append(float(r["pnl"]) / float(r["risk_pln"] or 100.0))
    return out


def history(conn, limit: int = 20) -> list[dict]:
    ensure_schema(conn)
    return [dict(r) for r in conn.execute("SELECT * FROM learning_log ORDER BY id DESC LIMIT ?", (limit,))]


# ---------------------------------------------------------------- prognozy: momentum czy model

RANKER_IC_MARGIN = 0.01
RANKER_MIN_T = 2.0


def pick_ranker(ic_model: dict, ic_mom: dict, current: str) -> tuple[str, str]:
    """Model zastępuje momentum tylko przy wyraźnie wyższym i istotnym IC w walk-forward."""
    m, b = ic_model.get("mean"), ic_mom.get("mean")
    if m is None or b is None:
        return current, "za mało dat do oceny — bez zmian"
    desc = f"IC modelu {m:+.3f} (t {ic_model['t']:+.2f}), IC momentum {b:+.3f} (t {ic_mom['t']:+.2f})"
    if m >= b + RANKER_IC_MARGIN and ic_model["t"] >= RANKER_MIN_T:
        return "model", f"{desc} — model wyraźnie lepszy, używam modelu"
    return "momentum", f"{desc} — model nie jest wyraźnie lepszy (wymagane +{RANKER_IC_MARGIN:.2f} i t ≥ {RANKER_MIN_T:.0f}), używam momentum"
