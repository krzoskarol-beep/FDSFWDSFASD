# STRATEGY_ATTRIBUTION — skąd biorą się wyniki strategii (AUDIT V2 pkt 9–13)

Dane: Binance, świece 1 h, 10 instrumentów (BTC, ETH, SOL, BNB, XRP, ADA, DOGE, AVAX, LINK, LTC),
2024-12-21 → 2026-12-21 (17 525 świec; symulacja od świecy 300). Kopia bazy `lab2/lab.sqlite`
(sha256 `c37dc80a29c51fa7…`). Kapitał 6000 USD na portfel, koszty z konfiguracji: prowizja 10 bps, połowa spreadu
2 bps, wpływ na rynek 0,1 × zakres świecy × √udział. Ochrona zysku wariant C (jak w laboratorium), limit
obsunięcia 35%. Surowe wyniki: `paper-trading/quant-lab/dowody/audit-v2-etap3-4-wyniki.md`.

Wszystkie liczby dotyczą przeszłości i jednego okresu, który dla krypto był w większości spadkowy (kup i trzymaj
BTC/ETH/SOL: −56,7%). Nie są prognozą.

## Najważniejsze wnioski

1. **Strata pochodzi z samego sygnału, nie z kosztów.** W 9 z 11 aktywnych portfeli (M01–M09) wynik brutto
   (przed kosztami) jest wyraźnie ujemny. Koszty stanowią 9–53% straty netto.
2. **Wyjątek: M11 (reżim makro).** Brutto +214,56 USD, koszty 925,10 USD (obrót 128 × kapitał), netto −710,54 USD.
   To jedyny portfel, który zarabiał na sygnale i stracił przez nadmierny handel.
3. **10 z 12 portfeli przekroczyło limit obsunięcia 35%** i od tego momentu stoi w gotówce (M02 już 2025-03-10,
   M12 2025-02-28). Wynik roczny to w praktyce wynik z pierwszych miesięcy.
4. **Wszystkie strategie są tylko długie.** W reżimach wypadają jak pomniejszona ekspozycja na rynek bez przewagi:
   tracą w bessie więcej, niż zyskują w hossie, w porównaniu z kupnem i trzymaniem.
5. **Żadna z 6 nowych rodzin nie ma przewagi** (netto −17% … −33%). Część z nich rzeczywiście różni się od
   istniejących (korelacja 0,41–0,44), ale nowy sposób tracenia to nie dywersyfikacja zysków.
6. **Filtr NO TRADE zmniejsza straty we wszystkich 10 portfelach, które traciły** (np. M01 −30,9% → −7,6%), ale nadal
   przegrywa z gotówką (0%) w 9 z nich. Głównie dlatego, że w okresie spadków blokuje 66–100% czasu w rynku.

## pkt 9. Atrybucja wyniku (USD, cały okres)

Koszty liczone **księgowo na rzeczywistych wykonaniach**: brutto = netto + prowizje + spread + wpływ na rynek.

Pierwsza wersja liczyła koszt jako różnicę wyniku z kosztami i bez nich. Dało to nonsens: dla M01 „prowizje”
−14,74 USD przy 500,59 USD zapłaconych. Bez kosztów strategia idzie inną ścieżką (580 zamiast 388 wykonań, inny
moment przekroczenia limitu obsunięcia). Ta metoda została odrzucona; test w `test_audit_v2_stage3.py`
pilnuje tożsamości.

Decyzje mierzone kontrfaktycznie: składnik = wynik rzeczywisty − wynik bez elementu. Wartość dodatnia oznacza,
że element pomógł.

| Portfel | Rodzina | Brutto | Prowizje | Spread | Wpływ | **Netto** | Stop | Ochrona zysku | +1 h opóźnienia | Handel raz/dobę | Wykonania | Obrót × kapitał | Limit DD |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| M01 | hybryda | −1241,47 | 500,59 | 100,12 | 8,60 | **−1850,78** | +54,32 | −10,76 | +71,81 | −69,16 | 388 | 83,4 | 2025-10-14 |
| M02 | alokacja equal | −1760,71 | 138,49 | 27,70 | 1,59 | **−1928,50** | +29,29 | −5,24 | +25,16 | 0 | 425 | 23,1 | 2025-03-10 |
| M03 | risk parity | −1546,28 | 313,02 | 62,60 | 2,58 | **−1924,48** | −3,96 | +31,12 | −28,26 | 0 | 1038 | 52,2 | 2025-11-13 |
| M04 | inverse vol | −1744,56 | 146,61 | 29,32 | 1,46 | **−1921,95** | −4,14 | +23,06 | +89,77 | 0 | 449 | 24,4 | 2025-04-07 |
| M05 | min variance | −694,07 | 649,15 | 129,83 | 5,17 | **−1478,22** | +78,60 | 0 | +138,13 | 0 | 569 | 108,2 | — |
| M06 | HRP | −1386,80 | 367,18 | 73,44 | 2,75 | **−1830,16** | +76,25 | +144,57 | +24,48 | 0 | 901 | 61,2 | 2026-02-11 |
| M07 | Kelly | −1698,79 | 174,05 | 34,81 | 2,39 | **−1910,04** | −12,27 | −74,00 | −84,72 | 0 | 267 | 29,0 | 2025-03-29 |
| M08 | sygnał | −1229,03 | 370,88 | 74,18 | 5,36 | **−1679,45** | +139,47 | +79,51 | +229,86 | 0 | 586 | 61,8 | 2025-11-25 |
| M09 | trend | −1389,63 | 220,23 | 44,05 | 2,69 | **−1656,60** | −0,49 | −65,61 | −55,77 | −97,08 | 351 | 36,7 | 2025-03-20 |
| M10 | okazje | +28,06 | 20,96 | 4,19 | 0,52 | **+2,38** | +25,39 | 0 | +85,76 | 0 | 10 | 3,5 | — |
| M11 | reżim makro | **+214,56** | 767,89 | 153,58 | 3,63 | **−710,54** | +471,58 | −4,72 | +35,68 | 0 | 677 | 128,0 | — |
| M12 | kup i trzymaj | −3392,58 | 5,60 | 1,12 | 0,03 | **−3399,34** | 0 | 0 | 0 | 0 | 3 | 0,9 | 2025-02-28 |

„Handel raz/dobę” = 0 tam, gdzie strategia i tak zmienia pozycje co 24–72 h. Pasmo rebalansu 15% nie nadawało się
do tego pomiaru (przy wagach ~10% blokuje każdą transakcję) — poprawione przed raportem.

**Jakość wejść i wyjść** (średni zwrot w kolejnych 24 h wobec ceny wykonania; kupno dobre, gdy cena potem rośnie,
sprzedaż dobra, gdy spada; ocena wyłącznie ex post):

| Portfel | Wejścia: średnio bps / odsetek złych | Wyjścia: średnio bps / odsetek złych |
|---|---|---|
| M01 | −34,5 / 50,8% | −5,4 / 47,7% |
| M02 | −127,6 / 59,2% | +142,1 / 34,9% |
| M04 | −76,3 / 57,3% | +70,4 / 42,9% |
| M07 | −56,8 / 55,8% | +99,9 / 40,1% |
| M09 | −67,3 / 58,0% | +48,7 / 42,9% |
| M11 | +2,7 / 45,4% | +12,1 / 51,9% |

Wzorzec: wejścia przeciętnie złe (kupno przed dalszym spadkiem), wyjścia przeciętnie dobre (sprzedaż przed
spadkiem). To spójne z rynkiem spadkowym i strategiami tylko długimi: każdy zakup traci, każda sprzedaż „ratuje”.

**Stop-loss** pomógł w 7 z 11 portfeli (najbardziej M11: +471,58 USD), zaszkodził w 4 (najbardziej M07: −12,27 USD).
**Ochrona zysku (wariant C)** bez stałego kierunku: pomogła w 4, zaszkodziła w 5, bez wpływu w 2.
**Opóźnienie sygnału o 1 h** pogorszyłoby wynik w 8 z 11 portfeli. Wynik nie zależy od jednej świecy wykonania,
ale sygnały tracą wartość z czasem.

## pkt 10. Ablacje (M01 — konsensus 12 agentów; wynik netto całego okresu)

| Wariant | Netto | Maks. obsunięcie | Wykonania | Prowizje USD |
|---|---|---|---|---|
| bazowy (jak w laboratorium) | −30,85% | 35,35% | 388 | 500,59 |
| **z ML** (agent 09 z prawdziwymi prognozami poza próbą) | −32,32% | 35,47% | 397 | 490,83 |
| bez wiadomości | −30,85% | 35,35% | 388 | 500,59 |
| bez śledzenia dużych graczy | −33,18% | 35,05% | 359 | 439,20 |
| bez filtrów (Crash Risk, manipulacja) | −31,61% | 36,11% | 318 | 402,58 |
| bez wyjść (stop, trailing) | −31,75% | 35,44% | 517 | 628,17 |
| bez ochrony zysku | −30,67% | 35,09% | 367 | 471,06 |
| rebalans co 4 h | −32,45% | 35,47% | 398 | 516,53 |
| rebalans co 24 h | −32,00% | 35,61% | 338 | 460,71 |
| pasmo rebalansu 2× szersze | −30,25% | 35,07% | 354 | 464,14 |

Odczyt:
- **ML pogarsza M01** (−1,47 pp). V2-F1 (agent ML nigdy nie dawał sygnału) zostaje zamknięty decyzją: nie
  włączać ML w M01. Gdyby błąd naprawić „po cichu”, portfel by stracił.
- **Wiadomości: pomiar niemożliwy.** Historia sentymentu ma 5 godzin z 17 525 (od 2026-12-21 04:00). Brak różnicy
  oznacza brak danych, a nie brak wpływu.
- **Duzi gracze** (proxy: przepływ agresywnych kupujących): +2,33 pp. **Filtry**: +0,76 pp. **Wyjścia**: +0,90 pp.
  Wszystkie różnice to pojedyncza ścieżka, w każdym wariancie ograniczona przez limit obsunięcia 35%, więc żadna
  nie jest statystycznie istotna. Nie wyciągam z nich wniosków o skuteczności poszczególnych modułów.
- Szersze pasmo rebalansu (+0,60 pp) i rzadszy handel nie zmieniają obrazu. Problemem nie jest częstotliwość, tylko
  kierunek sygnału.

## pkt 11. Reżimy rynku i przejścia

Etykiety (`quant_lab/regimes.py`) liczone wyłącznie z danych do chwili t. Test
`test_regime_labels_do_not_use_future` zmienia przyszłe ceny i sprawdza, że przeszłe etykiety się nie zmieniają.
Liczba godzin w okresie (17 225): hossa 3379, bessa 6258, rynek boczny 7168, wysoka zmienność 924, niska 3708,
panika 539, akumulacja 309, dystrybucja 239, **kryzys płynności 0** (warunek „wolumen 24 h < 10. percentyl i zakres
> 90. percentyl jednocześnie” nie wystąpił w tych danych), przejście (48 h po zmianie trendu) 4816.

Wynik łączny w godzinach danego reżimu, **sam sygnał** (limit obsunięcia wyłączony tylko w tym pomiarze
badawczym, bo po jego przekroczeniu portfel stoi w gotówce i wynik w późniejszych reżimach byłby zerowy; limity w
konfiguracji bez zmian):

| Portfel | Hossa | Bessa | Boczny | Wys. zmienność | Panika | Akumulacja | Dystrybucja | Przejście |
|---|---|---|---|---|---|---|---|---|
| kup i trzymaj (M12) | +110,19% | −83,11% | +16,63% | −7,89% | −69,01% | +16,98% | −11,13% | −56,10% |
| M01 hybryda | +4,54% | −36,84% | −8,28% | −9,45% | −44,27% | −1,12% | +2,04% | −14,85% |
| M02 equal | +54,80% | −69,39% | −12,76% | −1,20% | −29,83% | +4,18% | −8,37% | −44,64% |
| M05 min variance | +36,03% | −49,48% | +9,66% | +1,36% | −21,14% | +3,87% | −3,41% | −23,00% |
| M09 trend | +51,43% | −61,34% | −26,51% | −0,68% | −12,69% | −2,18% | −9,49% | −41,28% |
| M11 reżim makro | +36,05% | −44,30% | +15,90% | −1,49% | −17,51% | +1,11% | −6,30% | −26,33% |

Pełne tabele dla wszystkich portfeli (z limitem i bez) są w pliku dowodów.

Odczyt: strategie łapią 4–50% wzrostu kupna i trzymania w hossie, ale 44–83% spadku w bessie. W każdym portfelu
udział w spadku jest większy niż udział we wzroście — poza M10, który prawie nie handluje (10 wykonań) — (np. M01: 4% wzrostu, 44% spadku; M09: 47% i 74%). Trend (M09)
w panice traci najmniej spośród aktywnych (−12,69% wobec −69%), ale
w rynku bocznym najwięcej (−26,51%), bo sygnał wejścia przychodzi za późno. Przejścia między reżimami są kosztowne
dla wszystkich. Nie ma reżimu, w którym któraś strategia systematycznie zarabia, kiedy rynek nie rośnie.

## pkt 12. Nowe rodziny strategii

Pokrycie listy z audytu: momentum przekrojowy, trend following, mean reversion, breakout, risk parity (oraz
inverse vol, HRP, min variance) i smart money (proxy przepływu) już istniały. Dodane w
`quant_lab/strategies/families_v2.py`, każda z innym mechanizmem, parametry ustalone z góry bez strojenia:

| Rodzina | Mechanizm | Netto | Koszty ×2 | 1. połowa | 2. połowa | PSR | Wykonania | Maks. korelacja z istniejącymi |
|---|---|---|---|---|---|---|---|---|
| tsmom | momentum szeregu czasowego (instrument wobec własnej historii) | −28,26% | −32,49% | −16,20% | −5,82% | 0,14 | 572 | 0,661 |
| relstrength | siła względna wobec BTC | −30,43% | −30,00% | −30,43% | −32,04% | 0,18 | 349 | 0,719 |
| voltarget | celowanie w zmienność 40% rocznie | −31,75% | −32,67% | −29,53% | −28,31% | 0,13 | 1031 | 0,789 |
| ofi | nierównowaga przepływu zleceń (z-score udziału kupujących agresorów) | −33,30% | −32,86% | −33,30% | −23,29% | 0,02 | 449 | **0,412** |
| liqimb | poprawa płynności (Amihud) bez skoku ceny | −22,35% | −23,75% | −22,35% | +4,65% | 0,06 | 76 | 0,542 |
| event | odbicie po szoku rynkowym (zdarzeniem jest szok cenowy; brak historii wiadomości) | −17,24% | −27,48% | **+11,72%** | −25,92% | 0,27 | 275 | **0,435** |

Różnorodność dziennych zwrotów 12 portfeli głównych: średnia korelacja 0,337, efektywna liczba niezależnych
portfeli 4,26. Z nowymi rodzinami 5,20. Najbardziej odrębne są `ofi` i `event` (korelacja ≤ 0,44), czyli
naprawdę inne mechanizmy, nie kosmetyczne warianty. `voltarget` (0,79) to w praktyce „równe wagi ze skalą”.

Żadna nowa rodzina nie przechodzi kryteriów (dodatni wynik, PSR > 0,95, odporność na koszty ×2, stabilność w obu
połowach). `event` zarabia w pierwszej połowie, a traci w drugiej: niestabilność, nie przewaga. **Nie dodaję ich
do populacji forward.** Zostają w kodzie jako narzędzie badawcze z testami braku zaglądania w przyszłość.

## pkt 13. Mechanizm NO TRADE

`quant_lab/no_trade.py`: pozycja w instrumencie zostaje tylko wtedy, gdy przewaga sygnału znana w chwili t (średni
zrealizowany zwrot 24 h po wcześniejszych chwilach z tą pozycją, wyłącznie z etykiet zamkniętych przed t) przekracza
koszt w obie strony (24 bps). Przy mniej niż 200 obserwacjach domyślna jest gotówka. Filtr może tylko zmniejszyć
ekspozycję; nie dodaje pozycji.

Testy: `test_no_trade_edge_known_only_after_label_end` (zmiana przyszłych cen nie zmienia przewagi w przeszłości),
`test_no_trade_blocks_when_edge_below_costs`.

| Portfel | Bez filtra: netto / maks. DD | Z filtrem: netto / maks. DD | Zablokowany czas w rynku |
|---|---|---|---|
| M01 | −30,85% / 35,35% | −7,55% / 8,08% | 77,9% |
| M02 | −32,14% / 36,33% | −1,10% / 1,10% | 99,6% |
| M05 | −24,64% / 28,89% | 0,00% / 0,00% | 65,7% (pozostałe wagi poniżej pasma — 0 transakcji) |
| M07 | −31,83% / 35,87% | −3,24% / 5,98% | 88,2% |
| M08 | −27,99% / 35,24% | −10,73% / 13,20% | 73,8% |
| M09 | −27,61% / 35,52% | −13,06% / 16,51% | 77,3% |
| M10 | +0,04% / 2,85% | 0,00% / 0,00% | 100% |
| M11 | −11,84% / 24,57% | −4,33% / 5,00% | 98,6% |
| M12 | −56,66% / 68,25% | −11,43% / 15,65% | 95,2% |

Ograniczenie: przewaga jest liczona narastająco od początku historii, więc filtr reaguje powoli. W tym okresie
spadkowym blokuje prawie wszystko. W okresie wzrostowym, po długiej bessie, długo blokowałby wejścia. Filtr nie
jest dowodem przewagi: zmniejsza straty, bo trzyma w gotówce. Status: hipoteza przetestowana na jednym okresie,
wymaga niezależnej walidacji na danych forward, zanim trafi do działających portfeli. Nie jest włączony w
laboratorium.

## Polecenia

```
PYTHONPATH=. python quant_lab/audit/scripts/v2_stage3_attribution.py <kopia lab.sqlite>         # pkt 9–10, ~3 min
PYTHONPATH=. python quant_lab/audit/scripts/v2_stage3_regimes_families.py <kopia lab.sqlite>    # pkt 11–13, ~3 min
python -m pytest -q -p no:cacheprovider quant_lab/tests/test_audit_v2_stage3.py                 # 14 testów
```
