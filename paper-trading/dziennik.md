# Dziennik papierowego tradingu

**Kapitał startowy:** 10 000 zł (wirtualne)
**Zasady:** gra jednodniowa · ryzyko maks. 100 zł na pozycję · maks. 200 zł straty dziennie · maks. 2 transakcje dziennie · wszystko zamknięte przed końcem sesji
**Koszty (symulowane):** GPW 0,39% prowizji od wartości transakcji (min. 5 zł) · USA: zakładamy subkonto USD (jednorazowe przewalutowanie już zrobione), prowizja 0,1% w każdą stronę + poślizg 0,02 USD na akcję
**Kto decyduje:** Claude, samodzielnie, na podstawie danych 5-minutowych z Yahoo Finance (przez Alexandria). Decyzje zapisywane z godziną, zanim znany jest wynik.
**Wykonanie (symulacja zleceń):** wejście zleceniem stop powyżej szczytu pierwszych 15 minut. Po wejściu od razu stop-loss i zlecenie z limitem na cel (OCO). Jeśli w tej samej 5-minutowej świecy zostaną dotknięte i stop, i cel, liczymy stop (wariant pesymistyczny). Pozycja zamykana po cenie rynkowej o 21:45.
**Kurs USD/PLN do przeliczeń:** 4,12

---

## Pon. 7.12.2026

### Plan
| # | Spółka | Kierunek | Warunek wejścia | Stop | Cel |
|---|---|---|---|---|---|
| 1 | Atende (ATD) | kupno | wybicie szczytu pierwszych 15–30 min, kurs nad VWAP | dołek pierwszych 15–30 min | 1R / 2R / 16:50 |
| 2 | SentinelOne (S) | kupno | wybicie szczytu pierwszych 15 min, kurs nad 31,89 USD i VWAP | dołek pierwszych 15 min | 1R / 2R / 21:45 |
| 3 | DocuSign (DOCU) | kupno | jak S, ale nad 88,27 USD | dołek pierwszych 15 min | 1R / 2R / 21:45 |
| 4 | Benefit Systems (BFT) | kupno warunkowe | powrót nad VWAP i wyższy dołek | dołek dnia (ok. −100 zł) | piątkowe zamknięcie |

S i DOCU traktujemy jako jedną pozycję: wybieramy silniejszą w pierwszych 15 minutach.
**Nie kupować:** NVDA, AVGO, MOD, BHF, LPP, banki GPW, mikrospółki ±50%.
**Filtr dnia:** QQQ spada o więcej niż 1,5% → brak pozycji na kupno w USA.

### Sesja GPW: przegląd o 14:40 (bez transakcji)
Rano nikt nie podejmował decyzji, więc poranne okazje NIE są liczone. Nie wpisujemy niczego wstecz.
- **Atende (ATD):** otwarcie 5,62 zł, szczyt pierwszych 15 minut 5,78 nigdy nie został przebity. Kurs spadł do 4,68–4,80 zł (ok. −15% od otwarcia, z dużym wolumenem). Warunek wejścia nie wystąpił, więc filtr ochronił przed stratą ✅
- **Benefit (BFT):** dołek 6 320 zł w pierwszych 15 minutach, potem powrót nad VWAP i wyższe dołki, maksimum 6 845. Schemat odbicia zadziałał, ale rano nikt nie decydował, więc nie jest liczony. Wejście o 14:40 (1 akcja, około 6 780 zł) pominięte: koszty ok. 53 zł w obie strony przy ryzyku ok. 100 zł dają zbyt słaby stosunek zysku do ryzyka.

### Sesja USA: dane przed otwarciem (14:40)
- DOCU: piątek O 87,69 / H 93,34 / L 86,21 / C 88,28. Przed otwarciem 89,86 (+1,8%).
- S: piątek O 29,21 / H 32,30 / L 28,65 / C 31,89.
- O 15:46 Claude sprawdza pierwsze 15 minut sesji i QQQ, a potem składa zlecenia albo rezygnuje z handlu.

### Transakcje (wpisujemy na bieżąco)
**Decyzja o 15:47 (14:47 UTC). Dane: Yahoo Finance, świece 5-minutowe**
- Filtr: QQQ −1,23% od piątkowego zamknięcia (654,41 → 646,35), czyli powyżej progu −1,5%. **Handel dozwolony**, ale rynek jest słaby.
- **DOCU:** pierwsze 15 minut H 92,49 / L 88,29, VWAP 90,65, kurs 92,58. Kurs jest nad VWAP (+2,1%) i nad piątkowym zamknięciem (88,28), wolumen wysoki. Szczyt pierwszych 15 minut przebity o 14:46 UTC, kurs atakuje 52-tygodniowe maksimum (93,34). ✅ **Wybrana.**
- **S:** pierwsze 15 minut H 33,13 / L 31,89, VWAP 32,54, kurs 32,45. Kurs jest **pod VWAP**, więc warunek nie jest spełniony ❌. Spółka zostaje tylko jako druga próba.

**Zlecenie 1: DOCU, kupno**
- Wejście: **92,58 USD** (zlecenie stop 92,51 aktywowane, wypełnienie po bieżącym kursie, wariant ostrożny)
- Stop-loss: **90,65** (VWAP; bliżej niż dołek pierwszych 15 minut 88,29). 1R = 1,93 USD
- Liczba akcji: **12** (24 USD / 1,93), wartość ok. 1 111 USD. Ryzyko ok. 23,2 USD ≈ 95 zł
- Cel 1: **94,51** (sprzedaż 6 akcji, potem stop na 92,58) · Cel 2: **96,44** (sprzedaż 6 akcji) · Zamknięcie najpóźniej o 20:45 UTC

**Zlecenie 2 (warunkowe): S, kupno**, tylko jeśli zlecenie 1 skończy się stopem przed 16:00 UTC
- Wejście: zlecenie stop **33,15** · Stop-loss **32,54** (VWAP) · 1R = 0,61 · **39 akcji** (ok. 1 293 USD, ryzyko ok. 23,8 USD)
- Cel 1: 33,76 (połowa) · Cel 2: 34,37 · Zlecenie wygasa o 16:00 UTC

| Godz. wejścia | Spółka | Liczba akcji | Wejście | Stop | Godz. wyjścia | Wyjście | Wynik brutto | Koszty | Wynik netto (zł) | Uwagi |
|---|---|---|---|---|---|---|---|---|---|---|
| 14:47 UTC | DOCU | 12 | 92,60 (z poślizgiem) | 90,65 | 16:00–16:05 UTC | 90,63 (stop) | −23,64 USD | 2,20 USD | **−106,46** | wybicie nie utrzymało się, Nasdaq −1,7% |

**Kontrola o 17:03 (16:03 UTC):** DOCU po 90,83 (maksimum dnia 93,19 o 14:55 UTC, cel 1 nieosiągnięty). Najniższy dołek po wejściu to 90,67, czyli 0,02 nad stopem. Strata niezrealizowana ok. −21 USD (≈ −86 zł). QQQ −1,58%: filtr blokuje nowe pozycje na kupno. Zlecenie 2 (S) wygasło o 16:00 UTC i nie zostało aktywowane. **Decyzja: bez zmian.** Stop zostaje na 90,65, nie przesuwamy go.

**Korekta (17:35):** świeca 16:00–16:05 UTC nie była jeszcze zamknięta podczas kontroli o 16:03. Po jej zamknięciu dołek wyniósł **90,50**, więc **stop zadziałał między 17:00 a 17:05 czasu polskiego**. Wyjście po 90,63 (stop 90,65 minus poślizg). Zlecenie warunkowe na S anulowane, bo stop wypadł dopiero po wygaśnięciu zlecenia (16:00 UTC). Rozliczenie z bazy `market_monitor`: **−106,46 zł netto** (12 × (90,63 − 92,60) USD minus prowizje, kurs 4,12).

### Podsumowanie dnia
- Wynik netto: **−106,46 zł** (1 transakcja, stop)
- Saldo konta: **9 893,54 zł**
- Trafność planu: —, rozpisana niżej („Rozliczenie wieczorne 22:30”)
- Wnioski: rozpisane niżej

**Rozliczenie wieczorne (22:30, 7.12):** `settle` + `report` z bazy: saldo **9 893,54 zł**, brak otwartych pozycji. Zamknięcia dzienne z Yahoo (`fetch … --interval 1d`).

**(A) Transakcje dnia**
- **DOCU (stop): −106,46 zł**, czyli ok. −1,1 R. Planowane ryzyko wynosiło ok. 95 zł, różnicę dały poślizg i prowizje. Wybicie z 92,58 nie utrzymało się: maksimum dnia 93,19 było o 14:55 UTC, stop zadziałał między 16:00 a 16:05 UTC. Zamknięcie dnia to **87,96 USD**. Gdyby trzymać pozycję do 21:45 bez stopu, strata wyniosłaby ok. −56 USD ≈ −230 zł, więc **stop ograniczył stratę mniej więcej o połowę**.
- **S (anulowane):** zlecenie warunkowe wygasło o 16:00 UTC, zanim zadziałał stop DOCU. Gdyby było aktywne od rana, wejście 33,15 nastąpiłoby o 14:50 UTC. Maksimum wyniosło 33,57, cel 1 (33,76) nie został osiągnięty, a o 15:50 UTC kurs spadł do 32,45, poniżej stopu 32,54. Byłaby to **druga strata ok. −100 zł**. Zasada „jedna próba” ochroniła kapitał. Zamknięcie dnia: 32,22 (+1,0% d/d, ale pod poziomem wejścia).

**(B) Trafność planu** (zmiana od piątkowego zamknięcia)
| Pozycja planu | Wynik dnia | Ocena |
|---|---|---|
| ATD: kupno tylko po wybiciu | −13,95% (O→C −15,5%), wybicia nie było | ✅ warunek ochronił |
| BFT: kupno warunkowe na odbiciu | −2,1% d/d, ale od dołka 6 320 do 6 775 (+7%) | ⚪ schemat zadziałał, rano nikt nie decydował, o 14:40 pominięte z powodu kosztów |
| DOCU: kupno po wybiciu | −0,4% d/d, O→C −1,6% | ❌ fałszywe wybicie, strata |
| S: kupno po wybiciu nad VWAP | +1,0% d/d, ale pod 33,15 | ✅ brak wejścia był słuszny |
| Nie kupować NVDA | −5,72% | ✅ |
| Nie kupować AVGO | −2,19% | ✅ |
| Nie kupować banków GPW | PKO +0,2%, PEO +0,1%, MBK +0,2%, ALR −0,3% | ✅ neutralnie: nic nie straciliśmy i nic nie uciekło |
| Nie kupować LPP | +2,79% | ❌ uciekło, ale 1 akcja (33 840 zł) i tak przekracza kapitał 10 000 zł |
| Filtr Nasdaq (QQQ < −1,5% = brak kupna) | QQQ −1,57%, Nasdaq −1,49%, S&P 500 −1,02% | ⚠️ w chwili decyzji było −1,23%, więc handel był dozwolony. Rynek spadał dalej i pociągnął DOCU |
| WIG20 | Yahoo zwróciło zepsutą świecę (O/H/L = 0, C 4 208,02). ETF WIG20TR: +0,5% | ⚠️ błąd danych, ocena niemożliwa |

Bilans listy „nie kupować” i filtrów: 6 trafień, 1 pudło bez znaczenia (LPP i tak za drogie dla konta), 1 nierozstrzygnięty (WIG20). Wejście na kupno okazało się chybione: 1 transakcja, 1 strata.

**Pomyłki (uczciwie)**
1. **Kontrola o 17:03 oceniła niezamkniętą świecę 16:00–16:05 UTC.** Uznała, że stop nie zadziałał i że „dołek 90,67 jest 0,02 nad stopem”. W rzeczywistości świeca zamknęła się z dołkiem 90,50, a stop wypadł. Korekta nastąpiła dopiero o 17:35. Zasada od teraz: oceniamy wyłącznie zamknięte świece. Nowy cykl (`daily.py`) rozlicza wejścia i wyjścia po zamknięciu świecy.
2. **Kupno przy słabnącym Nasdaqu.** Filtr −1,5% jest progiem „na teraz”, a w chwili decyzji QQQ był już −1,23% i spadał. To hipoteza do zbadania (np. QQQ nad VWAP lub nad otwarciem). **Nie zmieniam reguł po jednym dniu.**
3. **Rano na GPW nikt nie podejmował decyzji.** Odbicie BFT przepadło, bo nie mogliśmy go zaliczyć wstecz.
4. **Najważniejsze:** strategia, na której handlowaliśmy (ORB / wybicie z pierwszych 15 minut w USA), w wieczornym badaniu walk-forward **miała ujemną expectancy w każdym oknie uczącym i jest odrzucona przez bramkę**. Dzisiejsza strata jest z tym zgodna. Ta transakcja nie powinna była się odbyć w systemie produkcyjnym. Teraz kod jej nie dopuści.

**(C) Wtorek 8.12: wnioski**
- **Żadna strategia nie jest dopuszczona przez bramkę, więc system mówi „nie handluj”.** Nowych zleceń nie będzie, ani jednodniowych (ORB odrzucony), ani swing (trend USA odrzucony z powodu obsunięcia 26%). Cykle z harmonogramu tylko aktualizują dane i pilnują limitów.
- Kalendarz podwyższonego ryzyka: **Fed w środę 9.12**, **CPI i wyniki Broadcomu w czwartek 10.12**. Nawet gdyby jakaś strategia była dopuszczona, filtr wyników blokuje AVGO w czwartek, a przed Fedem i CPI zmienność rośnie. Spokojny tydzień to dobra pora na badania, nie na handel.
- Do sprawdzenia w badaniu (na danych, nie na wyczucie): filtr rynku dla ORB i swing (QQQ/SPY nad VWAP lub SMA200), dopiero gdy zbierze się więcej danych 5-minutowych. Dane z Yahoo dla WIG20.WA są niewiarygodne, więc dla GPW benchmarkiem zostaje ETF WIG20TR.
- Saldo dnia: **−106,46 zł (−1,06%)**. Limit dzienny 200 zł nie został przekroczony.

**Przegląd 18:47:** brak otwartych pozycji, saldo 9 893,54 zł. QQQ −1,89% → blokada nowych pozycji na kupno w USA, GPW zamknięta. Bez transakcji.

---
Od 7.12 wieczorem dziennik prowadzony jest także w bazie SQLite (`market_monitor/store/market.db`). Komendy: `python -m market_monitor report`.

### 7.12, 19:05 — rozbudowa narzędzi (bez nowych transakcji)

- Przeglądy przesunięte na 10:07, 13:07, 16:07, 19:07, 22:07, bo przy zakresie otwarcia 30 minut sygnał z USA jest gotowy po 16:00.
- Testy monitora uruchamiają się automatycznie na GitHubie (`.github/workflows/market-monitor.yml`).
- Druga strategia, swing na świecach dziennych, testowana od 2016 r. na 62 spółkach.
  - Wariant wybrany na próbie to „trend+wybicie20”: CAGR +15,6% na próbie i +20,5% na sprawdzianie, przy obsunięciu 14,5% i 12,3%.
  - SPY w PLN dał +13,4% i +17,1%.
  - Te same spółki kupione po równo dały jednak +23,1% i +33,4%, przy obsunięciu 33,0% i 18,2%.
  - Wniosek: strategia głównie ogranicza obsunięcia i nie wybiera lepiej niż trzymanie. Lista spółek jest dzisiejsza, więc wszystkie liczby są zawyżone. To nie jest gotowy system do handlu.
- Panel wyników: `paper-trading/panel.html` (komenda `panel`).

### 7.12, 19:15: swing włączony do papierowego handlu, start uczenia się

- **Swing.** Osobna pula 10 000 zł, liczona tym samym silnikiem co backtest (test potwierdza identyczne transakcje).
  - Decyzja działa tylko na sesji, która zaczęła się po jej zapisaniu.
  - Pierwszy przebieg o 19:13: sygnały wybicia na GPW to LPP, CDR, ALE, OPL, PCO i ACP. Kupno na otwarciu 8.12, najwyżej 5 najsilniejszych.
  - LPP nie zmieści się w limicie 25% puli, bo jedna akcja kosztuje 33 840 zł.
  - Sygnały z USA dopiero po zamknięciu sesji w USA, w przebiegu o 22:07.
- **Uczenie (`learn`, w piątki).** Wariant zmienia się tylko przy wyraźnej przewadze, a ryzyko zależy od wyników z handlu na żywo.
  - Pierwsze uczenie: bez zmian.
  - Swing: „trend+wybicie55” był minimalnie lepszy (2,04 wobec 2,01), poniżej progu 1,15×.
  - ORB: „ORB30 rynek+siła” nadal najlepszy, EV +0,02 R na 29 transakcjach z ostatnich ok. 59 dni.
  - Ryzyko w obu pulach pełne, bo za mało transakcji na wnioski.

### 7.12, 19:15: przegląd z 19:07

Gra jednodniowa: brak otwartych zleceń, saldo 9 893,54 zł, wyłącznik w porządku (obsunięcie 1,1%). Swing: sesja GPW jest już rozliczona, nowych świec nie ma. W kolejce na otwarcie 8.12 czeka 6 sygnałów z GPW.

### 7.12, 19:30: prognozy „co kupić” i trzecia pula

- **Model uczony (gradient boosting, 23 cechy)** sprawdzony uczciwie w walk-forward: co miesiąc trening tylko na przeszłości, przerwa 35 dni.
  - 2019–2022: IC +0,043.
  - 2023–2026: IC −0,006, czyli brak trafności.
- **Momentum 12-1:** IC +0,064 i +0,036. Słaby, niepewny statystycznie, ale dodatni sygnał.
- **Uczenie wybrało momentum.** Model może je zastąpić dopiero przy wyraźnej i istotnej przewadze.
- **Ranking z 7.12** (spółki GPW z zamknięcia 7.12, z USA z 4.12): ASB, MU, AMD, CRI, ALE.
  - Pełny ranking zostanie przeliczony o 22:07 po zamknięciu sesji w USA.
  - Wtedy portfel prognoz (osobne 10 000 zł) zapisze piątkę do kupienia na otwarciu 8.12.
- **Każda prognoza jest rozliczana po 20 sesjach.** Trafność na żywo widać w panelu.

### 7.12, 19:40: tylko rynek amerykański

Decyzja użytkownika: nowe pozycje tylko w USA, we wszystkich trzech pulach.

**Swing**
- Sześć zleceń kupna na GPW (LPP, CDR, ALE, OPL, PCO, ACP) anulowane przed otwarciem 8.12. Nic nie zostało kupione.
- Swing w USA na historii (34 spółki i ETF-y), sprawdzian 2023–2026: wariant „trend+wybicie20” dał +13,4% rocznie, przy SPY w PLN +16,9%.
- Inne warianty dały od +5,8% do +12,1%.
- Wniosek: swing w USA nie bije indeksu i działa tylko jako ochrona przed dużym obsunięciem (11% zamiast 22%).

**Uczenie na liście USA**
- Swing zostaje przy „trend+wybicie20”.
- Prognozy zostają przy momentum. Model ma IC +0,05 przy t 1,3, momentum +0,04 przy t 0,8, więc oba są niepewne.
- Gra jednodniowa (ORB) jest wstrzymana: wszystkie warianty na ostatnich ok. 59 dniach dały od −0,30 R do −0,51 R.

**Poprawka błędu w regule uczenia**
- Przy zbyt małej próbie obecnego wariantu reguła przełączała na wariant z gorszym wynikiem: „rynek+siła” −0,33 R zamiast −0,32 R.
- Ten jeden błędny wpis usunąłem, a wariant przywróciłem. Test pilnuje, żeby to się nie powtórzyło.

**Ranking prognoz USA** (zamknięcie 4.12): MU, AMD, CRWD, PANW, FTNT. Pierwsza piątka portfela prognoz zostanie zapisana o 22:07 po sesji.

**Przeglądy:** 13:07, 16:07, 19:07, 22:07. Poranny przegląd GPW usunięty.

### 7.12, wieczór — przebudowa na system produkcyjny (GPW + USA)

**Zmiana zasad.** Użytkownik zażądał systemu, który handluje tylko strategiami z udowodnioną przewagą. Nadrzędna zasada to ochrona kapitału przed zyskiem. Zakres obejmuje znów GPW i USA. Poprzednia decyzja „tylko USA” jest nieaktualna.

**Etap 1, zasady planu:**
- minimalny stop: GPW 2%, USA 0,4%;
- plan odrzucany, gdy zysk netto przy 1R jest mniejszy niż 0,8 R ryzyka netto;
- stop po pierwszym celu nigdy nad ceną sprzedaży połowy;
- filtr wyników uwzględnia porę raportu.

**Etap 2, dane:**
- pamięć SQLite z danymi z Yahoo, kontrola jakości; brak danych oznacza brak handlu;
- Stooq blokuje automaty stroną weryfikacji, więc system traktuje go jako źródło niedostępne;
- zmiana tickerów: SPL.WA → EBP.WA, CCC.WA → MDV.WA.

**Etap 3, badanie.** Walk-forward 2011–2026, z kosztami i historycznym składem S&P 500. **Żadna strategia nie przeszła bramki.**
- Najlepszy był trend w USA: +0,22 R na transakcję, profit factor 1,34, ale obsunięcie 25%. Dał 5% rocznie wobec 15,7% dla SPY w PLN.
- Na GPW przy 10 000 zł żadna transakcja nie przechodzi progu 0,8 R przez minimalną prowizję 5 zł.

**Skutek:**
- ORB, swing i portfel prognoz nie składają nowych zleceń;
- otwartych pozycji brak;
- konto ORB: 9 893,54 zł; swing: 10 000 zł.

**Harmonogram:**
- dni robocze 8:37, 12:37, 14:37, 17:37 i 22:37: `dane` i `cykl`;
- niedziela 18:43: ponowne badanie i raport tygodniowy.

### 7.12, noc — kontrola obsunięcia i prowizja GPW

**Pytanie.** Czy da się ściąć obsunięcie trendu SEPA w USA poniżej 15% bez psucia bramki, i od jakiego kapitału albo prowizji trend na GPW w ogóle ma transakcje.

**USA.** Powtórzenie bazy na świeżych notowaniach: 560 transakcji, PF 1,33, +0,194 R, DD 26,4%, CAGR +4,3% wobec SPY +15,8% i równej wagi +12,6%. Poprzedni zapis (590 transakcji, DD 25,1%, +5,0% wobec SPY +15,7%) różni się danymi, nie regułami. Filtr reżimu (SPY pod SMA200), skalowanie ryzyka przez ATR, węższy limit pozycji w słabym reżimie oraz 8–10 pozycji przy ryzyku 0,5% — osobno i razem — **nie przeszły bramki**. Najbliżej był wybór wariantu na oknie uczącym: PF 1,50, DD 16,8% (limit 15%). Handlu nie włączam.

**GPW.** Przy 10 000 zł zero transakcji przy 0,39%, 0,29% i 0,19% — zostaje minimum 5 zł. Pierwsze transakcje od 12 000 zł, gdy nie ma dodatkowego progu wartości pozycji. Lista to dzisiejsze spółki, więc wynik jest zawyżony. Nie jest to zgoda na handel.

Raport: `paper-trading/kontrola-obsuniecia.md`.

### 7.12, noc — poprawki po audycie kontroli

- `save()` przy wynikach z etykietą (kontrola / wrażliwość) **nie kasuje** już listy dopuszczonych strategii.
- Prowizja przy wyjściu bierze stawkę z dnia wejścia — zmiana wariantu w trakcie pozycji nie przepisuje kosztów.
- Wybór wariantu na oknie uczącym przy remisie wyniku uczenia bierze niższe obsunięcie; handel w oknie wymaga ≥ 30 transakcji jawnie.
- Raport GPW: kolumna „Progi (informacyjnie)” zamiast mylącego „Bramka”; werdykt wypisuje najniższy kapitał z transakcjami per stawka.

### 7.12, noc — elementy z otwartych repo

**Cel.** Wmieszać tylko to, co poprawia wynik albo uczciwość; bramka bez zmian.

**Wzięte.** WIG20 PIT (antekipod-pixel, MIT/CC0); block-bootstrap MC (pomysł july-backtester); RS + Weinstein stage 2 (pomysł stock-screener); filtr wolumenu ORB 1,2× (pomysł trading-orb); pauza po stratach (pomysł freqtrade); koszt złamanej zasady w R (pomysł plainbook); URL Stooq d1/d2 (pystooq).

**Odrzucone.** vectorbt (niejasna licencja); kopiowanie GPL/LGPL/PolyForm; pełna szerokość rynku stock-screener; VIX heatmap.

**Wynik ponownego badania.** Żaden wariant USA nie przeszedł bramki. Najbliżej: pauza po 3 stratach — DD 16,6%, PF 1,56. GPW z WIG20 PIT: nadal 0 transakcji przy 10k zł; pierwsze od 12k. Raport: `paper-trading/raport-podobne-repo.md`.

### 7.12, noc — tarcza DD i nowe strategie

**Pytanie Karola.** Szukać rozwiązania albo innej strategii — DD trendu bez luzowania bramki; sprawdzić momentum/GTAA/mean-rev/core+sat/GPW ETF.

**DD.** Liczbowo DD ≤ 15% przy PF ≥ 1,3 i ≥ 100 tx dały m.in. „pauza + 0,5%” (DD 11,4%, PF 1,38) i „heat 2% + 3 pozycje” (DD 14,5%, PF 1,59). Wybór wariantu tylko na IS nadal odpada (DD 16,3%). Handlu nie włączam — wiele wariantów naraz, brak jednej reguły z góry. Wszystkie przegrywają SPY na CAGR.

**Alternatywy.** GEM: PF 1,29, DD 3,2%, za niski PF. GTAA: PF 1,22, niski DD. ETF MR: EV ≤ 0. GPW ETF przy 10k: 0 tx (min. 5 zł + 0,8 R). Raport: `paper-trading/raport-nowe-strategie.md`.

### 7.12, noc — zamrożenie i test forward

**Decyzja Karola.** „Wybierz optymalnie” → forward na **pauza + 0,5%** (DD 11,4%, 565 tx). Reguły w `paper-trading/frozen/strategia-v1.yaml` (hash). Komendy: `python -m market_monitor.forward run|weekly|status`. Opis: `paper-trading/forward-test.md`. Pierwsze wejścia możliwe od sesji po 2026-12-07.

### 8.12 — przegląd zmian z Cursora (Claude)

Sprawdzone commity 4d36395…7b2aca5. Bramka i progi bez zmian, lista dopuszczonych strategii pusta — to się zgadza. Poprawione błędy:
1. **Forward nie aktualizował notowań spółek** — `forward run` odświeżał tylko SPY i USD/PLN. Od pierwszej nowej sesji liczyłby się na ok. 60 spółkach z listy obserwowanych zamiast na S&P 500 (nieporównywalne z badaniem). Teraz aktualizuje cały obecny skład (505 symboli, ok. 1 min), a sesja liczy się dopiero, gdy ma ją ≥ 90% członków indeksu.
2. **Forward mógł uciąć historię badania** — odświeżanie SPY i USD/PLN ze startem „zamrożenie − 2 lata”: przy zmianie korekty dywidendowej Yahoo seria jest pobierana od nowa od tej daty, a starsze świece kasowane. Kurs USD/PLN 2008–2024 i benchmark SPY zniknęłyby po cichu. Teraz pełna historia.
3. **Filtr wolumenu ORB zaglądał w przyszłość** — decyzję o wejściu podejmował na pełnym wolumenie świecy wybicia, znanym dopiero po jej zamknięciu. Teraz porównuje wolumen świecy otwarcia (zamkniętej przed wejściem) ze średnią z poprzednich sesji. ORB i tak odrzucony; wynik ORB zostanie przeliczony w niedzielnym badaniu.
4. **Pusty `content_hash` wyłączał kontrolę zamrożenia** — teraz brak hasha blokuje uruchomienie; test pilnuje też, że koszty w YAML = koszty silnika.

### 8.12 — strategia v2: momentum S&P 500, profil agresywny (prośba „bardziej ryzykowne”)

Specyfikacja zapisana **przed** badaniem (commit 22b1c98, `frozen/strategia-v2-momentum.yaml`): co miesiąc 10 spółek S&P 500 z najwyższym zwrotem 12-1, tylko gdy SPY > SMA200, ryzyko 2% na pozycję (4× więcej niż v1), bramka agresywna DD ≤ 30% + musi pobić SPY i równą wagę uniwersum.

**Wynik 2011–2026: odrzucona.** 1 363 transakcje, PF 1,09, +0,027 R, obsunięcie 41,3%, CAGR 2,8% wobec SPY 15,8% (PLN) i równej wagi 14,9%. Żaden z 4 wariantów odporności (top 5/20, 6 mies., bez filtra) nie bije SPY (najlepszy 7,8%). Sama strategia przed kosztami i przy pełnym zaangażowaniu: ok. 4,9% rocznie — słabość jest w sygnale, nie w kosztach. 256 zakupów pominiętych: przy 10 000 zł (ok. 1 000 zł na pozycję) jedna akcja drogich spółek przekracza budżet. Raport: `paper-trading/raport-momentum.md`. Handel bez zmian: wyłączony.

### 8.12, noc — tryb „zawodowy”: odprawa rynkowa, plan, hipoteza nr 1

- **Odprawa rynkowa** (`python -m market_monitor odprawa`, raporty w `paper-trading/odprawa/`): reżim indeksów, szerokość S&P 500, sektory, liderzy. Po 7.12: stan **defensywny** — SPY −1,6% pod SMA200, Nasdaq 100 −5,9%, ale 60% spółek S&P 500 nad SMA200 (spadek ciągną największe spółki technologiczne); technologia −10,6 pkt vs rynek w 3 mies., ochrona zdrowia i dobra podstawowe +16–17 pkt (ucieczka w obronę).
- **Plan zawodowy** (`paper-trading/plan-zawodowy.md`): uczciwa matematyka (10 000 zł przy wyniku jak SPY ≈ 107 zł/mies. po Belce; życie z kapitału ≈ 2,2 mln zł), rdzeń w indeksie + satelita tylko z przewagą, kolejka 3 hipotez zapisanych z góry.
- **Hipoteza nr 1 — rotacja sektorowa (v3), odrzucona.** 486 transakcji, PF 1,54, obsunięcie 22,9%, ale CAGR 6,5% wobec SPY 15,8% i równej wagi sektorów 14,4% (PLN). 0/4 wariantów odporności bije SPY. Sama selekcja przed kosztami: 9,3% rocznie wobec 13,5% SPY (USD) w tych samych miesiącach.
- **Poprawka metody (przyznaję błąd):** warianty odporności z inną liczbą spółek nie zmieniały wielkości pozycji (np. „top 5” w v2 trzymał tylko 50% kapitału). Teraz kapitał po równo na `top_n`; oba badania przeliczone — wnioski bez zmian (wariant główny był spójny od początku).

### 8.12 — skille tradingowe z GitHuba (prośba „dodaj najlepsze skile do tradingu”)

Przejrzane: tradermonty/claude-trading-skills (ok. 10 tys. gwiazdek, MIT, ok. 80 skilli), Viprasol-Tech/trading-strategy-review,
friday-james/quant-review, alpacahq/alpaca-skills i kilka mniejszych. Dodane 4 skille (opis i powody odrzuceń: `.claude/skills/THIRD_PARTY.md`):

| Skill | Do czego | Sprawdzenie na naszych danych |
|---|---|---|
| `trading-strategy-review` | lista 16 błędów backtestu (zaglądanie w przyszłość, przetrwanie, wiele prób — Deflated Sharpe, PBO) | sam tekst, bez kodu |
| `backtest-expert` | punktowa ocena wyniku (próba, expectancy, ryzyko, odporność, koszty) | v2: RISK_LIMIT_EXCEEDED (DD 41,3% > 30%); v3: **DEPLOY 83/100** |
| `position-sizer` | wielkość pozycji z ryzyka i stopu | 10 000 zł, ryzyko 5%, stop 15%, limit 34% → 33 akcje po 100 USD, ryzyko 4,95% |
| `data-quality-checker` | błędy dat, skali cen, sum alokacji w raportach | 4 raporty: 0 błędów, 1 fałszywy alarm (S&P 500 vs SPY); polskich dat nie czyta |

**Wniosek z v3:** `backtest-expert` mówi „wdrażaj”, choć v3 przegrywa z samym SPY o ok. 9 pkt proc. rocznie — skill nie porównuje
wyniku z benchmarkiem. Dlatego skille są tylko drugą opinią: decyduje bramka systemu, która v3 słusznie odrzuciła. Handel bez zmian: wyłączony.

### 8.12 — codzienny „trening” i samodzielne ulepszenia (prośba Karola)

„Trening” = codzienny pomiar na nowych danych + badanie nowych hipotez z poprawką na wielokrotne testowanie + poprawki kodu.
**Nie** codzienne strojenie parametrów pod ostatnie dane (to przeuczenie: piękny backtest, strata na żywo).

- **Rejestr prób** (`paper-trading/rejestr-prob.json`): 48 konfiguracji ocenionych dotąd poza oknem uczącym (z raportów).
- **Deflated Sharpe** (`market_monitor/proby.py`, Bailey i López de Prado 2014): prawdopodobieństwo prawdziwej przewagi po
  uwzględnieniu liczby prób. Nowe hipotezy muszą mieć ≥ 0,95 (zapisane w planie przed ich badaniem). Informacyjnie:
  v3 0,37, v2 0,10, a nawet SPY jako 49. próba 0,85 — poprzeczka jest wysoka i rośnie z każdą próbą.
- **Kolejka**: hipotezy 4–7 z literatury dopisane z parametrami z publikacji (niska zmienność, szczyt 52 tyg.,
  odwrócenie tygodniowe, SPY z zarządzaniem zmiennością); `paper-trading/kolejka-ulepszen.md` z pozycjami U1–U4.
- **Harmonogram**: codziennie o 22:37 jedno ulepszenie (błąd → następna hipoteza → pozycja U…), niedziela — przegląd
  tygodnia i uzupełnianie kolejki tylko z literatury. Granice bez zmian: bez luzowania bramki, bez handlu, live i resume.
- Poprawka rano: intraday Yahoo przez datę startu (ZAB.WA bez świec 60m).

### 8.12 — „Trader skill” z GitHuba (Jakeschincariol)

Przejrzane oba repozytoria (trader-skill, day-trader-skill; MIT). Na prośbę Karola („tak, dodaj”):
- **Dodany tylko `trader-timemachine`** — 10 000 symulacji reszty sesji z 5-minutowych świec + ta sama reguła na prawdziwych
  sesjach; sprawdzony na danych autora (TSLA 19.10: 29,4% cel / 25,5% stop, zgodnie z opisem) i na żywych danych Yahoo.
  Reszta paczki (skaner, wejście, ryzyko, zlecenia do Alpaca) celowo nie — omija bramkę; ORB już odrzucony.
- **Hipoteza nr 8: kopiowanie Berkshire Hathaway z 13F** zapisana w planie z parametrami z Martin i Puthenpurackal (2008),
  przed jakimkolwiek wynikiem. Czeka na zgodę Karola: sec.gov jest zablokowany w sieci środowiska, a SEC wymaga
  nagłówka z kontaktem.

### 8.12 (22:37) — codzienne ulepszenie: hipoteza nr 2, przełom miesiąca na SPY

- Specyfikacja `frozen/strategia-v4-przelom-miesiaca.yaml` zapisana i wypchnięta przed kodem (korekta przed wynikiem:
  cały kapitał w oknie zamiast ~40%). Kod `market_monitor/przelom.py`, 8 testów bez sieci; test braku zaglądania
  w przyszłość sprawdzony celowym zepsuciem (wejście dzień później, stop w dniu wejścia) — oba wyłapane.
- Wynik (2011–2026, 191 okien): **odrzucona**. PF 0,78, EV −0,03 R, DD 37%, CAGR −1,9% vs SPY +15,8% w PLN,
  Deflated Sharpe 0,00 przy 49 próbach. Odporność 0/4 wariantów bije SPY.
- Sprawdzenie ręczne: przed kosztami SPY w oknach daje tylko ~+0,16% na okno w USD (+0,07% w PLN), a prowizje zabierają
  ~0,2% na okno. Efekt z literatury (1926–2005) w ostatnich 15 latach prawie zniknął. Handel bez zmian: wyłączony.
- Rejestr prób: 49. Następna w kolejce: hipoteza nr 3 (PEAD) — z zastrzeżeniem krótkiej historii zaskoczeń w Yahoo.

### 9.12 (22:37) — codzienne ulepszenie: hipoteza nr 3, dryf po wynikach (PEAD)

- Specyfikacja `frozen/strategia-v5-pead.yaml` zapisana i wypchnięta przed kodem (a1cace5), kod `market_monitor/pead.py`
  (ee2c41e), 9 testów bez sieci; cztery celowe zepsucia (ATR z dnia reakcji, zawsze ta sama sesja, wejście na zamknięciu,
  stop od dnia po wejściu) — każde wyłapane.
- Dane: raporty kwartalne z Yahoo dla 627/643 spółek, od 1999 r.; test 2011–2026.
- Wynik: **odrzucona**. 1460 transakcji, PF 1,19, EV +0,15 R, DD 25,6%, CAGR +6,8% vs SPY +15,8% i równa waga
  uniwersum +14,9% w PLN, Deflated Sharpe 0,37 przy 50 próbach. Odporność 0/5 wariantów bije SPY.
- Przed kosztami efekt jest (+1,06% na sygnał, 4559 sygnałów), ale za mały, by pobić samo trzymanie indeksu; do tego
  skrzywienie przetrwania działa na korzyść wyniku. Wariant 40 sesji (PF 1,28) tylko informacyjnie — nie strojone.
- Handel bez zmian: wyłączony. Rejestr prób: 50. Następna w kolejce: hipoteza nr 4 z planu.

### 10.12 — raport brokerski i portfele wielorybów (prośba Karola)

- Nowa komenda `python -m market_monitor raport-brokerski` (moduły `raport_brokerski.py`, `wieloryby.py`, 10 testów bez
  sieci, dwa testy braku zaglądania w przyszłość sprawdzone celowym zepsuciem). Sześć list: wieloryby (13F), liderzy
  roku, ulubieńcy analityków, solidne spółki, przed wynikami, zbieg list. **Opis, nie sygnały** — żadna lista nie
  przeszła bramki, handel bez zmian; przy każdej liście wynik dotychczasowych testów (momentum i PEAD odrzucone).
- 13F pobrane z SEC EDGAR przez Firecrawl Alexandria (sec.gov zablokowany w sieci środowiska; Karol nie zgodził się
  na dodanie dataroma.com): Berkshire, Baupost, Akre, Third Point, Duquesne, Appaloosa, Himalaya — Q2 i Q3 2026.
  Pershing Square nie złożył 13F pod dotychczasowym CIK za Q2/Q3 — do sprawdzenia, gdy wrócą kredyty Firecrawl.
- Poprawka po pierwszym uruchomieniu: pusta ramka notowań jednej spółki wywracała raport.

### 10.12 (wieczór) — hipoteza nr 8: kopiowanie Berkshire z 13F (priorytet Karola)

- Karol: „kopiowanie Buffetta najpierw albo innych”. Zaczęte od Berkshire (hipoteza z literatury: Martin
  i Puthenpurackal 2008). Specyfikacja `frozen/strategia-v6-berkshire-13f.yaml` zapisana i wypchnięta przed kodem
  i przed pobraniem historii (58bd1c5). Kod `market_monitor/kopiowanie13f.py`, 7 testów bez sieci; dwie celowe
  mutacje (wejście w dniu przyjęcia raportu, stop dopiero od dnia po wejściu) wyłapane — druga dopiero po dopisaniu
  testu (pierwsza wersja testów jej nie łapała).
- Czeka na dane: historia 13F 2013–2026 (ok. 52 kwartały) przez Firecrawl — kredyty wyczerpane do 11.12 rano.
  „Innych” wielorybów (konsensus kilku funduszy) — dopiero po wyniku Berkshire i jako osobna hipoteza z literatury
  (np. Cohen, Polk i Silli 2010, „Best Ideas”), z nową specyfikacją przed danymi.

### 2026-12-10 22:37 — cykl wieczorny i ulepszenie dnia (U11)

- Dane 65/66 OK (GLD: zła świeca 10.12, odrzucona przez kontrolę jakości). Żadna strategia nie jest dopuszczona —
  brak handlu. Forward v1: 0 transakcji, DD 0,1%, status „kontynuuj”. Portfele treningowe: pierwsze zlecenia jutro 14:37.
- Ulepszenie: U11 — wyniki badań w USD (`wyniki-usd.md`). SPY 2011–2026: +13,3% rocznie w USD (+15,7% w PLN).
  Najlepsza dotąd strategia (PEAD) +4,5% w USD, czyli −8,8 pkt do SPY. Bramka bez zmian (ocena „bije/nie bije SPY”
  nie zależy od waluty). Hipoteza 8 czeka na kredyty Firecrawl (rano), nowej hipotezy dziś nie zaczynam (limit:
  jedna dziennie — v6 zaczęta dziś).

### 2026-12-11 (noc) — hipoteza 8 w toku, hipoteza 9 zbadana

- Hipoteza 8 (Berkshire 13F): pobrane 20 kwartałów (2013-06 … 2018-03); dzienny limit Firecrawl ≈ 100 kredytów,
  więc reszta 12.12 i 13.12 (przypomnienia ustawione), badanie dopiero na komplecie danych.
- Hipoteza 9 (podwyżki rekomendacji, Womack 1996): specyfikacja v7 zamrożona przed kodem (8dff085), kod z testami
  (df2bf89, 3 mutacje wykryte), badanie `raport-podwyzki.md`: **odrzucona**. Netto +10,9% rocznie w PLN / +8,5% w USD
  vs SPY +16,3% / +13,8%; PF 1,28; DD 25,1%; Deflated Sharpe 0,58 przy 51 próbach. Przed kosztami sygnał istnieje
  (+1,51% na transakcję, 58% trafień — zgodnie z literaturą), ale za mały, by przy 10 pozycjach pobić indeks.
  Wariant 63 sesji (+15,9%) zbliża się do SPY — informacyjnie; wybieranie go po wyniku byłoby strojeniem pod dane.
- Portfel treningowy „podwyzki” zostaje jako pomiar na żywo (gdy Yahoo odświeży dane).

## 11.12.2026 rano — „rób 1, 4, 3 i 2”

- Punkt 1: domyślnie rdzeń S&P 500. Z 8 zbadanych strategii żadna nie pobiła SPY, głównie przez czas w gotówce.
  Plan (sekcja 2) i odprawa mówią teraz wprost: rdzeń — trzymaj szeroki fundusz S&P 500; satelita — nie handluj,
  dopóki strategia nie przejdzie bramki. To opis, nie zlecenie.
- Punkt 4: `python -m market_monitor moje-pozycje [dodaj SYMBOL --akcje N --cena P]` — wynik w USD, stop
  chandelier (LeBeau 22/3 ATR), trend, wyniki kwartalne, ostrzeżenia. Plik pozycji lokalny i wyłączony z gita,
  bo repozytorium jest publiczne.
- Punkt 3 (hipoteza 7) i punkt 2 (nowa hipoteza 11, przechył SPY + satelita PEAD/podwyżki): specyfikacje zamrożone
  przed kodem (e13dbc0), kod z testami bez sieci i mutacjami look-ahead (0efdd64, 9184b4c). Badania zgodnie z zasadą
  „najwyżej jedno badanie dziennie” (dziś już była hipoteza 9): hipoteza 7 — 12.12, hipoteza 8 — 13.12,
  hipoteza 11 — 14.12. Próba techniczna na ostatnich miesiącach tylko sprawdziła, że się liczy (bez oglądania wyniku).

## 2026-12-12 — hipoteza 7: SPY z zarządzaniem zmiennością (odrzucona)

- Badanie według zamrożonej specyfikacji v8 (bez zmian po wyniku): udział SPY = min(1; 15% / zmienność 21 sesji),
  rebalans miesięczny, gotówka bez odsetek, 2011–2026.
- W USD: CAGR +11,3% vs SPY +13,3%; maks. obsunięcie 25,4% vs 33,7%; Sharpe 0,84 vs 0,82; Deflated Sharpe 0,85 < 0,95.
  W PLN: +13,6% vs +15,7%, DSR 0,82. Odporność (cel 10%, 20%, okno 63) — 0/3 bije SPY.
- Wniosek: mniejsze obsunięcie (o ok. 8 pkt) kosztuje ok. 2 pkt rocznie, a zysk na jednostkę ryzyka prawie się nie
  zmienia. Gotówka bez odsetek zaniża wynik, ale nawet z odsetkami (średnio 9% kapitału w gotówce) nie zamknie to luki.
  Rdzeń zostaje zwykłym SPY kup i trzymaj. Próba nr 52 w rejestrze.
- 13F Berkshire: 42 kwartały w repo (2013-06 … 2023-03 + 2026-06, 2026-09); reszta 13.12, potem badanie hipotezy 8.

## 2026-12-13 — hipoteza 8: kopiowanie Berkshire z 13F (odrzucona)

- Dane: 54 raporty 13F-HR Berkshire (2013-06-30 … 2026-09-30) z SEC EDGAR przez Firecrawl Alexandria; mapowanie CUSIP →
  ticker ręczne (`wieloryby/tickery.md`): 67 CUSIP, 13 pominiętych (przejęte bez notowań; USG i PARA to dziś inne
  spółki w Yahoo — celowo niezmapowane). W top 10 zabrakło tylko DIRECTV (8 kwartałów) i Activision (5) — gotówka.
- Wynik według zamrożonej v6 (bez zmian po wyniku): w USD +5,3% rocznie vs SPY +13,1% i BRK-B +12,4%; w PLN +7,4% vs
  +15,3%. PF 1,57, DD 25,7%, Sharpe 0,54, Deflated Sharpe 0,38 (próba nr 53). Brutto +2,27% na pozycję na kwartał.
  Odporność (top 5, top 20, wagi wg wartości): 0/3 bije SPY.
- Wniosek: kopiowanie z opóźnieniem 45 dni nie działa po 2013 — spółki z portfela Berkshire (banki, Kraft Heinz,
  IBM, linie lotnicze) były słabsze od indeksu (kup i trzymaj od 08.2013 w USD: KHC −4,8%, AAL −1,7%, USB +6,2%,
  WFC +7,2%, IBM +7,4% rocznie vs SPY +13,3%), a Apple (+26,2%) przy wadze 10% tego nie nadrobił. Nawet samo BRK-B przegrało z SPY.
  Wynik zgodny z tym, że efekt opisany do 2006 r. zniknął po publikacji.
- Uwaga techniczna: „MC DD 95%” w raporcie (5,4%) jest zaniżone, bo losowanie kolejności transakcji nie uwzględnia
  10 pozycji otwartych naraz — miarodajne jest rzeczywiste obsunięcie 25,7%.

## 2026-12-13 — trend wieloaktywowy (kod Karola z PR #19): odrzucony

- Na wyraźne polecenie Karola (PR #19, zadania 5–8) — druga hipoteza tego dnia, wyjątek od zasady „jedno badanie
  dziennie”. Kolejność: specyfikacja `frozen/strategia-v10-trend-wieloaktywowy.yaml` z parametrami z kodu Karola,
  hash i wpis w rejestrze prób, commit i push (69cb77d) → kod badania i testy bez sieci → dopiero potem dane.
- Dane: ETF z Yahoo skorygowane o dywidendy, wspólna historia od 18.11.2004 (GLD); gotówka SHY; kurs PLN=X; ^IRX.
- Wynik (okres bramki 2011–2026, koszt 10 pb na stronę): w USD +4,7% rocznie, maks. obsunięcie 14,8%, Sharpe 0,65.
  Porównania w USD: SPY +13,3% (DD 33,7%), 60/40 +9,0% (DD 21,2%, Sharpe 0,93), równa waga 6 ETF +6,9%, mieszanka
  SPY/SHY 45/55 o tej samej zmienności (dobrana po fakcie) +6,8% przy DD 15,0% i Sharpe 0,92.
  W PLN +6,9% vs SPY +15,7%. Deflated Sharpe 0,46 (próba nr 54). Odporność: 0/8 wariantów bije SPY; koszt 50 pb
  obcina wynik do +3,3% w USD; zmiana horyzontów ±0,5 pkt.
- Kryzysy (okres pełny od 12.2005, USD): 2008 −0,2% vs SPY −54,8% i 60/40 −32,2%; Covid −14,3% vs −33,4%;
  2022 −9,4% vs −24,1% (60/40 −20,7%). Ochrona w kryzysach jest prawdziwa, ale ta sama zmienność kupiona prostą
  mieszanką SPY + krótkie obligacje dała więcej zysku — trend nie dodał wartości ponad zwykłe zmniejszenie udziału akcji.
- Błąd znaleziony przez test przed uruchomieniem: w rozgrzewce (< 252 sesje) sygnał wychodził jako „cała gotówka”
  zamiast braku sygnału — poprawione, symulacja odmawia startu bez pełnej historii.
- Uwaga techniczna: „MC DD 95%” (55,8%) jest zawyżone — losowanie kolejności sumuje wyniki 6 części portfela jak
  kolejne transakcje; miarodajne jest rzeczywiste obsunięcie 19,0% w PLN / 14,8% w USD.

## 2026-12-13 (niedziela) — przegląd tygodnia

- Dane: 66/66 spółek do handlu, 0 błędów, 141 ostrzeżeń jakości. Intraday odświeżone.
- Błąd w kodzie: pełne `badanie` od commitu 0073744 wywracało się (`MeanReversion.candidates()` i
  `PullbackSwing.candidates()` nie przyjmowały `bench`), więc tabela bramki była z 7.12. Dodany test dla każdej
  strategii dziennej z indeksem odniesienia, poprawka, 336 testów zielonych (8c2ab56). Progi i siatki bez zmian.
- Bramka po ponownym badaniu: bez zmian — żadna strategia nie przechodzi. Trend US: PF 1,40, DD 25,6% (limit 15%).
  ORB US pierwszy raz z transakcjami (218, dzięki danym intraday): PF 0,54, expectancy −0,10 R — odrzucona.
  Trend GPW przy 30 000 zł nadal tylko informacyjnie (PF 2,37, DD 14,0%).
- Papier: brak zamkniętych transakcji w tygodniu; dziennik psychologiczny pusty (0 tak / 0 nie).
- Forward v1 (od 8.12): 0 zamkniętych transakcji, wynik −14 zł (otwarte pozycje), DD 0,2% — kontynuuj.
  SPY w tygodniu −3,1% w USD (−1,7% w PLN).
- Odprawa: rynek defensywny (SPY 3,8% pod SMA200, 50% spółek nad SMA200, zmienność 96. percentyl roku);
  najsilniejsze sektory: ochrona zdrowia, dobra podstawowe, dobra zbywalne.
- Hipotezy w tygodniu: nr 1, 2, 3, 7, 8, 9 zbadane i odrzucone (żadna nie bije SPY w PLN, najwyższy Deflated Sharpe
  0,82 — v8). Nr 12 (trend wieloaktywowy, prośba Karola w PR #19) odrzucona, DSR 0,46 — wpis w rejestrze na gałęzi
  PR #19 (próba nr 54). Rejestr po scaleniu PR #19: 54 próby, nic nie przeszło. Niezbadane: 4, 5, 6, 11 (+10 czeka
  na dane) — nowych hipotez nie dopisuję. Następna: nr 11 jutro.

## 2026-12-14 (poniedziałek) — hipoteza 11 (przechył)

- Badanie hipotezy 11 według specyfikacji v9 z 11.12 (bez zmian), na prośbę Karola w ciągu dnia zamiast o 22:37;
  jedyne badanie hipotezy dziś. Raport `raport-przechyl.md`, próba nr 55 w rejestrze.
- Wynik: **odrzucona**. SPY + do 10 spółek po 2% (PEAD i podwyżki): 1847 transakcji, PF 0,86, EV −0,036 R względem
  SPY, trafność 44%. CAGR +13,0% w USD vs SPY +13,8% (w PLN +15,4% vs +16,3%), Sharpe 0,82 vs 0,86, DD 33,3% w USD
  (SPY 33,7%). Deflated Sharpe 0,79 < 0,95. Odporność: 0/4 wariantów bije SPY (1%, 3%, tylko PEAD, tylko podwyżki).
- Wniosek: sygnały PEAD i podwyżek po kosztach przegrywają z samym SPY w tym samym okresie — przechył tylko rozcieńcza
  rdzeń. Zgodne z oczekiwaniem zapisanym z góry. Rejestr: 55 prób, nic nie przeszło. Niezbadane: 4, 5, 6 (+10 czeka
  na dane).
- Wieczór 14.12: dane 66/66, 0 błędów; żadna strategia nie przechodzi bramki — brak zleceń, wyłącznik nieaktywny.
- Forward v1: 0 zamkniętych transakcji, 2 otwarte pozycje (NDAQ, FOX), wynik −21,54 zł (≈ −5 $), DD 0,2% —
  kontynuuj. Pierwsze wykonania w niezmiennym rejestrze od poprawki kursu USD/PLN (PR #22). Za mało danych do
  porównania z badaniem (PF ≈ 1,38, EV ≈ +0,18 R, DD ≈ 11,4%).
- Ulepszenie dnia: błąd B1 — `trening-rozlicz` nie odświeżał cen spółek z portfeli; test, poprawka (ba17dc3),
  463 testy zielone. Badanie hipotezy dziś już było (nr 11), więc bez drugiego.

## 2026-12-15 (wtorek) — hipoteza 4 (niska zmienność)

- Na prośbę Karola („testuj nowe strategie, zostawiaj tylko te, które działają”) badanie hipotezy 4 w ciągu dnia —
  jedyne badanie hipotezy dziś. Specyfikacja v11 zapisana i wypchnięta przed kodem (a4ea326), kod z testami
  (51574e6; test braku zaglądania w przyszłość sprawdzony celowym zepsuciem), raport `raport-niska-zmiennosc.md`.
- Wynik: **odrzucona**. 20 spółek S&P 500 o najniższej zmienności z 252 sesji: 3712 transakcji, PF 1,37, EV +0,043 R,
  ale CAGR +5,8% w USD vs SPY +13,2% (w PLN +8,0% vs +15,6%), też poniżej równej wagi uniwersum. Mniejsze obsunięcie
  (27,5% vs 33,7% w USD), ale Sharpe niższy niż SPY (0,57 vs 0,81). Deflated Sharpe 0,48. Odporność 0/4.
- Zgodnie z uwagą zapisaną z góry: niska zmienność nie dała zysku wyższego niż rynek w latach 2011–2026 (silna hossa
  spółek wzrostowych). Zaangażowanie 81% (mały kapitał, całe akcje) — po przeskalowaniu nadal wyraźnie pod SPY.
- Rejestr: 56 prób, nic nie przeszło. Niezbadane: 5 (bliskość szczytu 52 tyg.), 6 (odwrócenie tygodniowe),
  10 (czeka na dane).


### 2026-12-15 wieczór (rutyna 22:37)

- Dane 66/66, 0 błędów; żadna strategia nie przechodzi bramki — brak zleceń, wyłącznik nieaktywny.
- Trening: wykonane kupna COP, LRCX, META, STX, HOOD po otwarciu 15.12; SPY od startu −2,03% (dziś −1,3%),
  portfele od −0,90% do +0,08% — przewaga nad SPY to nadal głównie gotówka (szczegóły w dzienniku treningu).
- Ulepszenie dnia: badanie hipotezy już dziś było (nr 4), więc pozycja z kolejki — **U1**: raport badania głównego
  (`badanie-strategii.md`) pokazuje informacyjnie Deflated Sharpe z liczbą prób z rejestru; 2 testy bez sieci
  (najpierw czerwone), 471 testów zielonych. Badania głównego nie przeliczałem (pojawi się przy następnym przebiegu).
- Nowa hipoteza: dziś nie dopisuję — zasada planu to najwyżej jedna dziennie, a rano dopisałem trzy (13–15), czyli
  już ponad limit. Zamiast tego nowe źródło wiedzy **U13**: historia sprawozdań z SEC (XBRL companyfacts przez
  Alexandria) z datą złożenia — otwiera niebadaną rodzinę „jakość / fundamenty”.
- Forward v1 (sesja 15.12 zweryfikowana, pokrycie 477/503): 0 zamkniętych transakcji, 2 otwarte (NDAQ −23 zł,
  FOX −5 zł), wynik −28,69 zł (≈ −6,9 $, −0,29%), DD 0,3% — kontynuuj. SPY w tym czasie −4,5% (od zamknięcia 7.12: 721,14 → 688,57 $); 3 sygnały pominięte
  (za mało kapitału na 1 akcję). Nadal za mało danych do porównania z badaniem (PF ≈ 1,38, EV ≈ +0,18 R, DD ≈ 11,4%).

## 2026-12-16 (środa) — hipoteza 5 (bliskość szczytu 52 tyg.)

- Dane 66/66, 0 błędów; żadna strategia nie przechodzi bramki — brak zleceń, wyłącznik nieaktywny.
- Trening: kupna WDAY, NVDA, BAC, WDC, WAT (pierwsza pozycja „podwyzki” — rekomendacje Yahoo znów aktualne), BG;
  SPY od startu −0,95%, portfele od −1,10% (jakosc) do +2,52% (analitycy) — prowadzenie to jedna branża
  (półprzewodniki/pamięci), szczegóły w dzienniku treningu.
- Ulepszenie dnia: badanie hipotezy 5. Specyfikacja v12 wypchnięta przed kodem (6c7f29d), kod `score: high52`
  z testami (6e980ae; test braku zaglądania w przyszłość sprawdzony celowym przesunięciem okna — 2 testy czerwone;
  dane testowe poprawione, bo pierwsza wersja nie odróżniała nowej miary od momentum 12-1), 475 testów zielonych.
- Wynik: **odrzucona**. 1501 transakcji, PF 1,25, EV +0,030 R, DD 22,0%; CAGR w USD +2,4% vs SPY +13,2% (w PLN
  +4,6% vs +15,7%), poniżej równej wagi uniwersum; Sharpe 0,25 vs 0,81, Deflated Sharpe 0,09. Zaangażowanie 66,5%,
  brutto ok. 6,0% w PLN — przegrywa także przed kosztami. Odporność 0/4. Rejestr: 57 prób, nic nie przeszło.
- Nowa hipoteza **16**: premia za rentowność brutto (Novy-Marx 2013), rodzina jakość/fundamenty, dane z SEC przez
  Alexandria (U13). Kolejka niezbadanych: 6, 13, 14, 15, 16 (10 czeka na dane).
- Forward v1 (sesja 16.12 zweryfikowana, pokrycie 486/503): 0 zamkniętych transakcji, 2 otwarte (NDAQ −16 zł,
  FOX −4 zł), wynik −20,03 zł (≈ −4,8 $, −0,20%), DD 0,3% — kontynuuj. SPY od zamknięcia 7.12: −3,5%
  (721,14 → 696,15 $). Nadal za mało danych do porównania z badaniem (PF ≈ 1,38, EV ≈ +0,18 R, DD ≈ 11,4%).

## 2026-12-17 (czwartek) — scalenie PR #34 i dwie poprawki (na prośbę Karola)

- PR #34 scalony do gałęzi bazowej (testy zielone na Linux i Windows).
- **paper-history bez VIX:** gdy Cboe nie opublikowało jeszcze VIX dla zamkniętej sesji, przebieg kończy się
  bez błędu i bez treningu (status w JSON), zapisany model zostaje bez zmian; następny przebieg co godzinę
  spróbuje ponownie. Wcześniej takie przebiegi kończyły się czerwonym błędem. Test bez sieci.
- **laboratorium strategii w rejestrze prób:** 405 reguł wpisane jako jedna pozycja (405 konfiguracji);
  rejestr liczy teraz 462 próby. Deflated Sharpe kolejnych hipotez będzie przez to surowszy — to celowe,
  bo laboratorium też przeszukuje wiele reguł. Raport laboratorium mówi wprost, że „kept” to kandydat do
  bramki, nie strategia do handlu. Testy bez sieci.

### 2026-12-17 wieczór (rutyna 22:37) — hipoteza 6 (odwrócenie krótkoterminowe) i hipoteza 17

- **Hipoteza 6 zbadana — odrzucona** (`raport-odwrocenie-5.md`, specyfikacja `frozen/strategia-v13-odwrocenie-5.yaml`
  zapisana i wysłana przed kodem). 6368 transakcji, PF 1,04, EV +0,009 R, DD 32,0%; w USD CAGR −0,1% vs SPY +13,4%
  (w PLN +2,0% vs +15,8%), Sharpe 0,08 vs 0,82, Deflated Sharpe 0,00 przy 463 próbach. Odporność 0/4.
  Zaangażowanie 65,7%, koszty ok. 17 150 zł (≈ 5,3 pkt rocznie), brutto ok. 7,3% w PLN — też za SPY.
  Kod: `momentum.py` (rebalans tygodniowy, filtr SMA200 spółki, stały czas trzymania), testy bez sieci
  z dwiema mutacjami zaglądania w przyszłość (obie wykryte). Starsze specyfikacje bez zmian.
- **Nowa hipoteza 17:** parzyste tygodnie cyklu FOMC (Cieslak, Morse i Vissing-Jorgensen 2019), rodzina makro /
  polityka pieniężna; SPY w tygodniach 0, 2, 4, 6 cyklu, BIL w pozostałych. Dane: daty FOMC (U14), SPY i BIL z Yahoo.
- Kolejka niezbadanych hipotez: 13, 14, 15, 16, 17 (10 czeka na dane).
- Forward v1 (sesja 17.12 zweryfikowana, pokrycie 463/503 — dokładnie minimum; 40 spółek bez świeżych notowań z
  Yahoo): 0 zamkniętych transakcji, 2 otwarte (NDAQ −15,5 zł, FOX −9,0 zł), wynik −24,46 zł (≈ −5,9 $, −0,24%),
  DD 0,29% — kontynuuj. SPY od zamknięcia 7.12: −0,3% (721,14 → 719,14 $). Za mało danych do porównania z badaniem.

### 2026-12-18 wieczór (rutyna 22:37, piątek) — hipoteza 13 (efekt Halloween) i hipoteza 18

- **Hipoteza 13 zbadana — odrzucona** (`raport-halloween.md`, specyfikacja `frozen/strategia-v14-halloween.yaml`
  zapisana i wysłana przed kodem). W USD CAGR +7,0% vs SPY +13,3% i 50/50 SPY/SHY +7,4% (w PLN +9,3% vs +15,7%),
  DD 33,7%, Sharpe 0,58 vs 0,82, Deflated Sharpe 0,24 przy 464 próbach; 95 transakcji < 100; odporność 0/3.
  Pełny okres od 2003 r.: +6,5% / DD 34,1% vs SPY +10,9% / 55,2% — mniejsze obsunięcie, ale za cenę połowy zysku.
  Kod: `halloween.py`, testy bez sieci z mutacją zaglądania w przyszłość (wykryta).
- **Nowa hipoteza 18:** odkup akcji własnych (net share issues, Fama i French 2008; Pontiff i Woodgate 2008),
  rodzina finanse przedsiębiorstw; raz w roku w czerwcu, dane SEC XBRL (U13).
- Kolejka niezbadanych hipotez: 14, 15, 16, 17, 18 (10 czeka na dane).
- Trening: tygodniowe podsumowanie 14–18.12 w `trening/dziennik.md`.
- Forward v1 (sesja 18.12 zweryfikowana, pokrycie 489/503): 0 zamkniętych transakcji, 2 otwarte pozycje, wynik
  −14,94 zł (≈ −3,6 $, −0,15%; dzień wcześniej −24,46 zł), DD 0,29% — kontynuuj. SPY od zamknięcia 7.12: +0,9%
  (721,14 → 727,39 $). Nadal za mało danych do porównania z badaniem.

## 2026-12-20 (niedziela) — przegląd tygodnia 14–20.12

- Bramka (ponowny walk-forward z nowymi danymi): bez zmian statusu — żadna strategia nie weszła ani nie wypadła;
  nadal żadna nie jest dopuszczona, system nie generuje zleceń. Trend SEPA US osłabł: 524 → 565 transakcji OOS,
  PF 1,40 → 1,31, EV +0,238 → +0,201 R (DD 26,6%). GPW-trend „dopuszczona” tylko w wariancie wrażliwości 30 000 zł
  (informacyjnie, nie do handlu).
- Papier tygodnia: 0 zamkniętych transakcji, 0 zł, zasady tak/nie 0/0. Dane: 66/66 spółek GPW do handlu, 0 błędów,
  141 ostrzeżeń (starsze luki poza oknem kontroli).
- Forward v1 (sesja 18.12, pokrycie 493/503): 0 transakcji, 2 otwarte, −16,73 zł (−0,17%), DD 0,3% vs SPY +2,55% w PLN
  — kontynuuj; stop nie zadziałał. Pierwszy przebieg przerwany blokadą bazy (równolegle z badaniem), drugi poprawny.
- Hipotezy zbadane w tygodniu: 4 (nr 5 v12, 6 v13, 13 v14; nr 4 v11 z 15.12) — wszystkie odrzucone, żadna nie bije SPY
  w PLN, Deflated Sharpe 0,00–0,24. Rejestr: 464 próby (17 wpisów, w tym 405 reguł laboratorium); przeszło 0.
- Niezbadane w sekcji 4: 14, 15, 16, 17, 18 (+10 czeka na dane) — ≥ 3, więc bez nowych hipotez w tym przeglądzie.
- Odprawa 18.12: risk-off, SPY −0,6% od SMA200, 53% spółek nad SMA200, zmienność 96. percentyl; najsilniejsze
  sektory: dobra podstawowe, użyteczność publiczna, ochrona zdrowia.

## 2026-12-21 (poniedziałek) — rutyna 14:37: poprawka składu S&P 500

- **Błąd danych:** plik składu S&P 500 (fja05680/sp500) dostał nową kolumnę `company`; parser sprawdzał nagłówek
  po kolejności kolumn, więc odprawa (i forward) kończyły się błędem „nieoczekiwany format”. Poprawka: nagłówek
  sprawdzany po nazwach kolumn; test bez sieci dla nowego formatu; 525 testów przechodzi. Skład: 503 bieżące spółki.
- Odprawa, raport brokerski, nowe źródła, trening (7 zleceń papierowych na otwarcie), cykl — bez handlu.

### 2026-12-21 wieczór (rutyna 22:37) — druga zmiana źródła składu S&P 500, hipoteza 19

- **Ulepszenie dnia = błąd znaleziony dziś (pozycja 1 kolejki), więc bez badania hipotezy:** po południu fja05680/sp500
  przemianował plik składu (`S&P 500 Ticker Intervals.csv`; stary adres 404, forward przerwany) i przepisał historię
  sprzed 2019 r. na tickery z dnia notowania. Adres zmieniony, test bez sieci, 526 testów przechodzi; U15 w kolejce
  (wpływ na pokrycie notowań 2011–2018, wersja źródła w raportach).
- **Nowa hipoteza 19:** rotacja wartość/wzrost sygnałem VIX (Copeland i Copeland 1999), rodzina opcje / zmienność
  implikowana; ETF IWD/IWF, zawsze pełna ekspozycja. Kolejka niezbadanych: 14, 15, 16, 17, 18, 19 (10 czeka na dane).
- Forward v1 (sesja 21.12 zweryfikowana, pokrycie 492/503): 0 transakcji, 2 otwarte, −5,93 zł (≈ −1,4 $, −0,06%),
  DD 0,29% — kontynuuj. SPY od zamknięcia 7.12: +1,4% (721,14 → 731,48 $).
- Trening: SPY od startu +4,4%; nad SPY tylko analitycy (+5,3%) i insiderzy (+4,9%); 0 zamkniętych transakcji.

## 2026-12-22 (wtorek) — rutyna 14:37

- Odprawa, raport brokerski, nowe źródła, trening (zlecenia papierowe na otwarcie), cykl — bez handlu.
- **Błąd danych do poprawy wieczorem:** `zrodla` — Yahoo zwracało 401 „Invalid Crumb” (691 błędów yfinance), a
  licznik pokazał 503 pobrane i 0 nieudanych: yfinance przy błędzie oddaje pustą tabelę, którą liczymy jak sukces.
  Raport opiera się dziś głównie na historii z pamięci (świeże zmiany rekomendacji i Form 4 mogą brakować).

### 2026-12-22 wieczór (rutyna 22:37) — poprawka `zrodla`, hipoteza 20

- **Ulepszenie dnia = błąd znaleziony dziś, bez badania hipotezy:** `zrodla` liczy teraz błąd zalogowany przez
  yfinance (401/„Invalid Crumb”) jako nieudaną próbę (do 3 prób); spółka bez udanego pobrania nie jest oznaczana jako
  świeża, więc kolejny przebieg ponowi pobranie, a licznik „nieudane” pokazuje prawdę. Test bez sieci; 527 testów.
- **Nowa hipoteza 20:** odbicie po usunięciu z S&P 500 (Chen, Noronha i Singal 2004), rodzina przepływy funduszy
  indeksowych; rdzeń SPY + 5% na usuniętą spółkę przez 60 sesji. Kolejka niezbadanych: 14–20 (10 czeka na dane).
- Forward v1 (sesja 22.12 zweryfikowana, pokrycie 488/503): 0 zamkniętych transakcji, 3 otwarte pozycje, −3,01 zł
  (≈ −0,7 $, −0,03%), DD 0,29% — kontynuuj. SPY od zamknięcia 7.12: +1,0% (721,14 → 728,70 $).
- Trening: SPY od startu +4,0%; wszystkie 7 portfeli pod SPY (od insiderzy +3,7% do podwyzki +0,7%); 0 zamkniętych.

### 2026-12-23 14:37 — odprawa, raport brokerski, źródła, trening

- Rynek: risk-off (SPY −0,5% od SMA200, −1,2% od SMA50; 56% spółek nad SMA200, 43% nad SMA50; zmienność 88. percentyl).
  Najsilniejsze: użyteczność, dobra podstawowe, ochrona zdrowia; najsłabsza technologia (−10,8 pkt vs SPY, 3 mies.).
- `zrodla` po wczorajszej poprawce liczy uczciwie: 435 pobranych, 68 nieudanych (Yahoo 401/429, 411 błędów w logu);
  wczoraj ten sam problem dawał fałszywe „503 pobrane, 0 nieudanych”. Nieudane spółki nie są oznaczone jako świeże.
  Koszt: ponowienia wydłużyły przebieg do ok. 40 min.
- Trening: decyzje podjęte przed otwarciem (ok. 14:10 UTC), gdy `zrodla` jeszcze pobierało — portfele podwyzki i
  insiderzy oparły się na historii z poprzednich dni (bez zaglądania w przyszłość). Zlecenia: XOM, VRT, CRWD, XYZ,
  DAL, NDAQ, GEV.
- Bramka: brak dopuszczonych strategii; brak handlu; limity i wyłącznik OK.

### 2026-12-23 wieczór (rutyna 22:37) — badanie hipotezy 14, hipoteza 21

- **Ulepszenie dnia = hipoteza 14 (premia za ogłoszenie wyników), pełna procedura:** specyfikacja
  `frozen/strategia-v15-premia-wynikow.yaml` zapisana i wysłana przed kodem (3ca496e), kod `premia_wynikow.py` z 10
  testami bez sieci (test braku zaglądania w przyszłość sprawdzony dwiema celowymi mutacjami — obie wykryte; 537
  testów), badanie na datach raportów z pamięci (badanie PEAD, bez nowych zapytań do Yahoo).
- **Wynik: odrzucona.** W USD CAGR −2,1% vs SPY +13,6%, DD 48,0%, Sharpe −0,07, Deflated Sharpe 0,00 przy 465 próbach;
  PF 1,00 przy 4347 transakcjach; przed kosztami +0,47% na sygnał (trafność 55%); odporność 0/3. Raport
  `raport-premia-wynikow.md`, wpis w rejestrze prób (465).
- **Nowa hipoteza 21:** rotacja sektorów wg kierunku polityki Fed (Conover, Jensen, Johnson i Mercer 2008), rodzina
  makro / polityka pieniężna, zawsze pełna ekspozycja w ETF sektorowych. Kolejka niezbadanych: 15–21 (10 czeka na dane).
- Forward v1 (sesja 23.12 zweryfikowana, pokrycie 480/503): 0 zamkniętych transakcji, 3 otwarte pozycje, +3,05 zł
  (≈ +0,7 $, +0,03%), DD 0,29% — kontynuuj.
- Trening: SPY od startu +4,8%; wszystkie 7 portfeli pod SPY (insiderzy +4,6%, wieloryby +3,3%, analitycy +3,1%,
  liderzy +2,6%, zbieg +2,4%, jakosc +1,6%, podwyzki +1,2%); 0 zamkniętych.

### 2026-12-24 14:37 — odprawa, raport brokerski, źródła, trening (sesja skrócona do 13:00 NY)

- Rynek: neutralny/mieszany (SPY +0,3% od SMA200, −0,3% od SMA50; 57% spółek nad SMA200, 47% nad SMA50; zmienność
  88. percentyl). Najsilniejsze: użyteczność, dobra podstawowe, nieruchomości; najsłabsza technologia (−10,2 pkt, 3 mies.).
- `zrodla`: 464 pobrane, 39 nieudanych (Yahoo; uczciwie liczone od poprawki 22.12); w ostatnich 7 dniach brak
  podwyżek rekomendacji. Zakupy insiderów (30 dni): HOOD 29,9 mln $, SKYD 14,5 mln $, CRH 5,3 mln $.
- Trening (decyzje przed otwarciem, po pełnym pobraniu źródeł): TER, SN, MSFT, SNDK, MCHP; jakosc i podwyzki bez zlecenia.
- Bramka: brak dopuszczonych strategii; brak handlu; limity i wyłącznik OK.

### 2026-12-24 wieczór (rutyna 22:37) — badanie hipotezy 15, blokada forward, hipoteza 22

- **Ulepszenie dnia = hipoteza 15 (zwrot nocny SPY), pełna procedura:** specyfikacja
  `frozen/strategia-v16-zwrot-nocny.yaml` wysłana przed kodem (fc164f0), kod `zwrot_nocny.py` z 6 testami bez sieci
  (mutacja z wyceną z przyszłego otwarcia wykryta przez test braku zaglądania w przyszłość; 543 testy), badanie.
- **Wynik: odrzucona.** W USD CAGR −34,1% vs SPY +13,6%, PF 0,45, DD 99,9%, Deflated Sharpe 0,00 przy 466 próbach;
  przed kosztami +3,7 pb na noc vs 20 pb kosztu; bez kosztów +9,1% rocznie < SPY. Raport `raport-zwrot-nocny.md`.
  Przy okazji poprawka raportu: ogólna gałąź uwag dla koszyków ETF przechwytywała v16 (wynik bez zmian).
- **Forward v1 — przebieg 24.12 PRZERWANY przez strażnika** („Korekta zmienia historyczne wykonania”). Diagnostyka
  bez zapisu: Yahoo poprawiło otwarcie GM z 22.12 (91,98 → 91,75 $). Stan forward bez zmian (ostatni ważny: 23.12,
  0 transakcji, 3 otwarte pozycje, +3,05 zł, DD 0,29%). Strażnika nie luzuję; poprawka opisana jako U16 (priorytet 1).
- **Nowa hipoteza 22:** odwrócenie długoterminowe — 35 „przegranych” 3 lat (De Bondt i Thaler 1985), rodzina
  długoterminowe odwrócenie / przesadna reakcja. Kolejka niezbadanych: 16–22 (10 czeka na dane).
- Trening: SPY od startu +5,7%; wszystkie 7 portfeli pod SPY (insiderzy +5,4%, wieloryby +3,9%, analitycy +3,3%,
  liderzy +2,9%, zbieg +2,3%, jakosc +2,2%, podwyzki +1,5%); 0 zamkniętych.

### 2026-12-27 (niedziela) — przegląd tygodnia 21–24.12

- Badanie walk-forward z nowymi danymi: bez zmian w bramce — żadna strategia nie przeszła. SEPA US najbliżej
  (PF 1,34, EV +0,23 R, ale DD 23,0% > 15%); premia_wynikow US PF 1,05; etf_mr PF 0,99. Cykl: 0 transakcji, 0 zł.
- Forward v1: nadal zablokowany przez strażnika (korekta Yahoo GM z 22.12, U16) — stan z 23.12 bez zmian
  (0 transakcji, +3 zł, DD 0,3%); SPY w tym okresie +3,7% w PLN.
- Tydzień ulepszeń: poprawka `zrodla` (błędy Yahoo liczone jako nieudane), hipoteza 14 (premia za ogłoszenie
  wyników) i 15 (zwrot nocny) zbadane i odrzucone; dopisane hipotezy 20–22; rejestr: 466 prób, 0 przeszło.
  Niezbadanych hipotez 7 (16–22) — nowych nie dopisuję.

### 2026-12-28 14:37 (rutyna przed sesją)

- Odprawa: rynek neutralny (SPY +1,0% nad SMA200, 60% spółek nad SMA200), najsilniejsze sektory defensywne
  (użyteczność publiczna, nieruchomości, dobra podstawowe). Brak dopuszczonych strategii, brak zleceń.
- Raport brokerski przekroczył 10 min (ponowione w tle, rc=0, 13:56 UTC). `trening-decyduj` o 13:57 UTC przed
  otwarciem, na danych `zrodla` z 24.12 (świeże `zrodla` liczone w tle po decyzji): brak nowych zleceń — wszystkie
  spółki z list są już w portfelach, lista podwyżek z 7 dni pusta.

### 2026-12-28 wieczór (rutyna 22:37) — hipoteza 17, forward nadal zablokowany, hipoteza 23

- **Ulepszenie dnia = hipoteza 17 (parzyste tygodnie cyklu FOMC)**, pełna procedura (nr 16 i 18 czekają na dane
  SEC — U13): specyfikacja `frozen/strategia-v17-cykl-fomc.yaml` przed kodem (3587401); kod `cykl_fomc.py`, kalendarz
  129 planowanych posiedzeń z federalreserve.gov w `dane/fomc-posiedzenia.json` (z SHA-256 stron), 8 testów bez
  sieci, mutacja „zwrot z następnej sesji” wykryta; 551 testów (1a33113); badanie.
- **Wynik: odrzucona.** W USD CAGR −4,0% vs SPY +13,6%, PF 0,89, DD 55,6%, Deflated Sharpe 0,00 przy 467 próbach.
  Przed kosztami +0,23% na pobyt w SPY (trafność 61%) wobec 40 pb kosztu dwóch zmian; poza próbą autorów
  (2017–2026) −5,7% vs SPY +14,4%. Raport `raport-cykl-fomc.md`.
- **Forward v1:** przebieg 28.12 znów przerwany przez strażnika (korekta Yahoo GM z 22.12, U16 czeka na decyzję
  Karola). Stan z 23.12 bez zmian: 0 transakcji, +3,05 zł, DD 0,29%.
- **Nowa hipoteza 23:** sezonowość zwrotów sektorów — Keloharju, Linnainmaa i Nyberg (2016); rodzina sezonowość
  przekrojowa.
- Trening: SPY od startu +5,4%; wszystkie 7 portfeli pod SPY, ale 4 z 7 zyskały w spadkowej sesji.

### 2026-12-29 14:37 (rutyna przed sesją)

- Odprawa: rynek neutralny (SPY +0,7% nad SMA200, 61% spółek nad SMA200), najsilniejsze sektory defensywne.
  Brak dopuszczonych strategii, brak zleceń.
- Raport brokerski za pierwszym razem przerwany przez „database is locked” — uruchomiłem go równolegle z odprawą
  (błąd kolejności w rutynie, nie w kodzie); ponowiony po odprawie, rc=0. `trening-decyduj` o 14:01 UTC przed
  otwarciem: brak nowych zleceń (spółki z list już w portfelach). `zrodla` liczone w tle po decyzji.

### 2026-12-29 wieczór (rutyna 22:37) — hipoteza 19, hipoteza 24, restart kontenera

- **Restart kontenera w ciągu dnia:** `zrodla` uruchomione o 14:02 zostało przerwane o 14:08 (kontener odtworzony,
  uptime 0 min o 21:37). Raport z 17:37 podał „350/503” z nieaktualnego logu — to był błąd raportu, nie postęp.
  Na jutro: `zrodla` w tle z zapisem rc i sprawdzeniem, czy proces żyje, zanim podam postęp.
- **Ulepszenie dnia = hipoteza 19 (VIX a styl, IWD/IWF)**, pełna procedura: specyfikacja v18 przed kodem
  (75a3908), kod `vix_styl.py` + 6 testów bez sieci, mutacja „sygnał z jutra” wykryta (2f0c66f), badanie.
  **Odrzucona:** w USD +10,0% vs SPY +10,6% i 50/50 +10,4%, PF 0,82, DSR 0,44 przy 468 próbach; sygnały po kosztach
  −1 566 $ wobec 50/50. Poprawka miary obrotu w raporcie (krotność bieżącej wartości) — wynik bez zmian.
- **Nowa hipoteza 24:** dryf po splicie akcji (Ikenberry, Rankine i Stice 1996; Desai i Jain 1997), rodzina
  zdarzenia korporacyjne / sygnał zarządu.
- Trening: SPY od startu +5,1%; wszystkie portfele pod SPY; duży rozrzut dnia przez koncentrację w półprzewodnikach.

### 2026-12-30 17:37 — przyczyna przerwanego `zrodla`

- Kontener jest odtwarzany kilka minut po zakończeniu rutyny (uptime 0 min o 13:37 i 16:37), więc procesy w tle
  giną: `zrodla` z 14:37 zatrzymało się o 13:52 UTC na 300/503 (wczoraj tak samo). Procedura od dziś: długie kroki
  (`zrodla`, `forward run`) uruchamiam na pierwszym planie z czekaniem w tej samej rutynie, nie w tle na zapas.
  `zrodla` wznawia się samo (pamięć 20 h na spółkę): o 16:37 dokończone w ~5 min (204 pobrane, 289 z pamięci,
  10 nieudanych), raport `broker/zrodla-2026-12-30.md`.

### 2026-12-30 wieczór (rutyna 22:37) — hipoteza 20, hipoteza 25

- **Ulepszenie dnia = hipoteza 20 (usunięte z S&P 500)**, pełna procedura: specyfikacja v19 przed kodem (b848a92),
  kod `usuniete_sp500.py` + 6 testów bez sieci, mutacja „cena z jutra” wykryta (92c860d), badanie (19cc2c1).
  **Błąd znaleziony i poprawiony w trakcie:** pierwszy przebieg kupował tickery należące dziś do innych firm (CPWR po
  0,003 $), co dawało absurdalne koszty (PF 0,45, DD 66%); dodana reguła danych: cena notowana < 1 $ w dniu wejścia =
  błędna seria. **Odrzucona przed i po poprawce:** w USD +13,3% vs SPY +13,5%, PF 0,82, DSR 0,55 przy 469 próbach.
- **Nowa hipoteza 25:** „Psy Dow” (McQueen, Shields i Thorley 1997; O'Higgins 1991), rodzina dywidendy; dane składu
  DJIA dopisane do kolejki jako U17.
- Trening: SPY od startu +4,2%; liderzy +5,9% (jedyny nad SPY), zbieg −0,6%.

### 2026-12-31 wieczór (rutyna 22:37) — hipoteza 21, hipoteza 26

- **Ulepszenie dnia = hipoteza 21 (Fed a sektory)**, pełna procedura: specyfikacja v20 przed kodem (b0e5d15), kod
  `fed_sektory.py` + tabela zmian stopy z federalreserve.gov (`dane/fed-stopy.json`, 61 zmian od 06.2003, sha256) +
  7 testów bez sieci, dwie mutacje wykryte (15bb0a8), badanie (c7e4988). Strona Fed odrzuca domyślnego klienta
  Pythona (403) — zapytanie z ogólnym nagłówkiem User-Agent. Doprecyzowanie przed wynikiem: zmiana portfela na
  otwarciu sesji PO dacie z tabeli (starsze wiersze to dzień komunikatu). **Odrzucona:** w USD +10,5% = SPY, DD 63%,
  DSR 0,44 przy 470 próbach, 21 transakcji.
- **Nowa hipoteza 26:** spółki wydzielone (Cusatis, Miles i Woolridge 1993), rodzina restrukturyzacje; dane → U18.
- 17:37: kontrola jakości odrzuciła niepełną świecę XOM z Yahoo w trakcie sesji; po sesji 66/66 bez błędów.
- Trening: pierwsze zamknięcia — MU na stopie w trzech portfelach (−15…−16%).
