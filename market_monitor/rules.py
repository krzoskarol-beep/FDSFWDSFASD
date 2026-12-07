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
