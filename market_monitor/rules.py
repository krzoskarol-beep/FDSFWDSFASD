"""Stałe zasad papierowego tradingu.

Jedno miejsce, żeby wiersz poleceń i backtest liczyły ryzyko tak samo.
"""

RISK_PLN = 100.0
DAILY_LOSS_LIMIT = 200.0
MAX_TRADES_PER_DAY = 2
FILTER_PCT = -1.5          # zmiana indeksu w procentach; handel tylko gdy zmiana jest wyższa
INDEX_FILTER = {"US": "QQQ", "GPW": "WIG20.WA"}
ORDER_TTL_MIN = {"US": 90, "GPW": 120}
CLOSE_BEFORE_MIN = {"US": 15, "GPW": 15}
# Yahoo oddaje świece 5-minutowe za ostatnie 60 dni. Prosimy o 59, żeby nie stanąć na granicy okna.
MAX_INTRADAY_DAYS = 59
FX_FALLBACK = 4.12
BLOCK_SIZE = 20

# Aktywny wariant filtrów sygnału (nazwa z filters.VARIANTS). Wybrany komendą `compare`
# 7.12.2026 (40 spółek, 41 sesji, wybór na pierwszej połowie, sprawdzian na drugiej):
# najlepszy na próbie był „ORB30 rynek+siła” (EV −0,13 R), na sprawdzianie −0,10 R (16 transakcji).
# Żaden wariant nie ma dodatniej wartości oczekiwanej. To test w przód, nie udowodniona przewaga.
ACTIVE_VARIANT = "ORB30 rynek+siła"
# Rynki, na których system otwiera nowe pozycje (decyzja użytkownika z 7.12.2026: tylko USA).
# Pozycje już otwarte na innych rynkach są dalej rozliczane do wyjścia.
ACTIVE_MARKETS = ("US",)

# Wyłącznik bezpieczeństwa: wstrzymuje nowe pozycje, gdy seria wychodzi poza normę.
KILL_DRAWDOWN_PCT = 8.0      # obsunięcie od szczytu salda, w procentach
KILL_LOSING_STREAK = 6       # tyle strat z rzędu
