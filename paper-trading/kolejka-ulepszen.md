# Kolejka ulepszeń systemu (praca codzienna, 22:37)

Spisana 8.12.2026 na prośbę Karola: „trenuj codziennie, wprowadzaj zmiany i ulepszenia sam”.

## Co znaczy „trening” w tym systemie

- **Nie** jest to codzienne strojenie parametrów pod ostatnie dane. Strategia dopasowana do historii każdego dnia
  wygląda świetnie w backteście i traci na żywo (przeuczenie). Takiej „nauki” system nie robi.
- Jest to: (1) codzienny pomiar na nowych danych — test forward zamrożonej strategii, (2) badanie nowych hipotez
  z literatury według reguł zapisanych z góry, z poprawką na liczbę prób (Deflated Sharpe, `rejestr-prob.json`),
  (3) poprawki kodu, danych i testów.

## Kolejność pracy każdego wieczoru

1. Błąd znaleziony w cyklu dnia (dane, kod, raport) — najpierw test, potem poprawka.
2. Następna hipoteza z `plan-zawodowy.md` (sekcja 4), najwyżej jedna dziennie, kroki a–d jak w poleceniu niedzielnym.
3. Pierwsza otwarta pozycja z listy poniżej.

## Lista (otwarte)

- [x] B1. (14.12, ba17dc3: `_load_prices` odświeża spółki z portfeli, SPY i PLN=X; 2 testy bez sieci) `trening-rozlicz` bierze ceny tylko z pamięci
      `cache.db` i jej nie odświeża. Spółki spoza 66 śledzonych (np. CTSH, COHR) nie miały świecy z dnia, więc
      zlecenie czekało dzień dłużej; świece SPY/ORCL/NVDA były zapisane w trakcie sesji, więc wycena nie była z
      zamknięcia. Ręcznie: `datastore.update_daily` dla spółek z portfeli, potem rozliczenie. Do zrobienia: test bez
      sieci i odświeżenie spółek z portfeli (i SPY, PLN=X) w `cmd_settle` przed rozliczeniem.
- [x] U1. (15.12: `research.report_markdown` dopisuje Deflated Sharpe z liczbą prób z rejestru, informacyjnie; 2 testy bez sieci; pojawi się przy następnym przeliczeniu `badanie-strategii.md` — nie przeliczałem badania głównego, żeby nie dokładać prób) Deflated Sharpe informacyjnie w raporcie badania głównego (`badanie-strategii.md`) — liczba prób z rejestru.
- [ ] U2. Zapisywać w rejestrze dzienny Sharpe każdej nowej próby, żeby wariancję między próbami liczyć z danych,
      a nie z założenia 1/(T−1).
- [ ] U3. Test forward: czy bieżący wynik mieści się w rozkładzie z badania (np. bootstrap PF i EV dla tej samej liczby
      transakcji) — sygnał wcześniejszy niż sztywny STOP.
- [x] U5a. (13.12: komplet 54 raportów 13F 2013-06 … 2026-09, `tickery.json` + `tickery.md`, badanie → `raport-berkshire-13f.md`, odrzucona) **priorytet Karola 10.12.** Postęp 11.12: zapisane 2013-06-30 … 2018-03-31 (20 kwartałów, top 22–30 pozycji
      po CUSIP; skrypt `paper-trading/wieloryby/wyciag13f.py`); dzienny limit Firecrawl ≈ 100 kredytów = 20 kwartałów;
      12.12: dopisane 2018-06-30 … 2023-03-31 (20 kwartałów, top 22 pozycji SH bez opcji; 100 kredytów). Jest 42 kwartały: 2013-06 … 2023-03 oraz 2026-06 i 2026-09. Zostało 13.12: 2023-06 … 2026-03 (12 kwartałów) + tickery.json + badanie — przypomnienie ustawione. Opis „zapisane N największych” w migawkach poprawiony na faktyczne N. Hipoteza nr 8, krok (c): specyfikacja (58bd1c5) i kod z testami (6bae0c3)
      gotowe. Zostało: (1) pobrać 13F Berkshire (CIK 1067983) za kwartały 2013-06-30 … 2026-03-31 przez Alexandria
      `sec-gov/filings/holdings_13f` (`report_date`, limit 200; po 10 wywołań w jednym `alexandria_library_read`),
      zapisać `kopiowanie13f.snapshot_from_alexandria` → `paper-trading/wieloryby/13f-1067983-<kwartał>.json`;
      (2) zbudować `paper-trading/wieloryby/tickery.json` (CUSIP → ticker) dla top 20 każdego kwartału:
      `wieloryby.match_tickers` z nazwami Yahoo + ręczna kontrola, niejednoznaczne opisane; (3) `python -m market_monitor
      badanie-momentum --spec paper-trading/frozen/strategia-v6-berkshire-13f.yaml --output paper-trading/raport-berkshire-13f.md`;
      (4) [ZBADANA …] w planie, dziennik, commit. Nie zmieniać specyfikacji po zobaczeniu danych.
- [x] U5. (13.12 — zrobione w U5a) Hipoteza nr 8 (13F Berkshire): dane 13F są osiągalne przez Firecrawl Alexandria (`sec-gov/filings/holdings_13f`,
      5 kredytów za kwartał; bez podawania kontaktu Karola). Historia od 2011 = ok. 60 kwartałów = ok. 300 kredytów —
      pobierać partiami, gdy kredyty są dostępne, zapis jak `paper-trading/wieloryby/13f-<cik>-<kwartał>.json`.
      Mapowanie CUSIP → ticker: `wieloryby.match_tickers` + ręczna kontrola niejednoznacznych.
- [ ] U6. Insiderzy: zakupy członków zarządów (SEC Form 4, Alexandria `filings/insider_transactions_list`) jako sekcja
      raportu brokerskiego; po zebraniu historii — hipoteza „klastry zakupów insiderów” (literatura: Lakonishok i Lee
      2001, Cohen, Malloy i Pomorski 2012) ze specyfikacją z góry.
- [ ] U7. Rewizje prognoz analityków (yfinance `eps_trend`, `eps_revisions`) — dzienna migawka dla S&P 500 obok
      `paper-trading/dane/migawki/`; sekcja „prognozy rosną” w raporcie brokerskim.
- [ ] U8. Hipoteza „zmiany rekomendacji analityków”: gdy migawki (`paper-trading/dane/migawki/`, od 10.12.2026) obejmą
      ≥ 6 miesięcy — specyfikacja z góry, badanie z Deflated Sharpe. Wcześniej za mało danych — nie badać.
- [—] U9. (wstrzymane 10.12 — Karol: „Tylko USA!”) Raport brokerski dla GPW (WIG20 + mWIG40): liderzy roku, wycena, kalendarz wyników — źródło Yahoo/Stooq.
- [ ] U10. 13F co kwartał: odświeżyć migawki wielorybów 15–20 lutego, maja, sierpnia i listopada (termin SEC: 45 dni
      po kwartale); sprawdzić, pod jakim CIK składa raporty Pershing Square (stary CIK 1336528 bez 13F za Q2/Q3 2026).
- [ ] U12. Rekomendacje analityków: Yahoo `upgrades_downgrades` 10.12 kończy się na 12.11.2026 (opóźnienie ok. 4 tyg.),
  więc portfel treningowy „podwyzki” na razie nie ma kandydatów. Sprawdzać co tydzień; poszukać świeższego darmowego
  źródła (np. Alexandria, strony domów maklerskich). Historia do badania hipotezy 9 jest kompletna do 12.11.
  11.12: znalezione świeższe źródło — Alexandria `benzinga` / `calendar/ratings` (30 kredytów za wywołanie, do 1000
  wpisów; pola: data i godzina ET, ticker, dom maklerski, ocena przed/po, cel przed/po). Godzina publikacji pozwala
  liczyć wejście bez zaglądania w przyszłość. Plan: od 14.12 (po pobraniu 13F) raz w tygodniu jedno wywołanie
  (~30 kredytów), zapis do tabeli `rekomendacje` z oznaczeniem źródła; parser z testami bez sieci napisać na
  podstawie pierwszej prawdziwej odpowiedzi (przykładu w katalogu Alexandria brak — nie zgadujemy formatu).
  16.12: Yahoo `upgrades_downgrades` znów aktualne (najnowszy wpis 2026-12-16; 12 podwyżek w 7 dni), portfel
  „podwyzki” dostał pierwszego kandydata (WAT). Luka w historii ok. 13.11–9.12 zostaje; sprawdzać dalej co tydzień.
- [ ] U13. (15.12, nowe źródło wiedzy) Historia sprawozdań finansowych spółek USA: Alexandria `sec-gov` /
  `filings/concept` (jedna pozycja XBRL, np. `GrossProfit`, `Revenues`, `Assets`, dla spółki) i `filings/facts_list`
  (wszystkie pozycje, stronami). Dane z SEC companyfacts od ok. 2009 r., każda wartość z datą złożenia raportu
  (`filed`), więc można liczyć wskaźniki tylko z raportów już opublikowanych w dniu decyzji (bez zaglądania w
  przyszłość). Otwiera rodzinę „jakość / fundamenty” (np. rentowność brutto do aktywów), której dotąd nie badaliśmy.
  Koszt: kredyty Firecrawl za wywołanie (sprawdzić cennik przed pobraniem ~500 spółek); zapis do `cache.db` z
  oznaczeniem źródła, parser z testami bez sieci na podstawie pierwszej prawdziwej odpowiedzi.
- [ ] U14. (17.12, nowe źródło wiedzy) Daty posiedzeń FOMC 2011–2026 (planowane, z oznaczeniem dwudniowych i
  nadzwyczajnych) do `cache.db`: Alexandria `federalreserve-gov` / `central-bank-communications/fomc_meetings`
  (kredyty Firecrawl) albo kalendarz federalreserve.gov przez parser `history_lab.fed_rows` (host poza listą
  dozwolonych w kontenerze; działa w GitHub Actions). Potrzebne do hipotezy 17; przyda się też jako kontekst
  dla odprawy (np. „dziś ogłoszenie FOMC”). Daty z harmonogramu znane z góry, więc bez zaglądania w przyszłość.
- [ ] U15. (21.12, zmiana źródła) Skład S&P 500 z fja05680/sp500 ma od 21.12 nowy plik (`S&P 500 Ticker Intervals.csv`)
  i przepisaną historię sprzed 2019 r.: ticker z dnia notowania (np. HWP do 2002, potem HPQ), przywrócone brakujące
  spółki, poprawione daty. Kod już czyta nowy plik. Do zrobienia: (a) zmierzyć wpływ na pokrycie notowań Yahoo w
  latach 2011–2018 (stare tickery mogą nie mieć notowań pod tą nazwą) — liczba spółek bez danych przed i po zmianie;
  (b) jeśli pokrycie spadło, mapa starych tickerów na obecne nazwy Yahoo (tylko dla notowań, skład bez zmian);
  (c) zapisać w raportach nowych badań wersję źródła (commit fja05680). Wcześniejszych badań NIE przeliczamy pod wynik.
- [ ] U16. (24.12, BŁĄD — priorytet 1 na następny wieczór sesyjny) Forward v1 zablokowany przez strażnika
  „Korekta zmienia historyczne wykonania”: Yahoo poprawiło wstecz otwarcie GM z 22.12 (91,98 → 91,75 $; w dzienniku
  wykonań kupno po 92,00 $ z poślizgiem, teraz symulacja daje 91,77 $). Strażnik działa poprawnie — nie wolno go
  luzować ani kasować dziennika. Przyczyna: symulacja forward co wieczór liczy wykonania od nowa na bieżących danych,
  więc każda korekta źródła zmienia „przeszłość”. Propozycja poprawki (do akceptacji Karola, bo dotyczy integralności
  testu forward): zaakceptowane wykonania z dziennika są faktami — przy powtórce symulacja przyjmuje zapisaną cenę
  i ilość wejścia (jak u prawdziwego brokera, gdzie wypełnienie się nie zmienia), stop liczony od zapisanej ceny;
  korekta źródła trafia do dziennika zdarzeń z wielkością zmiany; nowa cena tylko dla przyszłych wykonań. Test bez
  sieci: korekta otwarcia po wykonaniu nie zmienia wykonania ani salda, a zmiana strony/ilości nadal blokuje.
  Diagnostyka bez zapisu: `scratchpad` — skrypt podmienia `forward_ledger.record` na porównanie i przerywa.
- [x] U11. (10.12: `market_monitor/waluta.py`, `paper-trading/wyniki-usd.md`, plan sekcja 1 w USD; nowe badania podają USD w raporcie — w rutynie) Wynik każdego badania także w USD (informacyjnie: CAGR, DD, vs SPY w USD) obok PLN — Karol mieszka w USA.
  Bramka bez zmian. Przy okazji przeliczyć „Uczciwą matematykę” w planie na USD.
- [—] U4. (wstrzymane 10.12 — tylko USA) Kontrola jakości: osobny alert, gdy spółka z listy GPW nie ma notowań dłużej niż 3 sesje.

## Zrobione

- 11.12 (Karol: „rób 1, 4, 3 i 2”): (1) domyślnie rdzeń S&P 500 — plan sekcja 2, odprawa z „Decyzją dnia”
  (rdzeń: trzymaj; satelita: nie handluj bez strategii po bramce); (4) komenda `moje-pozycje` (prawdziwe pozycje
  Karola: wynik USD, stop chandelier 22/3 ATR, wyniki kw., ostrzeżenia; plik lokalny poza gitem — repozytorium jest
  publiczne); (3) hipoteza 7: specyfikacja v8 + kod `spy_zmiennosc.py` (badanie 12.12); (2) nowa hipoteza 11
  „przechył”: specyfikacja v9 + kod `przechyl.py` (badanie 14.12). Bramka hipotez 7 i 11 liczona w PLN i w USD.

- 11.12: hipoteza 9 (podwyżki rekomendacji) zbadana — odrzucona (`raport-podwyzki.md`).

- 10.12: nowe źródła USA (`market_monitor/zrodla.py`, komenda `zrodla`): historia zmian rekomendacji analityków (Yahoo, od 2012, kumulowana w cache.db) i transakcje insiderów (Form 4, ok. 2 lata); raport `paper-trading/broker/zrodla-*.md`; portfele treningowe „podwyzki” i „insiderzy” (reguły v3). Hipotezy 9 i 10 dopisane do planu przed danymi.

- [x] 10.12 Raport brokerski (`raport-brokerski`): wieloryby 13F, liderzy roku, analitycy, jakość, przed wynikami,
      zbieg list; dzienna migawka ocen analityków i fundamentów w `paper-trading/dane/migawki/` (budowa historii).
- [x] 8.12 Rejestr prób + Deflated Sharpe w bramce nowych hipotez (`market_monitor/proby.py`).
- [x] 8.12 Intraday Yahoo przez datę startu (ZAB.WA bez świec 60m).

## Granice (nie do przekroczenia bez Karola)

- Progi bramki i siatki parametrów tylko zaostrzane, nigdy luzowane; nigdy zmieniane po zobaczeniu wyniku.
- Zamrożonych YAML nie edytować, `rehash` tylko dla nowej specyfikacji przed kodem.
- Nic nie włącza handlu: przejście bramki = informacja dla Karola. Tryb live, `resume`, zlecenia — tylko Karol.
- Wszystkie testy muszą przechodzić przed commitem; każda zmiana w dzienniku.
- [ ] U17. (30.12, nowe źródło, do hipotezy 25) Historyczny skład DJIA 2010–2026 z datami zmian — darmowo z Wikipedii
  („Historical components of the Dow Jones Industrial Average”, licencja CC BY-SA), zapis jako
  `paper-trading/dane/djia-sklad.json` z adresem i datą pobrania, test parsera bez sieci. Wikipedia nie jest na liście
  dozwolonych hostów: pobranie przez Firecrawl (scrape) albo prośba do Karola o dodanie hosta.
- [ ] U18. (31.12, nowe źródło, do hipotezy 26) Lista wydzieleń (spin-off) ze spółek S&P 500 w 2011–2026 z datą
  pierwszej sesji normalnego obrotu i tickerem spółki wydzielonej. Darmowe źródła: formularze Form 10-12B w EDGAR
  (www.sec.gov jest na liście dozwolonych hostów; wyszukiwarka pełnotekstowa efts.sec.gov — nie, więc przez Firecrawl
  albo indeksy kwartalne EDGAR `full-index/…/form.idx`, filtr typu 10-12B) + sprawdzenie dat w notowaniach Yahoo.
  Zapis `paper-trading/dane/wydzielenia.json` ze źródłem każdego wiersza, test parsera bez sieci.

