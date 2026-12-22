# SOURCES_AND_INVESTORS — źródła publiczne i ranking śledzonych inwestorów (AUDIT V2 pkt 20–21)

## pkt 20. Źródła publiczne: data zdarzenia ≠ data publikacji ≠ dostępność

Każda obserwacja w `source_obs` ma teraz cztery znaczniki czasu:
- `event_ts` (nowy, AUDIT V2) — kiedy zdarzenie **nastąpiło**;
- `published_ts` — kiedy źródło je opublikowało;
- `available_ts` — od kiedy system mógł je znać;
- `fetched_ts` — kiedy je pobrał.

Decyzje używają wyłącznie `available_ts ≤ t` (`sources.as_of`, `sources.series`). Data zdarzenia służy tylko do
oceny, jak „stara” jest informacja w chwili publikacji. Test `test_event_date_never_makes_information_available_earlier`:
transakcja insidera z 15.12 zgłoszona 18.12 o 22:00 nie jest widoczna ani 16.12, ani sekundę przed pobraniem
zgłoszenia.

- Źródła typu „migawka” (stan rynku, pozycje, podaż stablecoinów, obrót ETF): zdarzenie = publikacja.
- Źródła typu „dokument” (SEC Form 4, 13F): data zdarzenia jest czytana z dokumentu zgłoszenia
  (`index.json` → XML). Form 4: najwcześniejsza `transactionDate`. 13F: `periodOfReport`, czyli koniec kwartału,
  do 45 dni przed zgłoszeniem. **Gdy dokumentu nie da się odczytać, data zdarzenia zostaje pusta — nigdy nie jest
  zastępowana datą publikacji** (`test_unreadable_document_leaves_event_unknown_not_publication`).
- Stare bazy dostają kolumnę przez migrację (`test_event_column_migrates_old_database`).
- `sources.timing_report()` podaje dla każdego źródła liczbę obserwacji, medianę opóźnienia publikacji względem
  zdarzenia, medianę opóźnienia dostępności względem publikacji i udział obserwacji z nieznaną datą zdarzenia.

Stan źródeł z listy audytu (sprawdzone na żywo 2026-12-22 ok. 00:45 UTC):

| Źródło z audytu | Realizacja | Stan |
|---|---|---|
| Hyperliquid (funding, OI, ceny) | `hyperliquid_market` | działa: 705 obserwacji w jednym odczycie, opóźnienie publikacji 0 h |
| duże portfele | `hyperliquid_leaders` (pozycje liderów Hyperliquid) + ranking poniżej | działa; on-chain (Etherscan, Whale Alert) wymaga klucza — `onchain_whales` niedostępne z przyczyną |
| SEC Form 4 / 13F | `sec_form4`, `sec_13f` + data zdarzenia z dokumentu | **wymaga `QUANT_LAB_SEC_UA`** (SEC wymaga nazwy i kontaktu; nie wpisuję danych Karola) — do ustawienia u Karola |
| politycy USA | `us_politicians` | **niedostępne, z przyczyną**: ujawnienia STOCK Act są na efdsearch.senate.gov i disclosures-clerk.house.gov (PDF, opóźnienie do 45 dni), hosty poza tym środowiskiem; agregatory wymagają klucza |
| FED, Treasury, SEC, CFTC, Biały Dom, ECB | `news.py` (oficjalne kanały RSS/JSON) | działa (etap 6 poprzedniego audytu); historia od 2026-12-21, więc w backteście niemierzalna |
| przepływy ETF | `etf_dollar_volume` (obrót, przybliżenie) | działa; prawdziwe kreacje/umorzenia: `etf_creations` niedostępne, z przyczyną |
| funding, OI | Hyperliquid | działa |
| likwidacje | `kraken_liquidations` (nowe) | działa jako **próbka**: Kraken Futures zwraca ostatnie 100 transakcji, czyli okno 106–2308 s na instrument przy odczycie co 10 min. Okno jest zapisywane przy każdej obserwacji, wynik nie jest ekstrapolowany. W pierwszym odczycie 0 likwidacji. |
| stablecoiny | `stablecoin_supply`, `stablecoin_supply_history` | działa: 3310 dni historii, dostępność +24 h po dniu |

## pkt 21. Ranking śledzonych inwestorów — `quant_lab/investor_rank.py`

Hyperliquid, 30 kont z publicznego rankingu (≥ 1 mln USD) o najwyższym PnL miesiąca. Odczyt 2026-12-22 ok.
00:40 UTC. Tylko publiczne, dokumentowane zapytania `info`, z odstępem 1 s i ponowieniem przy limicie zapytań.
Pierwszy odczyt bez odstępu dostał HTTP 429 dla 5 adresów.

Metodyka:
- Obsunięcie i stabilność liczone z historii PnL, nie z wartości konta, żeby wpłaty i wypłaty nie udawały zysków.
- Dźwignia, koncentracja i otwarte pozycje z bieżącego stanu konta.
- Historia transakcji z `userFillsByTime` w oknie [−90 d, −25 h], więc każda oceniana decyzja ma już znany wynik 24 h.
- **Wynik po opóźnieniu kopiowania**: decyzje otwierające (wykonania zgrupowane po monecie, godzinie i kierunku,
  cena VWAP), zwrot 24 h od ceny lidera oraz od ceny po 1 h.

Pierwsza wersja liczyła każde częściowe wykonanie jako osobną transakcję. Dała jednego „kwalifikującego się”
lidera i średnie rzędu +500 bps z ~1500 „transakcji”. Po zgrupowaniu wykonań w decyzje ten wynik znika:
**to był artefakt liczenia, nie przewaga.**

Progi kwalifikacji ustalone z góry: dodatni PnL całości i miesiąca, obsunięcie ≤ 30%, dźwignia ≤ 5,
koncentracja ≤ 0,6, ≥ 30 decyzji z wynikiem, kopia po opóźnieniu > 24 bps (koszt w obie strony).

| # PnL | Adres | PnL miesiąc (mln USD) | PnL całość (mln USD) | Obsunięcie | Stabilność | Dźwignia | Koncentracja | Decyzje z wynikiem | Lider 24 h (bps) | Kopia po 1 h (bps) | Koszt opóźnienia (bps) | Kwalifikacja |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 0xa822a9ce… | 225.50 | -0.00 | 47.0% | 0.51 | 0.00 | 0.00 | 0 | — | — | — | nie: PnL; obsunięcie; za |
| 2 | 0x393d0b87… | 35.58 | 244.59 | — | 0.56 | — | 0.00 | 0 | — | — | — | nie: obsunięcie; dźwignia; za |
| 3 | 0x87f9cd15… | 26.47 | 129.36 | 17.9% | 0.57 | 0.00 | 0.00 | 5 | 102.3 | 3.8 | 98.5 | nie: za |
| 4 | 0x7fdafde5… | 26.28 | 208.33 | — | 0.50 | 7.24 | 0.60 | 0 | — | — | — | nie: obsunięcie; dźwignia; koncentracja; za |
| 5 | 0xdf954bbe… | 15.55 | 49.63 | — | 0.59 | 9.25 | 0.48 | 0 | — | — | — | nie: obsunięcie; dźwignia; za |
| 6 | 0x856c3503… | 15.19 | 58.15 | 17.1% | 0.57 | 7.88 | 0.56 | 84 | 266.9 | 236.3 | 30.6 | nie: dźwignia |
| 7 | 0x218a65e2… | 14.41 | 40.45 | — | 0.57 | 4.04 | 1.00 | 17 | 87.0 | 91.1 | -4.1 | nie: obsunięcie; koncentracja; za |
| 8 | 0x45d26f28… | 13.86 | 116.74 | — | 0.51 | 4.97 | 0.32 | 6 | 847.6 | 701.1 | 146.5 | nie: obsunięcie; za |
| 9 | 0xecb63caa… | 13.63 | 247.32 | — | 0.54 | 2.54 | 0.24 | 0 | — | — | — | nie: obsunięcie; za |
| 10 | 0x875783b1… | 13.24 | 0.00 | 33.6% | 0.55 | — | 0.00 | 0 | — | — | — | nie: PnL; obsunięcie; dźwignia; za |
| 11 | 0x488d2a9b… | 13.08 | 97.93 | 36.5% | 0.51 | — | 0.00 | 0 | — | — | — | nie: obsunięcie; dźwignia; za |
| 12 | 0x519c721d… | 11.06 | 22.01 | 45.2% | 0.65 | 10.39 | 1.00 | 0 | — | — | — | nie: obsunięcie; dźwignia; koncentracja; za |
| 13 | 0x4eb8d907… | 10.39 | 68.12 | 35.9% | 0.56 | — | 0.00 | 0 | — | — | — | nie: obsunięcie; dźwignia; za |
| 14 | 0xc8b52786… | 10.30 | 10.42 | 41.0% | 0.61 | — | 0.00 | 0 | — | — | — | nie: obsunięcie; dźwignia; za |
| 15 | 0x659ddde4… | 10.13 | 64.56 | — | 0.67 | — | 0.00 | 0 | — | — | — | nie: obsunięcie; dźwignia; za |
| 16 | 0x05cafe98… | 10.06 | 64.94 | 43.3% | 0.56 | — | 0.00 | 0 | — | — | — | nie: obsunięcie; dźwignia; za |
| 17 | 0xca4903c2… | 9.63 | 33.01 | — | 0.55 | 3.60 | 0.68 | 19 | 9.3 | -57.4 | 66.7 | nie: obsunięcie; koncentracja; za |
| 18 | 0x0b8aa35c… | 9.28 | 8.99 | 1.7% | 0.47 | 8.29 | 1.00 | 0 | — | — | — | nie: dźwignia; koncentracja; za |
| 19 | 0x9a80d88c… | 8.89 | 6.71 | 37.2% | 0.64 | — | 0.00 | 0 | — | — | — | nie: obsunięcie; dźwignia; za |
| 20 | 0x6910c590… | 8.53 | 9.53 | 46.0% | 0.60 | — | 0.00 | 0 | — | — | — | nie: obsunięcie; dźwignia; za |
| 21 | 0xff4cd382… | 8.01 | 40.04 | 7.4% | 0.56 | 0.00 | 0.00 | 0 | — | — | — | nie: za |
| 22 | 0xe657c2b5… | 8.00 | 6.42 | 57.3% | 0.69 | 6.09 | 1.00 | 0 | — | — | — | nie: obsunięcie; dźwignia; koncentracja; za |
| 23 | 0x85530f0f… | 7.98 | 52.08 | 43.3% | 0.57 | — | 0.00 | 0 | — | — | — | nie: obsunięcie; dźwignia; za |
| 24 | 0xb695651d… | 7.88 | 51.89 | — | 0.51 | 1.59 | 0.57 | 0 | — | — | — | nie: obsunięcie; za |
| 25 | 0x1ab185be… | 7.33 | 2.84 | 36.5% | 0.56 | — | 0.00 | 0 | — | — | — | nie: obsunięcie; dźwignia; za |
| 26 | 0xcf90cfec… | 6.89 | 12.87 | — | 0.45 | 3.49 | 1.00 | 4 | 372.5 | 347.8 | 24.6 | nie: obsunięcie; koncentracja; za |
| 27 | 0xfc27136e… | 6.05 | 49.06 | — | 0.51 | 4.52 | 0.69 | 0 | — | — | — | nie: obsunięcie; koncentracja; za |
| 28 | 0xc926ddba… | 6.03 | 27.38 | 7.3% | 0.59 | 0.36 | 0.73 | 29 | -21.9 | -143.9 | 122.0 | nie: koncentracja; za |
| 29 | 0x7839e2f2… | 5.99 | 30.63 | 14.2% | 0.55 | 0.00 | 0.00 | 1 | -49.4 | -29.6 | -19.8 | nie: za |
| 30 | 0x3258e4e0… | 5.90 | 35.81 | 43.4% | 0.57 | — | 0.00 | 0 | — | — | — | nie: obsunięcie; dźwignia; za |

Wnioski (adresy skrócone; pełne są publiczne w rankingu Hyperliquid):
- **0 z 30 kont kwalifikuje się do kopiowania.** Najczęstsze przyczyny:
  - za mało decyzji z wynikiem: 29 kont;
  - obsunięcie > 30% albo nieznane: 24 konta (u wielu kont nieznane, bo przepływy kapitału uniemożliwiają policzenie);
  - dźwignia > 5 albo nieznana: 18 kont;
  - koncentracja > 0,6: 9 kont.
- **Pozycja nr 1 według PnL** (0xa822a9ce…: +225,5 mln USD w miesiącu) ma PnL całości −500 USD i obsunięcie 47%.
  To przykład, dlaczego ślepe kopiowanie najwyższego PnL jest błędem: miesięczny wynik może pochodzić z
  przepływów lub jednego zakładu.
- **Opóźnienie kopiowania kosztuje.** U 6 z 8 kont z jakąkolwiek oceną kopia po 1 h zarabia mniej niż lider, a
  koszt sięga 146 bps na decyzję. U jedynego konta z ≥ 30 decyzjami (0x856c3503…, 84 decyzje) wynosi 30,6 bps
  przy dźwigni 7,9.
- Istniejący portfel kopiujący liderów Hyperliquid (rodzina `hl_copy`) bierze 20 kont o najwyższym PnL
  miesiąca. **Rekomendacja:** zastąpić ten wybór listą kwalifikującą się z `investor_rank` (dziś pustą, czyli brak
  kopiowania). Nie zmieniam działającej strategii bez decyzji Karola, bo to zmiana logiki portfela w trakcie
  testu forward. Ranking jest zapisywany codziennie (`investor_rank`, tylko do dopisywania), żeby decyzję dało się
  oprzeć na historii, a nie na jednym odczycie.

## Poprawka po niezależnym audycie danych (V2-D1, V2-D2; commit 0d820b7) i ponowny ranking

Audytor danych wykazał dwa błędy metody (odtworzone testami w `test_audit_v2_data_findings.py`):
- **V2-D1, selekcja = ocena.** Liderów wybiera PnL ostatniego miesiąca, a wynik kopii liczono na wykonaniach z 90
  dni, które obejmowały ten sam miesiąc. W symulacji audytora (400 traderów bez umiejętności) top-30 dawał wtedy
  średnio +61 bps, a 24 z 30 przechodziło próg kopii. Teraz kopia jest oceniana tylko na wykonaniach z okna
  [teraz − 120 dni, teraz − 30 dni − 25 h], czyli sprzed okna selekcji. Wykonania spoza okna są odrzucane także
  lokalnie.
- **V2-D2, obsunięcie.** Wspólna baza kapitału dla całej historii: strata 90% przykryta późniejszą wpłatą dawała
  ~2% obsunięcia, a trader, który wypłacił zyski, dostawał „nieznane”. Teraz obsunięcie jest ważone czasem
  (`accountValueHistory` + `pnlHistory`; zwrot kroku = przyrost PnL / wartość konta na początku kroku). Zapasowa
  metoda z samego PnL ma szczyt początkowy 0.

Ponowny ranking na prawdziwych danych (2026-12-22 ~02:30 UTC, 30 kont, 0 błędów API):
- **0 z 30 kwalifikuje się do kopiowania** (bez zmiany).
- Za mało decyzji z wynikiem: 29 kont. Przyczyna to głównie limit API, a nie brak handlu: `userFillsByTime`
  udostępnia tylko ostatnie ~10 000 wykonań, a u aktywnych traderów nie sięgają one 31 dni wstecz. **Uczciwej
  oceny kopii (sprzed okna selekcji) dla większości liderów nie da się dziś zrobić.** To brak danych, nie wynik.
- Obsunięcie znane u 18 kont (wcześniej mniej, bo przepływy uniemożliwiały policzenie); ≤ 30% u 6 z nich.
- Jedyne konto z ≥ 30 decyzjami sprzed okna selekcji (0x856c3503…, 84 decyzje): lider +267 bps / 24 h, kopia po
  1 h +236 bps, koszt opóźnienia 30,6 bps, obsunięcie ważone czasem 17%. **Odpada przez dźwignię 7,8 > 5.**
  To jedna obserwacja; nawet bez dźwigni nie byłaby dowodem umiejętności.
- Pozycja nr 1 według PnL (0xa822a9ce…): obsunięcie ważone czasem 47%, PnL całości −500 USD.

Surowe wyniki: zapis JSON w dzienniku sesji (nie w repozytorium: zawiera pełne adresy). Polecenie jak niżej.

## Testy i polecenia

```
python -m pytest -q -p no:cacheprovider quant_lab/tests/test_audit_v2_stage5.py quant_lab/tests/test_stage6_sources.py
PYTHONPATH=. python -c "from quant_lab import investor_rank as ir, db; import time; r=ir.rank(top=30); ir.store(db.connect('rank.sqlite'), r, int(time.time()))"
```
