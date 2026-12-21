# AUDIT_PROGRESS — naprawa i rozbudowa po niezależnym audycie (ocena wyjściowa 7/10)

Tryb: wyłącznie PAPER TRADING. Kod nie zawiera ścieżki do składania prawdziwych zleceń
(`test_no_live_trading_code`). PR: #41, gałąź `claude/jolly-babbage-ct5ogo`.

| Etap | Zakres | Status | Commit | Dowód |
|---|---|---|---|---|
| 1 | 5 krytycznych błędów wykonania i księgowania | ZROBIONE | `760e39e` (CI 50749884094: sukces) | `BUG_REPORT.md`, `TEST_RESULTS.md`, `tests/test_stage1_bugs.py` |
| 2 | Silnik realizacji na księdze L2 | ZROBIONE (z zastrzeżeniem poniżej) | (commit etapu 2) | `l2.py`, `tests/test_l2.py`, `paper-trading/quant-lab/dowody/etap2-l2-na-zywo.md` |
| 3 | Rozbudowa ochrony kapitału | nie rozpoczęty | — | — |
| 4 | Uczenie maszynowe (modele, drift, champion/challenger) | nie rozpoczęty | — | — |
| 5 | Zapobieganie przeuczeniu (PBO, purged CV, Monte Carlo) | nie rozpoczęty | — | — |
| 6 | Źródła informacji | nie rozpoczęty | — | — |
| 7 | Architektura 112 portfeli × 6000 USD | nie rozpoczęty | — | — |
| 8 | Praca 24/7 | nie rozpoczęty | — | — |
| 9 | Dashboard | nie rozpoczęty | — | — |
| 10 | Testy końcowe (≥200, pokrycie ≥85%) | nie rozpoczęty | — | — |

## Dziennik

### 2026-12-21 — etap 1

- Polecenia: `python -m pytest quant_lab/tests/test_stage1_bugs.py -q -rf` (przed i po),
  `python -m pytest quant_lab/tests -q`.
- Wynik: 7 testów odtwarzających błędy nie przechodziło na `1a26ecc`; po poprawkach wszystkie przechodzą;
  pełny zestaw 106 → 107 testów, wszystkie zaliczone.
- Uwaga do audytu: łączny kapitał początkowy w specyfikacji audytu (672 000 USD) to 112 × 6000 USD. Dashboard
  pokazuje 1 110 000 USD, bo sumuje także warianty wycofane przez ewolucję (ich historia zostaje w bazie).
  Do poprawy w etapie 7/9: suma tylko aktywnych portfeli, wycofane osobno.

### 2026-12-21 — etap 2

- Nowy moduł `quant_lab/l2.py`: księgi L2 z Kraken (`/0/public/Depth`), Coinbase (`/products/{id}/book?level=2`),
  Binance (`data-api.binance.vision/api/v3/depth`; `api.binance.com` zwraca HTTP 451 w tym regionie); parametry
  instrumentów (krok ceny, krok ilości, min. ilość, min. wartość zlecenia) z publicznych endpointów giełd;
  przejście po kolejnych poziomach, VWAP, spread, wpływ na rynek; opóźnienie wykonania (pierwsza księga po
  chwili decyzji + opóźnienie, inaczej odrzucenie `no_book_after_latency`); prowizje maker/taker; ID zlecenia,
  ID wykonania (jedno na poziom), klucz idempotencji (UNIQUE); księgowanie w jednej transakcji
  `BEGIN IMMEDIATE`; dziennik tylko do dopisywania (wyzwalacze); `reconcile` odtwarza saldo i pozycje z dziennika.
- Rozdzielenie i oznaczenie jakości danych: `paper_fills`/`paper_orders` = `L2_REAL`; `fills` (model na świecach)
  = `MODEL_HIST` (migracja schematu nr 2, istniejące wiersze dostają etykietę, nic nie jest kasowane);
  `l2_crosscheck` porównuje wykonanie modelu z prawdziwą księgą z ±30 min — bez migawki w oknie wykonanie
  zostaje nieporównane (nie zgadujemy).
- Integracja: cykl godzinowy z `--extras` pobiera księgi L2 co godzinę, parametry instrumentów raz na dobę,
  po kroku forward uruchamia porównanie; polecenie `python -m quant_lab.cli l2 [--paper-test 0.01] [--crosscheck]`.
- Polecenia i wyniki: `python -m pytest quant_lab/tests/test_l2.py -q` → 13 passed; pełny zestaw → 120 passed
  (3 min 42 s); cykl godzinowy na prawdziwych danych (`hourly --extras --no-evolve`, 07:28 UTC): 13/13 ksiąg i
  13/13 specyfikacji OK, migracja do wersji 2, 335 wykonań oznaczonych `MODEL_HIST`.
- **Zastrzeżenie (nierozwiązane w tym etapie):** 112 portfeli nadal księguje się modelem na świecach; księga L2
  służy do realizacji PAPER na żądanie i do porównania kosztów modelu z rzeczywistością. Pierwsze porównanie w
  cyklu 07:28 objęło 0 wykonań (najnowsze wykonania z 05:00 UTC, migawki z 07:28 — poza oknem 30 min); wynik
  porównania po następnym cyklu zostanie dopisany. Darmowych historycznych ksiąg L2 nie ma, więc backtest
  wieloletni pozostaje modelem szacunkowym (`MODEL_HIST`).
