# L2_EXECUTION_VALIDATION — realizacja na prawdziwych księgach zleceń (AUDIT V2, etap 2)

Wszystko w trybie PAPER: księgi są pobierane z publicznych, tylko-do-odczytu endpointów
(api.kraken.com, api.exchange.coinbase.com, data-api.binance.vision); żadne zlecenie nie trafia na giełdę.

## Pkt 7. 411 wykonań bez migawki L2 w ostatnim cyklu CI — wyjaśnienie

Artefaktu stanu z CI (run 50808625486, bf7661f) nie dało się pobrać z tej sesji (host magazynu artefaktów
GitHub poza listą dozwolonych). Analiza na bazach z prawdziwych cykli uruchomionych lokalnie na tym samym kodzie
(`quant_lab/audit/scripts/v2_l2_coverage.py`, działa na kopii bazy) daje ten sam obraz i liczbę rzędu 411:

| Baza (prawdziwe dane) | Wykonania | Zweryfikowane L2 | % | Instrument bez księgi | Przed pierwszą migawką | Migawka > 30 min |
|---|---|---|---|---|---|---|
| lab7 (cykle 2026-12-21 03:00–08:00) | 477 | 63 | 13,21% | 271 | 143 | 0 |
| soak (cykle do 12:00) | 522 | 76 | 14,56% | 303 | 143 | 0 |
| stage3 (pierwszy cykl) | 335 | 0 | 0,0% | 192 | 143 | 0 |

Przyczyny (obie w kodzie, nie w danych giełd):
1. **Księgi zbierane tylko dla 5 z 10 instrumentów.** `pipeline.py` wywoływał `l2.collect_books(conn, CRYPTO[:5])`,
   a laboratorium handluje 10 (BTC, ETH, SOL, BNB, XRP, ADA, DOGE, AVAX, LINK, LTC). Wykonania ADA/DOGE/AVAX/
   LINK/LTC nigdy nie miały z czym być porównane: 57–58% wszystkich wykonań.
2. **Historia forward sprzed startu zbierania ksiąg.** Pierwsze wykonania forward pochodzą z 03:00, a pierwsza
   migawka z 07:28. Ksiąg z przeszłości nie da się pobrać — te wykonania pozostają NIEZWERYFIKOWANE (bez
   dosztukowania).

Poprawka (etap 2 AUDIT V2):
- `pipeline.py` zbiera księgi i parametry instrumentów dla wszystkich `TRADABLE`; próbki top-of-book (model
  spreadu) i polecenie `l2` w CLI także dla wszystkich,
- `l2.coverage()` (w każdym cyklu w `summary.l2_crosscheck.coverage`) raportuje: liczbę wykonań, zweryfikowane, %,
  przyczyny braków (`no_book_for_symbol`, `before_first_snapshot`, `gap_over_window`) i podział na instrumenty.

Weryfikacja na żywo, 2026-12-21, wszystkie instrumenty:

```
$ PYTHONPATH=. python -c "from quant_lab import db,l2; from quant_lab.config import TRADABLE; print(l2.collect_books(db.connect('x.sqlite'), list(TRADABLE)))"
czas 16.1 s; migawki OK: 28, błędy: 0
binance: 10/10 instrumentów (200 poziomów),
coinbase: 9/9 (BNB nie jest notowany), kraken: 9/9 (BNB nie jest notowany)
spready: BTC 0,002 bps (Binance, Coinbase), ADA 7,9 bps (Binance) / 2,4 bps (Coinbase), LTC 2,4–4,8 bps
```

Odsetek wykonań zweryfikowanych L2 w kolejnych cyklach pokaże `l2_crosscheck.coverage.verified_pct`.
Wykonania sprzed poprawki zostaną w statystyce jako niezweryfikowane (`before_first_snapshot` albo
`no_book_for_symbol`). Nie zostaną usunięte ani „uzupełnione”.

## Pkt 6. Tryb forward na żywych księgach L2

Moduł `quant_lab/l2_forward.py`. Działa w każdym cyklu (`pipeline.py`, po kroku forward i porównaniu L2).
- **Co:** każde wykonanie modelu strategii głównych (M01–M12) powstałe po włączeniu trybu (`meta
  l2_forward_start_seq`) jest składane w `l2.PaperExchange` na koncie `L2-<strategia>`, w osobnej puli płynności
  (niezależny eksperyment, P0-5).
- **Gdzie:** Binance (najniższa prowizja taker 10 bps; jedyna z 10/10 instrumentów).
- **Kiedy:** na pierwszej prawdziwej księdze zebranej po decyzji (decyzja + opóźnienie). Opóźnienie od decyzji
  do księgi jest zapisywane — to rzeczywisty koszt tego, że cykl widzi decyzję dopiero po zamknięciu świecy.
  Gdy księgi jeszcze nie ma, a okno 2 h trwa, zlecenie czeka (`deferred`); po oknie: odrzucenie
  `no_book_after_latency`.
- **Jak:**
  - bid/ask i VWAP po poziomach (głębokość), prowizja taker,
  - lot / minimalna ilość / minimalna wartość z `instrument_specs` (odrzucenie `below_minimum`),
  - częściowe wykonania (`partially_filled`),
  - ograniczenie gotówką (`insufficient_cash`),
  - płynność już zużyta w puli (`liquidity_consumed`), wyłącznik awaryjny (`emergency_halt`),
  - sprzedaż modelu bez pozycji L2, gdy zakup L2 odrzucono (`no_l2_position`),
  - zmienna płynność: każda decyzja widzi aktualną księgę.
- **Wielkość:** ten sam udział kapitału co w modelu (ilość modelu × kapitał L2 / kapitał modelu). Pełne wyjście
  modelu oznacza sprzedaż całej pozycji L2.
- **Idempotencja:** klucz `l2fwd-<fill_id>`.
- **Bez wstecznego odtwarzania:** wykonania sprzed włączenia nie są lustrzane, bo nie ma ich ksiąg.
- **Raport:** `l2_forward.summary(conn)`. Dla każdej strategii: zlecenia, wykonane, częściowe, odrzucone,
  średnie opóźnienie, prowizje L2, kapitał L2 (wyceniony po mid) i kapitał modelu.

Testy (`quant_lab/tests/test_audit_v2_stage2.py`):
- `test_l2_forward_mirrors_only_new_fills_on_first_book_after_decision` — VWAP po 2 poziomach, prowizja
  10 bps, opóźnienie 900 s, brak odtwarzania historii, idempotencja,
- `test_l2_forward_defers_then_rejects_missing_book_and_records_reasons` — oczekiwanie, potem
  `no_book_after_latency`, potem `no_l2_position`,
- `test_l2_forward_partial_fill_minimum_size_and_emergency_halt` — częściowe wykonanie na płytkiej księdze,
  odrzucenie drugiego zlecenia (płynność zużyta / poniżej minimum), `emergency_halt`.

**Stan wyników:** tryb włącza się przy pierwszym cyklu po wdrożeniu tego commitu; do chwili pisania nie ma
jeszcze ani jednego lustrzanego wykonania. Porównanie MODEL_HIST vs L2_REAL będzie w `FORWARD_PERFORMANCE.md`
dopiero po zebraniu prawdziwych danych. Nie podaję żadnej liczby przed ich zebraniem.

## Pkt 8. Kontrola dostawców danych

Moduł `quant_lab/data_quality.py`, raport w każdym cyklu (`summary.data_quality`, `health:data_quality`).

| Kontrola | Implementacja | Skutek |
|---|---|---|
| świeżość | wiek ostatniej świecy (limit 2 × krok + 15 min) | `stale`/`missing` → problem; wycena STALE blokuje zakupy (istniejące) |
| spójność giełd | rozjazd mid ksiąg L2 różnych giełd (≤ 50 bps) i zamknięcia świecy wobec mediany ksiąg (≤ 150 bps) | `inconsistent`/`bar_book_mismatch` → problem |
| anomalie cen | zły tick (skok > 12 × MAD z powrotem ≥ 70%), skok idiosynkratyczny (rynek < ⅓ skoku), złe OHLC | `anomaly` → problem; ruchy całego rynku tylko w `market_moves`; dane NIE są zmieniane |
| opóźnienia API | p50/p95 z `fetch_log` na dostawcę | raport |
| niekompletne odpowiedzi | `fetch_log.status='incomplete'`, gdy świec < oczekiwanych z zakresu (rynek 24/7) | brak uzupełniany z innego dostawcy (istniejące wyszukiwanie luk) |
| automatyczne przełączanie | istniejące: kolejni dostawcy; zmiana formatu → wyłączenie dostawcy na 1 h, 451/403 → 6 h | — |
| awaria wielu dostawców | incydent `data_outage_all_providers` (high), brak danych zastępczych | wycena STALE blokuje zakupy |

Wynik na prawdziwej bazie (lab7, cykle 2026-12-21):
- status `ok`;
- spójność BTC/ETH/SOL/XRP: rozjazd między giełdami 9,95–10,33 bps;
- BNB: tylko Binance;
- ADA–LTC: `no_books` (baza sprzed poprawki pkt 7);
- 1–2 ruchy rynku na instrument rozpoznane jako ruchy rynku (2026-12-04 22:00: −4,3% BTC, −6,4% ETH, −6,8%
  SOL), a nie błędy danych;
- API: Binance p50 863 ms / p95 20,6 s, Yahoo p50 348 ms / p95 902 ms.

Pierwsza wersja wykrywania anomalii (sam próg 12 × MAD) oznaczała wszystkie 10 instrumentów jako anomalie, choć
były to prawdziwe spadki całego rynku. Poprawione przed commitem: test
`test_freshness_anomalies_and_cross_venue_consistency` sprawdza oba przypadki.

Testy:
- `test_freshness_anomalies_and_cross_venue_consistency`,
- `test_incomplete_response_logged_and_filled_from_other_provider_then_total_outage` (urwana odpowiedź 20 z
  50 świec → uzupełnienie z drugiego dostawcy; awaria obu → incydent, zero danych zastępczych).

## Polecenia

```
python -m pytest -q -p no:cacheprovider quant_lab/tests/test_audit_v2_stage2.py
PYTHONPATH=. python quant_lab/audit/scripts/v2_l2_coverage.py <lab.sqlite>   # pokrycie i przyczyny braków
```
