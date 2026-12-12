"""Definicje rynków: strefy czasowe, godziny sesji, waluty i koszty transakcyjne."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class Market:
    code: str
    tz: str
    open: time
    close: time
    currency: str
    tick: float

    def session_bounds(self, day: date) -> tuple[datetime, datetime]:
        """Początek i koniec sesji danego dnia, w UTC."""
        zone = ZoneInfo(self.tz)
        start = datetime.combine(day, self.open, tzinfo=zone)
        end = datetime.combine(day, self.close, tzinfo=zone)
        utc = ZoneInfo("UTC")
        return start.astimezone(utc), end.astimezone(utc)


MARKETS = {
    "US": Market("US", "America/New_York", time(9, 30), time(16, 0), "USD", 0.01),
    "GPW": Market("GPW", "Europe/Warsaw", time(9, 0), time(17, 0), "PLN", 0.01),
}


def market_of(symbol: str) -> Market:
    """Spółki z GPW mają w Yahoo przyrostek .WA, reszta to rynek amerykański."""
    return MARKETS["GPW"] if symbol.upper().endswith(".WA") else MARKETS["US"]


from .config import GPW_COMMISSION, GPW_MIN_COMMISSION, US_COMMISSION, US_SLIPPAGE  # noqa: E402


def commission(market: Market, notional: float, rate: float | None = None,
               minimum: float | None = None) -> float:
    """Prowizja w walucie rynku za jedną stronę transakcji.

    `rate` i `minimum` nadpisują stawki z konfiguracji (badanie wrażliwości GPW).
    Domyślnie zostają 0,39% i minimum 5 zł na GPW oraz 0,1% w USA.
    """
    if market.code == "GPW":
        r = GPW_COMMISSION if rate is None else rate
        floor = GPW_MIN_COMMISSION if minimum is None else minimum
        return max(floor, notional * r)
    r = US_COMMISSION if rate is None else rate
    return notional * r


def slippage(market: Market) -> float:
    return US_SLIPPAGE if market.code == "US" else 0.0
