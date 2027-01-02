"""Wieloagentowy system decyzyjny (rozdz. 33).

12 niezależnych modułów (deterministyczne algorytmy i ML, bez płatnych modeli językowych). Każdy zwraca
ustrukturyzowaną decyzję BUY / SELL / HOLD / ABSTAIN z pewnością, dowodami, źródłami, ryzykami i
warunkami unieważnienia. Wagi głosów pochodzą z historycznej trafności POZA PRÓBĄ (trafność liczona tylko
z wyników znanych przed daną chwilą, z rozkładem a priori Beta(20,20)). Zależność sygnałów jest
korygowana: waga agenta jest dzielona przez sumę dodatnich korelacji jego wyników z innymi agentami,
więc kilka agentów niosących tę samą informację nie liczy się wielokrotnie. Risk Manager ma prawo weta.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

import numpy as np
import pandas as pd

from . import indicators as ind
from .context import Ctx
from .timegrid import grid

AGENTS = ["01_technical", "02_fundamental", "03_whale", "04_news", "05_macro", "06_risk_manager",
          "07_liquidity", "08_manipulation", "09_ml", "10_portfolio_manager", "11_contrarian", "12_auditor"]
DIRECTIONAL = ["01_technical", "02_fundamental", "03_whale", "04_news", "05_macro", "07_liquidity", "09_ml",
               "11_contrarian"]


@dataclass
class Vote:
    agent: str
    symbol: str
    ts: int
    action: str                  # BUY | SELL | HOLD | ABSTAIN
    confidence: float
    evidence: dict
    sources: list[str]
    risks: list[str]
    invalidation: list[str]
    veto: bool = False

    def to_json(self) -> str:
        return json.dumps(asdict(self), default=float)


def _clip(x: pd.DataFrame) -> pd.DataFrame:
    return x.clip(-1, 1)


def technical(ctx: Ctx) -> pd.DataFrame:
    c = ctx.close
    trend = np.sign(ind.ema(c, 50) - ind.ema(c, 200))
    mom = np.tanh(ind.returns(c, 72) / (ind.vol(c, 72) * np.sqrt(72)).replace(0, np.nan))
    r = ind.rsi(c, 14)
    ob = ((r - 50) / 50).clip(-1, 1)
    return _clip(0.45 * trend + 0.4 * mom + 0.15 * ob).fillna(0)


def fundamental(ctx: Ctx) -> pd.DataFrame:
    # Krypto nie ma sprawozdań finansowych; bez darmowych danych sieciowych (NVT, adresy) agent wstrzymuje się.
    dev = ctx.opp_components.get("developer_activity")
    if dev is None:
        return pd.DataFrame(np.nan, index=ctx.index, columns=ctx.symbols)
    return _clip((dev - 0.5) * 2)


def whale(ctx: Ctx) -> pd.DataFrame:
    imb = ctx.opp_components.get("taker_imbalance")
    va = ctx.opp_components["volume_anomaly"]
    if imb is None:
        return _clip((va - 0.5) * np.sign(ind.returns(ctx.close, 6))).fillna(0)
    return _clip((imb - 0.5) * 2 * (0.5 + va)).fillna(0)


def news(ctx: Ctx) -> pd.DataFrame:
    s = ctx.news.reindex(columns=ctx.symbols).fillna(0.0)
    return s.where(s.abs() > 0.05, np.nan)  # brak wiadomości = wstrzymanie się


def macro(ctx: Ctx) -> pd.DataFrame:
    return pd.DataFrame({s: ctx.regime for s in ctx.symbols}).clip(-1, 1)


def risk_manager(ctx: Ctx, crash_block: float = 61, manip_reject: float = 70) -> pd.DataFrame:
    """Wynik ≤ 0: −1 = weto (blokada zakupów), wartości pośrednie = ostrożność."""
    crash = pd.DataFrame({s: ctx.crash for s in ctx.symbols})
    v = ind.vol(ctx.close, 24)
    vz = ind.zscore(v, 720)
    r = -(crash / 100) * 0.6 - (ctx.manip / 100) * 0.3 - vz.clip(lower=0).fillna(0) * 0.05
    veto = (crash >= crash_block) | (ctx.manip >= manip_reject)
    return r.clip(-1, 0).mask(veto, -1.0)


def liquidity(ctx: Ctx) -> pd.DataFrame:
    dollar = (ctx.close * ctx.volume).rolling(24, min_periods=6).sum()
    z = ind.zscore(np.log1p(dollar), 720)
    return _clip(np.tanh(z.fillna(0)) * 0.5)


def manipulation(ctx: Ctx) -> pd.DataFrame:
    return -(ctx.manip / 100).clip(0, 1)


def ml(ctx: Ctx) -> pd.DataFrame:
    p = ctx.cache.get("ml_proba")
    if p is None:
        return pd.DataFrame(np.nan, index=ctx.index, columns=ctx.symbols)
    return _clip((p - 0.5) * 4)


def portfolio_manager(ctx: Ctx) -> pd.DataFrame:
    # zniechęca do dokładania w silnie skorelowanym rynku (mała efektywna liczba zakładów)
    corr = ctx.crash_components.get("correlation_rise")
    base = pd.DataFrame({s: -(corr.fillna(0.5) - 0.5) for s in ctx.symbols}) if corr is not None else \
        pd.DataFrame(0.0, index=ctx.index, columns=ctx.symbols)
    return _clip(base)


def contrarian(ctx: Ctx) -> pd.DataFrame:
    r = ind.rsi(ctx.close, 14)
    z = ind.zscore(ind.returns(ctx.close, 24), 720)
    s = ((50 - r) / 50 * 0.5 - z.clip(-3, 3) / 3 * 0.5)
    return _clip(s.where((r < 25) | (r > 75) | (z.abs() > 2), 0.0)).fillna(0)


def auditor(ctx: Ctx, halted: bool = False) -> pd.DataFrame:
    # Audytor nie typuje kierunku. Brak danych w świecy = sygnał ostrzegawczy.
    miss = (~ctx.present.astype(bool)).astype(float)
    out = -miss
    if halted:
        out[:] = -1.0
    return out


FUNCS = {"01_technical": technical, "02_fundamental": fundamental, "03_whale": whale, "04_news": news,
         "05_macro": macro, "06_risk_manager": risk_manager, "07_liquidity": liquidity,
         "08_manipulation": manipulation, "09_ml": ml, "10_portfolio_manager": portfolio_manager,
         "11_contrarian": contrarian, "12_auditor": auditor}

SOURCES = {"01_technical": ["świece OHLCV"], "02_fundamental": ["GitHub API (aktywność deweloperów)"],
           "03_whale": ["taker buy volume (Binance klines)", "wolumen"], "04_news": ["oficjalne RSS instytucji"],
           "05_macro": ["Yahoo: SPX, NDX, VIX, DXY, GC, CL, TLT, TNX", "świece krypto"],
           "06_risk_manager": ["Crash Risk Engine", "detektor manipulacji", "zmienność"],
           "07_liquidity": ["wolumen w USD"], "08_manipulation": ["detektor manipulacji"],
           "09_ml": ["model walk-forward (rejestr modeli)"], "10_portfolio_manager": ["korelacje"],
           "11_contrarian": ["RSI", "z-score zwrotów"], "12_auditor": ["kontrola kompletności danych", "audyt"]}


def all_scores(ctx: Ctx, halted: bool = False) -> dict[str, pd.DataFrame]:
    key = ("agent_scores", halted)
    if key not in ctx.cache:
        out = {}
        for a, f in FUNCS.items():
            out[a] = f(ctx, halted=halted) if a == "12_auditor" else f(ctx)
        ctx.cache[key] = out
    return ctx.cache[key]


def oos_weights(scores: dict[str, pd.DataFrame], close: pd.DataFrame, horizon: int = 24,
                prior: float = 20.0, min_abs: float = 0.1) -> dict[str, pd.Series]:
    """Waga agenta w czasie = (trafność a posteriori − 0,5) × 2, licząc tylko wyniki znane przed t.
    Liczone na regularnej siatce czasowej (AUDIT V2 P0-3): wynik z t znany dokładnie w t + horyzont."""
    base = close.index
    close = grid(close)
    fwd = (close.shift(-horizon) / close - 1)
    out = {}
    for a in DIRECTIONAL:
        s = grid(scores[a])
        active = s.abs() > min_abs
        hit = ((np.sign(s) == np.sign(fwd)) & active & fwd.notna()).sum(axis=1)
        cnt = (active & fwd.notna()).sum(axis=1)
        hit_known = hit.shift(horizon).fillna(0).cumsum()      # wynik z t znany dopiero w t+horizon
        cnt_known = cnt.shift(horizon).fillna(0).cumsum()
        post = (hit_known + prior) / (cnt_known + 2 * prior)
        out[a] = ((post - 0.5) * 2).clip(lower=0).reindex(base)
    return out


def dependency_adjust(scores: dict[str, pd.DataFrame], weights: dict[str, pd.Series], window: int = 720
                      ) -> dict[str, pd.Series]:
    """Dzieli wagę przez liczbę „klonów” informacji: 1 + Σ dodatnich korelacji z innymi agentami."""
    names = list(weights)
    flat = {a: scores[a].mean(axis=1) for a in names}
    df = pd.DataFrame(flat)
    out = {}
    for a in names:
        denom = pd.Series(1.0, index=df.index)
        for b in names:
            if a == b:
                continue
            rho = df[a].rolling(window, min_periods=window // 4).corr(df[b]).shift(1)
            denom = denom + rho.clip(lower=0).fillna(0)
        out[a] = weights[a] / denom
    return out


def consensus(ctx: Ctx, horizon: int = 24, halted: bool = False) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Ważony głos agentów kierunkowych (−1..1) i maska weta Risk Managera / Audytora."""
    sc = all_scores(ctx, halted)
    w = dependency_adjust(sc, oos_weights(sc, ctx.close, horizon))
    num = pd.DataFrame(0.0, index=ctx.index, columns=ctx.symbols)
    den = pd.DataFrame(0.0, index=ctx.index, columns=ctx.symbols)
    for a, wa in w.items():
        s = sc[a]
        num += s.fillna(0).mul(wa, axis=0)
        den += s.notna().mul(wa, axis=0)
    cons = (num / den.replace(0, np.nan)).fillna(0)
    veto = (sc["06_risk_manager"] <= -1) | (sc["12_auditor"] <= -1)
    return cons, veto, w


def votes_at(ctx: Ctx, pos: int, symbol: str, weights: dict | None = None, halted: bool = False) -> list[Vote]:
    """Ustrukturyzowane głosy wszystkich agentów dla jednej decyzji (zapisywane w bazie wiedzy)."""
    sc = all_scores(ctx, halted)
    ts = int(ctx.index[pos])
    out = []
    for a in AGENTS:
        v = sc[a].iloc[pos].get(symbol, np.nan)
        if pd.isna(v):
            action, conf = "ABSTAIN", 0.0
        elif a in ("06_risk_manager", "08_manipulation", "12_auditor", "10_portfolio_manager"):
            action = "SELL" if v <= -0.6 else "HOLD"
            conf = float(abs(v))
        else:
            action = "BUY" if v > 0.15 else "SELL" if v < -0.15 else "HOLD"
            conf = float(min(1.0, abs(v)))
        ev = {"score": None if pd.isna(v) else round(float(v), 4)}
        if a == "06_risk_manager":
            ev.update(crash=round(float(ctx.crash.iloc[pos]), 1) if pd.notna(ctx.crash.iloc[pos]) else None,
                      manipulation=round(float(ctx.manip[symbol].iloc[pos]), 1)
                      if pd.notna(ctx.manip[symbol].iloc[pos]) else None)
        if weights and a in weights:
            ev["oos_weight"] = round(float(weights[a].iloc[pos]), 4)
        risks = []
        if a == "06_risk_manager" and pd.notna(v) and v <= -1:
            risks.append("WETO: krytyczne ryzyko załamania lub manipulacji")
        inval = {"01_technical": ["zamknięcie pod EMA200", "odwrócenie momentum 72h"],
                 "09_ml": ["nowa wersja modelu wycofana", "AUC walidacji < 0,5"],
                 "05_macro": ["zmiana reżimu na defensywny"], "04_news": ["dementi lub korekta komunikatu"],
                 "03_whale": ["przewaga agresywnej sprzedaży"], "11_contrarian": ["kontynuacja skrajnego ruchu"]}
        out.append(Vote(a, symbol, ts, action, round(conf, 4), ev, SOURCES[a], risks, inval.get(a, []),
                        veto=(a in ("06_risk_manager", "12_auditor") and pd.notna(v) and v <= -1)))
    return out
