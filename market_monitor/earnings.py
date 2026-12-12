"""Filtr wyników spółek z uwzględnieniem pory raportu.

Zasady (dzień D = data raportu w strefie giełdy):
- zawsze blokowany jest poprzedni dzień sesyjny (D−1): pozycja otwarta wtedy wisiałaby przez raport;
- raport PO SESJI (AMC) blokuje też dzień D (pozycja z dnia D też wisiałaby przez noc z raportem);
- raport PRZED SESJĄ (BMO) nie blokuje dnia D — to dzień luki, raport jest już znany;
- pora nieznana (Yahoo podaje północ albo godzinę w trakcie sesji) → ostrożnie jak AMC.

yfinance 1.8: `Ticker.get_earnings_dates(limit=...)` zwraca ramkę z indeksem „Earnings Date”
albo None, gdy kalendarza nie ma. None oraz pusta ramka oznaczają brak danych — filtr się zamyka.
Pusta lista dat (udana odpowiedź, zero pozycji) nie blokuje; w praktyce Yahoo przy braku tabeli
zwraca None, więc ETF bez kalendarza wyników też jest zablokowany, dopóki nie podasz `--bez-wynikow`.
"""
from __future__ import annotations

from datetime import date, time, timedelta

import pandas as pd

BMO, AMC, UNKNOWN = "przed sesją", "po sesji", "pora nieznana"
SESSION = {"US": (time(9, 30), time(16, 0), "America/New_York"), "GPW": (time(9, 0), time(17, 0), "Europe/Warsaw")}


def previous_weekday(day: date) -> date:
    """Poprzedni dzień roboczy. Poniedziałek cofa do piątku, sobota i niedziela też."""
    cursor = day - timedelta(days=1)
    while cursor.weekday() >= 5:
        cursor -= timedelta(days=1)
    return cursor


def timing_of(stamp: pd.Timestamp, market: str = "US") -> str:
    """Pora raportu z godziny znacznika w strefie giełdy."""
    open_t, close_t, tz = SESSION[market]
    if stamp.tzinfo is not None:
        stamp = stamp.tz_convert(tz)
    t = stamp.time()
    if t == time(0, 0):
        return UNKNOWN
    if t < open_t:
        return BMO
    if t >= close_t:
        return AMC
    return UNKNOWN


def decision(day: date, earnings: dict[date, str] | set[date] | None) -> tuple[bool, str]:
    """Zwraca (zablokowane, komunikat). `None` = brak informacji, filtr zamknięty.

    `earnings`: data → pora raportu; zbiór dat (bez pory) traktowany jak pora nieznana.
    """
    if earnings is None:
        return True, "brak dat wyników — filtr zamknięty, brak nowych pozycji na kupno"
    events = earnings if isinstance(earnings, dict) else {d: UNKNOWN for d in earnings}
    for earn, timing in events.items():
        if day == previous_weekday(earn):
            return True, f"dzień przed wynikami ({earn}, {timing}) — brak nowych pozycji na kupno"
        if day == earn and timing != BMO:
            return True, f"dzień wyników ({timing}) — brak nowych pozycji na kupno"
    return False, ""


def dates_from_frame(frame, market: str = "US") -> dict[date, str] | None:
    """Daty i pory raportów z ramki yfinance. None, gdy ramki nie da się odczytać (filtr ma się zamknąć)."""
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
    found: dict[date, str] = {}
    for ts in stamps:
        if ts is None or pd.isna(ts):
            continue
        stamp = pd.Timestamp(ts)
        if pd.isna(stamp):
            continue
        # Dzień ściany zegara ze strefy znacznika (nie przesuwamy na UTC).
        timing = timing_of(stamp, market)
        day = stamp.date()
        # dwa wpisy tego samego dnia: zostaje ostrożniejsza pora (nieznana/po sesji przed „przed sesją”)
        if day not in found or found[day] == BMO:
            found[day] = timing
    return found or None


def fetch_earnings_dates(symbol: str) -> dict[date, str] | None:
    """Najbliższe i niedawne daty wyników z porą raportu. None = Yahoo nie oddało kalendarza."""
    try:
        import yfinance as yf

        frame = yf.Ticker(symbol).get_earnings_dates(limit=24)
    except Exception:
        return None
    return dates_from_frame(frame, "GPW" if symbol.upper().endswith(".WA") else "US")
