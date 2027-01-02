"""Etap 5: walidacja strategii przed awansem.

Zasada: strategia nie jest promowana na podstawie najwyższego ROI. Awans wymaga zaliczenia bramki,
w której nie występuje ranking zwrotu: Deflated Sharpe, PBO (CSCV), walk-forward z wyborem parametrów
wyłącznie na przeszłości, purged K-fold z embargiem, Monte Carlo transakcji (≥ 10 000), stacjonarny
bootstrap blokowy zwrotów, testy kosztów ×2/×3/×5, odporność na sąsiednie parametry i jednorazowa
ocena na zamrożonym zbiorze testowym (ostatnia część danych, granica zapisana raz i nieprzesuwalna)
w porównaniu z BTC, ETH, koszykiem kup-i-trzymaj i gotówką.

Wszystkie symulacje są przyczynowe (decyzja na zamknięciu t, wykonanie na otwarciu t+1); dane
zamrożonego zbioru nie są używane przy wyborze parametrów ani przy żadnym innym teście tej bramki.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import math

import numpy as np
import pandas as pd

from . import db, guard, metrics
from . import strategies as S
from .context import Ctx
from .execution import CostModel
from .simulator import simulate

STABLE = {"USDT", "USDC", "DAI", "FDUSD", "TUSD"}

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS frozen_split(id INTEGER PRIMARY KEY CHECK (id = 1), boundary_ts INTEGER NOT NULL,
  data_start_ts INTEGER NOT NULL, frac REAL NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS frozen_access(seq INTEGER PRIMARY KEY AUTOINCREMENT, strategy_id TEXT NOT NULL,
  config_hash TEXT NOT NULL, ts TEXT NOT NULL, boundary_ts INTEGER NOT NULL, end_ts INTEGER NOT NULL,
  result TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS validations(seq INTEGER PRIMARY KEY AUTOINCREMENT, strategy_id TEXT NOT NULL,
  config_hash TEXT NOT NULL, ts TEXT NOT NULL, passed INTEGER NOT NULL, failed TEXT NOT NULL, report TEXT NOT NULL);
"""
APPEND_ONLY = ["frozen_split", "frozen_access", "validations"]


def ensure_schema(conn) -> None:
    conn.executescript(SCHEMA_SQL)
    for t in APPEND_ONLY:
        conn.execute(f"CREATE TRIGGER IF NOT EXISTS {t}_no_update BEFORE UPDATE ON {t} "
                     f"BEGIN SELECT RAISE(ABORT, '{t}: tylko do dopisywania'); END")
        conn.execute(f"CREATE TRIGGER IF NOT EXISTS {t}_no_delete BEFORE DELETE ON {t} "
                     f"BEGIN SELECT RAISE(ABORT, '{t}: tylko do dopisywania'); END")
    conn.commit()


def config_hash(sp: S.Spec) -> str:
    # V2-M3: wersja w skrócie — nowa wersja strategii (np. zmieniony kod rodziny) nie dziedziczy ocen poprzedniej
    raw = json.dumps({"family": sp.family, "version": sp.version, "params": sp.params, "risk": sp.risk},
                     sort_keys=True, default=str)
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


# --------------------------------------------------------------------------------------- podziały danych

def purged_kfold(n: int, k: int = 5, purge: int = 24, embargo: int = 24) -> list[tuple[np.ndarray, np.ndarray]]:
    """K-fold na szeregu czasowym z oczyszczeniem (purge) przed blokiem testowym i embargiem po nim.
    Obserwacje treningowe z odległości < purge przed testem i < embargo po teście są usuwane, więc
    etykiety/pozycje nachodzące na blok testowy nie przeciekają do treningu (López de Prado, AFML 7.4)."""
    if k < 2 or n < 2 * k:
        raise ValueError("za mało obserwacji na K-fold")
    bounds = np.linspace(0, n, k + 1).astype(int)
    out = []
    for f in range(k):
        a, b = bounds[f], bounds[f + 1]
        test = np.arange(a, b)
        keep = np.ones(n, dtype=bool)
        keep[max(0, a - purge):min(n, b + embargo)] = False
        out.append((np.flatnonzero(keep), test))
    return out


def walk_forward_splits(n: int, folds: int = 5, embargo: int = 24) -> list[tuple[np.ndarray, np.ndarray]]:
    """Walk-forward z rosnącym oknem treningowym: trening = wszystko przed testem minus embargo."""
    bounds = np.linspace(0, n, folds + 2).astype(int)
    out = []
    for f in range(1, folds + 1):
        a, b = bounds[f], bounds[f + 1]
        out.append((np.arange(0, max(0, a - embargo)), np.arange(a, b)))
    return out


# ------------------------------------------------------------------------------------------ statystyki

def _sr(r: np.ndarray) -> float:
    r = np.asarray(r, dtype=float)
    if len(r) < 2:
        return float("nan")
    sd = r.std(ddof=1)
    return float(r.mean() / sd) if sd > 0 else 0.0


def pbo_cscv(R: np.ndarray, n_blocks: int = 16) -> dict:
    """Probability of Backtest Overfitting metodą CSCV (Bailey, Borwein, López de Prado, Zhu 2015).
    R: macierz T×N zwrotów okresowych N konfiguracji. Dla każdego podziału bloków na połowy IS/OOS
    wybieramy najlepszą konfigurację IS (Sharpe) i sprawdzamy jej rangę OOS; PBO = udział logitów ≤ 0."""
    R = np.asarray(R, dtype=float)
    T, N = R.shape
    if N < 2:
        return {"pbo": float("nan"), "note": "potrzebne ≥ 2 konfiguracje"}
    n_blocks -= n_blocks % 2
    if T < n_blocks * 10:
        return {"pbo": float("nan"), "note": "za mało obserwacji"}
    edges = np.linspace(0, T, n_blocks + 1).astype(int)
    s1 = np.array([R[edges[i]:edges[i + 1]].sum(0) for i in range(n_blocks)])
    s2 = np.array([(R[edges[i]:edges[i + 1]] ** 2).sum(0) for i in range(n_blocks)])
    cnt = np.diff(edges).astype(float)
    logits, degr = [], []
    for comb in itertools.combinations(range(n_blocks), n_blocks // 2):
        m = np.zeros(n_blocks, dtype=bool)
        m[list(comb)] = True

        def sr(mask):
            c = cnt[mask].sum()
            mu = s1[mask].sum(0) / c
            var = np.maximum(s2[mask].sum(0) / c - mu ** 2, 1e-30)
            return mu / np.sqrt(var)

        is_sr, oos_sr = sr(m), sr(~m)
        best = int(np.argmax(is_sr))
        rank = (oos_sr < oos_sr[best]).sum() + 0.5 * ((oos_sr == oos_sr[best]).sum() - 1) + 1
        w = rank / (N + 1)
        logits.append(math.log(w / (1 - w)))
        degr.append((float(is_sr[best]), float(oos_sr[best])))
    logits = np.array(logits)
    d = np.array(degr)
    slope = float(np.polyfit(d[:, 0], d[:, 1], 1)[0]) if len(d) > 2 and np.ptp(d[:, 0]) > 0 else float("nan")
    return {"pbo": float((logits <= 0).mean()), "combinations": int(len(logits)), "n_configs": int(N),
            "median_logit": float(np.median(logits)), "is_oos_slope": slope,
            "p_oos_loss": float((d[:, 1] < 0).mean())}


def monte_carlo_trades(pnls, capital: float, n: int = 10_000, seed: int = 0) -> dict:
    """Monte Carlo transakcji: (a) bootstrap z powtórzeniami → rozkład wyniku końcowego,
    (b) permutacja kolejności → rozkład maksymalnego obsunięcia przy tych samych transakcjach."""
    p = np.asarray(pnls, dtype=float)
    if len(p) < 10:
        return {"n": n, "trades": int(len(p)), "note": "za mało transakcji (< 10)"}
    rng = np.random.default_rng(seed)
    finals = np.empty(n)
    dd_boot = np.empty(n)
    dd_perm = np.empty(n)
    for lo in range(0, n, 1000):
        hi = min(n, lo + 1000)
        b = p[rng.integers(0, len(p), size=(hi - lo, len(p)))]
        eq = capital + np.cumsum(b, axis=1)
        finals[lo:hi] = eq[:, -1]
        peak = np.maximum.accumulate(np.concatenate([np.full((hi - lo, 1), capital), eq], axis=1), axis=1)[:, 1:]
        dd_boot[lo:hi] = ((peak - eq) / peak).max(axis=1)
        perm = rng.permuted(np.tile(p, (hi - lo, 1)), axis=1)
        eqp = capital + np.cumsum(perm, axis=1)
        pk = np.maximum.accumulate(np.concatenate([np.full((hi - lo, 1), capital), eqp], axis=1), axis=1)[:, 1:]
        dd_perm[lo:hi] = ((pk - eqp) / pk).max(axis=1)
    ret = finals / capital - 1
    return {"n": int(n), "trades": int(len(p)), "p_loss": float((ret < 0).mean()),
            "ret_p05": float(np.quantile(ret, 0.05)), "ret_p50": float(np.quantile(ret, 0.5)),
            "ret_p95": float(np.quantile(ret, 0.95)), "maxdd_p50": float(np.quantile(dd_boot, 0.5)),
            "maxdd_p95": float(np.quantile(dd_boot, 0.95)), "perm_maxdd_p95": float(np.quantile(dd_perm, 0.95))}


def stationary_bootstrap(r, n: int = 10_000, mean_block: int = 168, seed: int = 0,
                         periods: int = metrics.HOURS_YEAR) -> dict:
    """Stacjonarny bootstrap blokowy (Politis, Romano 1994): zachowuje autokorelację i skupienia zmienności
    zwrotów godzinowych. Zwraca przedziały dla Sharpe'a (rocznego) i zwrotu łącznego."""
    r = np.asarray(r, dtype=float)
    T = len(r)
    if T < 2 * mean_block:
        return {"n": n, "note": "za mało obserwacji"}
    rng = np.random.default_rng(seed)
    p = 1.0 / mean_block
    srs = np.empty(n)
    tot = np.empty(n)
    for lo in range(0, n, 250):
        hi = min(n, lo + 250)
        m = hi - lo
        start = rng.integers(0, T, size=(m, T))
        new = rng.random((m, T)) < p
        new[:, 0] = True
        # indeks: przy nowym bloku losowy start, w przeciwnym razie poprzedni + 1 (z zawinięciem)
        idx = np.empty((m, T), dtype=np.int64)
        idx[:, 0] = start[:, 0]
        for t in range(1, T):
            idx[:, t] = np.where(new[:, t], start[:, t], (idx[:, t - 1] + 1) % T)
        x = r[idx]
        sd = x.std(axis=1, ddof=1)
        srs[lo:hi] = np.where(sd > 0, x.mean(axis=1) / np.where(sd > 0, sd, 1) * math.sqrt(periods), 0.0)
        tot[lo:hi] = np.prod(1 + x, axis=1) - 1
    return {"n": int(n), "mean_block": mean_block, "sharpe_p05": float(np.quantile(srs, 0.05)),
            "sharpe_p50": float(np.quantile(srs, 0.5)), "sharpe_p95": float(np.quantile(srs, 0.95)),
            "p_sharpe_le_0": float((srs <= 0).mean()), "ret_p05": float(np.quantile(tot, 0.05)),
            "ret_p50": float(np.quantile(tot, 0.5)), "p_loss": float((tot < 0).mean())}


def _curve_stats(eq: np.ndarray, periods: int = metrics.HOURS_YEAR) -> dict:
    eq = np.asarray(eq, dtype=float)
    r = eq[1:] / eq[:-1] - 1 if len(eq) > 1 else np.array([])
    return {"net_return": float(eq[-1] / eq[0] - 1) if len(eq) else float("nan"),
            "sharpe": metrics.sharpe(r, periods) if len(r) > 2 else float("nan"),
            "max_drawdown": metrics.max_drawdown(eq) if len(eq) else float("nan")}


def benchmarks(ctx: Ctx, a: int, b: int, fee_bps: float = 10.0) -> dict:
    """Punkty odniesienia na przedziale świec [a, b): BTC, ETH, koszyk równych wag (bez stablecoinów)
    kupione na otwarciu a i trzymane (prowizja wejścia i wyjścia), oraz gotówka (0%)."""
    fee = fee_bps / 1e4
    C = ctx.close.iloc[a:b]
    O0 = ctx.open.iloc[a]
    out = {"cash": {"net_return": 0.0, "sharpe": 0.0, "max_drawdown": 0.0}}

    def bh(cols):
        cols = [c for c in cols if c in C.columns and np.isfinite(O0.get(c, np.nan)) and O0[c] > 0
                and C[c].notna().all()]
        if not cols:
            return None
        rel = (C[cols] / O0[cols]).mean(axis=1).to_numpy() * (1 - fee)
        eq = np.concatenate([[1.0], rel])
        eq[-1] *= (1 - fee)
        return {**_curve_stats(eq), "symbols": cols}

    for name, cols in (("BTC", ["BTC"]), ("ETH", ["ETH"]),
                       ("equal_weight", [s for s in ctx.symbols if s not in STABLE])):
        v = bh(cols)
        if v:
            out[name] = v
    return out


# AUDIT V2 pkt 25: dwa brakujące punkty odniesienia, z parametrami ustalonymi z góry (bez dopasowania do wyniku)
TREND_SMA_H = 50 * 24        # prosty trend: cena > średnia 50-dniowa
BALANCED_REBAL_H = 7 * 24    # portfel zrównoważony: 50% koszyk kryptowalut, 50% gotówka, rebalans co tydzień


def benchmark_weights(ctx: Ctx) -> dict[str, pd.DataFrame]:
    """Wagi pasywnych punktów odniesienia (wiersz t używa wyłącznie danych ≤ t):
    - balanced: 50% równych wag kryptowalut + 50% gotówki, rebalans co tydzień;
    - trend_sma: równe wagi kryptowalut z zamknięciem > SMA(50 dni), rebalans raz na dobę, reszta w gotówce."""
    syms = [s for s in ctx.symbols if s not in STABLE]
    C = ctx.close[syms]
    on = C.notna()
    eq = on.div(on.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    keep = np.arange(len(C)) % BALANCED_REBAL_H == 0
    bal = (0.5 * eq).where(pd.Series(keep, index=C.index), np.nan).ffill().fillna(0.0)
    up = (C > C.rolling(TREND_SMA_H, min_periods=TREND_SMA_H).mean()) & on
    tw = up.div(up.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    keep_d = np.arange(len(C)) % 24 == 0
    tr = tw.where(pd.Series(keep_d, index=C.index), np.nan).ffill().fillna(0.0)
    full = lambda W: W.reindex(columns=ctx.symbols, fill_value=0.0)  # noqa: E731
    return {"balanced": full(bal), "trend_sma": full(tr)}


def benchmarks_v2(ctx: Ctx, a: int, b: int, costs, capital: float = 6000.0) -> dict:
    """Punkty odniesienia przez ten sam symulator i te same koszty co strategie, bez limitów ryzyka
    (pasywne portfele odniesienia nie są handlowane), na przedziale świec [a, b)."""
    from .execution import Risk
    from .simulator import simulate
    out = benchmarks(ctx, a, b, costs.fee_bps)
    passive = Risk(max_position=1.0, stop_pct=None, max_gross=1.0, rebalance_band=0.02, dd_halt=1.0,
                   reentry_cooldown=0)
    for name, W in benchmark_weights(ctx).items():
        res = simulate(f"bench_{name}", W, ctx, costs, passive, capital=capital, start=a, end=b,
                       crash_block=1e9, manip_reject=1e9)
        out[name] = {**_curve_stats(res.equity), "fees": res.fees, "slippage": res.slippage}
    return out


# ------------------------------------------------------------------------------------- przestrzeń parametrów

def neighbors(sp: S.Spec, limit: int = 12) -> list[S.Spec]:
    """Sąsiedzi w przestrzeni parametrów: każda wartość przesunięta o jeden krok (deterministycznie)."""
    space = S.SPACE.get(sp.family)
    if not space:
        return []
    out = []
    for k, vals in space.items():
        v = sp.params.get(k)
        if v not in vals:
            continue
        i = vals.index(v)
        for j in (i - 1, i + 1):
            if 0 <= j < len(vals):
                p = dict(sp.params)
                p[k] = vals[j]
                if sp.family == "trend" and p["fast"] >= p["slow"]:
                    continue
                if sp.family == "meanrev" and p["entry"] >= p["exit"]:
                    continue
                out.append(S.Spec(f"{sp.strategy_id}~{k}={vals[j]}", sp.slot, sp.family, sp.version, p,
                                  dict(sp.risk), origin="neighbor"))
    return out[:limit]


# ------------------------------------------------------------------------------------------ zamrożony zbiór

def frozen_boundary(conn, ctx: Ctx, frac: float = 0.25) -> int:
    """Granica zamrożonego zbioru testowego: ustalana RAZ (ostatnie `frac` danych dostępnych w chwili
    pierwszego wywołania) i zapisywana w tabeli tylko do dopisywania — nie przesuwa się z nowymi danymi."""
    ensure_schema(conn)
    row = conn.execute("SELECT boundary_ts FROM frozen_split WHERE id=1").fetchone()
    if row:
        return int(row[0])
    idx = ctx.index
    b = int(idx[int(len(idx) * (1 - frac))])
    conn.execute("INSERT INTO frozen_split VALUES(1,?,?,?,?)", (b, int(idx[0]), frac, db.now_iso()))
    conn.commit()
    return b


def frozen_accesses(conn, sid: str, chash: str | None = None) -> int:
    """V2-M2: dostępy do zbioru zamrożonego dla strategii w KAŻDEJ konfiguracji — zmiana parametru po obejrzeniu
    wyniku nie czyni kolejnej oceny „pierwszą”. `chash` zostawiony dla zgodności wywołań (nie zawęża)."""
    ensure_schema(conn)
    return conn.execute("SELECT COUNT(*) FROM frozen_access WHERE strategy_id=?", (sid,)).fetchone()[0]


def dsr_trials_variance(srs, t: int) -> float:
    """V2-M1: wariancja Sharpe'ów prób do DSR. Sąsiedzi parametrów są silnie skorelowani ze strategią, więc ich
    wariancja zaniża próg E[max SR]; nigdy nie mniej niż wariancja pod H0 (brak przewagi): 1/(T−1)."""
    h0 = 1.0 / max(t - 1, 1)
    v = float(np.var(srs, ddof=1)) if srs is not None and len(srs) > 2 else 0.0
    return max(v if np.isfinite(v) else 0.0, h0)


# ------------------------------------------------------------------------------------------------ bramka

GATE = {"min_dsr": 0.95, "max_pbo": 0.5, "min_wf_positive": 0.6, "max_mc_p_loss": 0.10,
        "min_cost_mult_positive": 2.0, "min_neighbors_positive": 0.6}


def gate(rep: dict, limits: dict | None = None, g: dict | None = None) -> list[str]:
    """Lista niespełnionych warunków (pusta = awans dopuszczalny). Żaden warunek nie porównuje ROI
    z innymi strategiami — liczy się istotność, stabilność, odporność i wynik na zamrożonym zbiorze."""
    g = {**GATE, **(g or {})}
    lim = limits or guard.load_limits()
    f = []
    dev = rep.get("dev", {})
    if not (dev.get("dsr", float("nan")) >= g["min_dsr"]):
        f.append(f"DSR {dev.get('dsr')} < {g['min_dsr']}")
    pbo = rep.get("pbo", {}).get("pbo")
    if pbo is None or not np.isfinite(pbo) or pbo >= g["max_pbo"]:
        f.append(f"PBO {pbo} ≥ {g['max_pbo']} lub nieobliczalne")
    wf = rep.get("walk_forward", {})
    if not (wf.get("positive_fraction", 0) >= g["min_wf_positive"] and wf.get("oos_net", -1) > 0):
        f.append(f"walk-forward: dodatnie okna {wf.get('positive_fraction')}, wynik OOS {wf.get('oos_net')}")
    cv = rep.get("purged_cv", {})
    if not (cv.get("mean_test_sharpe", -1) > 0):
        f.append(f"purged CV: średni Sharpe testowy {cv.get('mean_test_sharpe')} ≤ 0")
    bs = rep.get("bootstrap", {})
    if not (bs.get("sharpe_p05", -1) > 0):
        f.append(f"bootstrap blokowy: 5. percentyl Sharpe'a {bs.get('sharpe_p05')} ≤ 0")
    mc = rep.get("monte_carlo", {})
    if not (mc.get("p_loss", 1) <= g["max_mc_p_loss"]):
        f.append(f"Monte Carlo: P(straty) {mc.get('p_loss')} > {g['max_mc_p_loss']}")
    dd_lim = lim.get("strategy_max_drawdown_halt", 0.35)
    if not (mc.get("maxdd_p95", 1) <= dd_lim):
        f.append(f"Monte Carlo: 95. percentyl obsunięcia {mc.get('maxdd_p95')} > {dd_lim}")
    costs = rep.get("costs", {})
    need = f"x{g['min_cost_mult_positive']:g}"
    if not (costs.get(need, {}).get("net_return", -1) > 0):
        f.append(f"koszty {need}: wynik {costs.get(need, {}).get('net_return')} ≤ 0")
    rb = rep.get("robustness", {})
    if not (rb.get("positive_fraction", 0) >= g["min_neighbors_positive"]):
        f.append(f"odporność parametrów: {rb.get('positive_fraction')} sąsiadów z zyskiem "
                 f"(wymagane {g['min_neighbors_positive']}){' — ' + rb['note'] if rb.get('note') else ''}")
    fz = rep.get("frozen", {})
    if fz.get("reused"):
        f.append("zamrożony zbiór był już użyty dla tej konfiguracji — liczy się tylko pierwsza ocena")
    res = fz.get("strategy", {})
    bench = fz.get("benchmarks", {})
    if not (res.get("net_return", -1) > 0):
        f.append(f"zamrożony test: wynik {res.get('net_return')} nie bije gotówki")
    ew = bench.get("equal_weight", {}).get("sharpe")
    if ew is None or not (res.get("sharpe", -9) > ew):
        f.append(f"zamrożony test: Sharpe {res.get('sharpe')} nie bije koszyka kup-i-trzymaj ({ew})")
    return f


# ------------------------------------------------------------------------------------------------ przebieg

def _run(sp: S.Spec, ctx: Ctx, costs: CostModel, limits: dict, start: int, end: int, cfg: dict,
         leaders=None):
    key = ("validation_W", sp.strategy_id, config_hash(sp))
    W = ctx.cache.get(key)
    if W is None:
        W = S.weights(sp, ctx, limits, leaders=leaders)  # wagi przyczynowe: wiersz t używa danych ≤ t
        ctx.cache[key] = W
    risk = sp.risk_obj(limits)
    return simulate(sp.strategy_id, W, ctx, costs, risk, capital=cfg["capital_per_strategy"], start=start, end=end,
                    min_profit=cfg["protection"]["min_profit_to_activate"], stress_mult=cfg["stress_cost_multiplier"],
                    crash_block=limits["crash_block_buys_at"], manip_reject=limits["manipulation_reject_at"])


def _rets(eq: np.ndarray) -> np.ndarray:
    eq = np.asarray(eq, dtype=float)
    return eq[1:] / eq[:-1] - 1 if len(eq) > 1 else np.array([])


def validate(conn, sp: S.Spec, ctx: Ctx, *, warmup: int = 300, frozen_frac: float = 0.25, wf_folds: int = 5,
             cv_folds: int = 5, embargo: int = 24, n_mc: int = 10_000, n_boot: int = 10_000, pbo_blocks: int = 16,
             cost_mults=(1.0, 2.0, 3.0, 5.0), max_neighbors: int = 12, seed: int = 0, record: bool = True,
             n_trials: int | None = None, cfg: dict | None = None, limits: dict | None = None,
             gate_overrides: dict | None = None) -> dict:
    """Pełna walidacja jednej strategii. Zbiór deweloperski = [warmup, granica); zamrożony = [granica, koniec)."""
    from .lab import costs_for, load_research_config
    cfg = cfg or load_research_config()
    limits = limits or guard.load_limits()
    base_costs = costs_for(cfg)
    ensure_schema(conn)
    bts = frozen_boundary(conn, ctx, frozen_frac)
    idx = ctx.index.to_numpy()
    dev_end = int(np.searchsorted(idx, bts))
    n = len(idx)
    if dev_end - warmup < 20 * pbo_blocks:
        raise ValueError("za mało danych deweloperskich przed granicą zamrożonego zbioru")
    chash = config_hash(sp)
    rep: dict = {"strategy_id": sp.strategy_id, "family": sp.family, "config_hash": chash,
                 "dev_range": [int(idx[warmup]), int(idx[dev_end - 1])], "frozen_boundary_ts": bts,
                 "frozen_range": [int(idx[min(dev_end, n - 1)]), int(idx[-1])]}

    # 1) przebieg deweloperski: kandydaci = strategia + sąsiedzi (tylko dane sprzed granicy)
    cands = [sp] + neighbors(sp, max_neighbors)
    runs, R = {}, []
    for c in cands:
        r = _run(c, ctx, base_costs, limits, warmup, dev_end, cfg)
        runs[c.strategy_id] = r
        R.append(_rets(r.equity))
    L = min(len(x) for x in R)
    R = np.column_stack([x[:L] for x in R])
    base = runs[sp.strategy_id]
    r0 = R[:, 0]
    trials = n_trials or conn.execute("SELECT COUNT(*) FROM strategies").fetchone()[0] or 1
    trials += len(cands) - 1
    srs = [_sr(R[:, j]) for j in range(R.shape[1])]
    var_sr = dsr_trials_variance(srs, len(r0))
    rep["dev"] = {**_curve_stats(base.equity), "trades": len(base.trades), "fees": base.fees,
                  "dsr": metrics.deflated_sharpe(r0, trials, var_sr)["dsr"], "n_trials": int(trials),
                  "halted_ts": base.state.book.halted_ts}
    if base.state.book.halted_ts is not None:
        rep["dev"]["note"] = "limit obsunięcia przekroczony w okresie deweloperskim — od tej chwili bez zakupów"

    # 2) PBO (CSCV) na macierzy kandydatów
    rep["pbo"] = pbo_cscv(R, pbo_blocks)

    # 3) walk-forward: wybór kandydata wyłącznie po Sharpe z przeszłości, ocena na następnym oknie
    folds = []
    oos = []
    for tr, te in walk_forward_splits(L, wf_folds, embargo):
        if len(tr) < 48:
            continue
        j = int(np.nanargmax([_sr(R[tr, c]) for c in range(R.shape[1])]))
        seg = R[te, j]
        net = float(np.prod(1 + seg) - 1)
        folds.append({"chosen": cands[j].strategy_id, "test_from": int(base.index[1 + te[0]]),
                      "test_to": int(base.index[1 + te[-1]]), "oos_net": net, "oos_sharpe_ann":
                      _sr(seg) * math.sqrt(metrics.HOURS_YEAR), "is_sharpe_ann": _sr(R[tr, j]) * math.sqrt(
                          metrics.HOURS_YEAR)})
        oos.append(seg)
    allo = np.concatenate(oos) if oos else np.array([])
    is_mean = np.nanmean([f["is_sharpe_ann"] for f in folds]) if folds else float("nan")
    oos_sr = _sr(allo) * math.sqrt(metrics.HOURS_YEAR) if len(allo) > 2 else float("nan")
    rep["walk_forward"] = {"folds": folds, "positive_fraction": float(np.mean([f["oos_net"] > 0 for f in folds]))
                           if folds else 0.0, "oos_net": float(np.prod(1 + allo) - 1) if len(allo) else float("nan"),
                           "oos_sharpe_ann": oos_sr,
                           "efficiency": float(oos_sr / is_mean) if is_mean and np.isfinite(is_mean) and is_mean > 0
                           else float("nan"), "embargo_bars": embargo}

    # 4) purged K-fold z embargiem: wybór na pozostałych blokach, ocena na bloku testowym
    cv = []
    for tr, te in purged_kfold(L, cv_folds, purge=embargo, embargo=embargo):
        j = int(np.nanargmax([_sr(R[tr, c]) for c in range(R.shape[1])]))
        cv.append({"chosen": cands[j].strategy_id, "test_sharpe_ann": _sr(R[te, j]) * math.sqrt(metrics.HOURS_YEAR),
                   "test_net": float(np.prod(1 + R[te, j]) - 1)})
    rep["purged_cv"] = {"folds": cv, "mean_test_sharpe": float(np.mean([c["test_sharpe_ann"] for c in cv])),
                        "purge_bars": embargo, "embargo_bars": embargo,
                        "note": "bloki testowe obejmują także okresy wcześniejsze niż trening — ocena stabilności "
                                "wyboru, nie symulacja handlu w czasie (tę daje walk-forward)"}

    # 5) Monte Carlo transakcji i 6) bootstrap blokowy zwrotów (strategia oceniana, okres deweloperski)
    rep["monte_carlo"] = monte_carlo_trades(base.trades, cfg["capital_per_strategy"], n_mc, seed)
    rep["bootstrap"] = stationary_bootstrap(r0, n_boot, seed=seed)

    # 7) koszty ×1/×2/×3/×5
    costs = {}
    for m in cost_mults:
        if m == 1.0:
            res = base
        else:
            cm = CostModel(base_costs.fee_bps, base_costs.half_spread_bps, base_costs.impact_k, m)
            res = _run(sp, ctx, cm, limits, warmup, dev_end, cfg)
        costs[f"x{m:g}"] = {**_curve_stats(res.equity), "fees": res.fees, "slippage": res.slippage}
    pos = [m for m in cost_mults if costs[f"x{m:g}"]["net_return"] > 0]
    costs["breakeven_note"] = (f"zysk przy kosztach do ×{max(pos):g}" if pos else "strata już przy kosztach ×1")
    rep["costs"] = costs

    # 8) odporność: sąsiedzi w przestrzeni parametrów
    if len(cands) > 1:
        nets = {c.strategy_id: float(runs[c.strategy_id].equity[-1] / runs[c.strategy_id].equity[0] - 1)
                for c in cands[1:]}
        shs = [_sr(R[:, j]) * math.sqrt(metrics.HOURS_YEAR) for j in range(1, R.shape[1])]
        rep["robustness"] = {"neighbors": nets, "positive_fraction": float(np.mean([v > 0 for v in nets.values()])),
                             "sharpe_min": float(np.min(shs)), "sharpe_median": float(np.median(shs)),
                             "sharpe_base": float(_sr(r0) * math.sqrt(metrics.HOURS_YEAR))}
    else:
        rep["robustness"] = {"positive_fraction": 0.0, "note": f"rodzina '{sp.family}' nie ma przestrzeni "
                                                               "parametrów — odporności nie da się zweryfikować"}

    # 9) zamrożony zbiór: jedna ocena, stan przeniesiony z okresu deweloperskiego (bez zimnego startu)
    reused = frozen_accesses(conn, sp.strategy_id, chash) > 0
    if dev_end < n - 1:
        full = _run(sp, ctx, base_costs, limits, warmup, n, cfg)
        k = int(np.searchsorted(full.index, bts))
        seg = full.equity[max(0, k - 1):]
        rep["frozen"] = {"strategy": {**_curve_stats(seg), "bars": int(len(seg) - 1)},
                         "benchmarks": benchmarks(ctx, dev_end, n, base_costs.fee_bps), "reused": reused}
        h = full.state.book.halted_ts
        if h is not None and h < bts:
            flat = len(seg) > 1 and float(np.ptp(seg)) == 0.0
            rep["frozen"]["note"] = ("limit obsunięcia przekroczony przed granicą: " + (
                "w zamrożonym okresie płaska gotówka — to nie jest ocena strategii" if flat else
                "w zamrożonym okresie tylko trzymane pozycje, bez zakupów"))
        # V2-M2: każdy wynik policzony na zbiorze zamrożonym zostawia ślad — także podgląd (record=False)
        conn.execute("INSERT INTO frozen_access(strategy_id,config_hash,ts,boundary_ts,end_ts,result) "
                     "VALUES(?,?,?,?,?,?)", (sp.strategy_id, chash, db.now_iso(), bts, int(idx[-1]),
                                             json.dumps({**metrics.clean(rep["frozen"]["strategy"]),
                                                         "preview": not record})))
        conn.commit()
    else:
        rep["frozen"] = {"note": "brak danych po granicy", "reused": reused}

    failed = gate(rep, limits, gate_overrides)
    rep["passed"] = not failed
    rep["failed"] = failed
    if record:
        conn.execute("INSERT INTO validations(strategy_id,config_hash,ts,passed,failed,report) VALUES(?,?,?,?,?,?)",
                     (sp.strategy_id, chash, db.now_iso(), int(not failed), json.dumps(failed, ensure_ascii=False),
                      json.dumps(rep, default=_json_default)))
        conn.commit()
    return rep


def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if not np.isfinite(o) else float(o)
    return str(o)


def latest(conn, sid: str) -> dict | None:
    ensure_schema(conn)
    row = conn.execute("SELECT passed, failed, config_hash, ts FROM validations WHERE strategy_id=? "
                       "ORDER BY seq DESC LIMIT 1", (sid,)).fetchone()
    if not row:
        return None
    return {"passed": bool(row[0]), "failed": json.loads(row[1]), "config_hash": row[2], "ts": row[3]}


def passed(conn, sp: S.Spec) -> bool:
    """Awans tylko, gdy ostatnia walidacja dotyczy tej samej konfiguracji i ją zaliczyła."""
    v = latest(conn, sp.strategy_id)
    return bool(v and v["passed"] and v["config_hash"] == config_hash(sp))
