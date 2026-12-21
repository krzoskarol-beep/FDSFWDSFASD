"""100 niezależnych wariantów strategii w 10 rodzinach (rozdz. 23).

Strategia = (rodzina, parametry, zasady ryzyka, wersja). Funkcja sygnału zwraca wagi docelowe (0..1)
na zamknięciu każdej świecy, liczone wyłącznie z danych do tej świecy.
"""
from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .. import agents, allocation
from .. import indicators as ind
from ..context import Ctx
from ..config import SECTOR
from ..execution import Risk

FAMILY_SLOTS = {"momentum": range(1, 11), "trend": range(11, 21), "meanrev": range(21, 31),
                "breakout": range(31, 41), "whale": range(41, 51), "copy": range(51, 61), "news": range(61, 71),
                "ml": range(71, 81), "dynport": range(81, 91), "hybrid": range(91, 101)}

# Przestrzenie parametrów: lista dopuszczalnych wartości (eksploracja losuje z nich, optymalizacja
# przesuwa do sąsiedniej wartości). Wszystko na świecach godzinowych.
SPACE = {
    "momentum": {"lookback": [24, 48, 72, 120, 168, 336, 504, 720], "top_k": [1, 2, 3, 4, 5],
                 "rebalance": [6, 12, 24, 48, 168], "abs_filter": [True, False]},
    "trend": {"fast": [12, 24, 48, 72, 120], "slow": [96, 168, 240, 336, 480, 720], "kind": ["sma", "ema"],
              "vol_target": [0.0, 0.02, 0.03, 0.05]},
    "meanrev": {"rsi_len": [2, 3, 4, 6, 14], "entry": [5, 10, 15, 20, 25, 30], "exit": [50, 55, 60, 65, 70],
                "trend_len": [0, 200, 480, 720], "max_hold": [12, 24, 48, 96]},
    "breakout": {"n": [24, 48, 72, 120, 168, 336], "exit_n": [12, 24, 48, 72], "vol_mult": [1.0, 1.2, 1.5, 2.0]},
    "whale": {"z": [1.5, 2.0, 2.5, 3.0], "imb": [0.52, 0.55, 0.58, 0.6], "hold": [6, 12, 24, 48, 72],
              "confirm": [True, False]},
    "copy": {"leaders": [1, 3, 5, 10], "lookback": [168, 336, 720], "lag": [1, 2, 6, 24],
             "pool": ["all", "same_family_excluded"]},
    "news": {"threshold": [0.05, 0.1, 0.2, 0.3], "hold": [6, 12, 24, 72], "confirm_trend": [True, False],
             "fallback": ["cash", "btc_trend"]},
    "ml": {"model": ["logistic", "gbm"], "horizon": [6, 12, 24, 48], "threshold": [0.52, 0.55, 0.58, 0.6],
           "top_k": [1, 2, 3, 5]},
    "dynport": {"method": allocation.METHODS, "lookback": [168, 336, 720, 1440], "rebalance": [24, 72, 168],
                "cash_rule": ["none", "trend", "crash", "regime"]},
    "hybrid": {"tech_w": [0.0, 0.5, 1.0], "ml_w": [0.0, 0.5, 1.0], "macro_w": [0.0, 0.5, 1.0],
               "threshold": [0.1, 0.2, 0.3, 0.4], "top_k": [1, 2, 3, 5], "use_consensus": [True, False]},
}
RISK_SPACE = {"stop_pct": [0.05, 0.08, 0.12, 0.15], "trail_pct": [None, 0.05, 0.08, 0.12],
              "max_position": [0.2, 0.25, 0.35], "rebalance_band": [0.03, 0.05, 0.1], "defensive": [True, False]}


@dataclass
class Spec:
    strategy_id: str
    slot: int
    family: str
    version: int
    params: dict
    risk: dict
    parents: list[str] = field(default_factory=list)
    origin: str = "seed"
    generation: int = 0

    def risk_obj(self, limits: dict | None = None) -> Risk:
        r = dict(self.risk)
        lim = limits or {}
        if "max_position_weight" in lim:
            r["max_position"] = min(r.get("max_position", 1.0), lim["max_position_weight"])
        if "stop_loss_max_pct" in lim and r.get("stop_pct") is not None:
            r["stop_pct"] = min(r["stop_pct"], lim["stop_loss_max_pct"])
        if "max_participation" in lim:
            r["max_participation"] = min(r.get("max_participation", 1.0), lim["max_participation"])
        if self.family == "buyhold":            # benchmark: czyste kup-i-trzymaj, bez ochrony pozycji
            return Risk(**{k: v for k, v in r.items() if k in Risk.__dataclass_fields__})
        # etap 3: twarde limity (risk_limits.json) — zawsze, bez możliwości poluzowania przez strategię
        hard = {"daily_loss": "daily_loss_limit", "weekly_loss": "weekly_loss_limit", "flash_drop": "flash_crash_drop",
                "data_fail_frac": "data_failure_frac", "defensive_scale": "defensive_target_scale"}
        for k, lk in hard.items():
            if lk in lim:
                r[k] = min(r[k], lim[lk]) if r.get(k) else lim[lk]
        for k, lk in (("close_cooldown", "close_cooldown_bars"), ("flash_cooldown", "flash_crash_cooldown_bars")):
            if lk in lim:
                r[k] = max(r.get(k, 0), int(lim[lk]))
        # parametry ochrony pozycji z research_config.json, jeśli strategia nie ma własnych
        if lim:
            for k, v in _risk_defaults().items():
                if not k.startswith("_"):
                    r.setdefault(k, tuple(map(tuple, v)) if k == "take_profit" else v)
        return Risk(**{k: v for k, v in r.items() if k in Risk.__dataclass_fields__})

    def fingerprint(self) -> str:
        return hashlib.sha256(json.dumps([self.family, self.params, self.risk], sort_keys=True,
                                         default=str).encode()).hexdigest()[:12]


def make_id(slot: int, version: int, fp: str) -> str:
    return f"S{slot:03d}-v{version}-{fp[:6]}"


def seed_population(seed: int = 23) -> list[Spec]:
    """Deterministyczna populacja startowa: 10 wariantów w każdej z 10 rodzin."""
    rng = random.Random(seed)
    out = []
    for fam, slots in FAMILY_SLOTS.items():
        seen = set()
        for slot in slots:
            for _ in range(200):
                p = {k: rng.choice(v) for k, v in SPACE[fam].items()}
                if fam == "trend" and p["fast"] >= p["slow"]:
                    continue
                if fam == "meanrev" and p["entry"] >= p["exit"]:
                    continue
                key = json.dumps(p, sort_keys=True, default=str)
                if key not in seen:
                    seen.add(key)
                    break
            r = {k: rng.choice(v) for k, v in RISK_SPACE.items()}
            s = Spec("", slot, fam, 1, p, r)
            s.strategy_id = make_id(slot, 1, s.fingerprint())
            out.append(s)
    return out


# ------------------------------------------------------------------------------------------ sygnały

def _topk(score: pd.DataFrame, k: int, positive_only: bool = True) -> pd.DataFrame:
    s = score.where(score > 0) if positive_only else score
    rank = s.rank(axis=1, ascending=False, method="first")
    sel = (rank <= k) & s.notna()
    w = sel.astype(float)
    n = w.sum(axis=1).replace(0, np.nan)
    return w.div(n, axis=0).fillna(0.0)


def sig_momentum(ctx: Ctx, p: dict) -> pd.DataFrame:
    score = ind.returns(ctx.close, p["lookback"])
    w = _topk(score, p["top_k"], positive_only=p["abs_filter"])
    return ind.sample_and_hold(w, p["rebalance"])


def sig_trend(ctx: Ctx, p: dict) -> pd.DataFrame:
    f = ind.sma if p["kind"] == "sma" else ind.ema
    on = (f(ctx.close, p["fast"]) > f(ctx.close, p["slow"])).astype(float)
    if p["vol_target"]:
        v = ind.vol(ctx.close, 72) * np.sqrt(24)
        raw = on * (p["vol_target"] / v.replace(0, np.nan)).clip(upper=1.0)
    else:
        raw = on
    return ind.normalize_weights(raw.fillna(0.0) / len(ctx.symbols) * 3)


def sig_meanrev(ctx: Ctx, p: dict) -> pd.DataFrame:
    r = ind.rsi(ctx.close, p["rsi_len"])
    entry = r < p["entry"]
    if p["trend_len"]:
        entry &= ctx.close > ind.sma(ctx.close, p["trend_len"])
    exit_ = r > p["exit"]
    state = ind.hold_state(entry, exit_)
    held = state * ind.hold_for(entry, p["max_hold"])  # limit czasu trzymania od ostatniego sygnału wejścia
    return ind.normalize_weights(held / 3)


def sig_breakout(ctx: Ctx, p: dict) -> pd.DataFrame:
    hi = ctx.high.rolling(p["n"], min_periods=p["n"]).max().shift(1)
    lo = ctx.low.rolling(p["exit_n"], min_periods=p["exit_n"]).min().shift(1)
    vavg = ctx.volume.rolling(p["n"], min_periods=p["n"] // 2).mean().shift(1)
    entry = (ctx.close > hi) & (ctx.volume > p["vol_mult"] * vavg)
    state = ind.hold_state(entry, ctx.close < lo)
    return ind.normalize_weights(state / 3)


def sig_whale(ctx: Ctx, p: dict) -> pd.DataFrame:
    """Proxy śledzenia dużych graczy: skrajny wolumen + przewaga agresywnych kupujących.
    Brak darmowych danych on-chain w czasie rzeczywistym — strategia jest oznaczona jako proxy."""
    vz = ind.zscore(np.log1p(ctx.close * ctx.volume), 168)
    imb = ctx.taker_buy / ctx.volume.replace(0, np.nan)
    if imb.notna().sum().sum() == 0:  # brak taker buy: proxy z położenia zamknięcia w zakresie świecy
        imb = ((ctx.close - ctx.low) / (ctx.high - ctx.low).replace(0, np.nan))
    entry = (vz > p["z"]) & (imb > p["imb"])
    if p["confirm"]:
        entry &= ind.returns(ctx.close, 1) > 0
    return ind.normalize_weights(ind.hold_for(entry, p["hold"]) / 3)


def sig_news(ctx: Ctx, p: dict) -> pd.DataFrame:
    s = ctx.news.reindex(columns=ctx.symbols).fillna(0.0)
    entry = s > p["threshold"]
    if p["confirm_trend"]:
        entry &= ctx.close > ind.ema(ctx.close, 48)
    w = ind.hold_for(entry, p["hold"])
    if p["fallback"] == "btc_trend" and "BTC" in ctx.symbols:
        btc = (ind.ema(ctx.close["BTC"], 48) > ind.ema(ctx.close["BTC"], 240)).astype(float)
        none_active = w.sum(axis=1) == 0
        w.loc[none_active, "BTC"] = btc[none_active] * 0.5
    return ind.normalize_weights(w / 3)


def sig_ml(ctx: Ctx, p: dict) -> pd.DataFrame:
    from .. import ml as mlmod
    key = ("ml", p["model"], p["horizon"])
    if key not in ctx.cache:
        res = mlmod.walk_forward(ctx.close, ctx.volume, ctx.taker_buy, kind=p["model"], horizon=p["horizon"])
        ctx.cache[key] = res.proba
        ctx.cache[("ml_wf", p["model"], p["horizon"])] = res   # do rejestru modeli (lab.run_backtest)
    prob = ctx.cache[key]
    score = prob.where(prob > p["threshold"])
    return ind.sample_and_hold(_topk(score, p["top_k"]), max(1, p["horizon"] // 4))


def sig_dynport(ctx: Ctx, p: dict, limits: dict | None = None) -> pd.DataFrame:
    rets = np.log(ctx.close).diff()
    idx = ctx.index
    out = pd.DataFrame(np.nan, index=idx, columns=ctx.symbols)
    quality = None
    if p["method"] == "signal":
        cons, veto, _ = agents.consensus(ctx)
        quality = cons.clip(lower=0).where(~veto, 0.0)
    kf = (limits or {}).get("kelly_fraction_cap", 0.25)
    for i in range(p["lookback"], len(idx), p["rebalance"]):
        win = rets.iloc[i - p["lookback"] + 1:i + 1]
        q = quality.iloc[i] if quality is not None else None
        w = allocation.allocate(p["method"], win, quality=q, kelly_fraction=kf)
        cash = 0.0
        if p["cash_rule"] == "trend":
            mom = np.log(ctx.close.iloc[i] / ctx.close.iloc[max(0, i - 720)])
            w = w * (mom > 0).astype(float)
        elif p["cash_rule"] == "crash":
            cs = ctx.crash.iloc[i]
            cash = 0.0 if pd.isna(cs) else float(np.clip((cs - 30) / 50, 0, 1))
        elif p["cash_rule"] == "regime":
            cash = float(np.clip(-ctx.regime.iloc[i], 0, 1))
        out.iloc[i] = (w * (1 - cash)).to_numpy()
    return out.ffill().fillna(0.0)


def sig_hybrid(ctx: Ctx, p: dict) -> pd.DataFrame:
    sc = agents.all_scores(ctx)
    if p["use_consensus"]:
        cons, veto, _ = agents.consensus(ctx)
        score = cons
    else:
        parts, wsum = 0, 0.0
        for name, key in (("01_technical", "tech_w"), ("09_ml", "ml_w"), ("05_macro", "macro_w")):
            if p[key]:
                parts = parts + sc[name].fillna(0) * p[key]
                wsum += p[key]
        if wsum == 0:
            parts, wsum = sc["01_technical"].fillna(0), 1.0
        score = parts / wsum
        veto = sc["06_risk_manager"] <= -1
    score = score.where(~veto, np.nan)
    return ind.sample_and_hold(_topk(score.where(score > p["threshold"]), p["top_k"]), 6)


SIGNALS = {"momentum": sig_momentum, "trend": sig_trend, "meanrev": sig_meanrev, "breakout": sig_breakout,
           "whale": sig_whale, "news": sig_news, "ml": sig_ml, "dynport": sig_dynport, "hybrid": sig_hybrid}


def _risk_defaults() -> dict:
    import json as _json
    from ..config import PKG
    try:
        return _json.loads((PKG / "research_config.json").read_text(encoding="utf-8")).get("risk_defaults", {})
    except FileNotFoundError:
        return {}


def weights(spec: Spec, ctx: Ctx, limits: dict | None = None, leaders: dict | None = None) -> pd.DataFrame:
    """Wagi docelowe strategii (bez kopii: `copy` potrzebuje wyników innych strategii — patrz copy_weights)."""
    if spec.family == "copy":
        if leaders is None:
            raise ValueError("strategia copy wymaga wag liderów")
        return copy_weights(spec, ctx, leaders, limits)
    if spec.family == "dynport":
        w = sig_dynport(ctx, spec.params, limits)
    else:
        w = SIGNALS[spec.family](ctx, spec.params)
    return _limit(w.reindex(columns=ctx.symbols).fillna(0.0), limits, None if spec.family == "buyhold" else ctx)


def _limit(w: pd.DataFrame, limits: dict | None, ctx: Ctx | None = None) -> pd.DataFrame:
    """Limity portfelowe z risk_limits.json: udział sektora, ekspozycja brutto i łączna waga grup silnie
    skorelowanych instrumentów (wspólne dla wszystkich rodzin)."""
    lim = limits or {}
    w = allocation.cap_frame(w.clip(lower=0.0), SECTOR, lim.get("max_sector_weight", 1.0),
                             lim.get("max_gross_exposure", 1.0))
    if ctx is not None and "max_corr_cluster_weight" in lim:
        key = ("corr_clusters", lim.get("corr_cluster_threshold", 0.7))
        if key not in ctx.cache:
            rets = np.log(ctx.close).diff()
            ctx.cache[key] = allocation.cluster_timeline(rets.reindex(columns=w.columns), key[1])
        w = allocation.apply_cluster_cap(w, ctx.cache[key], lim["max_corr_cluster_weight"])
    return w


def copy_weights(spec: Spec, ctx: Ctx, leaders: dict, limits: dict | None = None) -> pd.DataFrame:
    """Copy trading: kopiowanie pozycji najlepszych strategii laboratorium (wg wyniku z ostatnich
    `lookback` świec znanego w chwili decyzji) z opóźnieniem `lag` (czas reakcji kopiującego).
    leaders = {strategy_id: (family, weights_df, equity_series)}."""
    p = spec.params
    pool = {k: v for k, v in leaders.items()
            if not (p["pool"] == "same_family_excluded" and v[0] == spec.family) and v[0] != "copy"}
    if not pool:
        return pd.DataFrame(0.0, index=ctx.index, columns=ctx.symbols)
    perf = pd.DataFrame({k: v[2].reindex(ctx.index).ffill() for k, v in pool.items()})
    trail = (perf / perf.shift(p["lookback"]) - 1).shift(1)  # wynik znany przed decyzją
    rank = trail.rank(axis=1, ascending=False, method="first")
    out = pd.DataFrame(0.0, index=ctx.index, columns=ctx.symbols)
    for k, v in pool.items():
        sel = (rank[k] <= p["leaders"]) & trail[k].notna() & (trail[k] > 0)
        out = out.add(v[1].reindex(ctx.index).fillna(0.0).mul(sel.astype(float), axis=0), fill_value=0.0)
    n = (rank.le(p["leaders"]) & trail.notna() & (trail > 0)).sum(axis=1).replace(0, np.nan)
    out = out.div(n, axis=0).fillna(0.0)
    return _limit(ind.sample_and_hold(out.shift(p["lag"]).fillna(0.0), 6), limits, ctx)


# ------------------------------------------------------------------------- 12 głównych portfeli papierowych

def sig_opportunity(ctx: Ctx, p: dict) -> pd.DataFrame:
    """Portfel Early Opportunity: wynik okazji ≥ progu, bez instrumentów o wysokim ryzyku manipulacji."""
    score = ctx.opp.where((ctx.opp >= p["min_score"]) & (ctx.manip < p["max_manip"]))
    return ind.sample_and_hold(_topk(score, p["top_k"]), p["rebalance"])


def sig_macro_regime(ctx: Ctx, p: dict) -> pd.DataFrame:
    """Global Market Intelligence: ekspozycja na BTC/ETH zależna od reżimu i fazy rotacji."""
    w = pd.DataFrame(0.0, index=ctx.index, columns=ctx.symbols)
    expo = ((ctx.regime + 1) / 2).clip(0, 1)
    expo = expo.where(ctx.regime_label != "defensive", 0.0)
    if "BTC" in w:
        w["BTC"] = expo * 0.5
    if "ETH" in w:
        w["ETH"] = expo * 0.5
    return ind.sample_and_hold(w, p["rebalance"])


def sig_buyhold(ctx: Ctx, p: dict) -> pd.DataFrame:
    w = pd.DataFrame(0.0, index=ctx.index, columns=ctx.symbols)
    for s, x in p["weights"].items():
        if s in w:
            w[s] = x
    return w


def sig_hl_copy(ctx: Ctx, p: dict) -> pd.DataFrame:
    """Kopiowanie publicznych pozycji liderów Hyperliquid (etap 6): długo tam, gdzie liderzy są netto długo
    powyżej progu; tylko pozycje długie (papierowy spot). Bez danych (NaN) → gotówka. Źródło nie ma historii
    — strategię można oceniać wyłącznie w przód, od chwili rozpoczęcia zbierania danych."""
    c = ctx.opp_components.get("hl_smart_money")
    if c is None:
        return pd.DataFrame(0.0, index=ctx.index, columns=ctx.symbols)
    c = c.reindex(index=ctx.index, columns=ctx.symbols)
    score = c.where(c >= p.get("min_score", 0.7))
    w = _topk(score, p.get("top_k", 3))
    return ind.sample_and_hold(w.fillna(0.0), p.get("rebalance", 6))


SIGNALS.update({"opportunity": sig_opportunity, "macro_regime": sig_macro_regime, "buyhold": sig_buyhold,
                "hl_copy": sig_hl_copy})


def main_portfolios() -> list[Spec]:
    """12 głównych portfeli papierowych (rdzeń systemu, kapitał symulacyjny 6000 USD każdy).
    Każdy korzysta z modułu ochrony zysku (wariant C, 70%), poza benchmarkiem M12."""
    base_r = {"stop_pct": 0.12, "trail_pct": 0.08, "max_position": 0.35, "rebalance_band": 0.05, "defensive": True}
    defs = [
        ("M01", "hybrid", {"tech_w": 1.0, "ml_w": 0.5, "macro_w": 0.5, "threshold": 0.2, "top_k": 3,
                           "use_consensus": True}, "Konsensus 12 agentów (Risk Manager z wetem)"),
    ]
    for k, m in enumerate(allocation.METHODS):
        defs.append((f"M{k + 2:02d}", "dynport", {"method": m, "lookback": 720, "rebalance": 72, "cash_rule": "regime"},
                     f"Alokacja: {m}"))
    defs += [
        ("M09", "trend", {"fast": 48, "slow": 240, "kind": "ema", "vol_target": 0.03}, "Trend z obroną Crash Risk"),
        ("M10", "opportunity", {"min_score": 65, "max_manip": 50, "top_k": 3, "rebalance": 24},
         "Early Opportunity Detector"),
        ("M11", "macro_regime", {"rebalance": 24}, "Global Market Intelligence (reżim)"),
        ("M12", "buyhold", {"weights": {"BTC": 1 / 3, "ETH": 1 / 3, "SOL": 1 / 3}},
         "Benchmark: BTC/ETH/SOL po 1/3, kup i trzymaj"),
    ]
    out = []
    for mid, fam, params, desc in defs:
        r = dict(base_r)
        if mid == "M12":
            r = {"stop_pct": None, "trail_pct": None, "max_position": 0.34, "rebalance_band": 0.2, "defensive": False}
        s = Spec(mid, 0, fam, 1, params, r, origin=desc)
        out.append(s)
    return out
