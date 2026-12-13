"""Strategie do badania: generują kandydatów na transakcje bez wiedzy o portfelu i bez zaglądania w przyszłość.

Wspólne zasady (dla każdej strategii):
- decyzja zapada na zamknięciu świecy sygnału, wejście najwcześniej na następnej sesji;
- stop ustalany w chwili decyzji, nigdy bliżej niż minimalna odległość rynku (USA 0,4%, GPW 2%);
- stop sprawdzany przed celem w tej samej świecy (pesymistycznie); luka przez stop → wyjście po otwarciu;
- wyjście „po zamknięciu” (np. zamknięcie pod średnią) wykonuje się na następnym otwarciu;
- jeden sygnał = jeden kandydat; portfel decyduje, czy go weźmie (sloty, gotówka, próg 0,8 R).
Kandydat bez wyjścia (dane się skończyły) ma `exit_day=None` — to pozycja nadal otwarta.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .config import MIN_STOP_PCT
from .indicators import atr, rsi, sma
from .markets import market_of


@dataclass
class Cand:
    strategy: str
    symbol: str
    signal_day: pd.Timestamp          # świeca, na której zamknięciu (albo w trakcie — ORB) zapadła decyzja
    entry_day: pd.Timestamp | None    # None = sygnał oczekujący (wejście na następnej sesji)
    entry: float                      # cena w ramce (skorygowana)
    stop: float
    exit_day: pd.Timestamp | None
    exit: float | None
    exit_at_open: bool                # wyjście po otwarciu (zwalnia miejsce przed wejściami tego dnia)
    reason: str
    scale: float                      # cena notowana / cena w ramce w dniu wejścia
    rank: float                       # wyższy = ważniejszy przy braku miejsca
    params: dict = field(default_factory=dict)


def _grid(**axes) -> list[dict]:
    keys = list(axes)
    return [dict(zip(keys, vals)) for vals in itertools.product(*axes.values())]


def _min_stop(entry: float, stop: float, symbol: str) -> float:
    return min(stop, entry * (1 - MIN_STOP_PCT[market_of(symbol).code]))


class _Arrays:
    def __init__(self, df: pd.DataFrame):
        self.idx = df.index
        self.o = df["open"].to_numpy(float)
        self.h = df["high"].to_numpy(float)
        self.l = df["low"].to_numpy(float)
        self.c = df["close"].to_numpy(float)
        self.v = df["volume"].to_numpy(float)
        self.scale = df["scale"].to_numpy(float) if "scale" in df.columns else np.ones(len(df))
        self.n = len(df)


def _walk(a: _Arrays, i: int, stop: float, *, target: float | None = None, exit_close_below: np.ndarray | None = None,
          exit_close_above: np.ndarray | None = None, max_hold: int | None = None, entry_after_open: bool = False):
    """Symulacja wyjścia od świecy wejścia `i`. Zwraca (indeks wyjścia, cena, po otwarciu?, powód) albo None."""
    j = i
    while j < a.n:
        # 1) stop (w dniu wejścia też — pesymistycznie, nawet gdy wejście było w trakcie sesji)
        if a.l[j] <= stop:
            if j > i and a.o[j] <= stop:
                return j, a.o[j], True, "stop (luka)"
            return j, stop, False, "stop"
        # 2) cel — nie w świecy wejścia po zleceniu stop (kolejność w świecy nieznana)
        if target is not None and a.h[j] >= target and not (j == i and entry_after_open):
            if j > i and a.o[j] >= target:
                return j, a.o[j], True, "cel (luka)"
            return j, target, False, "cel"
        held = j - i + 1
        # 3) warunki na zamknięciu → wyjście na następnym otwarciu
        why = None
        if exit_close_below is not None and a.c[j] < exit_close_below[j]:
            why = "zamknięcie pod średnią"
        elif exit_close_above is not None and a.c[j] > exit_close_above[j]:
            why = "zamknięcie nad średnią"
        elif max_hold is not None and held >= max_hold:
            why = "limit czasu"
        if why:
            if j + 1 < a.n:
                return j + 1, a.o[j + 1], True, why
            return None
        j += 1
    return None


def _cand(name, sym, a: _Arrays, t: int, i: int, entry: float, stop: float, res, rank: float, params: dict) -> Cand:
    if res is None:
        ex_day, ex_px, ex_open, why = None, None, False, "otwarta"
    else:
        k, ex_px, ex_open, why = res
        ex_day = a.idx[k]
    return Cand(name, sym, a.idx[t], a.idx[i], float(entry), float(stop), ex_day,
                None if ex_px is None else float(ex_px), ex_open, why, float(a.scale[i]), float(rank), params)


def _pending(name, sym, a: _Arrays, t: int, ref: float, stop: float, rank: float, params: dict, how: str) -> Cand:
    """Sygnał z ostatniej zakończonej sesji: zlecenie na następną sesję (cena i stop orientacyjne)."""
    return Cand(name, sym, a.idx[t], None, float(ref), float(stop), None, None, False, how, float(a.scale[t]),
                float(rank), params)


# ------------------------------------------------------------------ 1. trend / SEPA, wybicie z bazy

class TrendBreakout:
    key = "trend"
    name = "Trend + wybicie z bazy (SEPA)"
    hold = "tygodnie–miesiące"
    grid = _grid(base=[20, 50], exit_ma=[20, 50], stop_atr=[2.0, 3.5])

    def candidates(self, sym: str, df: pd.DataFrame, p: dict, allowed: np.ndarray,
                   pending: bool = False, bench: pd.Series | None = None) -> list[Cand]:
        from .swing import trend_template_series

        a = _Arrays(df)
        c = df["close"]
        require_rs = bool(p.get("require_rs"))
        tt_min = int(p.get("tt_min", 7))
        tt = trend_template_series(df, bench=bench if require_rs or tt_min >= 8 else None).to_numpy()
        hh = df["high"].rolling(p["base"]).max().shift(1).to_numpy()
        vavg = df["volume"].rolling(50).mean().shift(1).to_numpy()
        atr14 = atr(df, 14).to_numpy()
        ma = sma(c, p["exit_ma"]).to_numpy()
        r126 = (c / c.shift(126) - 1).to_numpy()
        sig = (tt >= tt_min) & (a.c > hh) & (a.v >= 1.3 * vavg) & allowed & np.isfinite(atr14)
        out = []
        for t in np.flatnonzero(sig):
            i = t + 1
            if i >= a.n:                                   # sygnał z ostatniej świecy — wejście dopiero jutro
                if pending:
                    out.append(_pending(self.key, sym, a, t, a.c[t], _min_stop(a.c[t], a.c[t] - p["stop_atr"] * atr14[t], sym),
                                        r126[t], p, "kupno po otwarciu; stop = otwarcie − "
                                        f"{p['stop_atr']}×ATR14"))
                continue
            entry = a.o[i]
            stop = _min_stop(entry, entry - p["stop_atr"] * atr14[t], sym)
            res = _walk(a, i, stop, exit_close_below=ma, max_hold=120)
            out.append(_cand(self.key, sym, a, t, i, entry, stop, res, r126[t], p))
        return out


# ------------------------------------------------------------------ 2. powrót do średniej (RSI 2)

class MeanReversion:
    key = "meanrev"
    name = "Powrót do średniej (RSI(2) nad SMA200)"
    hold = "1–10 dni"
    grid = _grid(rsi_max=[5, 10], max_hold=[5, 10], stop_atr=[2.5, 4.0])

    def candidates(self, sym: str, df: pd.DataFrame, p: dict, allowed: np.ndarray,
                   pending: bool = False, bench: pd.Series | None = None) -> list[Cand]:
        # bench (indeks odniesienia) przyjmowany dla zgodności z run_all; ta strategia go nie używa
        a = _Arrays(df)
        c = df["close"]
        r2 = rsi(c, 2).to_numpy()
        s200 = sma(c, 200).to_numpy()
        s5 = sma(c, 5).to_numpy()
        atr10 = atr(df, 10).to_numpy()
        sig = (a.c > s200) & (r2 < p["rsi_max"]) & allowed & np.isfinite(atr10)
        out = []
        for t in np.flatnonzero(sig):
            i = t + 1
            if i >= a.n:
                if pending:
                    out.append(_pending(self.key, sym, a, t, a.c[t], _min_stop(a.c[t], a.c[t] - p["stop_atr"] * atr10[t], sym),
                                        -r2[t], p, f"kupno po otwarciu; stop = otwarcie − {p['stop_atr']}×ATR10"))
                continue
            entry = a.o[i]
            stop = _min_stop(entry, entry - p["stop_atr"] * atr10[t], sym)
            res = _walk(a, i, stop, exit_close_above=s5, max_hold=p["max_hold"])
            out.append(_cand(self.key, sym, a, t, i, entry, stop, res, -r2[t], p))
        return out


# ------------------------------------------------------------------ 3. swing 2–10 dni: cofnięcie w trendzie

class PullbackSwing:
    key = "pullback"
    name = "Swing 2–10 dni (cofnięcie w trendzie, kupno stop nad szczytem)"
    hold = "2–10 dni"
    grid = _grid(lookback=[3, 5], target_r=[1.5, 3.0], stop_atr=[1.5, 3.0])

    def candidates(self, sym: str, df: pd.DataFrame, p: dict, allowed: np.ndarray,
                   pending: bool = False, bench: pd.Series | None = None) -> list[Cand]:
        # bench (indeks odniesienia) przyjmowany dla zgodności z run_all; ta strategia go nie używa
        a = _Arrays(df)
        c = df["close"]
        s50, s200 = sma(c, 50).to_numpy(), sma(c, 200)
        rising = (s200 > s200.shift(21)).to_numpy()
        s200 = s200.to_numpy()
        low_close = c.rolling(p["lookback"]).min().shift(1).to_numpy()
        atr14 = atr(df, 14).to_numpy()
        r126 = (c / c.shift(126) - 1).to_numpy()
        sig = (a.c > s50) & (s50 > s200) & rising & (a.c < low_close) & allowed & np.isfinite(atr14)
        out = []
        for t in np.flatnonzero(sig):
            i = t + 1
            if i >= a.n:
                if pending:
                    trig = a.h[t] + 0.01 / a.scale[t]
                    out.append(_pending(self.key, sym, a, t, trig, _min_stop(trig, trig - p["stop_atr"] * atr14[t], sym),
                                        r126[t], p, f"kupno stop {trig:.2f} ważne jedną sesję"))
                continue
            trigger = a.h[t] + 0.01 / a.scale[t]
            if a.h[i] < trigger:
                continue                                   # zlecenie kupna stop niewykonane, wygasa
            entry = max(a.o[i], trigger)
            stop = _min_stop(entry, trigger - p["stop_atr"] * atr14[t], sym)
            target = entry + p["target_r"] * (entry - stop)
            res = _walk(a, i, stop, target=target, max_hold=10, entry_after_open=entry > a.o[i])
            out.append(_cand(self.key, sym, a, t, i, entry, stop, res, r126[t], p))
        return out


# ------------------------------------------------------------------ 4. ORB na świecach godzinowych

class OpeningRangeBreakout:
    """Przełamanie zakresu pierwszej godziny (świece 60 min, Yahoo: ok. 2 lata historii).

    Wejście kupnem stop nad szczytem pierwszej godziny, stop pod jej dołkiem (min. odległość rynku),
    cel w R, wyjście na zamknięciu ostatniej świecy sesji. Stop przed celem w tej samej świecy,
    w świecy wejścia cel nie liczony.
    """
    key = "orb"
    name = "ORB — przełamanie pierwszej godziny (intraday)"
    hold = "w ciągu sesji"
    grid = _grid(target_r=[1.5, 3.0], bullish_or=[False, True], trend=[False, True],
                 min_rel_vol=[0.0, 1.2])

    def candidates_intraday(self, sym: str, bars: pd.DataFrame, daily: pd.DataFrame, p: dict,
                            allowed_days: set) -> list[Cand]:
        m = market_of(sym)
        if bars.empty or daily.empty:
            return []
        local = bars.tz_convert(m.tz)
        days = local.index.normalize().tz_localize(None)
        c = daily["close"]
        trend_ok = (c > sma(c, 50)).shift(1)                       # znane przed sesją
        min_rel = float(p.get("min_rel_vol") or 0.0)
        or_vol_hist: list[float] = []
        out = []
        for day, g in local.groupby(days):
            if len(g) < 3:
                continue
            or_vol = float(g["volume"].iloc[0])
            if day not in allowed_days:
                if or_vol > 0:
                    or_vol_hist.append(or_vol)
                continue
            if p["trend"] and not bool(trend_ok.get(day, False)):
                if or_vol > 0:
                    or_vol_hist.append(or_vol)
                continue
            o, h, l, cl = (g[x].to_numpy(float) for x in ("open", "high", "low", "close"))
            if p["bullish_or"] and not cl[0] > o[0]:
                if or_vol > 0:
                    or_vol_hist.append(or_vol)
                continue
            trigger = h[0] + m.tick
            avg_or = (sum(or_vol_hist[-20:]) / len(or_vol_hist[-20:])) if or_vol_hist else 0.0
            # Filtr wolumenu na świecy otwarcia (zamkniętej przed pierwszym możliwym wejściem) wobec średniej
            # świec otwarcia z poprzednich sesji. Wolumen świecy wybicia jest znany dopiero po jej zamknięciu,
            # a wejście następuje w jej trakcie — użycie go byłoby zaglądaniem w przyszłość.
            if min_rel > 0 and avg_or > 0 and or_vol < min_rel * avg_or:
                if or_vol > 0:
                    or_vol_hist.append(or_vol)
                continue
            for j in range(1, len(g) - 1):                         # w ostatniej świecy nie wchodzimy
                if h[j] >= trigger:
                    entry = max(o[j], trigger)
                    stop = _min_stop(entry, l[0] - m.tick, sym)
                    target = entry + p["target_r"] * (entry - stop)
                    ex = None
                    for k in range(j, len(g)):
                        if l[k] <= stop:
                            ex = (k, o[k] if (k > j and o[k] <= stop) else stop, "stop")
                            break
                        if k > j and h[k] >= target:
                            ex = (k, max(o[k], target), "cel")
                            break
                    if ex is None:
                        ex = (len(g) - 1, cl[-1], "koniec sesji")
                    rng = (h[0] - l[0]) / h[0]
                    out.append(Cand(self.key, sym, day, day, float(entry), float(stop), day, float(ex[1]),
                                    False, ex[2], 1.0, -rng, p))
                    break
            if or_vol > 0:
                or_vol_hist.append(or_vol)
        return out


STRATEGIES = {s.key: s for s in (TrendBreakout(), MeanReversion(), PullbackSwing(), OpeningRangeBreakout())}
DAILY = ("trend", "meanrev", "pullback")
