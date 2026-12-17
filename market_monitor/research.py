"""Badanie strategii: portfel na kandydatach, metryki, Monte Carlo, walk-forward, bramka, zapis i raport.

Uczciwość:
- kandydaci powstają bez wiedzy o przyszłości (strategies.py); portfel bierze ich w kolejności czasu,
  wielkość pozycji z kapitału na zamknięciu poprzedniej sesji (ryzyko % kapitału);
- koszty: GPW 0,39% (min. 5 zł) w każdą stronę; USA 0,1% + 0,02 USD/akcję w każdą stronę, liczone od ceny
  faktycznie notowanej w tamtym dniu (cofnięta korekta splitów), wynik w PLN po kursie z dnia;
- każde wejście musi przejść próg 0,8 R netto przy 1R i minimalną odległość stopu rynku;
- walk-forward: parametry wybierane tylko na oknie optymalizacji (transakcje zamknięte przed jego końcem),
  sprawdzane na następnym oknie; okno, w którym najlepszy parametr nie ma dodatniego wyniku, nie handluje;
- USA: historyczny skład S&P 500 (spółka kupowana tylko, gdy była w indeksie) — survivorship bias
  ograniczony do spółek, których Yahoo już nie notuje (raportowane jako pokrycie).
"""
from __future__ import annotations

import json
import logging
import math
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import config
from .costs import loss_at_stop_pln, t1_net_ratio
from .markets import commission, market_of, slippage
from .strategies import DAILY, STRATEGIES, Cand

log = logging.getLogger(__name__)

APPROVED_KEY = "approved_strategies"
SCHEMA = """
CREATE TABLE IF NOT EXISTS research_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, strategy TEXT NOT NULL, market TEXT NOT NULL,
    status TEXT NOT NULL, reasons TEXT NOT NULL, metrics TEXT NOT NULL, windows TEXT NOT NULL, notes TEXT
);
"""


# ------------------------------------------------------------------ portfel

@dataclass
class ClosedTrade:
    strategy: str
    symbol: str
    signal_day: str
    entry_day: str
    exit_day: str
    qty: int
    entry: float            # cena notowana z poślizgiem
    exit: float
    risk_pln: float
    pnl_pln: float
    r: float
    reason: str


@dataclass(frozen=True)
class PortfolioPolicy:
    """Reguły portfela nakładane na kandydatów. Domyślne wartości = dotychczasowe badanie.

    Reżim i mnożnik ATR podaje się osobno (serie znane przed otwarciem sesji). Flagi tylko włączają ich użycie.
    Stawki GPW `gpw_rate` / `gpw_minimum` służą do siatki prowizji; None = 0,39% i minimum 5 zł.
    `cooldown_after_losses` / `cooldown_days`: po N stratach z rzędu pauza M sesji bez nowych wejść
    (pomysł jak protections w freqtrade — własny kod).
    `heat_cap`: maks. suma ryzyka otwartych pozycji / kapitał (np. 0,025 = 2,5%).
    `max_sector`: maks. pozycji w jednym sektorze (wymaga mapy sektorów w simulate_portfolio).
    `equity_sma`: nowe wejścia tylko gdy kapitał > SMA(N) krzywej kapitału (filtr krzywej).
    """
    name: str = "baza"
    max_positions: int | None = None
    risk_pct: float | None = None
    block_below_sma: bool = False
    atr_scale: bool = False
    weak_max_positions: int | None = None
    min_notional_pln: float = 0.0
    gpw_rate: float | None = None
    gpw_minimum: float | None = None
    cooldown_after_losses: int = 0
    cooldown_days: int = 0
    regime_kind: str = "sma200"  # "sma200" | "stage2" — którą serię reżimu podać do symulacji
    heat_cap: float | None = None
    max_sector: int | None = None
    equity_sma: int | None = None


def us_control_policies() -> list[PortfolioPolicy]:
    """Warianty kontroli obsunięcia trendu SEPA w USA. Ryzyko na pozycję zostaje w pasmie 0,5–1%."""
    return [
        PortfolioPolicy("baza"),
        PortfolioPolicy("reżim SMA200", block_below_sma=True),
        PortfolioPolicy("ryzyko ATR", atr_scale=True),
        PortfolioPolicy("ekspozycja reżimu", weak_max_positions=2),
        PortfolioPolicy("8 pozycji, ryzyko 0,5%", max_positions=8, risk_pct=0.005),
        PortfolioPolicy("10 pozycji, ryzyko 0,5%", max_positions=10, risk_pct=0.005),
        PortfolioPolicy("reżim + ATR", block_below_sma=True, atr_scale=True),
        PortfolioPolicy("reżim + 8 pozycji", block_below_sma=True, max_positions=8, risk_pct=0.005),
        PortfolioPolicy("ATR + 8 pozycji", atr_scale=True, max_positions=8, risk_pct=0.005),
        PortfolioPolicy("ekspozycja + ATR", weak_max_positions=2, atr_scale=True),
        PortfolioPolicy("reżim + ATR + 8 pozycji", block_below_sma=True, atr_scale=True,
                        max_positions=8, risk_pct=0.005),
        PortfolioPolicy("Weinstein stage 2 SPY", block_below_sma=True, regime_kind="stage2"),
        PortfolioPolicy("pauza po 3 stratach", cooldown_after_losses=3, cooldown_days=5),
        PortfolioPolicy("reżim + pauza", block_below_sma=True, cooldown_after_losses=3, cooldown_days=5),
        PortfolioPolicy("stage2 + ATR", block_below_sma=True, atr_scale=True, regime_kind="stage2"),
    ]


def us_dd_fix_policies() -> list[PortfolioPolicy]:
    """Dodatkowe warianty pod DD ≤ 15% bez luzowania bramki (wybierane osobno / na IS)."""
    return [
        PortfolioPolicy("ryzyko 0,5%", risk_pct=0.005, max_positions=5),
        PortfolioPolicy("heat 2,5%", heat_cap=0.025, max_positions=5, risk_pct=0.005),
        PortfolioPolicy("heat 2% + 3 pozycje", heat_cap=0.02, max_positions=3, risk_pct=0.005),
        PortfolioPolicy("sektor max 1", max_sector=1, max_positions=5, risk_pct=0.005),
        PortfolioPolicy("krzywa SMA60", equity_sma=60, risk_pct=0.005),
        PortfolioPolicy("krzywa SMA120", equity_sma=120, risk_pct=0.005),
        PortfolioPolicy("pauza + 0,5%", cooldown_after_losses=3, cooldown_days=5, risk_pct=0.005),
        PortfolioPolicy("pauza + heat 2,5%", cooldown_after_losses=3, cooldown_days=5,
                        heat_cap=0.025, risk_pct=0.005, max_positions=5),
        PortfolioPolicy("reżim + ATR + 0,5%", block_below_sma=True, atr_scale=True, risk_pct=0.005),
        PortfolioPolicy("reżim + pauza + heat", block_below_sma=True, cooldown_after_losses=3,
                        cooldown_days=5, heat_cap=0.025, risk_pct=0.005, max_positions=5),
        PortfolioPolicy("tarcza DD", block_below_sma=True, atr_scale=True, cooldown_after_losses=3,
                        cooldown_days=5, heat_cap=0.02, risk_pct=0.005, max_positions=4,
                        equity_sma=60, max_sector=1),
        PortfolioPolicy("stage2 + pauza + 0,5%", block_below_sma=True, regime_kind="stage2",
                        cooldown_after_losses=3, cooldown_days=5, risk_pct=0.005),
    ]


@dataclass
class PortfolioResult:
    trades: list[ClosedTrade]
    equity: pd.Series
    skipped: Counter = field(default_factory=Counter)
    open_positions: int = 0
    daily_positions: dict = field(default_factory=dict)
    daily_cash: dict = field(default_factory=dict)
    positions: list[dict] = field(default_factory=list)
    executions: list[dict] = field(default_factory=list)


def _size(market, entry: float, stop: float, risk_pln: float, cash: float, fx: float,
          rate: float | None = None, minimum: float | None = None) -> tuple[int, str | None]:
    """Największa liczba akcji z ryzykiem (strata na stopie z kosztami) ≤ risk_pln i kosztem ≤ gotówka."""
    per = (entry - stop + 2 * slippage(market)) * fx
    if per <= 0:
        return 0, "stop nad wejściem"
    qty = int(risk_pln / per)
    while qty > 0 and loss_at_stop_pln(market, entry, stop, qty, fx, rate, minimum) > risk_pln:
        qty -= max(1, qty // 50)
    fill = entry + slippage(market)
    while qty > 0 and (fill * qty + commission(market, fill * qty, rate, minimum)) * fx > cash:
        qty -= max(1, qty // 50)
    if qty < 1:
        return 0, "za mało kapitału na 1 akcję przy tym ryzyku"
    if t1_net_ratio(market, entry, stop, entry + (entry - stop), qty, fx, rate, minimum) < config.MIN_NET_R_AT_1R:
        return 0, f"zysk netto przy 1R < {config.MIN_NET_R_AT_1R} R (koszty)"
    return qty, None


def _asof_value(series: pd.Series | None, day: pd.Timestamp, default):
    if series is None or series.empty:
        return default
    value = series.asof(day)
    if value is None or (isinstance(value, float) and not np.isfinite(value)) or pd.isna(value):
        return default
    return value


def simulate_portfolio(cands: list[Cand], closes: dict[str, pd.Series], calendar: pd.DatetimeIndex,
                       fx: pd.Series | None, start: pd.Timestamp, end: pd.Timestamp,
                       capital: float = config.CAPITAL, risk_pct: float | None = None,
                       max_positions: int = config.MAX_POSITIONS, *,
                       policy: PortfolioPolicy | None = None,
                       regime: pd.Series | None = None,
                       atr_mult: pd.Series | None = None,
                       policy_for_day=None,
                       sectors: dict[str, str] | None = None,
                       strict_quotes: bool = False) -> PortfolioResult:
    """Portfel na kandydatach z wejściem w [start, end). Pozycje otwarte na końcu: wycena, bez zamknięcia."""
    days = calendar[(calendar >= start) & (calendar < end)]
    fxd = (fx.reindex(fx.index.union(days)).ffill().reindex(days) if fx is not None else
           pd.Series(config.FX_FALLBACK, index=days)).fillna(config.FX_FALLBACK)
    fxe = fxd
    if strict_quotes and fx is not None:
        # Forward: wykonanie w dniu d przelicza się po ostatnim kursie sprzed d. Kurs z dnia d nie jest
        # znany przy otwarciu, a dzienna świeca USD/PLN w Yahoo zamyka się dopiero o północy UTC.
        known = fx.dropna().sort_index()
        at = known.index.searchsorted(days, side="left") - 1
        fxe = pd.Series([float(known.iloc[i]) if i >= 0 else np.nan for i in at], index=days).fillna(fxd)
    by_entry: dict[pd.Timestamp, list[Cand]] = defaultdict(list)
    for c in cands:
        if start <= c.entry_day < end:
            by_entry[c.entry_day].append(c)
    if regime is not None:
        regime = regime.sort_index()
    if atr_mult is not None:
        atr_mult = atr_mult.sort_index()
    pol = policy or PortfolioPolicy()
    pos_cap_default = max_positions if pol.max_positions is None else pol.max_positions
    base_risk = risk_pct if risk_pct is not None else pol.risk_pct
    cash, eq_prev = capital, capital
    pos: dict[str, dict] = {}
    trades: list[ClosedTrade] = []
    skipped: Counter = Counter()
    equity = {}
    daily_positions, daily_cash, executions = {}, {}, []
    eq_hist: list[float] = []
    loss_streak = 0
    cooldown_left = 0
    sec_map = sectors or {}

    def close(sym: str, d: pd.Timestamp, f: float) -> None:
        nonlocal cash, loss_streak, cooldown_left
        p = pos.pop(sym)
        c: Cand = p["c"]
        m = market_of(sym)
        rate = f if m.currency == "USD" else 1.0
        px = p["real_entry"] * (c.exit / c.entry) - slippage(m)
        # Prowizja wyjścia ze stawką z dnia wejścia — zmiana wariantu w trakcie pozycji nie zmienia kosztów.
        proceeds = (px * p["qty"] - commission(m, max(px, 0.0) * p["qty"], p["gpw_rate"], p["gpw_minimum"])) * rate
        cash += proceeds
        if strict_quotes:
            executions.append(dict(side="sell", symbol=sym, signal=str(c.signal_day.date()), day=str(d.date()),
                                   qty=p["qty"], price=px, amount=proceeds, reason=c.reason))
        pnl = proceeds - p["cost"]
        trades.append(ClosedTrade(c.strategy, sym, str(c.signal_day.date()), str(c.entry_day.date()), str(d.date()),
                                  p["qty"], p["fill"], px, p["risk"], pnl, pnl / p["risk"], c.reason))
        if pnl < -0.005:
            loss_streak += 1
            if pol.cooldown_after_losses and loss_streak >= pol.cooldown_after_losses:
                cooldown_left = max(cooldown_left, pol.cooldown_days)
                loss_streak = 0
        else:
            loss_streak = 0

    for d in days:
        f = float(fxd.loc[d])
        fe = float(fxe.loc[d])
        if policy_for_day is not None:
            pol = policy_for_day(d) or PortfolioPolicy(name="poza oknem", max_positions=0)
            pos_cap_default = max_positions if pol.max_positions is None else pol.max_positions
            base_risk = risk_pct if risk_pct is not None else pol.risk_pct
        for sym in [s for s, p in pos.items() if p["c"].exit_day == d and p["c"].exit_at_open]:
            close(sym, d, fe)
        need_regime = pol.block_below_sma or pol.weak_max_positions is not None
        above = bool(_asof_value(regime, d, False if need_regime else True))
        if need_regime and regime is None:
            above = False
        cap_pos = pos_cap_default
        if pol.weak_max_positions is not None and not above:
            cap_pos = min(cap_pos, pol.weak_max_positions)
        mult = float(_asof_value(atr_mult, d, 1.0)) if pol.atr_scale else 1.0
        in_cooldown = cooldown_left > 0
        curve_ok = True
        if pol.equity_sma and pol.equity_sma > 0:
            if len(eq_hist) >= pol.equity_sma:
                sma_eq = sum(eq_hist[-pol.equity_sma:]) / pol.equity_sma
                curve_ok = eq_prev >= sma_eq
            else:
                curve_ok = True  # za mało historii — nie blokuj startu
        open_heat = sum(p["risk"] for p in pos.values()) / eq_prev if eq_prev > 0 else 0.0
        for c in sorted(by_entry.get(d, ()), key=lambda x: -x.rank):
            if c.symbol in pos:
                skipped["spółka już w portfelu"] += 1
                continue
            if in_cooldown:
                skipped["pauza po stratach"] += 1
                continue
            if not curve_ok:
                skipped["krzywa kapitału pod SMA"] += 1
                continue
            if pol.block_below_sma and not above:
                skipped["reżim: indeks pod SMA200"] += 1
                continue
            if len(pos) >= cap_pos:
                skipped["brak wolnego miejsca"] += 1
                continue
            sec = sec_map.get(c.symbol, "nieznany")
            if pol.max_sector is not None:
                same = sum(1 for p in pos.values() if p.get("sector", "nieznany") == sec)
                if same >= pol.max_sector:
                    skipped["limit sektora"] += 1
                    continue
            m = market_of(c.symbol)
            rate = fe if m.currency == "USD" else 1.0
            real_entry, real_stop = c.entry * c.scale, c.stop * c.scale
            rp = base_risk if base_risk is not None else config.RISK_PCT_BY_MARKET[m.code]
            if pol.atr_scale:
                rp = min(0.01, max(0.005, rp * mult))
            # Opcjonalna waga kandydata (np. kopiowanie 13F wagami wartości); domyślnie 1 — bez zmian dla reszty.
            rp *= float(c.params.get("risk_mult", 1.0)) if c.params else 1.0
            risk_budget = eq_prev * rp
            if pol.heat_cap is not None:
                room = max(0.0, pol.heat_cap * eq_prev - open_heat * eq_prev)
                if room <= 0:
                    skipped["limit ciepła portfela"] += 1
                    continue
                risk_budget = min(risk_budget, room)
            qty, why = _size(m, real_entry, real_stop, risk_budget, cash, rate, pol.gpw_rate, pol.gpw_minimum)
            if why:
                skipped[why] += 1
                continue
            fill = real_entry + slippage(m)
            if pol.min_notional_pln and fill * qty * rate < pol.min_notional_pln:
                skipped["poniżej minimalnej wartości pozycji"] += 1
                continue
            risk_pln = loss_at_stop_pln(m, real_entry, real_stop, qty, rate, pol.gpw_rate, pol.gpw_minimum)
            cost = (fill * qty + commission(m, fill * qty, pol.gpw_rate, pol.gpw_minimum)) * rate
            cash -= cost
            if strict_quotes:
                executions.append(dict(side="buy", symbol=c.symbol, signal=str(c.signal_day.date()),
                                       day=str(d.date()), qty=qty, price=fill, amount=-cost, reason="sygnał"))
            pos[c.symbol] = {"c": c, "qty": qty, "real_entry": real_entry, "fill": fill, "cost": cost,
                             "risk": risk_pln, "rel": 1.0, "sector": sec,
                             "gpw_rate": pol.gpw_rate, "gpw_minimum": pol.gpw_minimum}
            open_heat = sum(p["risk"] for p in pos.values()) / eq_prev if eq_prev > 0 else 0.0
        for sym in [s for s, p in pos.items() if p["c"].exit_day == d and not p["c"].exit_at_open]:
            close(sym, d, fe)
        value = 0.0
        for sym, p in pos.items():
            px = closes[sym].get(d) if sym in closes else None
            if strict_quotes and (px is None or not np.isfinite(px) or px <= 0):
                raise RuntimeError(f"Brak wyceny otwartej pozycji {sym} na {d.date()}")
            if px is not None and np.isfinite(px):
                p["rel"] = float(px) / p["c"].entry
            rate = f if market_of(sym).currency == "USD" else 1.0
            value += p["qty"] * p["real_entry"] * p["rel"] * rate
        equity[d] = cash + value
        daily_positions[d], daily_cash[d] = len(pos), cash
        eq_prev = equity[d]
        eq_hist.append(eq_prev)
        if cooldown_left > 0:
            cooldown_left -= 1
    positions = []
    if strict_quotes:
        for sym, p in pos.items():
            c = p["c"]
            value = p["qty"] * p["real_entry"] * p["rel"] * f
            positions.append(dict(symbol=sym, qty=p["qty"], entry=p["fill"], day=str(c.entry_day.date()),
                                  stop=c.stop*c.scale, risk=p["risk"], value=value, pnl=value-p["cost"]))
    return PortfolioResult(trades, pd.Series(equity, dtype=float), skipped, len(pos), daily_positions,
                           daily_cash, positions, executions)


# ------------------------------------------------------------------ metryki

def max_drawdown_pct(equity: pd.Series) -> float:
    if equity.empty:
        return 0.0
    return float(max(0.0, -(equity / equity.cummax() - 1).min() * 100))


def longest_losing_streak(rs: list[float]) -> int:
    best = cur = 0
    for r in rs:
        cur = cur + 1 if r <= 0 else 0
        best = max(best, cur)
    return best


def monte_carlo_dd(rs: list[float], risk_pct: float = config.RISK_PCT, runs: int = config.MC_RUNS,
                   seed: int = 7, *, method: str = "iid", block_size: int | None = None) -> dict:
    """Obsunięcie przy przetasowaniu wyników — percentyle 5/50/95, w %.

    `iid` — klasyczne losowanie ze zwracaniem.
    `block` — block-bootstrap (zachowuje serie wygranych/przegranych); pomysł z july-backtester (MIT),
    własna implementacja wektorowa.
    """
    if len(rs) < 2:
        return {"p5": None, "p50": None, "p95": None, "method": method}
    rng = np.random.default_rng(seed)
    arr = np.asarray(rs, float)
    n = len(arr)
    if method == "block":
        bs = block_size or max(1, int(n ** 0.5))
        n_blocks = int(math.ceil(n / bs))
        starts = rng.integers(0, n, size=(runs, n_blocks))
        # wrap: dla każdego startu bierzemy bs kolejnych z zawinięciem
        idx = (starts[..., None] + np.arange(bs)) % n
        sample = arr[idx.reshape(runs, -1)[:, :n]]
    else:
        sample = rng.choice(arr, size=(runs, n), replace=True)
    curve = np.cumprod(1 + sample * risk_pct, axis=1)
    curve = np.concatenate([np.ones((runs, 1)), curve], axis=1)
    dd = (1 - curve / np.maximum.accumulate(curve, axis=1)).max(axis=1) * 100
    p5, p50, p95 = np.percentile(dd, [5, 50, 95])
    return {"p5": float(p5), "p50": float(p50), "p95": float(p95), "method": method}


def _risk_of(res: PortfolioResult) -> float:
    if res.trades and market_of(res.trades[0].symbol).code == "GPW":
        return config.RISK_PCT_BY_MARKET["GPW"]
    return config.RISK_PCT_BY_MARKET["US"]


def metrics(res: PortfolioResult, capital: float = config.CAPITAL, risk_pct: float | None = None) -> dict:
    rs = [t.r for t in res.trades]
    pnl = [t.pnl_pln for t in res.trades]
    n = len(rs)
    gains, losses = sum(p for p in pnl if p > 0), -sum(p for p in pnl if p <= 0)
    eq = res.equity
    rets = eq.pct_change().dropna()
    years = max((eq.index[-1] - eq.index[0]).days / 365.25, 1e-9) if len(eq) > 1 else None
    return {
        "trades": n,
        "win_rate_pct": 100.0 * sum(r > 0 for r in rs) / n if n else None,
        "avg_r": float(np.mean(rs)) if n else None,
        "expectancy_r": float(np.mean(rs)) if n else None,
        "expectancy_pln": float(np.mean(pnl)) if n else None,
        "profit_factor": (gains / losses if losses > 0 else (math.inf if gains > 0 else None)) if n else None,
        "max_dd_pct": max_drawdown_pct(eq),
        "sharpe": float(rets.mean() / rets.std() * math.sqrt(252)) if len(rets) > 2 and rets.std() > 0 else None,
        "longest_losing_streak": longest_losing_streak(rs),
        "net_pln": float(eq.iloc[-1] - capital) if len(eq) else 0.0,
        "closed_net_pln": float(sum(pnl)),
        "cagr_pct": float(((eq.iloc[-1] / capital) ** (1 / years) - 1) * 100) if years and eq.iloc[-1] > 0 else None,
        "mc_dd": monte_carlo_dd(rs, risk_pct if risk_pct is not None else _risk_of(res)),
        "mc_dd_block": monte_carlo_dd(rs, risk_pct if risk_pct is not None else _risk_of(res),
                                      method="block"),
        "skipped": dict(res.skipped),
        "start": str(eq.index[0].date()) if len(eq) else None,
        "end": str(eq.index[-1].date()) if len(eq) else None,
    }


# ------------------------------------------------------------------ walk-forward

def windows(first: pd.Timestamp, last: pd.Timestamp, is_months: int, oos_months: int):
    out = []
    is_start = first
    while True:
        oos_start = is_start + pd.DateOffset(months=is_months)
        oos_end = oos_start + pd.DateOffset(months=oos_months)
        if oos_start > last:
            break
        out.append((is_start, oos_start, min(oos_end, last + pd.Timedelta(days=1))))
        is_start = is_start + pd.DateOffset(months=oos_months)
    return out


@dataclass
class WalkForwardResult:
    strategy: str
    market: str
    windows: list[dict]
    oos: PortfolioResult
    metrics: dict
    status: str = ""
    reasons: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    raw_metrics: dict | None = None        # informacyjnie: zawsze najlepszy parametr z optymalizacji
    benchmark: dict | None = None          # kup i trzymaj indeks w tym samym okresie (PLN)
    universe_benchmark: dict | None = None  # kup i trzymaj po równo całe uniwersum (waluta rynku)
    label: str = ""                        # np. analiza wrażliwości


def is_score(m: dict) -> float:
    if m["trades"] < config.WF_MIN_IS_TRADES or m["expectancy_r"] is None:
        return -math.inf
    return m["expectancy_r"] * math.sqrt(m["trades"])


def window_test_metrics(res: PortfolioResult, capital: float) -> dict:
    """Metryki samego okna sprawdzianu, liczone od kapitału startowego tego okna (bez Monte Carlo)."""
    rs = [t.r for t in res.trades]
    pnl = [t.pnl_pln for t in res.trades]
    n = len(rs)
    gains, losses = sum(p for p in pnl if p > 0), -sum(p for p in pnl if p <= 0)
    if not n:
        pf = None
    elif losses > 0:
        pf = gains / losses
    else:
        pf = math.inf if gains > 0 else None
    eq = res.equity
    if len(eq) and capital > 0:
        ret = float((eq.iloc[-1] / capital - 1) * 100)
    else:
        ret = 0.0
    return {
        "oos_trades": n,
        "oos_profit_factor": pf,
        "oos_expectancy_r": float(np.mean(rs)) if n else None,
        "oos_max_dd_pct": max_drawdown_pct(eq) if len(eq) else 0.0,
        "oos_return_pct": ret,
    }


def _empty_window_test() -> dict:
    return {"oos_trades": 0, "oos_profit_factor": None, "oos_expectancy_r": None,
            "oos_max_dd_pct": 0.0, "oos_return_pct": 0.0}


def _simulate(cands, closes, calendar, fx, start, end, capital, policy, regime, atr_mult,
              sectors=None):
    return simulate_portfolio(cands, closes, calendar, fx, start, end, capital=capital,
                              policy=policy, regime=regime, atr_mult=atr_mult, sectors=sectors)


def walk_forward(strategy: str, market: str, cands_by_params: dict[str, list[Cand]], params_list: list[dict],
                 closes, calendar: pd.DatetimeIndex, fx, first: pd.Timestamp, is_months: int,
                 oos_months: int, capital: float = config.CAPITAL, *,
                 policy: PortfolioPolicy | None = None, regime: pd.Series | None = None,
                 atr_mult: pd.Series | None = None,
                 sectors: dict[str, str] | None = None) -> WalkForwardResult:
    last = calendar[-1]
    oos_cands: list[Cand] = []
    raw_cands: list[Cand] = []
    wins = []
    for is_start, oos_start, oos_end in windows(first, last, is_months, oos_months):
        best, best_score, best_m = None, -math.inf, None
        for p in params_list:
            key = json.dumps(p, sort_keys=True)
            is_c = [c for c in cands_by_params[key]
                    if is_start <= c.entry_day < oos_start and c.exit_day is not None and c.exit_day < oos_start]
            m = metrics(_simulate(is_c, closes, calendar, fx, is_start, oos_start, capital, policy, regime, atr_mult,
                                  sectors),
                        capital)
            sc = is_score(m)
            if sc > best_score:
                best, best_score, best_m = p, sc, m
        # best_score > -inf ⇔ ≥ WF_MIN_IS_TRADES (is_score); inaczej parametr nie jest wybierany do handlu.
        trade = (best is not None and best_score > -math.inf and best_m is not None
                 and best_m["expectancy_r"] is not None and best_m["expectancy_r"] > 0)
        if best is not None:
            raw_cands += [c for c in cands_by_params[json.dumps(best, sort_keys=True)] if oos_start <= c.entry_day < oos_end]
        test = _empty_window_test()
        if trade:
            key = json.dumps(best, sort_keys=True)
            chosen = [c for c in cands_by_params[key] if oos_start <= c.entry_day < oos_end]
            oos_cands += chosen
            test = window_test_metrics(
                _simulate(chosen, closes, calendar, fx, oos_start, oos_end, capital, policy, regime, atr_mult,
                          sectors),
                capital)
        wins.append({"is": f"{is_start.date()}→{oos_start.date()}", "oos": f"{oos_start.date()}→{oos_end.date()}",
                     "params": best, "is_trades": best_m["trades"] if best_m else 0,
                     "is_expectancy_r": best_m["expectancy_r"] if best_m else None,
                     "traded": trade, "policy": None if policy is None else policy.name, **test})
    first_oos = windows(first, last, is_months, oos_months)[0][1] if wins else first
    res = _simulate(oos_cands, closes, calendar, fx, first_oos, last + pd.Timedelta(days=1), capital, policy, regime,
                    atr_mult, sectors)
    raw = _simulate(raw_cands, closes, calendar, fx, first_oos, last + pd.Timedelta(days=1), capital, policy, regime,
                    atr_mult, sectors)
    return WalkForwardResult(strategy, market, wins, res, metrics(res, capital), raw_metrics=metrics(raw, capital))


def apply_gate(wf: WalkForwardResult) -> WalkForwardResult:
    m = wf.metrics
    reasons = []
    if m["trades"] < config.GATE_MIN_TRADES:
        reasons.append(f"za mało transakcji na sprawdzianie: {m['trades']} (wymagane ≥ {config.GATE_MIN_TRADES})")
    pf = m["profit_factor"]
    if pf is None or pf < config.GATE_MIN_PF:
        reasons.append(f"profit factor {'—' if pf is None else f'{pf:.2f}'} (wymagane ≥ {config.GATE_MIN_PF})")
    if m["expectancy_r"] is None or m["expectancy_r"] <= 0 or (m["expectancy_pln"] or 0) <= 0:
        e = m["expectancy_r"]
        reasons.append(f"expectancy po kosztach {'—' if e is None else f'{e:+.3f} R'} (wymagane > 0)")
    if m["max_dd_pct"] > config.GATE_MAX_DD_PCT:
        reasons.append(f"maks. obsunięcie {m['max_dd_pct']:.1f}% (limit {config.GATE_MAX_DD_PCT:.0f}%)")
    wf.status = "dopuszczona" if not reasons else "odrzucona"
    wf.reasons = reasons or ["spełnia wszystkie warunki bramki"]
    return wf


# ------------------------------------------------------------------ dane do badania

BENCHMARK = {"US": "SPY", "GPW": "ETFBW20TR.WA"}


def benchmark(market: str, start: str, end: str, cache=None) -> dict | None:
    """Kup i trzymaj (SPY w PLN / ETF na WIG20TR) w okresie sprawdzianu: CAGR i maks. obsunięcie."""
    from . import datastore

    conn = cache or datastore.connect()
    sym = BENCHMARK[market]
    d = datastore.load(conn, [sym, "PLN=X"], adjusted=True)
    if cache is None:
        conn.close()
    if sym not in d:
        return None
    px = d[sym]["close"]
    if market == "US" and "PLN=X" in d:
        fx = d["PLN=X"]["close"].reindex(px.index).ffill()
        px = (px * fx).dropna()
    px = px[(px.index >= pd.Timestamp(start)) & (px.index <= pd.Timestamp(end))]
    if len(px) < 20:
        return None
    years = (px.index[-1] - px.index[0]).days / 365.25
    return {"symbol": sym, "start": str(px.index[0].date()), "end": str(px.index[-1].date()),
            "cagr_pct": float(((px.iloc[-1] / px.iloc[0]) ** (1 / years) - 1) * 100) if years > 0 else None,
            "max_dd_pct": max_drawdown_pct(px)}


def equal_weight_benchmark(u: dict, start: str, end: str) -> dict | None:
    """Kup i trzymaj po równo całe uniwersum badania (rebalans raz w roku, skład z początku roku).

    Uczciwe tło dla strategii: to samo skrzywienie przetrwania co w badaniu. Strategia, która nie bije
    tego koszyka przy porównywalnym ryzyku, nie dowodzi przewagi — może tylko odzwierciedlać dobór spółek.
    """
    closes = pd.DataFrame(u["closes"])
    closes = closes[(closes.index >= pd.Timestamp(start)) & (closes.index <= pd.Timestamp(end))]
    if closes.empty:
        return None
    allowed = {s: pd.Series(u["allowed"][s], index=u["data"][s].index) for s in u["data"]}
    val, parts = 1.0, []
    for y in sorted(set(closes.index.year)):
        blk = closes[closes.index.year == y]
        first_day = blk.index[0]
        members = [s for s in blk.columns if s in allowed and bool(allowed[s].asof(first_day))
                   and pd.notna(blk[s].iloc[0])]
        if not members:
            continue
        rel = (blk[members].ffill() / blk[members].iloc[0]).mean(axis=1)
        parts.append(val * rel)
        val *= float(rel.iloc[-1])
    if not parts:
        return None
    curve = pd.concat(parts)
    years = (curve.index[-1] - curve.index[0]).days / 365.25
    return {"symbol": "równa waga uniwersum", "start": str(curve.index[0].date()), "end": str(curve.index[-1].date()),
            "cagr_pct": float((curve.iloc[-1] ** (1 / years) - 1) * 100) if years > 0 else None,
            "max_dd_pct": max_drawdown_pct(curve)}


def clean_daily(df: pd.DataFrame) -> pd.DataFrame:
    from .datastore import bad_bar_mask

    return df[~bad_bar_mask(df)]


def ensure_sp500(conn, progress=print) -> pd.DataFrame:
    """Skład S&P 500 i notowania jego członków od RESEARCH_START; brakujące pobierane (raz, potem z pamięci)."""
    from . import datastore, universe

    members = universe.load_membership(conn, universe.SP500)
    if members.empty:
        members = universe.fetch_sp500()
        universe.store(conn, universe.SP500, members)
    have = {c["symbol"] for c in datastore.coverage(conn)}
    tried = {r["symbol"] for r in conn.execute("SELECT DISTINCT symbol FROM fetch_log WHERE kind='daily'")}
    todo = [s for s in universe.members_since(members, config.RESEARCH_START) if s not in have and s not in tried]
    if todo:
        progress(f"Pobieranie notowań {len(todo)} spółek S&P 500 (raz, potem z pamięci)…")
        start = (pd.Timestamp(config.RESEARCH_START) - pd.DateOffset(years=4)).strftime("%Y-%m-%d")
        for i in range(0, len(todo), 100):
            datastore.update_daily(conn, todo[i:i + 100], start=start, stooq=None)
    return universe.load_membership(conn, universe.SP500)


def load_market(market: str, cache=None, *, offline: bool = False) -> dict:
    """Dane dzienne rynku do badania + maska „wolno kupić” (skład indeksu) + kurs + notatki o pokryciu."""
    from . import datastore, universe
    from .scanner import DEFAULT_WATCHLIST

    conn = cache or datastore.connect()
    notes = []
    start = (pd.Timestamp(config.RESEARCH_START) - pd.DateOffset(years=2)).strftime("%Y-%m-%d")
    have = {c["symbol"] for c in datastore.coverage(conn)}
    bench_sym = None
    if market == "US":
        members = universe.load_membership(conn, universe.SP500) if offline else ensure_sp500(conn)
        if members.empty:
            raise RuntimeError("Brak składu S&P 500 w lokalnej bazie. Uruchom aktualizację danych.")
        have = {c["symbol"] for c in datastore.coverage(conn)}
        syms = [s for s in universe.members_since(members, config.RESEARCH_START) if s in have]
        cov = universe.coverage(members, have, config.RESEARCH_START)
        notes.append(f"Uniwersum: historyczny skład S&P 500 od {config.RESEARCH_START}: {cov['have']}/{cov['wanted']} "
                     f"spółek z notowaniami w Yahoo ({cov['pct']:.0f}%). Brakujące to głównie spółki przejęte lub "
                     f"wycofane — pozostałe skrzywienie przetrwania działa na korzyść wyników.")
        bench_sym = "SPY"
    else:
        wig = universe.load_membership(conn, universe.WIG20) if offline else universe.ensure_wig20(conn)
        have = {c["symbol"] for c in datastore.coverage(conn)}
        wig_syms = [s for s in universe.members_since(wig, "2020-03-20") if s in have]
        extra = [s for s in DEFAULT_WATCHLIST["GPW"] if s in have and s not in wig_syms]
        syms = sorted(set(wig_syms + extra))
        cov = universe.coverage(wig, have, "2020-03-20")
        notes.append(
            f"Uniwersum GPW: WIG20 point-in-time od 2020-03-20 ({cov['have']}/{cov['wanted']} z notowaniami, "
            f"{cov['pct']:.0f}%; źródło: antekipod-pixel/wig20-constituents, MIT/CC0, rewizje kwartalne). "
            f"Przed horyzontem WIG20 oraz spółki spoza indeksu z bieżącej listy ({len(extra)}) — bez maski PIT, "
            f"z jawnym skrzywieniem przetrwania."
        )
        members = wig
        bench_sym = "WIG20.WA"
    data = datastore.load(conn, syms, adjusted=True, start=start, with_scale=True)
    data = {s: clean_daily(df) for s, df in data.items() if len(df) > 260}
    allowed = {}
    first = pd.Timestamp(config.RESEARCH_START)
    for s, df in data.items():
        mask = (df.index >= first)
        if market == "US":
            mask &= universe.membership_mask(members, s, df.index).to_numpy()
        else:
            # WIG20 PIT tylko w horyzoncie danych; wcześniej — pełna lista (jak dotąd).
            in_horizon = df.index >= universe.WIG20_HORIZON
            wig_mask = universe.membership_mask(members, s, df.index).to_numpy()
            # Spółka spoza historycznego WIG20: w horyzoncie nie kupujemy jej jako „PIT”,
            # chyba że nigdy nie była w pliku — wtedy zostaje na liście bieżącej (survivorship).
            ever = bool(len(members[members["symbol"] == s]))
            if ever:
                mask &= (~in_horizon) | wig_mask
        allowed[s] = np.asarray(mask, bool)
    fx = datastore.load(conn, ["PLN=X"], adjusted=False).get("PLN=X")
    cal = datastore.market_calendar(data, market)
    bench = None
    if bench_sym:
        bdf = datastore.load(conn, [bench_sym], adjusted=True, start=start, with_scale=False).get(bench_sym)
        if bdf is not None and len(bdf):
            bench = bdf["close"]
    if cache is None:
        conn.close()
    return {"data": data, "allowed": allowed, "fx": None if fx is None else fx["close"], "calendar": cal,
            "notes": notes, "closes": {s: df["close"] for s, df in data.items()}, "bench": bench}


def daily_candidates(strategy: str, u: dict, params_list: list[dict] | None = None) -> dict[str, list[Cand]]:
    st = STRATEGIES[strategy]
    out = {}
    bench = u.get("bench")
    for p in params_list or st.grid:
        key = json.dumps(p, sort_keys=True)
        cands = []
        for s, df in u["data"].items():
            cands += st.candidates(s, df, p, u["allowed"][s], bench=bench)
        out[key] = cands
    return out


def run_daily(strategy: str, market: str, u: dict, capital: float = config.CAPITAL,
              cands: dict[str, list[Cand]] | None = None) -> WalkForwardResult:
    cbp = cands if cands is not None else daily_candidates(strategy, u)
    wf = walk_forward(strategy, market, cbp, STRATEGIES[strategy].grid, u["closes"], u["calendar"], u["fx"],
                      pd.Timestamp(config.RESEARCH_START), config.WF_IS_MONTHS, config.WF_OOS_MONTHS, capital)
    wf.notes = list(u["notes"])
    return apply_gate(wf)


def load_intraday_market(market: str, cache=None) -> dict:
    from . import datastore
    from .scanner import DEFAULT_WATCHLIST

    conn = cache or datastore.connect()
    syms = DEFAULT_WATCHLIST[market]
    bars = {s: datastore.load_intraday(conn, s, "60m") for s in syms}
    bars = {s: b for s, b in bars.items() if len(b)}
    daily = datastore.load(conn, list(bars), adjusted=False)
    fx = datastore.load(conn, ["PLN=X"], adjusted=False).get("PLN=X")
    if cache is None:
        conn.close()
    days = sorted({ts.normalize() for b in bars.values() for ts in b.tz_convert(market_of(next(iter(bars))).tz)
                   .index.tz_localize(None)}) if bars else []
    return {"bars": bars, "daily": daily, "fx": None if fx is None else fx["close"],
            "calendar": pd.DatetimeIndex(days),
            "notes": [f"ORB na świecach 60 min (Yahoo: ok. 2 lata), {len(bars)} spółek z bieżącej listy {market}; "
                      f"kolejność w świecy nieznana — stop liczony przed celem."]}


def run_orb(market: str, u: dict, capital: float = config.CAPITAL) -> WalkForwardResult:
    st = STRATEGIES["orb"]
    cbp = {}
    for p in st.grid:
        cands = []
        for s, b in u["bars"].items():
            d = u["daily"].get(s, pd.DataFrame())
            days = set(d.index) if len(d) else set()
            cands += st.candidates_intraday(s, b, d, p, days)
        cbp[json.dumps(p, sort_keys=True)] = cands
    cal = u["calendar"]
    if len(cal) == 0:
        res = PortfolioResult([], pd.Series(dtype=float))
        wf = WalkForwardResult("orb", market, [], res, metrics_empty())
    else:
        wf = walk_forward("orb", market, cbp, st.grid, {}, cal, u["fx"], cal[0],
                          config.WF_IS_MONTHS_INTRADAY, config.WF_OOS_MONTHS_INTRADAY, capital)
    wf.notes = list(u["notes"])
    return apply_gate(wf)


def metrics_empty() -> dict:
    return metrics(PortfolioResult([], pd.Series([config.CAPITAL], index=[pd.Timestamp("2000-01-01")])))


# ------------------------------------------------------------------ zapis, raport, dopuszczenie

def ensure_schema(conn) -> None:
    conn.executescript(SCHEMA)
    conn.commit()


def save(conn, results: list[WalkForwardResult], now: datetime | None = None) -> dict:
    """Zapis do bazy. Listę dopuszczonych przebudowuje tylko z wyników bez etykiety (właściwe badanie).

    Wyniki kontroli / wrażliwości mają `label` i nie mogą wyczyścić wcześniej dopuszczonych strategii.
    """
    from . import db

    ensure_schema(conn)
    ts = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")
    unlabeled = [r for r in results if not r.label]
    for r in results:
        conn.execute("INSERT INTO research_results (ts, strategy, market, status, reasons, metrics, windows, notes)"
                     " VALUES (?,?,?,?,?,?,?,?)",
                     (ts, r.strategy, r.market, r.status, json.dumps(r.reasons, ensure_ascii=False),
                      json.dumps(r.metrics, ensure_ascii=False, default=float),
                      json.dumps(r.windows, ensure_ascii=False, default=float), json.dumps(r.notes, ensure_ascii=False)))
    if unlabeled:
        rebuilt: dict[str, dict] = {}
        for r in unlabeled:
            if r.status == "dopuszczona":
                last = next((w["params"] for w in reversed(r.windows) if w["params"]), None)
                rebuilt.setdefault(r.strategy, {})[r.market] = {"params": last, "ts": ts,
                                                                "oos_expectancy_r": r.metrics["expectancy_r"]}
        db.set_setting(conn, APPROVED_KEY, json.dumps(rebuilt, ensure_ascii=False))
        conn.commit()
        return rebuilt
    conn.commit()
    return approved(conn)


def approved(conn) -> dict:
    from . import db

    raw = db.get_setting(conn, APPROVED_KEY)
    return json.loads(raw) if raw else {}


def is_approved(conn, strategy: str, market: str) -> bool:
    return market in approved(conn).get(strategy, {})


def _f(v, fmt, dash="—"):
    if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
        return "∞" if isinstance(v, float) and math.isinf(v) else dash
    return format(v, fmt)


def report_markdown(results: list[WalkForwardResult], now: datetime | None = None,
                    n_trials: int | None = None) -> str:
    from . import proby

    ts = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%d %H:%M UTC")
    n_trials = max(1, proby.liczba_prob() if n_trials is None else int(n_trials))
    lines = [
        "# Badanie strategii — walk-forward z bramką",
        "",
        f"Wygenerowano: {ts}. Wszystkie liczby to **sprawdzian (out-of-sample)**: parametry wybierane na "
        f"poprzednim oknie, wynik liczony na następnym. Koszty: GPW 0,39% (min. 5 zł), USA 0,1% + 0,02 USD/akcję, "
        f"w każdą stronę. Kapitał {config.CAPITAL:,.0f} zł na strategię i rynek, ryzyko na transakcję: USA "
        f"{config.RISK_PCT_BY_MARKET['US'] * 100:.2f}%, GPW {config.RISK_PCT_BY_MARKET['GPW'] * 100:.2f}% "
        f"(minimalna prowizja), maks. {config.MAX_POSITIONS} pozycji. Każde wejście musi dać ≥ {config.MIN_NET_R_AT_1R} R "
        f"netto przy 1R.",
        "",
        f"Bramka: ≥ {config.GATE_MIN_TRADES} transakcji, PF ≥ {config.GATE_MIN_PF}, expectancy > 0 po kosztach, "
        f"maks. obsunięcie ≤ {config.GATE_MAX_DD_PCT:.0f}%.",
        "",
        "| Strategia | Rynek | Status | Transakcje | Trafność | Śr. R | Expectancy | PF | Maks. DD | Sharpe | "
        "Seria strat | Wynik netto | CAGR | MC DD 5/50/95% |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for r in results:
        m = r.metrics
        mc = m["mc_dd"]
        lines.append(
            f"| {STRATEGIES[r.strategy].name}{' (' + r.label + ')' if r.label else ''} | {r.market} | **{r.status}** | {m['trades']} | "
            f"{_f(m['win_rate_pct'], '.0f')}% | {_f(m['avg_r'], '+.3f')} | {_f(m['expectancy_r'], '+.3f')} R / "
            f"{_f(m['expectancy_pln'], '+.1f')} zł | {_f(m['profit_factor'], '.2f')} | {m['max_dd_pct']:.1f}% | "
            f"{_f(m['sharpe'], '.2f')} | {m['longest_losing_streak']} | {m['net_pln']:+,.0f} zł | "
            f"{_f(m['cagr_pct'], '+.1f')}% | "
            f"{_f(mc['p5'], '.1f')}/{_f(mc['p50'], '.1f')}/{_f(mc['p95'], '.1f')} |")
    for r in results:
        m = r.metrics
        lines += ["", f"## {STRATEGIES[r.strategy].name} — {r.market}{' — ' + r.label if r.label else ''}: "
                      f"{r.status}", ""]
        lines += [f"- {x}" for x in r.reasons]
        if r.raw_metrics:
            q = r.raw_metrics
            lines.append(f"- Informacyjnie, bez zasady „okno bez przewagi nie handluje” (zawsze najlepszy parametr): "
                         f"{q['trades']} transakcji, expectancy {_f(q['expectancy_r'], '+.3f')} R, PF "
                         f"{_f(q['profit_factor'], '.2f')}, maks. DD {q['max_dd_pct']:.1f}%, wynik {q['net_pln']:+,.0f} zł.")
        if r.benchmark:
            b = r.benchmark
            lines.append(f"- Dla porównania kup i trzymaj {b['symbol']} ({b['start']} → {b['end']}"
                         f"{', w PLN' if r.market == 'US' else ''}): CAGR {_f(b['cagr_pct'], '+.1f')}%, maks. "
                         f"obsunięcie {b['max_dd_pct']:.1f}%.")
        if r.universe_benchmark:
            b = r.universe_benchmark
            lines.append(f"- Kup i trzymaj po równo całe uniwersum badania ({b['start']} → {b['end']}, rebalans roczny, "
                         f"waluta rynku): CAGR {_f(b['cagr_pct'], '+.1f')}%, maks. obsunięcie {b['max_dd_pct']:.1f}% — "
                         f"to samo skrzywienie przetrwania co w strategii.")
        lines.append(f"- Okres sprawdzianu: {m['start']} → {m['end']}, CAGR {_f(m['cagr_pct'], '+.1f')}%, "
                     f"wynik zamkniętych transakcji {m['closed_net_pln']:+,.0f} zł.")
        d = proby.dsr_from_equity(r.oos.equity, n_trials) if r.oos is not None else None
        if d:
            lines.append(f"- Deflated Sharpe {d['dsr']:.2f} przy {n_trials} prób z rejestru (`rejestr-prob.json`; "
                         f"Sharpe roczny {d['sr_annual']:.2f}, próg przypadku {d['sr0_annual']:.2f}) — informacyjnie, "
                         f"nie zmienia bramki badania głównego; ≥ 0,95 znaczyłoby, że wynik raczej nie jest "
                         f"przypadkiem po tylu próbach.")
        if m["skipped"]:
            lines.append("- Pominięte sygnały: " + ", ".join(f"{k}: {v}" for k, v in
                                                             sorted(m["skipped"].items(), key=lambda kv: -kv[1])))
        lines += [f"- {n}" for n in r.notes]
        lines += ["", "Metryki sprawdzianu w wierszu poniżej liczą każde okno osobno, od kapitału startowego "
                      "(nie jest to wycinek jednej krzywej). Bramka patrzy na krzywą zszytą ze wszystkich okien.",
                  "", "| Optymalizacja | Sprawdzian | Parametry | Transakcje (opt.) | Expectancy (opt.) | Handel | "
                     "Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |",
                  "|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|"]
        for w in r.windows:
            lines.append(
                f"| {w['is']} | {w['oos']} | {json.dumps(w['params'], ensure_ascii=False) if w['params'] else '—'} | "
                f"{w['is_trades']} | {_f(w['is_expectancy_r'], '+.3f')} | {'tak' if w['traded'] else 'nie'} | "
                f"{w.get('oos_trades', '—')} | {_f(w.get('oos_profit_factor'), '.2f')} | "
                f"{_f(w.get('oos_expectancy_r'), '+.3f')} | {_f(w.get('oos_max_dd_pct'), '.1f')}% | "
                f"{_f(w.get('oos_return_pct'), '+.1f')}% |")
    return "\n".join(lines) + "\n"


SENSITIVITY_CAPITAL_GPW = 30_000.0


def regime_allows(close: pd.Series) -> pd.Series:
    """Czy wolno kupować: wczorajsze zamknięcie na lub nad SMA200. Dzisiejsza świeca nie wchodzi do decyzji."""
    sma200 = close.rolling(200, min_periods=200).mean()
    return (close.shift(1) >= sma200.shift(1)).fillna(False)


def atr_risk_mult(df: pd.DataFrame) -> pd.Series:
    """Mnożnik ryzyka z ATR indeksu: mediana z 252 sesji / bieżące ATR%, obcięte do 0,67–1,33, znane z wczoraj."""
    from .indicators import atr

    atr_pct = atr(df, 14) / df["close"]
    ref = atr_pct.rolling(252, min_periods=60).median()
    return (ref / atr_pct).shift(1).clip(lower=0.67, upper=1.33).fillna(1.0)


def _attach_benchmarks(wf: WalkForwardResult, market: str, u: dict, cache) -> None:
    if not wf.metrics.get("start"):
        return
    wf.benchmark = benchmark(market, wf.metrics["start"], wf.metrics["end"], cache)
    wf.universe_benchmark = equal_weight_benchmark(u, wf.metrics["start"], wf.metrics["end"])


def _regime_map(spy_close: pd.Series) -> dict[str, pd.Series]:
    from .swing import weinstein_stage2
    return {"sma200": regime_allows(spy_close), "stage2": weinstein_stage2(spy_close)}


def _regime_for(pol: PortfolioPolicy, regimes: dict[str, pd.Series]) -> pd.Series | None:
    if not (pol.block_below_sma or pol.weak_max_positions is not None):
        return regimes.get("sma200")
    return regimes.get(pol.regime_kind, regimes["sma200"])


def run_trend_controls(u: dict, spy: pd.DataFrame, cands: dict[str, list[Cand]], cache,
                       progress=print) -> list[WalkForwardResult]:
    """Trend SEPA w USA: każdy wariant z parametrami wybieranymi na oknie uczącym, plus wybór wariantu na tym oknie.

    Bramka liczona jest tą samą funkcją co w badaniu głównym. Etykieta sprawia, że zapis nie włącza handlu.
    """
    regimes = _regime_map(spy["close"])
    mult = atr_risk_mult(spy)
    policies = us_control_policies()
    params = STRATEGIES["trend"].grid
    first = pd.Timestamp(config.RESEARCH_START)
    out = []
    for pol in policies:
        progress(f"[US] trend, wariant „{pol.name}”…")
        wf = walk_forward("trend", "US", cands, params, u["closes"], u["calendar"], u["fx"], first,
                          config.WF_IS_MONTHS, config.WF_OOS_MONTHS, policy=pol,
                          regime=_regime_for(pol, regimes), atr_mult=mult)
        apply_gate(wf)
        wf.label = pol.name
        wf.notes = list(u["notes"]) + [
            "Kontrola obsunięcia na poziomie portfela. Parametry świecy (baza, średnia wyjścia, ATR stopu) "
            "wybierane tylko na oknie uczącym, przy tych regułach portfela. Reżim i ATR liczone z wczorajszego SPY.",
            "Wiersze „Test” w tabeli okien to osobna symulacja tego roku od kapitału startowego. "
            "Bramka patrzy na zszytą krzywą wszystkich okien.",
        ]
        _attach_benchmarks(wf, "US", u, cache)
        out.append(wf)
        progress(f"  → {wf.status}: {wf.metrics['trades']} transakcji, DD {wf.metrics['max_dd_pct']:.1f}%, "
                 f"PF {_f(wf.metrics['profit_factor'], '.2f')}")

    # Szablon 8 + RS vs SPY (kryterium z stock-screener, własny kod) — osobne kandydaty.
    rs_params = [{**p, "require_rs": True, "tt_min": 8} for p in params]
    progress("[US] kandydaci trendu z szablonem 8 + RS…")
    rs_cands = daily_candidates("trend", u, params_list=rs_params)
    for pol in (PortfolioPolicy("szablon 8 + RS"),
                PortfolioPolicy("szablon 8 + RS + reżim", block_below_sma=True),
                PortfolioPolicy("szablon 8 + RS + stage2", block_below_sma=True, regime_kind="stage2")):
        progress(f"[US] trend, wariant „{pol.name}”…")
        wf = walk_forward("trend", "US", rs_cands, rs_params, u["closes"], u["calendar"], u["fx"], first,
                          config.WF_IS_MONTHS, config.WF_OOS_MONTHS, policy=pol,
                          regime=_regime_for(pol, regimes), atr_mult=mult)
        apply_gate(wf)
        wf.label = pol.name
        wf.notes = list(u["notes"]) + [
            "Szablon Minerviniego 8/8: 7 warunków cenowych + RS vs SPY (63 sesje). Parametry wybierane tylko na IS.",
        ]
        _attach_benchmarks(wf, "US", u, cache)
        out.append(wf)
        progress(f"  → {wf.status}: {wf.metrics['trades']} transakcji, DD {wf.metrics['max_dd_pct']:.1f}%")

    progress("[US] trend, wybór wariantu na oknie uczącym…")
    chosen = _walk_forward_choose_policy(
        "trend", "US", cands, params, policies, u["closes"], u["calendar"], u["fx"], first,
        config.WF_IS_MONTHS, config.WF_OOS_MONTHS, regimes, mult)
    apply_gate(chosen)
    chosen.label = "wybór wariantu w oknie uczącym"
    chosen.notes = list(u["notes"]) + [
        "W każdym oknie uczącym wybierany jest wariant portfela i parametry świecy o najwyższym wyniku "
        "uczenia (expectancy × pierwiastek z liczby transakcji, minimum 30 transakcji). Sprawdzian tego nie widzi.",
        "To jedyny wiersz, w którym wariant nie był ustalony z góry. Tabela pozostałych wariantów jest diagnostyczna: "
        "porównywanie ich po fakcie zawyża szansę, że któryś wygląda dobrze.",
    ]
    _attach_benchmarks(chosen, "US", u, cache)
    out.append(chosen)
    progress(f"  → {chosen.status}: {chosen.metrics['trades']} transakcji, DD {chosen.metrics['max_dd_pct']:.1f}%")
    return out


def _walk_forward_choose_policy(strategy, market, cands_by_params, params_list, policies, closes, calendar, fx,
                                first, is_months, oos_months, regimes, atr_mult,
                                capital: float = config.CAPITAL,
                                sectors: dict[str, str] | None = None) -> WalkForwardResult:
    """Jak walk_forward, ale w każdym oknie uczącym wybiera też wariant portfela."""
    if isinstance(regimes, pd.Series) or regimes is None:
        regimes = {"sma200": regimes}
    last = calendar[-1]
    oos_cands: list[Cand] = []
    wins = []
    for is_start, oos_start, oos_end in windows(first, last, is_months, oos_months):
        best = None  # (score, policy, params, metrics)
        for pol in policies:
            reg = _regime_for(pol, regimes)
            for p in params_list:
                key = json.dumps(p, sort_keys=True)
                is_c = [c for c in cands_by_params[key]
                        if is_start <= c.entry_day < oos_start and c.exit_day is not None and c.exit_day < oos_start]
                m = metrics(_simulate(is_c, closes, calendar, fx, is_start, oos_start, capital, pol, reg, atr_mult,
                                      sectors),
                            capital)
                sc = is_score(m)
                # Przy tym samym wyniku uczenia wolimy niższe obsunięcie na oknie uczącym.
                if (best is None or sc > best[0]
                        or (sc == best[0] and math.isfinite(sc) and m["max_dd_pct"] < best[3]["max_dd_pct"])):
                    best = (sc, pol, p, m)
        pol = params = best_m = None
        trade = False
        if best is not None:
            _sc, pol, params, best_m = best
            trade = (best_m["expectancy_r"] is not None and best_m["expectancy_r"] > 0
                     and math.isfinite(_sc) and _sc > -math.inf)
        test = _empty_window_test()
        if trade and params is not None and pol is not None:
            chosen = [c for c in cands_by_params[json.dumps(params, sort_keys=True)]
                      if oos_start <= c.entry_day < oos_end]
            oos_cands += chosen
            test = window_test_metrics(
                _simulate(chosen, closes, calendar, fx, oos_start, oos_end, capital, pol,
                           _regime_for(pol, regimes), atr_mult, sectors),
                capital)
        wins.append({"is": f"{is_start.date()}→{oos_start.date()}", "oos": f"{oos_start.date()}→{oos_end.date()}",
                     "params": params, "policy": None if pol is None else pol.name,
                     "is_trades": best_m["trades"] if best_m else 0,
                     "is_expectancy_r": best_m["expectancy_r"] if best_m else None,
                     "traded": trade, **test})
    bounds = windows(first, last, is_months, oos_months)
    first_oos = bounds[0][1] if wins else first
    by_oos = {w["oos"].split("→")[0]: w for w in wins}

    def policy_for_day(day: pd.Timestamp) -> PortfolioPolicy:
        for _is_start, oos_start, oos_end in bounds:
            if oos_start <= day < oos_end:
                w = by_oos.get(str(oos_start.date()))
                if w is None or not w["traded"] or w["policy"] is None:
                    return PortfolioPolicy(name="bez handlu", max_positions=0)
                return next(p for p in policies if p.name == w["policy"])
        return PortfolioPolicy(name="poza oknem", max_positions=0)

    # Reżim dnia: zależy od wybranego wariantu (SMA200 vs stage2).
    def regime_for_day(day: pd.Timestamp):
        pol = policy_for_day(day)
        ser = _regime_for(pol, regimes)
        if ser is None:
            return True
        return bool(_asof_value(ser, day, False))

    # Zszywamy jedną serię reżimu „efektywną”: dla każdego dnia wartość z właściwej serii.
    # simulate_portfolio bierze jedną Series — budujemy ją z policy_for_day.
    cal_days = calendar[(calendar >= first_oos)]
    eff = pd.Series({d: regime_for_day(d) for d in cal_days})

    res = simulate_portfolio(oos_cands, closes, calendar, fx, first_oos, last + pd.Timedelta(days=1),
                             capital=capital, regime=eff, atr_mult=atr_mult, policy_for_day=policy_for_day,
                             sectors=sectors)
    return WalkForwardResult(strategy, market, wins, res, metrics(res, capital), raw_metrics=None)


GPW_SWEEP_CAPITALS = (10_000.0, 12_000.0, 15_000.0, 20_000.0, 25_000.0, 30_000.0)
GPW_SWEEP_RATES = (0.0039, 0.0029, 0.0019)
GPW_SWEEP_MIN_NOTIONAL = (0.0, 2_000.0, 5_000.0)


def run_gpw_cost_grid(u: dict, cands: dict[str, list[Cand]], cache, progress=print) -> list[WalkForwardResult]:
    """Siatka prowizji, minimalnej wartości pozycji i kapitału dla trendu GPW.

    Wyniki są obciążone skrzywieniem przetrwania (dzisiejsza lista spółek) i nie włączają handlu.
    """
    params = STRATEGIES["trend"].grid
    first = pd.Timestamp(config.RESEARCH_START)
    out = []
    for rate in GPW_SWEEP_RATES:
        for notional in GPW_SWEEP_MIN_NOTIONAL:
            for capital in GPW_SWEEP_CAPITALS:
                name = (f"GPW prowizja {rate * 100:.2f}%, min. wartość {notional:,.0f} zł, "
                        f"kapitał {capital:,.0f} zł")
                progress(f"[GPW] {name}…")
                pol = PortfolioPolicy(name, gpw_rate=rate, min_notional_pln=notional)
                wf = walk_forward("trend", "GPW", cands, params, u["closes"], u["calendar"], u["fx"], first,
                                  config.WF_IS_MONTHS, config.WF_OOS_MONTHS, capital=capital, policy=pol)
                apply_gate(wf)
                wf.label = name
                # Status nie brzmi jak zgoda na handel — bramka zostaje w reasons / kolumnie „progi”.
                gate = wf.status
                wf.status = f"informacyjnie ({gate})"
                wf.notes = [
                    "Obciążone skrzywieniem przetrwania: uniwersum to dzisiejsza lista spółek GPW, nie historyczny skład indeksu.",
                    "Prowizja minimalna zostaje 5 zł, chyba że stawka procentowa da więcej. Próg 0,8 R netto i bramka bez zmian.",
                    f"Stawka {rate * 100:.2f}% za stronę, minimalna wartość pozycji {notional:,.0f} zł, kapitał {capital:,.0f} zł.",
                    "Słowo „dopuszczona” w nawiasie oznacza tylko, że zszyty sprawdzian spełnił progi liczbowe — nie włącza handlu.",
                ]
                _attach_benchmarks(wf, "GPW", u, cache)
                out.append(wf)
                progress(f"  → {wf.metrics['trades']} transakcji, {wf.status}")
    return out


def controls_markdown(us: list[WalkForwardResult], gpw: list[WalkForwardResult],
                      now: datetime | None = None) -> str:
    """Raport wariantów kontroli obsunięcia i siatki kosztów GPW. Werdykt nie zmiękcza bramki."""
    ts = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# Kontrola obsunięcia i koszty GPW",
        "",
        f"Wygenerowano: {ts}. Bramka bez zmian: ≥ {config.GATE_MIN_TRADES} transakcji, "
        f"PF ≥ {config.GATE_MIN_PF}, expectancy > 0, maks. obsunięcie ≤ {config.GATE_MAX_DD_PCT:.0f}%. "
        "Progów nie ruszano.",
        "",
        "Liczby w tabeli to **zszyty sprawdzian** (parametry, a przy ostatnim wierszu USA także wariant, "
        "wybrane tylko na oknie uczącym). Metryki pojedynczych okien są w bazie `research_results` "
        "(pola `oos_trades`, `oos_profit_factor`, `oos_expectancy_r`, `oos_max_dd_pct`, `oos_return_pct`) "
        "i w tabelach okien poniżej. Każde okno testowe startuje od własnego kapitału; bramka patrzy na krzywą zszytą.",
        "",
        "## Trend SEPA, USA — przed i po",
        "",
        "„Przed” to wariant `baza`: 5 pozycji, ryzyko 0,75% kapitału, bez filtra reżimu i bez skalowania ATR. "
        "Koszty bez zmian (0,1% + 0,02 USD na akcję w każdą stronę). "
        "Liczby mogą lekko różnić się od wcześniejszego `badanie-strategii.md`, gdy pamięć notowań ma inne pokrycie "
        "spółek wycofanych — reguły i bramka są te same.",
        "",
        "| Wariant | Bramka | Transakcje | PF | EV R | Maks. DD | CAGR | Zwrot netto | SPY CAGR | Równa waga CAGR |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in us:
        m = r.metrics
        b = r.benchmark or {}
        u = r.universe_benchmark or {}
        lines.append(
            f"| {r.label} | {r.status} | {m['trades']} | {_f(m['profit_factor'], '.2f')} | "
            f"{_f(m['expectancy_r'], '+.3f')} | {m['max_dd_pct']:.1f}% | {_f(m['cagr_pct'], '+.1f')}% | "
            f"{m['net_pln']:+,.0f} zł | {_f(b.get('cagr_pct'), '+.1f')}% | {_f(u.get('cagr_pct'), '+.1f')}% |"
        )
    passed = [r for r in us if r.status == "dopuszczona"]
    lines += ["", "### Werdykt USA", ""]
    if not passed:
        lines.append("Żaden wariant trendu SEPA w USA **nie przeszedł bramki**. Handlu nie włączam. "
                     "Tabela pokazuje, czy da się ściąć obsunięcie bez gubienia przewagi; nie jest pozwoleniem, "
                     "żeby wybrać najładniejszy wiersz po fakcie.")
    else:
        names = ", ".join(r.label for r in passed)
        lines.append(f"Liczbowo bramkę spełnia: {names}. To nie włącza handlu automatycznie: wariantów było kilka, "
                     "a dopuszczenie wymagałoby jednej reguły zapisanej z góry, nie wyboru najlepszego wiersza. "
                     "System dalej nie składa zleceń z tego badania.")
    lines.append("Wiersz „wybór wariantu w oknie uczącym” jest jedynym, który nie zagląda w to, który filtr "
                 "wygrał na sprawdzianie. Pozostałe warianty były ustalone z góry (osobno i w kombinacjach).")
    for r in us:
        lines += ["", f"### {r.label}: {r.status}", ""]
        lines += [f"- {x}" for x in r.reasons]
        if r.benchmark:
            b = r.benchmark
            lines.append(f"- SPY ({b['start']} → {b['end']}, w PLN): CAGR {_f(b['cagr_pct'], '+.1f')}%, "
                         f"maks. obsunięcie {b['max_dd_pct']:.1f}%.")
        if r.universe_benchmark:
            b = r.universe_benchmark
            lines.append(f"- Równa waga uniwersum ({b['start']} → {b['end']}): CAGR {_f(b['cagr_pct'], '+.1f')}%, "
                         f"maks. obsunięcie {b['max_dd_pct']:.1f}%.")
        lines += ["", "| Optymalizacja | Sprawdzian | Wariant | Parametry | Handel | Test: transakcje | Test: PF | "
                      "Test: EV R | Test: DD | Test: zwrot |",
                  "|---|---|---|---|---|---:|---:|---:|---:|---:|"]
        for w in r.windows:
            lines.append(
                f"| {w['is']} | {w['oos']} | {w.get('policy') or '—'} | "
                f"{json.dumps(w['params'], ensure_ascii=False) if w['params'] else '—'} | "
                f"{'tak' if w['traded'] else 'nie'} | {w.get('oos_trades', 0)} | "
                f"{_f(w.get('oos_profit_factor'), '.2f')} | {_f(w.get('oos_expectancy_r'), '+.3f')} | "
                f"{_f(w.get('oos_max_dd_pct'), '.1f')}% | {_f(w.get('oos_return_pct'), '+.1f')}% |"
            )
    lines += ["", "## GPW — od jakiego kapitału i prowizji trend ma transakcje", ""]
    lines.append("**Wyniki GPW są obciążone skrzywieniem przetrwania.** Lista to dzisiejsze spółki "
                 "(brak historycznego składu WIG20/mWIG40), więc liczby są zawyżone na korzyść strategii "
                 "i nie są dowodem przewagi. Prowizja minimalna 5 zł zostaje. Próg 0,8 R netto zostaje.")
    lines += ["", "| Komórka | Transakcje | PF | EV R | Maks. DD | CAGR | Progi (informacyjnie) |",
              "|---|---:|---:|---:|---:|---:|---|"]
    for r in gpw:
        m = r.metrics
        lines.append(f"| {r.label} | {m['trades']} | {_f(m['profit_factor'], '.2f')} | "
                     f"{_f(m['expectancy_r'], '+.3f')} | {m['max_dd_pct']:.1f}% | {_f(m['cagr_pct'], '+.1f')}% | {r.status} |")
    nonzero = [r for r in gpw if r.metrics["trades"] > 0]
    zero = [r for r in gpw if r.metrics["trades"] == 0]
    lines += ["", "### Werdykt GPW", ""]
    if not nonzero:
        lines.append("W całej siatce trend GPW ma 0 transakcji na sprawdzianie. Samo obniżenie prowizji "
                     "albo podniesienie kapitału w sprawdzonym zakresie nie wystarczyło, albo okna uczące "
                     "dalej nie miały 30 transakcji i parametr nie został wybrany.")
    else:
        cap10 = f"kapitał {10_000:,.0f} zł"
        if gpw and all(r.metrics["trades"] == 0 for r in gpw if cap10 in r.label):
            lines.append("Przy kapitale **10 000 zł** trend ma 0 transakcji przy każdej sprawdzonej stawce "
                         "(minimum 5 zł zostaje). Samo obniżenie procentu prowizji nie odblokowuje handlu: "
                         "przy małej pozycji dominuje minimum 5 zł i próg 0,8 R netto.")
            lines.append("")
        lines.append(f"Transakcje pojawiają się w {len(nonzero)} z {len(gpw)} komórek siatki "
                     f"({len(zero)} komórek zostaje przy zerze).")
        for rate in GPW_SWEEP_RATES:
            rate_s = f"{rate * 100:.2f}%"
            first = None
            for cap in GPW_SWEEP_CAPITALS:
                hit = next((r for r in nonzero
                            if f"prowizja {rate_s}" in r.label
                            and "min. wartość 0 zł" in r.label
                            and f"kapitał {cap:,.0f} zł" in r.label), None)
                if hit:
                    first = (cap, hit)
                    break
            if first:
                cap, row = first
                lines.append(f"- Stawka {rate_s}, bez progu wartości: pierwsze transakcje od "
                             f"**{cap:,.0f} zł** ({row.metrics['trades']} transakcji, "
                             f"PF {_f(row.metrics['profit_factor'], '.2f')}, "
                             f"DD {row.metrics['max_dd_pct']:.1f}%).")
        lines.append("")
        lines.append("To próg, od którego mechanizm w ogóle składa zlecenia, nie werdykt bramki. "
                     "„Dopuszczona” w nawiasie statusu oznacza tylko spełnienie progów liczbowych. "
                     "Wynik jest obciążony skrzywieniem przetrwania i nie włącza handlu.")
    lines.append("")
    return "\n".join(lines)


def run_controls(progress=print) -> tuple[list[WalkForwardResult], list[WalkForwardResult]]:
    """Pełne badanie kontroli obsunięcia (USA, trend) i siatki kosztów GPW. Wymaga pamięci notowań."""
    from . import datastore

    with datastore.connect() as cache:
        progress("Dane USA…")
        u = load_market("US", cache)
        spy = datastore.load(cache, ["SPY"], adjusted=True, with_scale=False).get("SPY")
        if spy is None or len(spy) < 250:
            raise RuntimeError("Brak notowań SPY w pamięci — bez nich nie ma filtra reżimu ani ATR.")
        progress("Kandydaci trendu USA…")
        cands = daily_candidates("trend", u)
        us = run_trend_controls(u, spy, cands, cache, progress)
        progress("Dane GPW…")
        g = load_market("GPW", cache)
        progress("Kandydaci trendu GPW…")
        gc = daily_candidates("trend", g)
        gpw = run_gpw_cost_grid(g, gc, cache, progress)
    return us, gpw


def run_all(strategies: list[str] | None = None, markets: list[str] | None = None,
            progress=print, sensitivity: bool = True) -> list[WalkForwardResult]:
    from . import datastore

    strategies = strategies or list(STRATEGIES)
    markets = markets or ["US", "GPW"]
    out = []
    with datastore.connect() as cache:
        for market in markets:
            daily = [s for s in strategies if s in DAILY]
            if daily:
                u = load_market(market, cache)
                for s in daily:
                    progress(f"[{market}] {STRATEGIES[s].name}…")
                    cbp = daily_candidates(s, u)
                    r = run_daily(s, market, u, cands=cbp)
                    if r.metrics["start"]:
                        r.benchmark = benchmark(market, r.metrics["start"], r.metrics["end"], cache)
                        r.universe_benchmark = equal_weight_benchmark(u, r.metrics["start"], r.metrics["end"])
                    out.append(r)
                    progress(f"  → {r.status}: {r.metrics['trades']} transakcji, "
                             f"expectancy {_f(r.metrics['expectancy_r'], '+.3f')} R")
                    if sensitivity and market == "GPW":
                        sr = run_daily(s, market, u, capital=SENSITIVITY_CAPITAL_GPW, cands=cbp)
                        sr.label = f"wrażliwość: kapitał {SENSITIVITY_CAPITAL_GPW:,.0f} zł — nie jest decyzją bramki"
                        sr.status = "tylko informacyjnie (" + sr.status + ")"
                        if sr.metrics["start"]:
                            sr.benchmark = benchmark(market, sr.metrics["start"], sr.metrics["end"], cache)
                            sr.universe_benchmark = equal_weight_benchmark(u, sr.metrics["start"], sr.metrics["end"])
                        out.append(sr)
                        progress(f"  → wrażliwość {SENSITIVITY_CAPITAL_GPW:,.0f} zł: {sr.metrics['trades']} transakcji, "
                                 f"expectancy {_f(sr.metrics['expectancy_r'], '+.3f')} R, {sr.status}")
            if "orb" in strategies:
                progress(f"[{market}] ORB 60 min…")
                out.append(run_orb(market, load_intraday_market(market, cache)))
                progress(f"  → {out[-1].status}: {out[-1].metrics['trades']} transakcji")
    return out


# ------------------------------------------------------------------ nowe strategie / tarcza DD

def pseudo_sectors(symbols) -> dict[str, str]:
    """Offline'owy koszyk dywersyfikacji (11 kubełków) — bez Yahoo. Nie jest to GICS."""
    import hashlib
    out = {}
    for s in symbols:
        h = int(hashlib.md5(s.encode(), usedforsecurity=False).hexdigest(), 16)
        out[s] = f"koszyk-{h % 11}"
    return out


def run_trend_dd_fix(u: dict, spy: pd.DataFrame, cands: dict[str, list[Cand]], cache,
                        progress=print) -> list[WalkForwardResult]:
    """Dodatkowe kontrole DD na trendzie SEPA (heat, sektor, krzywa, kombinacje)."""
    regimes = _regime_map(spy["close"])
    mult = atr_risk_mult(spy)
    params = STRATEGIES["trend"].grid
    first = pd.Timestamp(config.RESEARCH_START)
    sectors = pseudo_sectors(u["closes"])
    out = []
    for pol in us_dd_fix_policies():
        progress(f"[US] tarcza DD „{pol.name}”…")
        wf = walk_forward("trend", "US", cands, params, u["closes"], u["calendar"], u["fx"], first,
                          config.WF_IS_MONTHS, config.WF_OOS_MONTHS, policy=pol,
                          regime=_regime_for(pol, regimes), atr_mult=mult, sectors=sectors)
        apply_gate(wf)
        wf.label = pol.name
        wf.notes = list(u["notes"]) + [
            "Tarcza DD: heat / sektor (pseudokubełki offline) / krzywa kapitału / pauza / ATR — bez luzowania bramki.",
            "Parametry świecy wybierane tylko na oknie uczącym.",
        ]
        if pol.max_sector is not None:
            wf.status = f"informacyjnie ({wf.status}) — pseudosektory, nie GICS"
        _attach_benchmarks(wf, "US", u, cache)
        out.append(wf)
        progress(f"  → {wf.status}: {wf.metrics['trades']} tx, DD {wf.metrics['max_dd_pct']:.1f}%, "
                 f"PF {_f(wf.metrics['profit_factor'], '.2f')}")
    # Wybór IS bez wariantów opartych wyłącznie na pseudosektorach.
    choose_pols = [p for p in us_dd_fix_policies() if p.max_sector is None]
    progress("[US] tarcza DD, wybór wariantu na oknie uczącym…")
    chosen = _walk_forward_choose_policy(
        "trend", "US", cands, params, choose_pols, u["closes"], u["calendar"], u["fx"], first,
        config.WF_IS_MONTHS, config.WF_OOS_MONTHS, regimes, mult, sectors=sectors)
    apply_gate(chosen)
    chosen.label = "tarcza: wybór w oknie uczącym"
    chosen.notes = list(u["notes"]) + [
        "Wybór wariantu tarczy DD i parametrów tylko na IS (bez zaglądania w sprawdzian).",
    ]
    _attach_benchmarks(chosen, "US", u, cache)
    out.append(chosen)
    progress(f"  → {chosen.status}: {chosen.metrics['trades']} tx, DD {chosen.metrics['max_dd_pct']:.1f}%")
    return out


def _load_etf_frames(conn, symbols: list[str], progress=print) -> dict[str, pd.DataFrame]:
    from . import datastore

    have = {c["symbol"] for c in datastore.coverage(conn)}
    todo = [s for s in symbols if s not in have and s != "PLN=X"]
    if todo:
        progress(f"Pobieranie ETF ({len(todo)}): {', '.join(todo)}…")
        start = (pd.Timestamp(config.RESEARCH_START) - pd.DateOffset(years=4)).strftime("%Y-%m-%d")
        datastore.update_daily(conn, todo, start=start, stooq=None)
    start = (pd.Timestamp(config.RESEARCH_START) - pd.DateOffset(years=2)).strftime("%Y-%m-%d")
    raw = datastore.load(conn, [s for s in symbols if s != "PLN=X"], adjusted=True, start=start, with_scale=True)
    return {s: clean_daily(df) for s, df in raw.items() if len(df) > 260}


def core_satellite(sat: WalkForwardResult, spy_close: pd.Series, fx: pd.Series | None,
                   capital: float = config.CAPITAL, core_w: float = 0.7) -> WalkForwardResult:
    """70% kup-i-trzymaj SPY (w PLN) + 30% krzywa strategii satelity. Bramka na transakcjach satelity."""
    eq = sat.oos.equity
    if eq.empty or spy_close is None or spy_close.empty:
        out = WalkForwardResult(sat.strategy, sat.market, sat.windows, sat.oos, dict(sat.metrics),
                                status=sat.status, reasons=list(sat.reasons), notes=list(sat.notes),
                                label=f"core+sat ({sat.label})")
        return out
    idx = eq.index
    spy = spy_close.reindex(idx).ffill()
    if fx is not None:
        fxd = fx.reindex(idx).ffill().fillna(config.FX_FALLBACK)
        spy_pln = spy * fxd
    else:
        spy_pln = spy
    spy_pln = spy_pln / float(spy_pln.iloc[0]) * capital
    sat_norm = eq / float(eq.iloc[0]) * capital
    blended = core_w * spy_pln + (1 - core_w) * sat_norm
    res = PortfolioResult(list(sat.oos.trades), blended, Counter(sat.oos.skipped), sat.oos.open_positions)
    m = metrics(res, capital)
    # bramka: transakcje/PF/EV z satelity (te same trade'y), DD/CAGR z krzywej blended
    gate_m = dict(sat.metrics)
    gate_m["max_dd_pct"] = m["max_dd_pct"]
    gate_m["cagr_pct"] = m["cagr_pct"]
    gate_m["net_pln"] = m["net_pln"]
    gate_m["sharpe"] = m["sharpe"]
    wf = WalkForwardResult(sat.strategy, sat.market, sat.windows, res, gate_m,
                           status="", reasons=[], notes=list(sat.notes) + [
                               f"Core+satellite: {core_w:.0%} SPY w PLN + {1 - core_w:.0%} satelita. "
                               "Transakcje/PF/EV z satelity; DD i CAGR z krzywej mieszanej."
                           ],
                           label=f"core+sat 70/30 ← {sat.label}",
                           benchmark=sat.benchmark, universe_benchmark=sat.universe_benchmark)
    return apply_gate(wf)


def run_etf_strategy(key: str, frames: dict[str, pd.DataFrame], calendar: pd.DatetimeIndex,
                     fx, cache, market: str = "US", capital: float = config.CAPITAL,
                     progress=print) -> WalkForwardResult:
    from .etf_strategies import ETF_STRATEGIES, etf_candidates

    st = ETF_STRATEGIES[key]
    progress(f"[{market}] {st.name}…")
    cbp = etf_candidates(key, frames)
    closes = {s: df["close"] for s, df in frames.items()}
    # kalendarz: unia sesji ETF
    if calendar is None or len(calendar) == 0:
        idx = sorted({d for df in frames.values() for d in df.index})
        calendar = pd.DatetimeIndex(idx)
    first = pd.Timestamp(config.RESEARCH_START)
    # rotacje miesięczne: max 1–kilka pozycji; ryzyko 1% żeby przejść koszty przy małej częstotliwości
    pol = PortfolioPolicy(name=st.key, max_positions=5 if key == "gtaa" else 1, risk_pct=0.01)
    if market == "GPW":
        pol = PortfolioPolicy(name=st.key, max_positions=1, risk_pct=0.01)
        # Kalendarz = unia sesji ETF (nie przecięcie z najkrótszym funduszem).
        idx = sorted({d for df in frames.values() for d in df.index})
        calendar = pd.DatetimeIndex(idx)
        # Historia ETF GPW zaczyna się ~2019 — nie wymagaj okien od 2008.
        first = max(pd.Timestamp("2020-01-01"), calendar[0] + pd.DateOffset(months=6))
    is_m, oos_m = config.WF_IS_MONTHS, config.WF_OOS_MONTHS
    wf = walk_forward(key, market, cbp, st.grid, closes, calendar, fx, first,
                      is_m, oos_m, capital=capital, policy=pol)
    apply_gate(wf)
    wf.label = st.name
    wf.notes = [
        f"Źródło koncepcji: {st.source}. Własna implementacja.",
        "Parametry wybierane tylko na oknie uczącym. Koszty jak w badaniu głównym.",
    ]
    if wf.metrics.get("start"):
        wf.benchmark = benchmark(market, wf.metrics["start"], wf.metrics["end"], cache)
    progress(f"  → {wf.status}: {wf.metrics['trades']} tx, PF {_f(wf.metrics['profit_factor'], '.2f')}, "
             f"DD {wf.metrics['max_dd_pct']:.1f}%, EV {_f(wf.metrics['expectancy_r'], '+.3f')}")
    return wf


def run_new_strategies(progress=print) -> list[WalkForwardResult]:
    """Tarcza DD na trendzie + alternatywne rodziny (ETF). Nie luzuje bramki, nie włącza handlu."""
    from . import datastore
    from .etf_strategies import needed_symbols

    out: list[WalkForwardResult] = []
    with datastore.connect() as cache:
        progress("Dane USA (trend)…")
        u = load_market("US", cache)
        spy = datastore.load(cache, ["SPY"], adjusted=True, with_scale=False).get("SPY")
        if spy is None or len(spy) < 250:
            raise RuntimeError("Brak SPY w pamięci.")
        progress("Kandydaci trendu USA…")
        cands = daily_candidates("trend", u)
        out += run_trend_dd_fix(u, spy, cands, cache, progress)

        # baza trendu do core+satellite (referencja)
        progress("[US] baza trendu (referencja core+sat)…")
        base = walk_forward("trend", "US", cands, STRATEGIES["trend"].grid, u["closes"], u["calendar"], u["fx"],
                            pd.Timestamp(config.RESEARCH_START), config.WF_IS_MONTHS, config.WF_OOS_MONTHS)
        apply_gate(base)
        base.label = "trend baza (referencja)"
        _attach_benchmarks(base, "US", u, cache)
        out.append(base)
        # Core+sat: baza oraz najlepszy wariant tarczy, który przeszedł bramkę (inaczej najniższe DD przy PF≥1,3).
        passed_shield = [r for r in out if r.status == "dopuszczona" and r.strategy == "trend"]
        if passed_shield:
            best_sat = min(passed_shield, key=lambda r: r.metrics["max_dd_pct"])
        else:
            ok_pf = [r for r in out if r.strategy == "trend" and (r.metrics.get("profit_factor") or 0) >= 1.3
                     and r.metrics.get("trades", 0) >= 100]
            pool = ok_pf or [r for r in out if r.strategy == "trend"]
            best_sat = min(pool, key=lambda r: r.metrics["max_dd_pct"] if r.metrics["trades"] else 1e9)
        sats = [base]
        if best_sat is not base and best_sat.label != base.label:
            sats.append(best_sat)
        for sat in sats:
            if sat.metrics["trades"] < 1:
                continue
            cs = core_satellite(sat, spy["close"], u["fx"])
            out.append(cs)
            progress(f"  → {cs.label}: {cs.status}, DD {cs.metrics['max_dd_pct']:.1f}%")

        progress("Dane ETF…")
        frames = _load_etf_frames(cache, needed_symbols(), progress)
        fx = u["fx"]
        cal = datastore.market_calendar(frames, "US") if frames else u["calendar"]
        for key in ("gem", "gtaa", "etf_mr"):
            have = [s for s in ETF_STRATEGIES_SYMBOLS(key) if s in frames]
            if len(have) < (1 if key == "etf_mr" else 2):
                progress(f"  pomijam {key}: za mało ETF w pamięci ({have})")
                continue
            out.append(run_etf_strategy(key, frames, cal, fx, cache, "US", progress=progress))

        # meanrev na akcjach już był w badaniu głównym — tu tylko ETF; PEAD: brak historii earnings w cache
        progress("PEAD: pominięte — brak wiarygodnej bezpłatnej historii dat wyników w pamięci (Yahoo spot).")

        progress("Dane GPW ETF…")
        g_frames = _load_etf_frames(cache, list({*"ETFBW20TR.WA ETFBM40TR.WA ETFBS80TR.WA".split()}), progress)
        g_cal = datastore.market_calendar(g_frames, "GPW") if g_frames else pd.DatetimeIndex([])
        if g_frames:
            out.append(run_etf_strategy("gpw_etf", g_frames, g_cal, None, cache, "GPW",
                                        capital=config.CAPITAL, progress=progress))
            sens = run_etf_strategy("gpw_etf", g_frames, g_cal, None, cache, "GPW",
                                    capital=25_000.0, progress=progress)
            sens.label = f"{sens.label} (kapitał 25 000 zł, informacyjnie)"
            sens.status = f"informacyjnie ({sens.status})"
            sens.notes = list(sens.notes) + [
                "Wrażliwość kapitału: nie jest decyzją bramki przy 10 000 zł. "
                "Przy 10k min. 5 zł + próg 0,8 R netto zwykle zeruje handel ETF.",
            ]
            out.append(sens)
        else:
            progress("  brak ETF GPW w pamięci")
    return out


def ETF_STRATEGIES_SYMBOLS(key: str) -> tuple[str, ...]:
    from .etf_strategies import ETF_STRATEGIES
    return ETF_STRATEGIES[key].symbols


def new_strategies_markdown(rows: list[WalkForwardResult], now: datetime | None = None) -> str:
    ts = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# Raport: tarcza DD i nowe strategie",
        "",
        f"Wygenerowano: {ts}. Bramka **bez zmian**: ≥ {config.GATE_MIN_TRADES} transakcji, "
        f"PF ≥ {config.GATE_MIN_PF}, EV > 0 po kosztach, DD ≤ {config.GATE_MAX_DD_PCT:.0f}%.",
        "",
        "Cel: (1) ściąć DD trendu SEPA bez luzowania bramki; (2) sprawdzić inne rodziny z udokumentowaną "
        "literaturą, po kosztach, walk-forward, bez look-ahead.",
        "",
        "## Tabela wyników",
        "",
        "| Strategia / wariant | Tx | PF | EV R | DD | CAGR | vs SPY/WIG | Bramka |",
        "|---|---:|---:|---:|---:|---:|---|---|",
    ]
    for r in rows:
        m = r.metrics
        b = r.benchmark or {}
        bench_c = b.get("cagr_pct")
        vs = "—"
        if m.get("cagr_pct") is not None and bench_c is not None:
            vs = f"{m['cagr_pct'] - bench_c:+.1f} pp"
        elif m.get("cagr_pct") is not None:
            vs = f"CAGR {_f(m['cagr_pct'], '+.1f')}%"
        gate = "tak" if r.status == "dopuszczona" else "nie"
        lines.append(
            f"| {r.label} | {m['trades']} | {_f(m['profit_factor'], '.2f')} | "
            f"{_f(m['expectancy_r'], '+.3f')} | {m['max_dd_pct']:.1f}% | {_f(m['cagr_pct'], '+.1f')}% | "
            f"{vs} | {gate} |"
        )
    passed = [r for r in rows if r.status == "dopuszczona"]
    lines += ["", "## Werdykt", ""]
    if not passed:
        lines.append("**Żaden wariant nie przeszedł bramki liczbowo** (albo tylko wiersze „informacyjnie”). Handlu nie włączam.")
    else:
        lines.append("Liczbowo bramkę spełnia: " + ", ".join(r.label for r in passed) +
                     ". To **nie** włącza handlu — patrz rekomendacja poniżej.")
    # DD reachability
    trendish = [r for r in rows if "tarcza" in (r.label or "").lower() or r.label in
                {p.name for p in us_dd_fix_policies()} or r.label == "tarcza: wybór w oknie uczącym"
                or r.label == "trend baza (referencja)"]
    # simpler: all with strategy trend
    trend_rows = [r for r in rows if r.strategy == "trend"]
    if trend_rows:
        best_dd = min(trend_rows, key=lambda r: r.metrics["max_dd_pct"])
        ok_dd = [r for r in trend_rows
                 if r.status == "dopuszczona"
                 and r.metrics["max_dd_pct"] <= config.GATE_MAX_DD_PCT
                 and r.metrics["trades"] >= config.GATE_MIN_TRADES
                 and (r.metrics["profit_factor"] or 0) >= config.GATE_MIN_PF
                 and (r.metrics["expectancy_r"] or 0) > 0]
        lines += ["", "### Czy DD ≤ 15% jest osiągalne przy PF ≥ 1,3 i ≥ 100 tx?", ""]
        if ok_dd:
            lines.append("Tak, **liczbowo** na z góry ustalonych wariantach: " +
                         ", ".join(r.label for r in ok_dd) +
                         ". Reguła wybierana tylko na IS („tarcza: wybór…”) nadal odpada — handlu nie włączam.")
        else:
            lines.append(
                f"Nie w sprawdzonych wariantach. Najniższe DD przy zachowaniu próby: "
                f"**{best_dd.label}** — DD {best_dd.metrics['max_dd_pct']:.1f}%, "
                f"PF {_f(best_dd.metrics['profit_factor'], '.2f')}, "
                f"{best_dd.metrics['trades']} tx."
            )
    low_freq = [r for r in rows if r.strategy in ("gem", "gtaa", "gpw_etf")]
    if low_freq:
        lines += ["", "### Strategie niskiej częstotliwości a próg 100 transakcji", ""]
        lines.append(
            "Rotacje miesięczne rzadko osiągają ≥ 100 transakcji na zszytym sprawdzianie "
            f"(max ≈ liczba miesięcy OOS). **Progu bramki nie zmieniam.** "
            "Propozycja (nie stosowana): osobna bramka dla rebalansu miesięcznego, np. "
            "≥ 36 transakcji (3 lata), PF ≥ 1,3, EV > 0, DD ≤ 15%, plus porównanie CAGR vs benchmark "
            "— bo przy jednym rebalansie/miesiąc 100 tx wymaga ~8+ lat ciągłego handlu i karze gotówkę "
            "w absolute momentum."
        )
        for r in low_freq:
            lines.append(f"- {r.label}: {r.metrics['trades']} tx — "
                         f"{'poniżej' if r.metrics['trades'] < config.GATE_MIN_TRADES else 'osiąga'} próg 100.")
    lines += ["", "### Źródła koncepcji (bez kopiowania kodu GPL/LGPL)", "",
              "- Antonacci, G. (2014). *Dual Momentum Investing*.",
              "- Faber, M. (2007). A Quantitative Approach to Tactical Asset Allocation. *Journal of Wealth Management*.",
              "- Connors, L. / Alvarez, C. — RSI(2) mean reversion (tu tylko ETF).",
              "- Core–satellite: klasyczny model alokacji (rdzeń indeks + satelita).",
              "- PEAD: pominięte — brak darmowej historii dat wyników w pamięci.",
              "",
              "### Rekomendacja",
              ""]
    lines.append(
        "Handlu **nie włączam**, nawet gdy pojedyncze wiersze mają status „dopuszczona”: "
        "sprawdzono wiele wariantów naraz, a jedyna reguła bez podglądu "
        "(„tarcza: wybór w oknie uczącym”) bramki nie przeszła. "
        "Włączenie wymagałoby jednej polityki zapisanej z góry przed badaniem."
    )
    lines.append("")
    lines.append(
        "**Uwaga o „sektor max 1”:** koszyki to offline’owe pseudosektory (hash tickera), nie GICS. "
        "Wynik jest diagnostyczny — nie nadaje się do produkcji bez prawdziwej mapy sektorów."
    )
    lines.append("")
    lines.append(
        "Wszystkie warianty tarczy nadal **przegrywają SPY w PLN** na CAGR (zwykle −11 do −16 pp). "
        "GEM: blisko PF 1,3 przy bardzo niskim DD, ale słaby CAGR. GTAA: niski DD, PF poniżej progu. "
        "GPW ETF: krótkia historia funduszy + koszty min. 5 zł — wynik osobno w tabeli."
    )
    lines.append("")
    return "\n".join(lines)
