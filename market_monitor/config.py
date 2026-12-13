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

# ---------------------------------------------------------------- ryzyko portfela (strategie dzienne i badanie)
CAPITAL = 10_000.0               # kapitał papierowy na strategię i rynek, zł
RISK_PCT = 0.0075                # ryzyko na transakcję jako ułamek kapitału (dozwolone 0,005–0,01)
# GPW: minimalna prowizja 5 zł w każdą stronę → próg 0,8 R netto wymaga ryzyka ≥ 90 zł na transakcję
# ((R − 10) / (R + 10) ≥ 0,8). Przy 10 000 zł to 1% — górna granica dozwolonego zakresu.
RISK_PCT_BY_MARKET = {"US": RISK_PCT, "GPW": 0.01}
MAX_POSITIONS = 5                # maks. liczba otwartych pozycji
MAX_SECTOR_POSITIONS = 2         # maks. liczba pozycji w jednym sektorze
DAILY_LOSS_LIMIT_PCT = 2.0       # dzienny limit straty (% kapitału) → brak nowych wejść do końca dnia
WEEKLY_LOSS_LIMIT_PCT = 4.0      # tygodniowy limit straty (% kapitału) → brak nowych wejść do końca tygodnia
MAX_DD_PCT = 15.0                # maks. obsunięcie: wyłącznik przełącza tryb na papierowy

# ---------------------------------------------------------------- badanie strategii i bramka
RESEARCH_START = "2008-01-01"    # początek danych do walk-forward (pierwsze okno sprawdzianu od 2011)
WF_IS_MONTHS = 36                # okno optymalizacji (in-sample)
WF_OOS_MONTHS = 12               # okno sprawdzianu (out-of-sample), przesuwane o tyle samo
WF_IS_MONTHS_INTRADAY = 6        # ORB: świece 60m tylko za ok. 2 lata
WF_OOS_MONTHS_INTRADAY = 3
WF_MIN_IS_TRADES = 30            # mniej transakcji w oknie optymalizacji → parametr nie wybierany
GATE_MIN_TRADES = 100            # bramka: min. liczba transakcji na sprawdzianie
GATE_MIN_PF = 1.3                # bramka: min. profit factor po kosztach
GATE_MAX_DD_PCT = MAX_DD_PCT     # bramka: maks. obsunięcie na sprawdzianie (to samo co wyłącznik)
MC_RUNS = 2000                   # Monte Carlo: losowania kolejności transakcji

# ---------------------------------------------------------------- tryby
MODE_DEFAULT = "paper"           # paper | live; live tylko po spełnieniu warunków (patrz modes.py)
LIVE_MIN_PAPER_DAYS = 30         # min. dni handlu papierowego przed trybem live
LIVE_MAX_DEVIATION_R = 0.30      # maks. różnica średniego R papier vs sprawdzian (w R), żeby uznać zgodność

# Wspólny limit dla aktywnych portfeli dziennych na tym samym rynku.
BOOK_RISK_LIMIT = 0.025
BOOK_CORRELATION_LIMIT = 0.85
BOOK_CORRELATION_DAYS = 60
