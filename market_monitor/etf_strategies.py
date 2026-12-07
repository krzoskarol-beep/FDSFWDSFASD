"""Strategie na ETF / indeksach: rotacja miesięczna i mean-reversion na dużych ETF.

Źródła koncepcji (literatura / publiczne opisy; własna implementacja, bez kopiowania kodu):
- Dual momentum / GEM: Gary Antonacci, *Dual Momentum Investing* (2014) — relative + absolute momentum.
- GTAA / 10-miesięczna SMA: Mebane Faber, „A Quantitative Approach to Tactical Asset Allocation”
  (Journal of Wealth Management, 2007).
- Mean reversion RSI(2): Larry Connors / Cesar Alvarez — tu tylko na ETF (SPY/QQQ/IWM), nie na akcjach.
- Core + satellite: klasyczny model alokacji (rdzeń indeksowy + satelita aktywny).

Zasady: decyzja na zamknięciu dnia sygnału, wejście następna sesja, bez zaglądania w przyszłość.
Stop procentowy służy do pomiaru R i wielkości pozycji (koszty w simulate_portfolio).
"""
from __future__ import annotations

import json
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .indicators import atr, rsi, sma
from .strategies import Cand, _Arrays, _cand, _grid, _min_stop, _walk


US_ROTATION = ("SPY", "EFA", "QQQ", "IWM", "TLT", "IEF", "AGG", "GLD")
US_GEM = ("SPY", "EFA", "AGG")  # Antonacci GEM: akcje US / rozwinięte / obligacje
US_GTAA = ("SPY", "EFA", "IEF", "GLD", "VNQ")  # Faber-like uproszczone (5 klas)
US_MR = ("SPY", "QQQ", "IWM")
GPW_ROTATION = ("ETFBW20TR.WA", "ETFBM40TR.WA", "ETFBS80TR.WA")  # sWIG80TR: ticker Yahoo ETFBS80TR.WA


def _month_ends(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Ostatnia sesja każdego miesiąca kalendarzowego (posortowana)."""
    s = pd.Series(index, index=index)
    ends = s.groupby(index.to_period("M")).max()
    return pd.DatetimeIndex(pd.to_datetime(ends.values)).sort_values()


def _frame(data: dict[str, pd.DataFrame], symbols: tuple[str, ...]) -> dict[str, pd.DataFrame]:
    out = {}
    for s in symbols:
        df = data.get(s)
        if df is not None and len(df) > 260:
            out[s] = df
    return out


def _aligned_closes(frames: dict[str, pd.DataFrame], *, how: str = "any") -> pd.DataFrame:
    """`how='any'`: tylko dni wspólne wszystkim; `how='all'`: unia z lukami (do rotacji GPW)."""
    closes = pd.DataFrame({s: df["close"] for s, df in frames.items()})
    return closes.dropna(how=how)


@dataclass
class EtfStrategy:
    key: str
    name: str
    source: str
    symbols: tuple[str, ...]
    grid: list[dict]

    def candidates(self, frames: dict[str, pd.DataFrame], p: dict) -> list[Cand]:
        raise NotImplementedError


class DualMomentumGem(EtfStrategy):
    """GEM: co miesiąc wybierz lepszy z SPY/EFA jeśli 12-mies. zwrot > 0; inaczej AGG (lub gotówka)."""

    def __init__(self):
        super().__init__(
            key="gem",
            name="Dual momentum GEM (Antonacci)",
            source="Antonacci 2014 — dual momentum (relative + absolute)",
            symbols=US_GEM,
            grid=_grid(lookback=[252], stop_pct=[0.08, 0.12], absolute_floor=[0.0]),
        )

    def candidates(self, frames: dict[str, pd.DataFrame], p: dict) -> list[Cand]:
        frames = _frame(frames, self.symbols)
        if len(frames) < 2 or "SPY" not in frames:
            return []
        closes = _aligned_closes(frames)
        if len(closes) < p["lookback"] + 5:
            return []
        ends = _month_ends(closes.index)
        mom = closes / closes.shift(p["lookback"]) - 1
        out: list[Cand] = []
        for i, sig in enumerate(ends):
            if sig not in mom.index:
                continue
            row = mom.loc[sig]
            if row.isna().all():
                continue
            # relative: najlepszy wśród akcji (SPY, EFA); absolute: tylko gdy mom > floor
            equity = [s for s in ("SPY", "EFA") if s in row.index and pd.notna(row[s])]
            if not equity:
                continue
            best = max(equity, key=lambda s: float(row[s]))
            floor = float(p["absolute_floor"])
            if float(row[best]) <= floor:
                # absolute momentum → obligacje jeśli dodatnie, inaczej gotówka (brak transakcji)
                if "AGG" in row.index and pd.notna(row["AGG"]) and float(row["AGG"]) > floor:
                    best = "AGG"
                else:
                    continue
            # wejście: następna sesja po sygnale; wyjście: następny miesiąc lub stop
            loc = closes.index.get_loc(sig)
            if isinstance(loc, slice):
                continue
            if loc + 1 >= len(closes.index):
                continue
            entry_day = closes.index[loc + 1]
            # wyjście na otwarciu dnia po następnym miesiącu (lub ostatnia dostępna)
            if i + 1 < len(ends):
                next_sig = ends[i + 1]
                nloc = closes.index.get_loc(next_sig)
                if isinstance(nloc, slice) or nloc + 1 >= len(closes.index):
                    continue
                exit_day = closes.index[nloc + 1]
            else:
                continue
            df = frames[best]
            if sig not in df.index or entry_day not in df.index or exit_day not in df.index:
                continue
            a = _Arrays(df)
            ti = int(df.index.get_loc(sig))
            ei = int(df.index.get_loc(entry_day))
            xi = int(df.index.get_loc(exit_day))
            if xi <= ei:
                continue
            entry = float(a.o[ei])
            stop = _min_stop(entry, entry * (1 - p["stop_pct"]), best)
            # walk do exit_day albo stop wcześniej
            res = _walk(a, ei, stop, max_hold=xi - ei)
            if res is None:
                res = (xi, a.o[xi], True, "rebalans miesięczny")
            else:
                k, px, op, why = res
                if k > xi:
                    res = (xi, a.o[xi], True, "rebalans miesięczny")
                else:
                    res = (k, px, op, why)
            rank = float(row[best]) if pd.notna(row[best]) else 0.0
            out.append(_cand(self.key, best, a, ti, ei, entry, stop, res, rank, p))
        return out


class FaberGtaa(EtfStrategy):
    """GTAA: trzymaj ETF, gdy cena > SMA 10 mies.; równa waga wśród kwalifikujących; inaczej gotówka."""

    def __init__(self):
        super().__init__(
            key="gtaa",
            name="GTAA Faber (SMA 10 mies.)",
            source="Faber 2007 — quantitative tactical asset allocation",
            symbols=US_GTAA,
            grid=_grid(sma_months=[10], stop_pct=[0.10, 0.15]),
        )

    def candidates(self, frames: dict[str, pd.DataFrame], p: dict) -> list[Cand]:
        frames = _frame(frames, self.symbols)
        if len(frames) < 2:
            return []
        closes = _aligned_closes(frames)
        # ~21 sesji ≈ 1 miesiąc
        win = int(p["sma_months"] * 21)
        if len(closes) < win + 5:
            return []
        sma_px = closes.rolling(win, min_periods=win).mean()
        ends = _month_ends(closes.index)
        out: list[Cand] = []
        for i, sig in enumerate(ends):
            if sig not in sma_px.index or sma_px.loc[sig].isna().all():
                continue
            above = [s for s in closes.columns
                     if pd.notna(sma_px.loc[sig, s]) and float(closes.loc[sig, s]) > float(sma_px.loc[sig, s])]
            if not above:
                continue
            if i + 1 >= len(ends):
                continue
            loc = closes.index.get_loc(sig)
            nloc = closes.index.get_loc(ends[i + 1])
            if isinstance(loc, slice) or isinstance(nloc, slice):
                continue
            if loc + 1 >= len(closes.index) or nloc + 1 >= len(closes.index):
                continue
            entry_day = closes.index[loc + 1]
            exit_day = closes.index[nloc + 1]
            for best in above:
                df = frames[best]
                if sig not in df.index or entry_day not in df.index or exit_day not in df.index:
                    continue
                a = _Arrays(df)
                ti = int(df.index.get_loc(sig))
                ei = int(df.index.get_loc(entry_day))
                xi = int(df.index.get_loc(exit_day))
                if xi <= ei:
                    continue
                entry = float(a.o[ei])
                stop = _min_stop(entry, entry * (1 - p["stop_pct"]), best)
                res = _walk(a, ei, stop, max_hold=xi - ei)
                if res is None or res[0] > xi:
                    res = (xi, a.o[xi], True, "rebalans miesięczny")
                rank = float(closes.loc[sig, best] / sma_px.loc[sig, best] - 1)
                out.append(_cand(self.key, best, a, ti, ei, entry, stop, res, rank, p))
        return out


class EtfMeanReversion(EtfStrategy):
    """Connors-style RSI(2) wyłącznie na dużych ETF + filtr SMA200."""

    def __init__(self):
        super().__init__(
            key="etf_mr",
            name="Mean reversion ETF (RSI2 + SMA200)",
            source="Connors/Alvarez RSI(2) — adaptacja na ETF, nie na akcjach",
            symbols=US_MR,
            grid=_grid(rsi_max=[5, 10], max_hold=[5, 10], stop_atr=[2.5, 4.0]),
        )

    def candidates(self, frames: dict[str, pd.DataFrame], p: dict) -> list[Cand]:
        frames = _frame(frames, self.symbols)
        out: list[Cand] = []
        for sym, df in frames.items():
            a = _Arrays(df)
            c = df["close"]
            r2 = rsi(c, 2).to_numpy()
            s200 = sma(c, 200).to_numpy()
            s5 = sma(c, 5).to_numpy()
            atr10 = atr(df, 10).to_numpy()
            sig = (a.c > s200) & (r2 < p["rsi_max"]) & np.isfinite(atr10)
            for t in np.flatnonzero(sig):
                i = t + 1
                if i >= a.n:
                    continue
                entry = a.o[i]
                stop = _min_stop(entry, entry - p["stop_atr"] * atr10[t], sym)
                res = _walk(a, i, stop, exit_close_above=s5, max_hold=p["max_hold"])
                out.append(_cand(self.key, sym, a, t, i, entry, stop, res, -r2[t], p))
        return out


class GpwEtfRotation(EtfStrategy):
    """GPW: miesięczna rotacja ETF indeksowych — jeden fundusz z najlepszym 6-mies. momentum nad SMA10m."""

    def __init__(self):
        super().__init__(
            key="gpw_etf",
            name="Rotacja ETF GPW (miesięczna)",
            source="Adaptacja GTAA/momentum na ETF GPW (WIG20TR / mWIG40TR / sWIG80TR)",
            symbols=GPW_ROTATION,
            # Stop ≥ ~8%: przy prowizji 0,39%/stronę węższy stop nigdy nie spełni progu 0,8 R netto.
            grid=_grid(lookback=[126], sma_months=[10], stop_pct=[0.08, 0.12]),
        )

    def candidates(self, frames: dict[str, pd.DataFrame], p: dict) -> list[Cand]:
        frames = _frame(frames, self.symbols)
        if not frames:
            return []
        # Unia sesji: krótsze ETF (np. sWIG80 od 2021) nie obcinają WIG20/mWIG40.
        closes = _aligned_closes(frames, how="all").ffill(limit=5)
        win = int(p["sma_months"] * 21)
        if len(closes) < max(win, p["lookback"]) + 5:
            return []
        sma_px = closes.rolling(win, min_periods=win).mean()
        mom = closes / closes.shift(p["lookback"]) - 1
        ends = _month_ends(closes.index)
        out: list[Cand] = []
        for i, sig in enumerate(ends):
            if sig not in mom.index or sma_px.loc[sig].isna().all():
                continue
            eligible = [s for s in closes.columns
                        if pd.notna(closes.loc[sig, s]) and pd.notna(mom.loc[sig, s])
                        and pd.notna(sma_px.loc[sig, s])
                        and float(closes.loc[sig, s]) > float(sma_px.loc[sig, s])]
            if not eligible:
                continue
            best = max(eligible, key=lambda s: float(mom.loc[sig, s]))
            if i + 1 >= len(ends):
                continue
            loc = closes.index.get_loc(sig)
            nloc = closes.index.get_loc(ends[i + 1])
            if isinstance(loc, slice) or isinstance(nloc, slice):
                continue
            if loc + 1 >= len(closes.index) or nloc + 1 >= len(closes.index):
                continue
            entry_day, exit_day = closes.index[loc + 1], closes.index[nloc + 1]
            df = frames[best]
            if sig not in df.index or entry_day not in df.index or exit_day not in df.index:
                continue
            a = _Arrays(df)
            ti = int(df.index.get_loc(sig))
            ei, xi = int(df.index.get_loc(entry_day)), int(df.index.get_loc(exit_day))
            if xi <= ei:
                continue
            entry = float(a.o[ei])
            stop = _min_stop(entry, entry * (1 - p["stop_pct"]), best)
            res = _walk(a, ei, stop, max_hold=xi - ei)
            if res is None or res[0] > xi:
                res = (xi, a.o[xi], True, "rebalans miesięczny")
            out.append(_cand(self.key, best, a, ti, ei, entry, stop, res, float(mom.loc[sig, best]), p))
        return out


ETF_STRATEGIES: dict[str, EtfStrategy] = {
    s.key: s for s in (DualMomentumGem(), FaberGtaa(), EtfMeanReversion(), GpwEtfRotation())
}


def etf_candidates(strategy: str, frames: dict[str, pd.DataFrame],
                   params_list: list[dict] | None = None) -> dict[str, list[Cand]]:
    st = ETF_STRATEGIES[strategy]
    out = {}
    for p in params_list or st.grid:
        out[json.dumps(p, sort_keys=True)] = st.candidates(frames, p)
    return out


def needed_symbols() -> list[str]:
    syms = set()
    for st in ETF_STRATEGIES.values():
        syms.update(st.symbols)
    syms.update(["SPY", "PLN=X", "ETFBW20TR.WA"])
    return sorted(syms)
