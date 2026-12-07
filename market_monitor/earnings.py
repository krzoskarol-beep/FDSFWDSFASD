"""Filtr wyników spółek: bez nowych pozycji w dniu publikacji i w poprzedni dzień roboczy.

yfinance 1.8: `Ticker.get_earnings_dates(limit=...)` zwraca ramkę z indeksem „Earnings Date”
albo None, gdy kalendarza nie ma. None oraz pusta ramka oznaczają brak danych — filtr się zamyka.
Pusta lista dat (udana odpowiedź, zero pozycji) nie blokuje; w praktyce Yahoo przy braku tabeli
zwraca None, więc ETF bez kalendarza wyników też jest zablokowany, dopóki nie podasz `--bez-wynikow`.
"""
from __future__ import annotations

from datetime import date, timedelta

import pandas as pd


def previous_weekday(day: date) -> date:
    """Poprzedni dzień roboczy. Poniedziałek cofa do piątku, sobota i niedziela też."""
    cursor = day - timedelta(days=1)
    while cursor.weekday() >= 5:
        cursor -= timedelta(days=1)
    return cursor


def decision(day: date, earnings_days: set[date] | None) -> tuple[bool, str]:
    """Zwraca (zablokowane, komunikat). `None` w datach = brak informacji, filtr zamknięty."""
    if earnings_days is None:
        return True, "brak dat wyników — filtr zamknięty, brak nowych pozycji na kupno"
    for earn in earnings_days:
        if day == earn or day == previous_weekday(earn):
            return True, "dzień wyników lub poprzedni dzień sesyjny — brak nowych pozycji na kupno"
    return False, ""


def dates_from_frame(frame) -> set[date] | None:
    """Daty z ramki yfinance. None, gdy ramki nie da się odczytać (filtr ma się zamknąć)."""
    if frame is None or not isinstance(frame, pd.DataFrame) or frame.empty:
        return None
    stamps: list = []
    if isinstance(frame.index, pd.DatetimeIndex):
        stamps.extend(list(frame.index))
    elif "Earnings Date" in frame.columns:
        parsed = pd.to_datetime(frame["Earnings Date"], errors="coerce")
        stamps.extend(list(parsed))
    else:
        return None
    found: set[date] = set()
    for ts in stamps:
        if ts is None or pd.isna(ts):
            continue
        stamp = pd.Timestamp(ts)
        if pd.isna(stamp):
            continue
        # Dzień ściany zegara ze strefy znacznika (nie przesuwamy na UTC).
        found.add(stamp.date())
    return found or None


def fetch_earnings_dates(symbol: str) -> set[date] | None:
    """Najbliższe i niedawne daty wyników. None = Yahoo nie oddało kalendarza."""
    try:
        import yfinance as yf

        frame = yf.Ticker(symbol).get_earnings_dates(limit=24)
    except Exception:
        return None
    return dates_from_frame(frame)
