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


# Koszty symulowane (papierowy trading)
GPW_COMMISSION = 0.0039      # 0,39% wartości transakcji
GPW_MIN_COMMISSION = 5.0     # minimum 5 zł
US_COMMISSION = 0.001        # 0,1% w każdą stronę
US_SLIPPAGE = 0.02           # poślizg w USD na akcję


def commission(market: Market, notional: float) -> float:
    """Prowizja w walucie rynku za jedną stronę transakcji."""
    if market.code == "GPW":
        return max(GPW_MIN_COMMISSION, notional * GPW_COMMISSION)
    return notional * US_COMMISSION


def slippage(market: Market) -> float:
    return US_SLIPPAGE if market.code == "US" else 0.0
