"""Pobieranie notowań (Yahoo Finance przez yfinance) i import surowego JSON z Yahoo chart API."""
from __future__ import annotations

import json
import logging
from datetime import date, timedelta

import pandas as pd

log = logging.getLogger(__name__)


def _to_long(frame: pd.DataFrame, symbol: str, interval: str) -> pd.DataFrame:
    frame = frame.rename(columns=str.lower)
    frame = frame.dropna(subset=["open", "high", "low", "close"])
    if frame.empty:
        return pd.DataFrame()
    idx = frame.index
    idx = idx.tz_localize("UTC") if idx.tz is None else idx.tz_convert("UTC")
    out = pd.DataFrame(
        {
            "symbol": symbol,
            "interval": interval,
            "ts": idx.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "open": frame["open"].astype(float).values,
            "high": frame["high"].astype(float).values,
            "low": frame["low"].astype(float).values,
            "close": frame["close"].astype(float).values,
            "volume": frame["volume"].fillna(0).astype(float).values,
        }
    )
    return out


def fetch_bars(
    symbols: list[str],
    interval: str = "5m",
    period: str = "1d",
    start: str | None = None,
    end: str | None = None,
) -> pd.DataFrame:
    """Świece dla wielu symboli naraz. Zwraca format długi gotowy do zapisania w bazie.

    `start`/`end` (YYYY-MM-DD, koniec wyłączny) zastępują `period` — tak bierzemy okno 5m
    mieszczące się w limicie Yahoo (około 60 dni).
    """
    import yfinance as yf

    kwargs = dict(
        interval=interval, group_by="ticker", auto_adjust=False, progress=False, threads=True,
    )
    if start or end:
        if start:
            kwargs["start"] = start
        if end:
            kwargs["end"] = end
    else:
        kwargs["period"] = period
    raw = yf.download(symbols, **kwargs)
    parts = []
    for sym in symbols:
        try:
            if isinstance(raw.columns, pd.MultiIndex):
                if sym not in raw.columns.get_level_values(0):
                    log.warning("brak danych: %s", sym)
                    continue
                frame = raw[sym]
            else:
                frame = raw
            part = _to_long(frame, sym, interval)
            if not part.empty:
                parts.append(part)
        except Exception as exc:  # pojedynczy symbol nie może zatrzymać całego pobierania
            log.warning("błąd %s: %s", sym, exc)
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


def parse_chart_json(text: str, interval: str | None = None) -> pd.DataFrame:
    """Import odpowiedzi https://query1.finance.yahoo.com/v8/finance/chart/<SYMBOL> (zapasowa ścieżka)."""
    payload = json.loads(text)
    res = payload["chart"]["result"][0]
    meta = res["meta"]
    q = res["indicators"]["quote"][0]
    frame = pd.DataFrame(
        {k: q.get(k) for k in ("open", "high", "low", "close", "volume")},
        index=pd.to_datetime(res["timestamp"], unit="s", utc=True),
    )
    frame = frame[frame["volume"].fillna(0) > 0]  # pomiń punkt „ostatnia transakcja” bez wolumenu
    return _to_long(frame, meta["symbol"], interval or meta.get("dataGranularity", "5m"))


def _close_by_date(hist: pd.DataFrame) -> pd.Series:
    """Zamknięcia indeksowane datą ściany zegara (bez przesuwania na UTC)."""
    if hist is None or hist.empty:
        return pd.Series(dtype=float)
    col = "Close" if "Close" in hist.columns else ("close" if "close" in hist.columns else None)
    if col is None:
        return pd.Series(dtype=float)
    series = hist[col].dropna()
    found: dict[date, float] = {}
    for ts, val in series.items():
        found[pd.Timestamp(ts).date()] = float(val)
    if not found:
        return pd.Series(dtype=float)
    ordered = sorted(found)
    return pd.Series([found[d] for d in ordered], index=ordered)


def fx_on_series(closes: pd.Series | dict, on: date | None = None, max_age_days: int = 5) -> float | None:
    """Kurs z serii dat. `on=None` bierze ostatni. W przeciwnym razie ostatni w dniu `on` lub wcześniej.

    Starszy niż `max_age_days` zwraca None — wolimy powiedzieć, że kursu nie ma, niż wziąć dawny.
    """
    if isinstance(closes, dict):
        items = [(d, float(v)) for d, v in closes.items() if v is not None and pd.notna(v)]
    else:
        if closes is None or len(closes) == 0:
            return None
        items = [(d, float(v)) for d, v in closes.items() if pd.notna(v)]
    items = [(d, v) for d, v in items if v > 0]
    if not items:
        return None
    items.sort(key=lambda item: item[0])
    if on is None:
        return items[-1][1]
    eligible = [(d, v) for d, v in items if d <= on]
    if not eligible:
        return None
    last_day, value = eligible[-1]
    if (on - last_day).days > max_age_days:
        return None
    return value


def fx_rate(pair: str = "PLN=X", on: date | None = None) -> float | None:
    """Kurs USD/PLN (Yahoo: PLN=X). None, gdy notowania nie ma — wołający decyduje o zapasie.

    Z podanym `on` bierzemy zamknięcie tego dnia albo ostatnie wcześniejsze (do 5 dni).
    """
    try:
        import yfinance as yf

        end_day = (on or date.today()) + timedelta(days=1)
        start_day = end_day - timedelta(days=10 if on is None else 12)
        hist = yf.Ticker(pair).history(
            start=start_day.isoformat(), end=end_day.isoformat(), interval="1d",
        )
    except Exception:
        return None
    return fx_on_series(_close_by_date(hist), on)


def fx_series(days: int, pair: str = "PLN=X") -> dict[date, float] | None:
    """Dzienne zamknięcia USD/PLN za ostatnie `days` dni. None, gdy pobranie się nie uda."""
    try:
        import yfinance as yf

        end_day = date.today() + timedelta(days=1)
        start_day = end_day - timedelta(days=max(int(days), 5))
        hist = yf.Ticker(pair).history(
            start=start_day.isoformat(), end=end_day.isoformat(), interval="1d",
        )
    except Exception:
        return None
    series = _close_by_date(hist)
    if series.empty:
        return None
    return {d: float(v) for d, v in series.items()}
