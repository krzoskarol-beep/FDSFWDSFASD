"""Konfiguracja systemu w jednym miejscu: koszty, plan wejścia, ryzyko, limity, bramka strategii, tryby.

Wartości wpisane tutaj są jedynym źródłem prawdy. Inne moduły importują je stąd (rules.py zostaje
jako zgodny wstecz alias). Zmiana parametru = zmiana w tym pliku + przejście testów.
"""
from __future__ import annotations

# ---------------------------------------------------------------- koszty (symulacja i plan)
GPW_COMMISSION = 0.0039          # 0,39% wartości transakcji
GPW_MIN_COMMISSION = 5.0         # minimum 5 zł
US_COMMISSION = 0.001            # 0,1% w każdą stronę
US_SLIPPAGE = 0.02               # poślizg w USD na akcję, w każdą stronę
FX_FALLBACK = 4.12               # USD/PLN, gdy brak kursu z dnia wejścia

# ---------------------------------------------------------------- plan wejścia (ORB i każdy plan z celem 1R)
# Minimalna odległość stopu od wejścia. GPW: prowizja 0,39% w każdą stronę, więc stop musi być szeroki.
MIN_STOP_PCT = {"US": 0.004, "GPW": 0.02}
# Zysk netto przy wyjściu całością na 1R (po prowizji i poślizgu obu stron) musi wynosić
# co najmniej tyle ryzyka netto (strata na stopie z kosztami). Inaczej plan jest odrzucany.
MIN_NET_R_AT_1R = 0.8

# ---------------------------------------------------------------- gra jednodniowa (ORB) — limity
RISK_PLN = 100.0                 # ryzyko na transakcję ORB w zł (pełna strata na stopie z kosztami)
DAILY_LOSS_LIMIT = 200.0
MAX_TRADES_PER_DAY = 2
FILTER_PCT = -1.5                # zmiana indeksu w %; nowe pozycje tylko gdy zmiana jest wyższa
INDEX_FILTER = {"US": "QQQ", "GPW": "WIG20.WA"}
ORDER_TTL_MIN = {"US": 90, "GPW": 120}
CLOSE_BEFORE_MIN = {"US": 15, "GPW": 15}
MAX_INTRADAY_DAYS = 59           # Yahoo: świece 5m za ok. 60 dni
BLOCK_SIZE = 20
ACTIVE_VARIANT = "ORB30 rynek+siła"

# Rynki objęte systemem. Nowe zlecenia powstają tylko dla strategii dopuszczonych przez bramkę (research).
ACTIVE_MARKETS = ("US", "GPW")

# Wyłącznik konta ORB
KILL_DRAWDOWN_PCT = 8.0
KILL_LOSING_STREAK = 6
