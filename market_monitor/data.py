"""Pobieranie notowań (Yahoo Finance przez yfinance) i import surowego JSON z Yahoo chart API."""
from __future__ import annotations

import json
import logging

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


def fetch_bars(symbols: list[str], interval: str = "5m", period: str = "1d") -> pd.DataFrame:
    """Świece dla wielu symboli naraz. Zwraca format długi gotowy do zapisania w bazie."""
    import yfinance as yf

    raw = yf.download(
        symbols, period=period, interval=interval, group_by="ticker",
        auto_adjust=False, progress=False, threads=True,
    )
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


def fx_rate(pair: str = "PLN=X") -> float:
    """Kurs USD/PLN (Yahoo: PLN=X). Gdy niedostępny, wartość domyślna 4,12."""
    try:
        import yfinance as yf

        hist = yf.Ticker(pair).history(period="5d", interval="1d")
        return float(hist["Close"].dropna().iloc[-1])
    except Exception:
        return 4.12
