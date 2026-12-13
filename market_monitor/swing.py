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

import logging
import math
from dataclasses import asdict, dataclass, field
from datetime import date

import numpy as np
import pandas as pd

from .costs import loss_at_stop_pln, max_qty
from .indicators import atr, sma
from .markets import commission, market_of, slippage

log = logging.getLogger(__name__)
from .stats import Trade, series_stats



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

def trend_template_series(df: pd.DataFrame, bench: pd.Series | None = None,
                          rs_lookback: int = 63) -> pd.Series:
    """Szablon trendu Minerviniego (0–7, albo 0–8 gdy podano benchmark).

    Kryteria 1–7 jak w skanerze. Kryterium 8 (opcjonalne): stopa zwrotu spółki z `rs_lookback`
    sesji wyższa niż indeksu — prosty zamiennik RS Rating ≥ 70 (bez IBD).
    """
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
    if bench is not None and len(bench):
        b = bench.reindex(c.index).ffill()
        stock_r = c / c.shift(rs_lookback) - 1
        bench_r = b / b.shift(rs_lookback) - 1
        conds.append((stock_r > bench_r).fillna(False))
    out = sum(x.fillna(False).astype(int) for x in conds)
    out[s200.isna()] = 0
    return out


def weinstein_stage2(close: pd.Series) -> pd.Series:
    """Faza 2 Weinsteina na zamknięciu indeksu, znana z wczoraj (bez dzisiejszej świecy).

    close > SMA50 > SMA150 > SMA200 i SMA200 rosnąca (≥ 1 miesiąc).
    """
    s50, s150, s200 = sma(close, 50), sma(close, 150), sma(close, 200)
    ok = (close > s50) & (s50 > s150) & (s150 > s200) & (s200 > s200.shift(21))
    return ok.shift(1).fillna(False)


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
    decided_at: str | None = None    # chwila decyzji o wejściu (UTC ISO); None w backteście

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
    # Pilnowanie czasu decyzji w handlu papierowym (w backteście None = zawsze na czas):
    stop_made: str | None = None     # kiedy ustawiono obecny stop
    stop_prev: float | None = None   # stop obowiązujący przed tym uruchomieniem
    exit_made: str | None = None     # kiedy podjęto decyzję o wyjściu na otwarciu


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


def _session_start_iso(symbol: str, day: date) -> str:
    start, _ = market_of(symbol).session_bounds(day)
    return start.strftime("%Y-%m-%dT%H:%M:%SZ")


def in_time(made: str | None, symbol: str, day: date) -> bool:
    """Decyzja obowiązuje na sesji tylko wtedy, gdy zapadła przed jej otwarciem (bez wpisywania wstecz)."""
    return made is None or made < _session_start_iso(symbol, day)


class SwingEngine:
    """Stan portfela swing i jeden krok dnia. Ten sam kod liczy backtest i handel papierowy.

    W handlu papierowym `now` (UTC ISO) oznacza chwilę uruchomienia: każda decyzja (wejście, stop kroczący,
    wyjście) dostaje tę datę i działa dopiero na sesji, która zaczęła się później.
    """

    def __init__(self, cfg: SwingConfig, capital: float = 10_000.0, fx: pd.Series | None = None):
        self.cfg = cfg
        self.fx = fx
        self.cash = capital
        self.positions: dict[str, _Pos] = {}
        self.pending: list[dict] = []     # {mom, symbol, atr, made, signal_date}
        self.last_close: dict[str, float] = {}
        self.trades: list[SwingTrade] = []
        self.skipped = 0
        self.risk_mult = 1.0
        self.halted = False               # wyłącznik: brak nowych wejść

    # -- pomocnicze
    def mark(self, day: date) -> float:
        return self.cash + sum(
            p.trade.qty * self.last_close.get(s, p.trade.entry) * _fx_on(self.fx, day, s)
            for s, p in self.positions.items()
        )

    def invested(self, day: date) -> float:
        return sum(p.trade.qty * self.last_close.get(s, p.trade.entry) * _fx_on(self.fx, day, s)
                   for s, p in self.positions.items())

    def _close(self, sym: str, price: float, day: date, reason: str) -> SwingTrade:
        pos = self.positions.pop(sym)
        proceeds, fill = _sell_value_pln(sym, price, pos.trade.qty, _fx_on(self.fx, day, sym))
        self.cash += proceeds
        t = pos.trade
        t.exit_date, t.exit, t.reason = day, round(fill, 4), reason
        t.pnl_pln = round(proceeds - pos.cost_in_pln, 2)
        self.trades.append(t)
        return t

    @staticmethod
    def _effective_stop(pos: _Pos, sym: str, day: date) -> float:
        if pos.stop_prev is not None and not in_time(pos.stop_made, sym, day):
            return pos.stop_prev
        return pos.stop

    # -- krok dnia
    def step(self, ts: pd.Timestamp, today: dict[str, dict], now: str | None = None,
             may_signal=None) -> list[str]:
        """today: symbol → wiersz z prepare() dla tej daty. Zwraca opis zdarzeń."""
        cfg, day, events = self.cfg, ts.date(), []

        # 1) otwarcie: wyjścia zaplanowane na otwarcie
        for sym in [s for s, p in self.positions.items() if p.exit_next_open and s in today]:
            if in_time(self.positions[sym].exit_made, sym, day):
                t = self._close(sym, float(today[sym]["open"]), day, "SMA")
                events.append(f"{day} {sym}: sprzedaż na otwarciu (zamknięcie pod SMA{cfg.exit_sma}), {t.pnl_pln:+.2f} zł")

        # 2) otwarcie: wejścia z wcześniejszych sygnałów (kolejność: momentum malejąco)
        mark = self.mark(day)
        still: list[dict] = []
        for pend in sorted(self.pending, key=lambda p: p["mom"], reverse=True):
            sym = pend["symbol"]
            if sym not in today or not in_time(pend.get("made"), sym, day):
                still.append(pend)          # spółka bez sesji albo decyzja po otwarciu: czeka na następną sesję
                continue
            if self.halted or sym in self.positions or len(self.positions) >= cfg.max_pos:
                self.skipped += 1
                if now is not None:
                    events.append(f"{day} {sym}: sygnał pominięty ({'wyłącznik' if self.halted else 'brak miejsca'})")
                continue
            m = market_of(sym)
            fx_e = _fx_on(self.fx, day, sym)
            open_px = float(today[sym]["open"])
            fill = open_px + slippage(m)
            stop = open_px - cfg.atr_stop * pend["atr"]
            risk_budget = cfg.risk_pct * mark * self.risk_mult
            qty = (max_qty(m, open_px, stop, risk_budget, min(self.cash, cfg.max_weight * mark), fx_e)
                   if stop > 0 else 0)
            if qty < 1:
                self.skipped += 1
                if now is not None:
                    events.append(f"{day} {sym}: sygnał pominięty (za mało gotówki albo ryzyka na 1 akcję)")
                continue
            cost = (fill * qty + commission(m, fill * qty)) * fx_e
            self.cash -= cost
            self.positions[sym] = _Pos(
                trade=SwingTrade(sym, day, round(fill, 4), qty, round(stop, 4),
                                 round(loss_at_stop_pln(m, open_px, stop, qty, fx_e), 2),
                                 decided_at=pend.get("made")),
                stop=stop, entry_fx=fx_e, cost_in_pln=cost, stop_made=pend.get("made"),
            )
            if now is not None:
                events.append(f"{day} {sym}: kupno {qty} szt. po {fill:.2f} (otwarcie), stop {stop:.2f}")
        self.pending = still

        # 3) sesja: stop w trakcie dnia (luka pod stopem → otwarcie)
        for sym in [s for s in self.positions if s in today]:
            bar, pos = today[sym], self.positions[sym]
            stop = self._effective_stop(pos, sym, day)
            if float(bar["low"]) <= stop:
                t = self._close(sym, min(float(bar["open"]), stop), day, "stop")
                if now is not None:
                    events.append(f"{day} {sym}: stop {stop:.2f}, sprzedaż po {t.exit:.2f}, {t.pnl_pln:+.2f} zł")

        # 4) zamknięcie: stop kroczący, wyjście pod SMA, nowe sygnały
        for sym, bar in today.items():
            self.last_close[sym] = float(bar["close"])
            if sym in self.positions:
                pos = self.positions[sym]
                if pd.notna(bar["atr"]):
                    new = float(bar["close"]) - cfg.atr_trail * float(bar["atr"])
                    if new > pos.stop:
                        pos.stop, pos.stop_made = new, now
                if pd.notna(bar["sma_exit"]) and bar["close"] < bar["sma_exit"] and not pos.exit_next_open:
                    pos.exit_next_open, pos.exit_made = True, now
                    if now is not None:
                        events.append(f"{day} {sym}: zamknięcie pod SMA{cfg.exit_sma} — sprzedaż na następnym otwarciu")
            elif bool(bar["signal"]) and (may_signal is None or may_signal(sym, ts)):
                if any(p["symbol"] == sym for p in self.pending):
                    continue
                mom = float(bar["mom"]) if pd.notna(bar["mom"]) else -math.inf
                self.pending.append({"mom": mom, "symbol": sym, "atr": float(bar["atr"]), "made": now,
                                     "signal_date": str(day)})
                if now is not None:
                    events.append(f"{day} {sym}: sygnał wybicia (zamknięcie {bar['close']:.2f} nad szczytem "
                                  f"{cfg.breakout} sesji, trend {int(bar['tt'])}/7) — kupno na następnym otwarciu")
        return events

    # -- zapis stanu (handel papierowy)
    def to_state(self) -> dict:
        def pos_dict(p: _Pos) -> dict:
            d = asdict(p)
            d["trade"]["entry_date"] = str(p.trade.entry_date)
            return d
        return {
            "variant": self.cfg.name, "cash": self.cash, "risk_mult": self.risk_mult, "halted": self.halted,
            "positions": {s: pos_dict(p) for s, p in self.positions.items()},
            "pending": self.pending, "last_close": self.last_close, "skipped": self.skipped,
        }

    @classmethod
    def from_state(cls, state: dict, cfg: SwingConfig, fx: pd.Series | None = None) -> "SwingEngine":
        eng = cls(cfg, state["cash"], fx)
        eng.risk_mult = state.get("risk_mult", 1.0)
        eng.halted = state.get("halted", False)
        eng.pending = state.get("pending", [])
        eng.last_close = state.get("last_close", {})
        eng.skipped = state.get("skipped", 0)
        for sym, d in state.get("positions", {}).items():
            tr = dict(d.pop("trade"))
            tr["entry_date"] = date.fromisoformat(tr["entry_date"])
            if tr.get("exit_date"):
                tr["exit_date"] = date.fromisoformat(tr["exit_date"])
            eng.positions[sym] = _Pos(trade=SwingTrade(**tr), **d)
        return eng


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

    eng = SwingEngine(cfg, capital, fx)
    equity, exposure = {}, {}
    for ts in days:
        eng.step(ts, {s: r[ts] for s, r in rows.items() if ts in r})
        inv = eng.invested(ts.date())
        equity[ts] = eng.cash + inv
        exposure[ts] = inv / equity[ts] if equity[ts] else 0.0

    # koniec danych: pozycje wyceniane po ostatnim zamknięciu (bez kosztu wyjścia) i oznaczone jako otwarte
    trades = list(eng.trades)
    for sym, pos in eng.positions.items():
        t = pos.trade
        t.exit, t.reason = eng.last_close[sym], "otwarta"
        t.pnl_pln = round(t.qty * eng.last_close[sym] * _fx_on(fx, days[-1].date(), sym) - pos.cost_in_pln, 2)
        trades.append(t)
    return SwingResult(cfg, pd.Series(equity, dtype=float), pd.Series(exposure, dtype=float), trades, eng.skipped)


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

def load_daily(symbols: list[str], start: str = "2015-01-01", refresh: bool = False,
               adjusted: bool = True, conn=None) -> dict[str, pd.DataFrame]:
    """Świece dzienne z pamięci SQLite (`datastore`). Dociąga brakujące spółki, z `refresh` — wszystkie.

    `adjusted`: OHLC skorygowane o dywidendy (do badań); bez korekty — ceny rynkowe (do handlu papierowego).
    """
    from . import datastore

    own = conn is None
    conn = conn or datastore.connect()
    try:
        have = {r["symbol"] for r in conn.execute("SELECT DISTINCT symbol FROM daily")}
        todo = list(symbols) if refresh else [s for s in symbols if s not in have]
        if todo:
            rep = datastore.update_daily(conn, todo)
            for sym, why in rep.failed.items():
                log.warning("dane %s: %s", sym, why)
        return datastore.load(conn, symbols, adjusted=adjusted, start=start)
    finally:
        if own:
            conn.close()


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
