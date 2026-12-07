"""Strategia swing na świecach dziennych: trend (szablon SEPA) + wybicie z N-dniowego szczytu.

Zasady (sygnał na zamknięciu dnia, wykonanie na otwarciu następnej sesji danej spółki):
- wejście: zamknięcie nad najwyższym szczytem z poprzednich N sesji, szablon trendu ≥ tt_min z 7,
  średni obrót z 20 sesji ≥ min_turnover_m (mln w walucie notowań);
- stop początkowy: otwarcie wejścia − atr_stop × ATR14; stop kroczący: zamknięcie − atr_trail × ATR14,
  tylko w górę;
- wyjście: stop w trakcie sesji (luka pod stopem → cena otwarcia) albo zamknięcie pod SMA50
  (sprzedaż na następnym otwarciu);
- wielkość: risk_pct kapitału na pełną stratę na stopie (z kosztami), najwyżej max_weight kapitału
  w jednej spółce, najwyżej max_pos pozycji; gdy sygnałów jest więcej niż miejsc, wygrywa
  mocniejsze momentum 6-miesięczne.

Koszty jak w papierowym handlu: GPW 0,39% (min. 5 zł), USA 0,1% + 0,02 USD poślizgu na akcję.
Kapitał w PLN, spółki z USA przeliczane po dziennym kursie USD/PLN (bez kosztu wymiany waluty).
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from .costs import loss_at_stop_pln, max_qty
from .indicators import atr, sma
from .markets import commission, market_of, slippage
from .stats import Trade, series_stats

CACHE_DIR = Path(__file__).resolve().parent / "store" / "cache"


@dataclass(frozen=True)
class SwingConfig:
    name: str = "trend+wybicie20"
    breakout: int = 20
    tt_min: int = 6
    atr_stop: float = 2.0
    atr_trail: float = 3.0
    exit_sma: int = 50
    risk_pct: float = 0.01
    max_pos: int = 5
    max_weight: float = 0.25
    min_turnover_m: float = 2.0

    def to_dict(self) -> dict:
        return asdict(self)


# Mała, z góry ustalona lista wariantów. Wybór tylko na danych z próby (przed datą podziału).
SWING_VARIANTS: list[SwingConfig] = [
    SwingConfig(),
    SwingConfig("trend7+wybicie20", tt_min=7),
    SwingConfig("trend+wybicie55", breakout=55),
    SwingConfig("samo wybicie20", tt_min=0),
    SwingConfig("trend+wybicie20 ciasny", atr_trail=2.0),
]


def swing_variant(name: str) -> SwingConfig:
    for cfg in SWING_VARIANTS:
        if cfg.name == name:
            return cfg
    raise ValueError(f"nieznany wariant: {name}. Dostępne: {', '.join(c.name for c in SWING_VARIANTS)}")


# ---------------------------------------------------------------- wskaźniki

def trend_template_series(df: pd.DataFrame) -> pd.Series:
    """Szablon trendu Minerviniego liczony dla każdej sesji (0–7), te same warunki co w skanerze."""
    c = df["close"]
    s50, s150, s200 = sma(c, 50), sma(c, 150), sma(c, 200)
    hi52 = df["high"].rolling(252, min_periods=200).max()
    lo52 = df["low"].rolling(252, min_periods=200).min()
    conds = [
        (c > s150) & (c > s200),
        s150 > s200,
        s200 > s200.shift(21),
        s50 > s150,
        c > s50,
        c >= lo52 * 1.30,
        c >= hi52 * 0.75,
    ]
    out = sum(x.fillna(False).astype(int) for x in conds)
    out[s200.isna()] = 0
    return out


def prepare(df: pd.DataFrame, cfg: SwingConfig) -> pd.DataFrame:
    """Kolumny potrzebne symulacji. Wszystko liczone z danych do dnia sygnału włącznie."""
    out = df[["open", "high", "low", "close", "volume"]].copy()
    out["atr"] = atr(df, 14)
    out["sma_exit"] = sma(df["close"], cfg.exit_sma)
    out["hh_prev"] = df["high"].rolling(cfg.breakout).max().shift(1)
    out["tt"] = trend_template_series(df)
    out["turnover_m"] = (df["close"] * df["volume"]).rolling(20).mean() / 1e6
    out["mom"] = df["close"] / df["close"].shift(126) - 1
    out["signal"] = (
        (out["close"] > out["hh_prev"])
        & (out["tt"] >= cfg.tt_min)
        & (out["turnover_m"] >= cfg.min_turnover_m)
        & out["atr"].notna()
        & out["sma_exit"].notna()
        & (out["close"] > out["sma_exit"])
    )
    return out


# ---------------------------------------------------------------- symulacja

@dataclass
class SwingTrade:
    symbol: str
    entry_date: date
    entry: float
    qty: int
    stop0: float
    risk_pln: float
    exit_date: date | None = None
    exit: float | None = None
    reason: str = ""
    pnl_pln: float = 0.0

    @property
    def r_multiple(self) -> float | None:
        return self.pnl_pln / self.risk_pln if self.risk_pln > 0 else None


@dataclass
class _Pos:
    trade: SwingTrade
    stop: float
    entry_fx: float
    cost_in_pln: float          # gotówka wydana na wejście (z prowizją)
    exit_next_open: bool = False


@dataclass
class SwingResult:
    config: SwingConfig
    equity: pd.Series
    exposure: pd.Series
    trades: list[SwingTrade] = field(default_factory=list)
    skipped: int = 0            # sygnały bez miejsca w portfelu albo gotówki


def _fx_on(fx: pd.Series | None, day: date, symbol: str) -> float:
    if market_of(symbol).code == "GPW":
        return 1.0
    if fx is None or fx.empty:
        return 4.0
    val = fx.asof(pd.Timestamp(day))
    return float(val) if pd.notna(val) else float(fx.iloc[0])


def _sell_value_pln(symbol: str, price: float, qty: int, fx: float) -> tuple[float, float]:
    """(gotówka po sprzedaży w PLN, cena wypełnienia w walucie rynku)."""
    m = market_of(symbol)
    fill = max(0.01, price - slippage(m))
    notional = fill * qty
    return (notional - commission(m, notional)) * fx, fill


def simulate_swing(
    data: dict[str, pd.DataFrame],
    cfg: SwingConfig,
    fx: pd.Series | None = None,
    start: date | None = None,
    end: date | None = None,
    capital: float = 10_000.0,
) -> SwingResult:
    """data: symbol → świece dzienne z indeksem dat (DatetimeIndex bez strefy). fx: USD/PLN po datach."""
    prepared = {s: prepare(df, cfg) for s, df in data.items() if len(df) > 0}
    rows = {s: p.to_dict("index") for s, p in prepared.items()}
    days = sorted({d for p in prepared.values() for d in p.index})
    if start:
        days = [d for d in days if d.date() >= start]
    if end:
        days = [d for d in days if d.date() <= end]

    cash = capital
    positions: dict[str, _Pos] = {}
    pending: list[tuple[float, str, float]] = []     # (momentum, symbol, ATR z dnia sygnału)
    last_close: dict[str, float] = {}
    trades: list[SwingTrade] = []
    equity, exposure = {}, {}
    skipped = 0

    def close_position(sym: str, price: float, day: date, reason: str) -> None:
        nonlocal cash
        pos = positions.pop(sym)
        fx_x = _fx_on(fx, day, sym)
        proceeds, fill = _sell_value_pln(sym, price, pos.trade.qty, fx_x)
        cash += proceeds
        t = pos.trade
        t.exit_date, t.exit, t.reason = day, round(fill, 4), reason
        t.pnl_pln = round(proceeds - pos.cost_in_pln, 2)
        trades.append(t)

    for ts in days:
        day = ts.date()
        today = {s: r[ts] for s, r in rows.items() if ts in r}

        # 1) otwarcie: wyjścia zaplanowane na otwarcie
        for sym in [s for s, pos in positions.items() if pos.exit_next_open and s in today]:
            close_position(sym, float(today[sym]["open"]), day, "SMA")

        # 2) otwarcie: wejścia z wczorajszych sygnałów (kolejność: momentum malejąco)
        mark = cash + sum(
            p.trade.qty * last_close.get(s, p.trade.entry) * _fx_on(fx, day, s) for s, p in positions.items()
        )
        still_pending: list[tuple[float, str, float]] = []
        for mom, sym, sig_atr in sorted(pending, reverse=True):
            if sym not in today:
                still_pending.append((mom, sym, sig_atr))   # spółka bez sesji tego dnia: czeka
                continue
            if sym in positions or len(positions) >= cfg.max_pos:
                skipped += 1
                continue
            m = market_of(sym)
            fx_e = _fx_on(fx, day, sym)
            open_px = float(today[sym]["open"])
            fill = open_px + slippage(m)
            stop = open_px - cfg.atr_stop * sig_atr
            if stop <= 0:
                skipped += 1
                continue
            risk_budget = cfg.risk_pct * mark
            qty = max_qty(m, open_px, stop, risk_budget, min(cash, cfg.max_weight * mark), fx_e)
            if qty < 1:
                skipped += 1
                continue
            cost = (fill * qty + commission(m, fill * qty)) * fx_e
            cash -= cost
            positions[sym] = _Pos(
                trade=SwingTrade(sym, day, round(fill, 4), qty, round(stop, 4),
                                   round(loss_at_stop_pln(m, open_px, stop, qty, fx_e), 2)),
                stop=stop,
                entry_fx=fx_e,
                cost_in_pln=cost,
            )
        pending = still_pending

        # 3) sesja: stop w trakcie dnia (luka pod stopem → otwarcie)
        for sym in [s for s in positions if s in today]:
            bar = today[sym]
            pos = positions[sym]
            if float(bar["low"]) <= pos.stop:
                close_position(sym, min(float(bar["open"]), pos.stop), day, "stop")

        # 4) zamknięcie: stop kroczący, wyjście pod SMA, nowe sygnały
        for sym, bar in today.items():
            last_close[sym] = float(bar["close"])
            if sym in positions:
                pos = positions[sym]
                if pd.notna(bar["atr"]):
                    pos.stop = max(pos.stop, float(bar["close"]) - cfg.atr_trail * float(bar["atr"]))
                if pd.notna(bar["sma_exit"]) and bar["close"] < bar["sma_exit"]:
                    pos.exit_next_open = True
            elif bool(bar["signal"]):
                mom = float(bar["mom"]) if pd.notna(bar["mom"]) else -math.inf
                pending.append((mom, sym, float(bar["atr"])))

        invested = sum(p.trade.qty * last_close[s] * _fx_on(fx, day, s) for s, p in positions.items())
        equity[ts] = cash + invested
        exposure[ts] = invested / equity[ts] if equity[ts] else 0.0

    # koniec danych: pozycje wyceniane po ostatnim zamknięciu (bez kosztu wyjścia) i oznaczone jako otwarte
    for sym, pos in list(positions.items()):
        t = pos.trade
        t.exit, t.reason = last_close[sym], "otwarta"
        t.pnl_pln = round(t.qty * last_close[sym] * _fx_on(fx, days[-1].date(), sym) - pos.cost_in_pln, 2)
        trades.append(t)

    return SwingResult(cfg, pd.Series(equity, dtype=float), pd.Series(exposure, dtype=float), trades, skipped)


# ---------------------------------------------------------------- miary

@dataclass
class PeriodStats:
    start: date
    end: date
    cagr_pct: float | None
    max_dd_pct: float
    trades: int
    win_rate: float | None
    expectancy_r: float | None
    profit_factor: float | None
    exposure_pct: float | None
    bench_cagr_pct: float | None = None
    bench_dd_pct: float | None = None


def cagr(curve: pd.Series) -> float | None:
    curve = curve.dropna()
    if len(curve) < 2 or curve.iloc[0] <= 0:
        return None
    years = (curve.index[-1] - curve.index[0]).days / 365.25
    if years <= 0:
        return None
    return ((curve.iloc[-1] / curve.iloc[0]) ** (1 / years) - 1) * 100


def max_drawdown_pct(curve: pd.Series) -> float:
    curve = curve.dropna()
    if curve.empty:
        return 0.0
    dd = curve / curve.cummax() - 1
    return float(-dd.min() * 100)


def period_stats(res: SwingResult, start: date, end: date, bench: pd.Series | None = None) -> PeriodStats:
    lo, hi = pd.Timestamp(start), pd.Timestamp(end)
    eq = res.equity[(res.equity.index >= lo) & (res.equity.index <= hi)]
    ex = res.exposure[(res.exposure.index >= lo) & (res.exposure.index <= hi)]
    closed = [t for t in res.trades if t.reason != "otwarta" and start <= t.entry_date <= end]
    st = series_stats([Trade(pnl_pln=t.pnl_pln, r_multiple=t.r_multiple) for t in closed])
    ps = PeriodStats(
        start=start,
        end=end,
        cagr_pct=cagr(eq),
        max_dd_pct=max_drawdown_pct(eq),
        trades=len(closed),
        win_rate=st.win_rate,
        expectancy_r=st.expectancy_r,
        profit_factor=st.profit_factor,
        exposure_pct=float(ex.mean() * 100) if not ex.empty else None,
    )
    if bench is not None:
        b = bench[(bench.index >= lo) & (bench.index <= hi)]
        ps.bench_cagr_pct, ps.bench_dd_pct = cagr(b), max_drawdown_pct(b)
    return ps


def benchmark_pln(close: pd.Series, fx: pd.Series | None, usd: bool = True) -> pd.Series:
    """Kup i trzymaj w PLN (ETF z USA przeliczony po dziennym kursie)."""
    if not usd or fx is None:
        return close
    rate = fx.reindex(close.index, method="ffill").bfill()
    return close * rate


def equal_weight_pln(data: dict[str, pd.DataFrame], fx: pd.Series | None, start: date, end: date,
                     capital: float = 10_000.0) -> pd.Series:
    """Kup i trzymaj tę samą listę spółek po równo (bez kosztów), w PLN.

    Uczciwy punkt odniesienia: ma to samo zawyżenie z doboru dzisiejszych spółek co strategia.
    Bierze tylko spółki notowane już na początku okresu.
    """
    curves = []
    for sym, df in data.items():
        c = df["close"]
        c = c[(c.index >= pd.Timestamp(start)) & (c.index <= pd.Timestamp(end))]
        if len(c) < 2 or c.index[0] > pd.Timestamp(start) + pd.Timedelta(days=10):
            continue
        if market_of(sym).code != "GPW":
            c = benchmark_pln(c, fx)
        curves.append((c / c.iloc[0]).rename(sym))
    if not curves:
        return pd.Series(dtype=float)
    frame = pd.concat(curves, axis=1, sort=True).ffill().dropna()
    return frame.mean(axis=1) * capital


# ---------------------------------------------------------------- dane

def load_daily(symbols: list[str], start: str = "2015-01-01", refresh: bool = False) -> dict[str, pd.DataFrame]:
    """Świece dzienne skorygowane o dywidendy i splity (auto_adjust). Pamięć podręczna w store/cache/.

    Nie trafiają do market.db, żeby nie powiększać bazy zapisywanej w repozytorium.
    """
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    out: dict[str, pd.DataFrame] = {}
    missing = []
    for sym in symbols:
        path = CACHE_DIR / f"{sym.replace('=', '_')}.csv.gz"
        fresh = path.exists() and (pd.Timestamp.now() - pd.Timestamp(path.stat().st_mtime, unit="s")).days < 1
        if path.exists() and (fresh or not refresh):
            out[sym] = pd.read_csv(path, index_col=0, parse_dates=True)
        else:
            missing.append(sym)
    if missing:
        import yfinance as yf

        raw = yf.download(missing, start=start, interval="1d", auto_adjust=True, progress=False,
                          group_by="ticker", threads=True)
        for sym in missing:
            try:
                frame = raw[sym] if isinstance(raw.columns, pd.MultiIndex) else raw
            except KeyError:
                continue
            frame = frame.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].dropna(
                subset=["open", "high", "low", "close"]
            )
            if frame.empty:
                continue
            frame.index = pd.DatetimeIndex(frame.index).tz_localize(None).normalize()
            frame.to_csv(CACHE_DIR / f"{sym.replace('=', '_')}.csv.gz")
            out[sym] = frame
    return out


def format_period(label: str, ps: PeriodStats, bench_label: str = "SPY w PLN") -> str:
    def f(v, fmt):
        return "—" if v is None or (isinstance(v, float) and np.isnan(v)) else format(v, fmt)

    line = (
        f"{label:<11} {ps.start}→{ps.end}  CAGR {f(ps.cagr_pct, '+.1f')}%  maks. obsunięcie "
        f"{ps.max_dd_pct:.1f}%  transakcje {ps.trades}  trafność {f(ps.win_rate and ps.win_rate * 100, '.0f')}%  "
        f"EV {f(ps.expectancy_r, '+.2f')}R  PF {f(ps.profit_factor, '.2f')}  zaangażowanie {f(ps.exposure_pct, '.0f')}%"
    )
    if ps.bench_cagr_pct is not None:
        line += f"\n{'':<11} {bench_label}: CAGR {ps.bench_cagr_pct:+.1f}%, maks. obsunięcie {ps.bench_dd_pct:.1f}%"
    return line
