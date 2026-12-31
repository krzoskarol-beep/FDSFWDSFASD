# Plan zawodowy — jak prowadzić to jak pełny etat

Spisany 8.12.2026 na prośbę Karola: „działaj jak zawodowiec, jakbyś miał z tego żyć”.
Papierowy trening, nie porada inwestycyjna.

**Zakres od 10.12.2026 (Karol: „Tylko USA!”): wyłącznie rynek USA.** GPW wstrzymana — bez nowych badań, raportów
i ulepszeń dla GPW; stary kod GPW zostaje, ale rutyna go nie używa do decyzji.

**Cel (Karol 10.12: „rozwinąć projekt tak, aby realnie zarabiał”; „jestem w USA — najpierw nauczmy się zarabiać,
potem będziemy liczyć pod podatki”).** Realny zarobek = wynik po kosztach lepszy niż bezczynne trzymanie S&P 500.
Karol mieszka w USA, więc liczy się dolar; podatki (USA) — później, gdy będzie przewaga do opodatkowania.
Kolejność: (1) rdzeń = szeroki indeks USA (jedyne, co w badaniach biło wszystkie strategie); (2) satelita = tylko
strategie po bramce i teście forward (hipotezy 4–8, wszystkie USA); (3) niskie koszty i mało transakcji.
Bramka w zamrożonych specyfikacjach porównuje z SPY w PLN — dla strategii na akcjach USA to prawie to samo co
w USD (kurs mnoży i strategię, i SPY; różnica tylko w okresach gotówki), więc progów nie ruszamy; raporty dostaną
wynik także w USD (U11). Sekcja 1 poniżej (PLN, Belka) to rachunek sprzed 10.12 — do przeliczenia w USD.

## 1. Uczciwa matematyka

**W USD (Karol mieszka w USA; przeliczone 10.12.2026, `wyniki-usd.md`):** SPY 2011–2026 ≈ **13,3% rocznie w USD**
(w PLN 15,7% — różnica to umocnienie dolara, ok. 2,2% rocznie). Rachunek przed podatkami:
10 000 $ → ok. 1 330 $ rocznie; 100 000 $ → ok. 13 300 $. Rozsądne założenie długoterminowe 7–10% rocznie,
z latami −20% i gorszymi. Żyć z kapitału przy bezpiecznej wypłacie ok. 4% rocznie: 60 000 $ rocznie wymaga
ok. 1,5 mln $. Wniosek ten sam: najpierw udowodnić przewagę na papierze, potem mała skala na żywo.

Rachunek z 8.12 w PLN (dla porządku):

Zawodowiec zaczyna od rachunku, nie od wykresu.

| Kapitał | Rok jak SPY 2011–2026 (≈ 15,8% w PLN) | Po podatku Belki (19%) | Miesięcznie |
|---:|---:|---:|---:|
| 10 000 zł | 1 580 zł | 1 280 zł | ≈ 107 zł |
| 100 000 zł | 15 800 zł | 12 800 zł | ≈ 1 070 zł |
| 600 000 zł | 94 800 zł | 76 800 zł | ≈ 6 400 zł |

- 15,8% rocznie to wyjątkowo dobre 15 lat (w tym umocnienie dolara). Rozsądne założenie długoterminowe: 7–10% rocznie, z latami −20% i gorszymi.
- Żeby **żyć** z kapitału bezpiecznie (wypłata ok. 4% rocznie, żeby kapitał przetrwał złe lata), 6 000 zł netto miesięcznie (72 000 zł rocznie, ok. 89 000 zł przed Belką) wymaga ok. **2,2 mln zł**.
- Wniosek: przy 10 000 zł trading nie da pensji. Zawodowa droga to: (1) udowodnić przewagę na papierze, (2) mała skala na żywo, (3) dopiero potem więcej kapitału. Do tego czasu dochód z pracy, a kapitał rośnie.

## 2. Struktura portfela (jak u zawodowców) — domyślnie rdzeń S&P 500

**Zasada od 11.12.2026 (Karol: „rób 1, 4, 3 i 2” — punkt 1):** punktem wyjścia jest trzymanie szerokiego indeksu,
nie gotówka. Z 8 zbadanych strategii żadna nie pobiła SPY (najlepsza +8,5% rocznie w USD vs SPY +13,8%), a główną
przyczyną był czas w gotówce. System pyta więc nie „czy handlować”, tylko „czy coś ma udowodnioną przewagę nad
zwykłym trzymaniem SPY”.

- **Rdzeń (domyślnie ≥ 80–90% kapitału):** szeroki, tani fundusz na S&P 500 (np. SPY, VOO, IVV), kupiony
  i trzymany. Jedyna rzecz, która w naszych badaniach biła wszystkie strategie (SPY 2011–2026 ≈ 13,3–13,8% rocznie
  w USD; równa waga S&P 500 ≈ 14,9% rocznie w PLN). To informacja, nie zlecenie: system niczego nie kupuje,
  decyzja i wykonanie należą do Karola.
- **Satelita (najwyżej 10–20%):** tylko strategie, które przeszły bramkę i test forward. Dziś: żadna, więc satelita
  „nie handluje”. Pieniądze satelity bez dopuszczonej strategii — w rdzeniu, nie w gotówce.
- **Ocena każdej nowej hipotezy względem SPY:** bramka profilu agresywnego wymaga pobicia SPY; od hipotezy 11
  (przechył) wynik transakcji liczony jest także względem SPY w tym samym okresie.
- Ryzyko satelity na transakcję 0,5–2% satelity, nie całego kapitału.
- Rdzeń też spada (2022: ok. −25%; 2008: ok. −55%). Zasada: nie sprzedawać rdzenia w panice; jeśli obsunięcie
  byłoby nie do zniesienia, mniejszy rdzeń + gotówka od początku, nie sprzedaż w dołku. Hipoteza 7 (SPY
  z zarządzaniem zmiennością) bada, czy da się zmniejszyć obsunięcie rdzenia bez dużej utraty zysku.

## 3. Rytm dnia

| Godzina | Co | Komenda |
|---|---|---|
| 8:37 | odprawa: stan rynku, szerokość, sektory, liderzy | `python -m market_monitor odprawa` |
| 8:37–17:37 | cykl: dane, strategie dopuszczone, limity, alerty | `python -m market_monitor cykl` |
| 14:37 | odprawa przed sesją USA | `python -m market_monitor odprawa` |
| 22:37 | rozliczenie, raport dnia, test forward v1 | `cykl`, `forward run` |
| niedziela | ponowne badanie, raport tygodnia, następna hipoteza z kolejki | `badanie`, `forward weekly` |

## 4. Kolejka hipotez (zapisane z góry — parametry nie będą zmieniane po wyniku)

Każda hipoteza: specyfikacja w `paper-trading/frozen/` przed kodem, ten sam okres 2011–2026, te same koszty,
bramka profilu agresywnego (≥ 100 transakcji, PF ≥ 1,3, EV > 0, obsunięcie ≤ 30%, **pobija SPY w PLN**)
oraz — dopisane 8.12.2026, przed zbadaniem hipotez 2–7 — **Deflated Sharpe ≥ 0,95** (`min_deflated_sharpe: 0.95`
w specyfikacji). Liczba prób z `paper-trading/rejestr-prob.json` (48 przed hipotezą nr 2); każde badanie dopisuje się
do rejestru. Dla porównania: przy 49 próbach sam SPY 2011–2026 miałby Deflated Sharpe 0,85, v3 0,37, v2 0,10.
Kolejność wg siły dowodów w literaturze i dostępności danych:

1. **[ZBADANA 8.12 — odrzucona, `raport-sektory.md`] Rotacja sektorowa (11 ETF SPDR).** Co miesiąc 3 sektory o najwyższej średniej zwrotów z 3, 6 i 12 miesięcy,
   tylko gdy SPY > SMA200 (inaczej gotówka). Wejście na otwarciu po ostatniej sesji miesiąca, stop 15%,
   ryzyko 2% na pozycję, maks. 3 pozycje. Źródło: Moskowitz i Grinblatt (1999) — momentum branż.
2. **[ZBADANA 8.12 — odrzucona, `raport-przelom-miesiaca.md`: netto −1,9% rocznie vs SPY +15,8% w PLN, DSR 0,00; brutto w USD tylko ~1,6% rocznie] Efekt przełomu miesiąca (SPY).** Kupno na zamknięciu przedostatniej sesji miesiąca, sprzedaż na zamknięciu
   3. sesji następnego miesiąca, stop 5%, ryzyko 2%. Źródło: Ariel (1987), McConnell i Xu (2008).
3. **[ZBADANA 9.12 — odrzucona, `raport-pead.md`: netto +6,8% rocznie vs SPY +15,8% i równa waga +14,9% w PLN, PF 1,19, DSR 0,37; brutto +1,06% na sygnał] Dryf po wynikach (PEAD), S&P 500.** Kupno na otwarciu sesji po raporcie, gdy zaskoczenie EPS > +5%
   i luka wzrostowa > 2%; wyjście po 20 sesjach albo na stopie 2×ATR14; ryzyko 1%. Źródło: Bernard i Thomas (1989).
   Ograniczenie danych: Yahoo daje historię zaskoczeń tylko z kilku lat — wynik będzie miał krótszy okres i to zostanie
   napisane wprost.

4. **[ZBADANA 15.12 — odrzucona, `raport-niska-zmiennosc.md`: w USD +5,8% rocznie vs SPY +13,2% (w PLN +8,0% vs
   +15,6%), PF 1,37, DD 26,0% (27,5% w USD vs SPY 33,7%), Sharpe 0,57 vs 0,81, DSR 0,48 (próba nr 56); odporność
   0/4 bije SPY; zaangażowanie 81%] Niska zmienność, S&P 500.** Co miesiąc 20 spółek (skład historyczny) o najniższym odchyleniu standardowym
   dziennych zwrotów z 252 sesji; po równo, wejście na otwarciu po ostatniej sesji miesiąca, wyjście przy rebalansie,
   stop awaryjny 20%, bez filtra reżimu. Źródło: Ang, Hodrick, Xing i Zhang (2006); Baker, Bradley i Wurgler (2011).
5. **[ZBADANA 16.12 — odrzucona, `raport-szczyt-52.md`: w USD CAGR +2,4% vs SPY +13,2% (w PLN +4,6% vs +15,7%), PF 1,25, DD 22,0%, Sharpe 0,25 vs 0,81, Deflated Sharpe 0,09 (PLN 0,24); 1501 transakcji, zaangażowanie 66,5%, brutto ok. 6,0% w PLN; odporność 0/4 bije SPY; specyfikacja `frozen/strategia-v12-szczyt-52.yaml`] Bliskość szczytu 52 tygodni, S&P 500.** Co miesiąc 10 spółek z najwyższym stosunkiem zamknięcia do maksimum
   z 252 sesji; tylko gdy SPY > SMA200; stop 20%; po równo. Źródło: George i Hwang (2004).
6. **[ZBADANA 17.12 — odrzucona, `raport-odwrocenie-5.md`: w USD CAGR −0,1% vs SPY +13,4% (w PLN +2,0% vs +15,8%), PF 1,04, DD 32,0% (USD 40,5%), Sharpe 0,08 vs 0,82, Deflated Sharpe 0,00 przy 463 próbach; 6368 transakcji, koszty ok. 5,3 pkt rocznie, brutto ok. 7,3% w PLN — też za SPY; odporność 0/4; specyfikacja `frozen/strategia-v13-odwrocenie-5.yaml`] Odwrócenie krótkoterminowe, S&P 500.** Na zamknięciu ostatniej sesji tygodnia 10 spółek z najgorszym zwrotem
   z 5 sesji, tylko nad SMA200; wejście na otwarciu następnej sesji, wyjście na otwarciu po 5 sesjach, stop 10%;
   po równo. Źródło: Jegadeesh (1990); Lehmann (1990). Duża rotacja — koszty liczone jak w badaniu głównym.
7. **[ZBADANA 12.12 — odrzucona, `raport-spy-zmiennosc.md`: w USD CAGR +11,3% vs SPY +13,3%, maks. obsunięcie 25,4% vs 33,7%, Sharpe 0,84 vs 0,82, Deflated Sharpe 0,85 (w PLN +13,6% vs +15,7%, DSR 0,82); odporność 0/3 bije SPY. Mniejsze obsunięcie kosztuje ok. 2 pkt rocznie, a Sharpe praktycznie ten sam — nie warto; specyfikacja `frozen/strategia-v8-spy-zmiennosc.yaml`] SPY z zarządzaniem zmiennością.** Na ostatniej sesji miesiąca udział SPY = min(1; 15% / zmienność zrealizowana
   z 21 sesji w skali roku), reszta gotówka; bez dźwigni. Źródło: Moreira i Muir (2017). Uwaga zapisana z góry:
   bez dźwigni pobicie CAGR SPY jest mało prawdopodobne — test sprawdza, czy obniżone ryzyko nie kosztuje zbyt wiele.
8. **[ZBADANA 13.12 — odrzucona, `raport-berkshire-13f.md`: w USD +5,3% rocznie vs SPY +13,1% i BRK-B +12,4% (w PLN +7,4% vs SPY +15,3%), PF 1,57, DD 25,7%, Sharpe 0,54, DSR 0,38; brutto +2,27% na pozycję na kwartał; odporność 0/3 bije SPY; 54 raporty 13F 2013–2026] Kopiowanie Berkshire Hathaway z raportów 13F** (prośba Karola 8.12). Na otwarciu pierwszej sesji po dniu
   przyjęcia raportu 13F przez EDGAR (nie po końcu kwartału — dane są znane dopiero wtedy) portfel = 10 największych
   pozycji akcyjnych Berkshire Hathaway (CIK 0001067983) wg wartości, po równo; trzymane do następnego raportu;
   stop awaryjny 25%. Okres: od pierwszego raportu 13F w formacie XML (2013) do dziś. Spółki bez notowań w naszych
   danych pomijane i wymienione w raporcie. Warianty odporności (informacyjne): top 5, top 20, wagi wg wartości.
   Źródło: Martin i Puthenpurackal (2008), „Imitation is the Sincerest Form of Flattery: Warren Buffett and Berkshire
   Hathaway” — dodatni wynik naśladowania z opóźnieniem w latach 1976–2006; 2013–2026 to sprawdzian po publikacji.
   Uwaga zapisana z góry: wybór Berkshire wynika z tej publikacji, nie z naszych danych, ale sława funduszu to też
   wiedza z perspektywy czasu — dlatego wymóg pobicia SPY w PLN. Dane: SEC EDGAR jest dziś zablokowany w sieci
   środowiska i wymaga nagłówka User-Agent z kontaktem — **przed badaniem zgoda Karola** na dostęp do sec.gov i na to,
   jaki kontakt podać. Bez niej hipoteza czeka, kolejka idzie dalej.
   **[W TOKU 10.12 — priorytet Karola („kopiowanie Buffetta najpierw”), przed nr 4–7.]** Dane 13F przez Firecrawl
   Alexandria (bez kontaktu Karola). Specyfikacja `frozen/strategia-v6-berkshire-13f.yaml` zapisana przed kodem
   i danymi. Historię pobierać partiami (ok. 5 kredytów na kwartał).

9. **[ZBADANA 11.12 — odrzucona, `raport-podwyzki.md`: netto +10,9% rocznie w PLN (+8,5% w USD) vs SPY +16,3% (+13,8% w USD), PF 1,28, DD 25,1%, DSR 0,58; brutto +1,51% na sygnał, trafność 58%; odporność 0/3 bije SPY] Podwyżki rekomendacji analityków, S&P 500** (Karol 10.12: „rozwijaj projekt o nowe źródła wiedzy i handlu, stosuj
   je” — priorytet zaraz po nr 8, przed 4–7, bo to nowe źródło z historią). Zapisane 10.12.2026 przed pobraniem
   i obejrzeniem jakichkolwiek wyników. Źródło danych: Yahoo `upgrades_downgrades` (od końca 2012). Sygnał: zmiana
   rekomendacji w górę (`Action == "up"`) dowolnego domu maklerskiego dla spółki ze składu S&P 500 z tego dnia.
   Wejście: otwarcie pierwszej sesji PO dniu kalendarzowym publikacji (strefa czasowa znacznika Yahoo nie jest pewna —
   wybór ostrożny, bez zaglądania w przyszłość). Wyjście: zamknięcie 21. sesji (ok. miesiąc) albo stop 15% od wejścia.
   Maks. 10 pozycji, ryzyko 1,5% na pozycję (przy stopie 15% = 10% kapitału na spółkę). Gdy sygnałów więcej niż
   miejsc: najpierw więcej podwyżek tego dnia, potem większy procentowy wzrost ceny docelowej. Okres: 2013-01-01 do
   dziś, te same koszty. Bramka profilu agresywnego + Deflated Sharpe ≥ 0,95; porównanie z SPY i z równą wagą tych
   samych spółek. Warianty odporności (informacyjne): trzymanie 5 i 63 sesji; tylko podwyżki do „Buy/Outperform/
   Overweight/Strong Buy”. Źródło: Womack (1996) „Do Brokerage Analysts' Recommendations Have Investment Value?”
   — dryf po podwyżkach ok. +2,4% w miesiącu; Jegadeesh, Kim, Krische i Lee (2004). Uwaga zapisana z góry: Yahoo
   daje historię tylko dla dzisiejszych tickerów — spółki usunięte z giełdy wypadają (błąd przeżycia, zawyża wynik);
   raport musi to napisać wprost i podać, ile historycznych członków indeksu nie ma danych.
10. **Zakupy insiderów na rynku (Form 4), S&P 500** — Lakonishok i Lee (2001), Cohen, Malloy i Pomorski (2012).
   Yahoo daje tylko ok. 2 lata transakcji, więc na razie wyłącznie portfel treningowy „insiderzy” (pomiar na żywo);
   badanie z bramką dopiero z pełną historią Form 4 (U6, Firecrawl Alexandria).

11. **[ZBADANA 14.12 — odrzucona, `raport-przechyl.md`: netto +15,4% rocznie w PLN (+13,0% w USD) vs SPY +16,3%
   (+13,8% w USD), PF 0,86, EV −0,036 R, DD 29,7% (33,3% w USD), DSR 0,79 (próba nr 55); odporność 0/4 bije SPY;
   specyfikacja `frozen/strategia-v9-przechyl.yaml` z 11.12] Przechył: SPY jako rdzeń + satelita z sygnałów, zawsze w pełni
   zainwestowany** (Karol 11.12: „rób 1, 4, 3 i 2” — punkt 2). Portfel = SPY + najwyżej 10 spółek po 2% wartości
   portfela (5 miejsc dla sygnałów PEAD z v5, 5 dla podwyżek z v7; parametry sygnałów, wyjść i stopów skopiowane bez
   zmian z zamrożonych specyfikacji); pieniądze na pozycję pochodzą ze sprzedaży SPY i do SPY wracają. Wynik
   transakcji do bramki liczony względem SPY w tym samym okresie, po kosztach wszystkich nóg. Okres od 2013-01-01,
   bramka profilu agresywnego + Deflated Sharpe ≥ 0,95, w PLN i w USD. Warianty odporności (informacyjne): pozycje
   po 1% i 3%; tylko PEAD; tylko podwyżki. Źródło: Grinold i Kahn (2000) „Active Portfolio Management”; sygnały:
   Bernard i Thomas (1989), Womack (1996). Uwaga zapisana z góry: wybór tych dwóch sygnałów nastąpił po obejrzeniu
   ich wyników brutto (hipotezy 3 i 9) — to też wiedza z danych, dlatego parametry bez zmian, liczba prób z rejestru
   w Deflated Sharpe i wynik transakcji względem SPY (surowiej niż w v5/v7). Oczekiwane: odrzucenie, chyba że
   przechył wyraźnie podnosi Sharpe ponad SPY.

12. **[ZBADANA 13.12 — odrzucona, `raport-trend-wieloaktywowy.md`: w USD +4,7% rocznie vs SPY +13,3%, 60/40 +9,0%,
   równa waga 6 ETF +6,9% i mieszanka SPY/SHY 45/55 o tej samej zmienności +6,8%; maks. obsunięcie 14,8% vs SPY 33,7%;
   Sharpe 0,65 vs 0,82; w PLN +6,9% vs +15,7%, DSR 0,46 (próba nr 54); odporność 0/8 bije SPY; specyfikacja
   `frozen/strategia-v10-trend-wieloaktywowy.yaml`] Zdywersyfikowany trend wielohoryzontowy** (kod Karola z PR #19,
   badanie na jego wyraźne polecenie 13.12 — druga hipoteza tego dnia). SPY, EFA, EEM, IEF, GLD, VNQ po 1/6; udział
   = 1/6 × odsetek horyzontów 63/126/252 sesji z dodatnim trendem, reszta SHY; rebalans na otwarciu pierwszej sesji
   miesiąca. Źródła: Moskowitz, Ooi i Pedersen (2012); Faber (2007); Hurst, Ooi i Pedersen (2017).

13. **[ZBADANA 18.12 — odrzucona, `raport-halloween.md`: w USD CAGR +7,0% vs SPY +13,3% i 50/50 SPY/SHY +7,4% (w PLN +9,3% vs +15,7%), DD 33,7% (= SPY, Covid wypadł w sezonie), Sharpe 0,58 vs 0,82, Deflated Sharpe 0,24 przy 464 próbach; 95 transakcji < 100; odporność 0/3; na naszych danych SPY listopad–kwiecień +1,30%/mies. vs maj–październik +1,07% — efekt słaby, a wyjście z rynku kosztuje ok. 6 pkt rocznie; specyfikacja `frozen/strategia-v14-halloween.yaml`] Efekt Halloween („sprzedaj w maju”), SPY** — Bouman i Jacobsen (2002); Jacobsen i Zhang (2014). SPY od
   otwarcia pierwszej sesji listopada do otwarcia pierwszej sesji maja; od maja do października kapitał w SHY
   (obligacje skarbowe USA 1–3 lata, z odsetkami). Bez stopów, bez filtra reżimu. Rodzina: sezonowość z pełną
   ekspozycją przez pół roku, 2 transakcje rocznie (niski koszt). Dopisana 15.12 (Karol: „codziennie twórz nowe
   hipotezy, różne rozwiązania”). Uwaga z góry: nawet licząc „transakcję” jako miesiąc trzymania SPY (jak w v8) wychodzi
   ok. 90 transakcji w 2011–2026, więc warunek ≥ 100 transakcji jest z góry niespełniony — bramki NIE luzujemy;
   badanie jest informacyjne (czy sezonowość bije SPY w USD i na jednostkę ryzyka).
14. **[ZBADANA 23.12 — odrzucona, `raport-premia-wynikow.md`: w USD CAGR −2,1% vs SPY +13,6% i równa waga +12,5% (w PLN 0,0% vs +16,0%), PF 1,00, EV +0,003 R, DD 48,0% w USD (40,0% w PLN), Sharpe −0,07 vs 0,83, Deflated Sharpe 0,00 przy 465 próbach; 4347 transakcji; przed kosztami i bez limitu +0,47% na sygnał w ok. 7 sesji (trafność 55%) — tyle co zwykły dryf rynku, premia zjedzona przez koszty i obrót; zaangażowanie 99% sesji, śr. 7,4 pozycji; odporność 0/3; specyfikacja `frozen/strategia-v15-premia-wynikow.yaml`] Premia za ogłoszenie wyników, S&P 500** — Frazzini i Lamont (2007); Barber, De George, Lehavy i Trueman (2013).
   Data ogłoszenia **przewidywana** jak w publikacji: data z tego samego kwartału rok wcześniej + 364 dni (bez
   zaglądania w przyszłość). Kupno na otwarciu 5 sesji przed przewidywaną datą, sprzedaż na zamknięciu sesji po
   niej; najwyżej 10 pozycji po 10%, kolejność wg największej kapitalizacji z dnia sygnału; stop 10%. Rodzina:
   zdarzenia kalendarzowe (inna niż PEAD — kupno PRZED wynikiem, bez znajomości wyniku). Dopisana 15.12.
15. **[ZBADANA 24.12 — odrzucona, `raport-zwrot-nocny.md`: w USD CAGR −34,1% vs SPY +13,6% (w PLN −32,7% vs +16,0%), PF 0,45, EV −0,17 R, DD 99,9%, Deflated Sharpe 0,00 przy 466 próbach; 4018 nocy, przed kosztami +3,7 pb na noc wobec 20 pb kosztu; premia nocna istnieje (same noce +302% vs same sesje +92% w 2011–2026), ale nawet bez kosztów daje +9,1% rocznie w USD < SPY +13,6%; przy 1 pb za stronę +3,7%; odporność 0/3; specyfikacja `frozen/strategia-v16-zwrot-nocny.yaml`] Zwrot nocny, SPY** — Cooper, Cliff i Gulen (2008); Kelly i Clark (2011); Lou, Polk i Skouras (2019). Kupno SPY
   na zamknięciu, sprzedaż na otwarciu następnej sesji, codziennie; koszty jak w badaniu głównym za każdą stronę.
   Rodzina: mikrostruktura / pora dnia. Uwaga z góry: ok. 250 transakcji rocznie — oczekiwane odrzucenie przez
   koszty; badanie ma zmierzyć, ile z premii nocnej zostaje po kosztach. Dopisana 15.12.
16. **Premia za rentowność brutto (gross profitability), S&P 500** — Novy-Marx (2013), „The Other Side of Value:
   The Gross Profitability Premium”, Journal of Financial Economics 108(1). Miara: (przychody − koszt sprzedanych
   towarów) / aktywa ogółem (GP/A) z ostatniego rocznego sprawozdania (10-K), którego **data złożenia** jest przed
   dniem decyzji. Raz w roku, na ostatniej sesji czerwca (jak w publikacji: dane za rok obrotowy zakończony w
   poprzednim roku kalendarzowym), kupno najwyższego kwintyla GP/A spośród spółek S&P 500 bez finansowych (jak w
   publikacji), po równo, trzymanie 12 miesięcy; bez stopów i bez filtra reżimu. Rodzina: jakość / fundamenty
   (dotąd niebadana). Zgodna z wnioskami: pełna ekspozycja, obrót raz w roku. Dane: SEC XBRL companyfacts przez
   Alexandria (U13) — dostępne od ok. 2009 r., kredyty Firecrawl do sprawdzenia przed pobraniem. Uwaga z góry:
   kwintyl to ok. 80–90 spółek, więc przy małym kapitale i całych akcjach część kapitału zostanie w gotówce —
   zaangażowanie podamy w raporcie. Dopisana 16.12, parametry z publikacji, bez oglądania wyników na naszych danych.
17. **[ZBADANA 28.12 — odrzucona, `raport-cykl-fomc.md`: w USD CAGR −4,0% vs SPY +13,6% (w PLN −1,9% vs +16,0%), PF 0,89, EV −0,03 R, DD 55,6% w USD, Deflated Sharpe 0,00 przy 467 próbach; 393 pobyty w SPY, przed kosztami +0,23% na pobyt (trafność 61%) wobec 40 pb kosztu dwóch zmian; w próbie autorów 2011–2016 −1,0% vs SPY +12,2%, poza próbą 2017–2026 −5,7% vs +14,4% (USD); nawet przy 1 pb za stronę +4,9% < SPY; odporność 0/3; specyfikacja `frozen/strategia-v17-cykl-fomc.yaml`] Parzyste tygodnie cyklu FOMC, SPY / bony skarbowe** — Cieslak, Morse i Vissing-Jorgensen (2019), „Stock Returns
   over the FOMC Cycle”, Journal of Finance 74(5). Czas liczony w dniach roboczych (pon.–pt., bez weekendów) od dnia
   **planowanego** ogłoszenia FOMC (dzień 0; przy posiedzeniu dwudniowym drugi dzień), jak w publikacji: tydzień 0 =
   dni −1…3, tydzień 2 = dni 9…13, tydzień 4 = dni 19…23, tydzień 6 = dni 29…33 (tydzień 7 pomijany, jak u autorów).
   W dniach tygodni parzystych kapitał w SPY (kupno na zamknięciu dnia poprzedzającego pierwszy dzień tygodnia
   parzystego, sprzedaż na zamknięciu jego ostatniego dnia), w pozostałych dniach w BIL (bony skarbowe 1–3 mies.).
   Tylko posiedzenia planowane; daty z kalendarza FOMC znane z góry (Fed publikuje harmonogram na rok naprzód).
   Bez stopów i filtra reżimu. Rodzina: makro / polityka pieniężna (dotąd niebadana). Zgodna z wnioskami: ETF,
   jedna pozycja, ok. 25 zmian rocznie. Uwagi z góry: (1) publikacja obejmuje 1994–2016, więc tylko 2017–2026 to
   prawdziwy sprawdzian poza próbą autorów — raport poda oba okresy osobno; (2) SPY tylko przez ok. połowę dni,
   więc pobicie CAGR SPY wymaga, by efekt nadal był bardzo silny; (3) koszty jak w badaniu głównym za każdą zmianę.
   Dane: daty posiedzeń FOMC — Alexandria `federalreserve-gov` / `central-bank-communications/fomc_meetings` albo
   kalendarz federalreserve.gov (parser już jest w `history_lab.py`, U14); notowania SPY i BIL z Yahoo (BIL od 2007 r.).
   Dopisana 17.12, parametry z publikacji (definicja tygodni sprawdzona w tekście pracy), bez oglądania wyników na
   naszych danych.
18. **Odkup akcji własnych (net share issues), S&P 500** — Fama i French (2008), „Dissecting Anomalies”, Journal of
   Finance 63(4); Pontiff i Woodgate (2008), „Share Issuance and Cross-sectional Returns”, Journal of Finance 63(2).
   Miara jak w publikacji: NS = ln(akcje w obrocie na koniec roku obrotowego t−1 / akcje na koniec roku obrotowego
   t−2), liczby akcji skorygowane o splity. Liczby akcji z rocznych sprawozdań (10-K), których **data złożenia** jest
   przed dniem decyzji; brak danych = spółka pominięta. Raz w roku, na ostatniej sesji czerwca (jak u autorów:
   informacja z czerwca roku t prognozuje lipiec t – czerwiec t+1), kupno spółek S&P 500 z grupy „Negative Low”
   (NS < 0 i poniżej mediany ujemnych NS — najsilniejszy odkup), po równo, trzymanie 12 miesięcy; bez stopów i bez
   filtra reżimu. Rodzina: finanse przedsiębiorstw / decyzje zarządu o emisji i odkupie (dotąd niebadana; inna niż
   rentowność nr 16 — mechanizm to wyczucie wyceny przez zarząd, nie jakość zysków). Zgodna z wnioskami: pełna
   ekspozycja, obrót raz w roku. Dane: SEC XBRL companyfacts (U13, te same co dla nr 16) + splity z Yahoo. Uwagi z
   góry: (1) grupa to ok. 120–170 spółek, więc przy małym kapitale i całych akcjach część kapitału zostanie w gotówce
   — zaangażowanie w raporcie; (2) Fama i French podają, że efekt dotyczy też dużych spółek, ale Pontiff i Woodgate
   nie znaleźli go przed 1963 r. — to ostrzeżenie, że może być zjawiskiem okresowym. Dopisana 18.12, parametry z
   publikacji (definicja NS i termin sprawdzone w tekście pracy), bez oglądania wyników na naszych danych.
19. **[ZBADANA 29.12 — odrzucona, `raport-vix-styl.md`: w USD CAGR +10,0% vs SPY +10,6% i 50/50 IWD/IWF +10,4% (w PLN 10,5% vs SPY 11,1%, 50/50 11,0%), PF 0,82, EV −0,03 R (okres sygnału wobec 50/50), DD 50,3% w USD, Deflated Sharpe 0,44 przy 468 próbach; 130 okresów sygnału, łączna przewaga nad 50/50 −1 566 $ po kosztach, obrót 11× rocznie; 2004–2026 (start kursu USD/PLN); odporność 0/3; specyfikacja `frozen/strategia-v18-vix-styl.yaml`] Rotacja wartość/wzrost sygnałem VIX, ETF IWD/IWF** — Copeland i Copeland (1999), „Market Timing: Style and Size
   Rotation Using the VIX”, Financial Analysts Journal 55(2). Sygnał jak w publikacji: odchylenie VIX na zamknięciu
   od jego 75-sesyjnej średniej, (VIX − SMA75) / SMA75. Gdy ≥ +20% (autorzy: „20 procent lub więcej” to najlepsze
   podejście), kupno na zamknięciu tej sesji 100% IWD (Russell 1000 Value); gdy ≤ −20% — 100% IWF (Russell 1000
   Growth); pozycja trzymana 10 sesji (najdłuższy okres w tabeli reguł autorów — niski obrót, zgodnie z naszymi
   wnioskami), nowy sygnał w trakcie trzymania przedłuża/zmienia pozycję od następnego zamknięcia. Poza sygnałem
   kapitał 50/50 IWD/IWF (zawsze pełna ekspozycja na duże spółki USA). Wersja tylko długa — u autorów długa-krótka
   na indeksach BARRA 1994–1997 (927 sesji), więc 2001–2026 to prawdziwy sprawdzian poza próbą autorów. Odporność
   (z góry): próg ±10%, próg ±30%, trzymanie 3 sesje. Benchmarki: SPY oraz stałe 50/50 IWD/IWF. Rodzina: opcje /
   zmienność implikowana (dotąd niebadana; inna niż nr 7, który używał zmienności zrealizowanej i zmieniał
   ekspozycję). Dane: ^VIX, IWD, IWF z Yahoo (ETF od 2000 r.), darmowe. Uwagi z góry: (1) parametry wybrane z siatki
   autorów, więc ich wynik jest w próbie — nasz sprawdzian jest poza nią; (2) wersja długa zarabia najwyżej połowę
   różnicy wartość−wzrost; (3) w latach 2011–2026 wzrost mocno wyprzedzał wartość, więc domyślne 50/50 może przegrać
   z SPY niezależnie od sygnału — to porównamy wprost z benchmarkiem 50/50. Dopisana 21.12, parametry z publikacji,
   bez oglądania wyników na naszych danych.
20. **[ZBADANA 30.12 — odrzucona, `raport-usuniete-sp500.md`: w USD CAGR +13,3% vs SPY +13,5% (w PLN 15,8% vs 16,0%), PF 0,82, EV +0,03 R, DD 36,6% w USD, Deflated Sharpe 0,55 przy 469 próbach; 117 transakcji 2011–2026, pozycja vs SPY +0,87% przed i +0,22% po kosztach; tylko 38% usunięć ma notowania pod tickerem z pliku (U15); odporność 0/3; specyfikacja `frozen/strategia-v19-usuniete-sp500.yaml`] Odbicie po usunięciu z S&P 500, rdzeń SPY + spółki usunięte** — Chen, Noronha i Singal (2004), „The Price
   Response to S&P 500 Index Additions and Deletions: Evidence of Asymmetry and a New Explanation”, Journal of
   Finance 59(4); Harris i Gurel (1986). Wynik publikacji: spadek ceny usuniętych spółek wywołany sprzedażą funduszy
   indeksowych w pełni odrabia się w ciągu 60 sesji po dacie wejścia zmiany w życie. Reguła: kapitał domyślnie w
   SPY; na zamknięciu pierwszej sesji, w której spółka nie należy już do indeksu (data z historycznego składu, U15),
   kupno usuniętej spółki za 5% kapitału (ze sprzedaży SPY), trzymanie 60 sesji, potem powrót do SPY; najwyżej 20
   takich pozycji naraz; bez stopów. Spółka bez notowania w dniu wejścia (przejęcie, wycofanie z obrotu) jest
   pomijana — to wiadomo w chwili decyzji. Odporność (z góry): trzymanie 20 sesji; pozycja 10%; bez rdzenia SPY
   (pozostały kapitał w BIL). Rodzina: przepływy funduszy indeksowych / presja cenowa (dotąd niebadana). Zgodna z
   wnioskami: zawsze pełna ekspozycja (rdzeń SPY), mało pozycji, ok. 10–25 wejść rocznie. Dane: skład S&P 500 z
   datami (fja05680, już w kodzie) + notowania Yahoo; uwagi z góry: (1) usunięte spółki to często słabe firmy,
   część bez notowań w Yahoo pod dawnym tickerem — luka pokrycia w raporcie (U15); (2) dawniejsze prace (do 2002 r.)
   mówią o pełnym odbiciu, nowsze (Greenwood i Sammon 2022) o zanikaniu efektu indeksu — to sprawdzian, czy efekt
   przetrwał; (3) data ogłoszenia jest wcześniejsza niż data wejścia w życie, a my używamy tylko tej drugiej
   (publicznej), więc bez zaglądania w przyszłość. Dopisana 22.12, parametry z publikacji (60 sesji od daty
   wejścia w życie sprawdzone w źródłach), bez oglądania wyników na naszych danych.
21. **[ZBADANA 31.12 — odrzucona, `raport-fed-sektory.md`: w USD CAGR +10,5% = SPY +10,5% i = równa waga 6 ETF (w PLN 11,1% vs SPY 11,0%), DD 63,3% w USD (SPY 55,2%; łagodzenie 2007–2015 trzymało XLF w kryzysie), Deflated Sharpe 0,44 przy 470 próbach; 7 zmian reżimu 2004–2026, 21 „transakcji” (< 100, z góry informacyjne); odporność 0/2; specyfikacja `frozen/strategia-v20-fed-sektory.yaml`] Rotacja sektorów wg kierunku polityki Fed, ETF sektorowe (zawsze w akcjach)** — Conover, Jensen, Johnson i
   Mercer (2008), „Sector Rotation and Monetary Conditions”, Journal of Investing 17(1); tychże (2005), „Is Fed Policy
   Still Relevant for Investors?”, Financial Analysts Journal 61(1); Jensen, Mercer i Johnson (1996), JFE 40(2).
   Wynik publikacji: w okresach łagodzenia polityki (ostatnia zmiana stopy Fed w dół) sektory cykliczne mają o ponad
   26 pkt rocznie wyższe zwroty niż w okresach zacieśniania; w okresach zacieśniania przewagę mają sektory defensywne,
   a zysk rotacji powstaje głównie w złych latach rynku. Reguła: reżim = kierunek ostatniej zmiany docelowej stopy
   funduszy federalnych (do 2003 r. stopy dyskontowej, jak w publikacji); łagodzenie → 100% po równo w sektorach
   wskazanych w publikacji jako najbardziej wrażliwe (dobra cykliczne XLY, finanse XLF, technologia XLK);
   zacieśnianie → 100% po równo w klasycznych defensywnych (dobra podstawowe XLP, użyteczność XLU, ochrona zdrowia
   XLV); zmiana na otwarciu sesji po komunikacie FOMC; trzymanie do zmiany kierunku. Przypisanie ETF do grup to nasze
   tłumaczenie klasyfikacji publikacji, zapisane przed wynikiem. Odporność (z góry): zmiana z opóźnieniem 21 sesji;
   wszystkie 9 sektorów cyklicznych/defensywnych wg GICS zamiast trzech. Porównania: SPY i równa waga 6 ETF. Rodzina:
   makro / polityka pieniężna (dotąd niebadana). Zgodna z wnioskami: zawsze pełna ekspozycja, kilka zmian na dekadę,
   ETF. Dane: ETF sektorowe SPDR z Yahoo (od 12.1998); daty i kierunki zmian stóp — strona Fed (federalreserve.gov,
   historia stóp docelowych, dostępna z naszej sieci). Uwagi z góry: (1) 2008–2015 bez zmian stopy (zero) — cały
   okres to reżim łagodzenia; (2) mało zmian reżimu → mało „transakcji”, warunek ≥ 100 może być z góry niespełniony
   (wtedy badanie informacyjne, bramki nie luzujemy). Dopisana 23.12, parametry z publikacji, bez oglądania wyników.
22. **Odwrócenie długoterminowe („przegrani” 3 lat), S&P 500** — De Bondt i Thaler (1985), „Does the Stock Market
   Overreact?”, Journal of Finance 40(3); De Bondt i Thaler (1987), JF 42(3). Wynik publikacji: 35 spółek z
   najgorszym zwrotem z 36 miesięcy w kolejnych 36 miesiącach bije rynek o ok. 20 pkt łącznie, a zwycięzcy
   zostają w tyle (przesadna reakcja inwestorów). Reguła: na ostatniej sesji każdego roku ranking spółek należących
   wtedy do S&P 500 wg zwrotu z 36 miesięcy (z dywidendami); kupno 35 najsłabszych po równo, trzymanie 36 miesięcy;
   jak w publikacji bez stopów i bez filtra reżimu. Uzupełnienie (z góry): trzy nakładające się roczniki po 1/3
   kapitału, żeby kapitał był zawsze w pełni zaangażowany od trzeciego roku (pierwsze lata — gotówka w części
   jeszcze nie otwartych roczników, raportowane osobno). Odporność (z góry): trzymanie 12 miesięcy (jeden rocznik);
   50 spółek zamiast 35; ranking z 60 miesięcy. Porównania: SPY i równa waga S&P 500. Rodzina: długoterminowe
   odwrócenie / przesadna reakcja (inna niż odwrócenie 5-dniowe nr 12 i momentum nr 1 — horyzont lat, nie dni ani
   miesięcy). Zgodna z wnioskami: pełna ekspozycja, obrót raz w roku, bez kalendarza zdarzeń spółek. Dane: notowania
   Yahoo + skład historyczny S&P 500 (już w kodzie). Uwaga z góry: najsłabsze spółki częściej znikają z Yahoo
   (przejęcia, upadłości) — skrzywienie przetrwania działa na korzyść wyniku; luka pokrycia w raporcie i wymóg
   pobicia równej wagi. Dopisana 24.12, parametry z publikacji, bez oglądania wyników.
23. **Sezonowość zwrotów sektorów (ten sam miesiąc w poprzednich latach), ETF sektorowe** — Keloharju, Linnainmaa i
   Nyberg (2016), „Return Seasonalities”, Journal of Finance 71(4); Heston i Sadka (2008), „Seasonality in the
   Cross-Section of Stock Returns”, Journal of Financial Economics 87(2). Wynik publikacji: aktywa (spółki, branże,
   kraje, czynniki) z wysokim średnim zwrotem w danym miesiącu kalendarzowym w poprzednich latach mają wyższy zwrot
   w tym samym miesiącu w kolejnych latach; efekt trwa do 20 lat wstecz i występuje także w portfelach branżowych.
   Reguła: na otwarciu pierwszej sesji każdego miesiąca ranking ETF sektorowych SPDR wg średniego zwrotu w tym samym
   miesiącu kalendarzowym z ostatnich do 20 lat (jak w publikacji; ETF bierze udział od 5 lat historii), kupno 3
   najwyżej ocenionych po równo, trzymanie do następnego miesiąca; bez stopów i bez filtra reżimu. Odporność
   (z góry): 1 ETF; 5 ETF; okno 10 lat. Porównania: SPY i równa waga ETF sektorowych. Rodzina: sezonowość
   przekrojowa (inna niż efekty kalendarzowe indeksu nr 5, 13, 15 — porównuje aktywa między sobą, zawsze w pełni w
   akcjach). Zgodna z wnioskami: pełna ekspozycja, 3 pozycje, ETF. Dane: ETF sektorowe SPDR z Yahoo (od 12.1998),
   darmowe; pierwszy ranking z 5 lat historii możliwy od 2004 r. Uwagi z góry: (1) rebalans co miesiąc to obrót do
   kilkunastu razy kapitału rocznie — koszty jak w badaniu głównym; (2) w publikacji efekt jest najsilniejszy dla
   pojedynczych spółek, dla branż słabszy — to sprawdzian, czy wersja ETF w ogóle go zachowuje. Dopisana 28.12,
   parametry z publikacji, bez oglądania wyników na naszych danych.
24. **Dryf po splicie akcji, rdzeń SPY + spółki po splicie** — Ikenberry, Rankine i Stice (1996), „What Do Stock
   Splits Really Signal?”, Journal of Financial and Quantitative Analysis 31(3); Desai i Jain (1997), „Long-Run
   Common Stock Returns following Stock Splits and Reverse Splits”, Journal of Business 70(3). Wynik publikacji:
   spółki po splicie (podziale akcji) mają w kolejnym roku zwrot ok. 7–8 pkt wyższy niż porównywalne spółki
   (zarząd sygnalizuje wiarę w dalszy wzrost), a po splicie odwrotnym — niższy. Reguła: kapitał domyślnie w SPY; na
   zamknięciu pierwszej sesji od dnia notowania „po splicie” (ex-date, dzień publiczny) spółki należącej wtedy do
   S&P 500, przy splicie zwykłym o współczynniku ≥ 1,25 (jak w publikacjach: splity ≥ 5 do 4), kupno tej spółki za
   5% kapitału (ze sprzedaży SPY), trzymanie 12 miesięcy (252 sesje), potem powrót do SPY; najwyżej 20 takich
   pozycji naraz; bez stopów. Uzupełnienie (z góry): używamy daty notowania po splicie, nie daty ogłoszenia
   (ogłoszenia nie ma w danych) — część efektu z okresu ogłoszenie → podział nam umyka, ale publikacje mierzą dryf
   także od tej daty (Desai i Jain). Odporność (z góry): trzymanie 6 miesięcy; pozycja 10%; bez rdzenia SPY (reszta
   w BIL). Porównania: SPY i równa waga S&P 500. Rodzina: zdarzenia korporacyjne / sygnał zarządu (inna niż
   kalendarz wyników nr 3, 14 — zdarzenie rzadkie, trzymanie rok, nie dni). Zgodna z wnioskami: zawsze pełna
   ekspozycja (rdzeń SPY), mało pozycji, niski obrót (kilkanaście wejść rocznie). Dane: historia splitów z Yahoo
   (`Ticker.splits`, darmowa) + skład historyczny S&P 500 i notowania (już w kodzie). Uwagi z góry: (1) w latach
   2011–2026 splity są rzadsze niż w próbie autorów (1975–1990), więc warunek ≥ 100 transakcji może być niespełniony
   (wtedy badanie informacyjne, bramki nie luzujemy); (2) splity robią głównie spółki po dużych wzrostach — efekt
   częściowo pokrywa się z momentum, raport poda to wprost. Dopisana 29.12, parametry z publikacji, bez oglądania
   wyników na naszych danych.
25. **„Psy Dow” — 10 spółek DJIA o najwyższej stopie dywidendy, rebalans roczny** — McQueen, Shields i Thorley
   (1997), „Does the »Dow-10 Investment Strategy« Beat the Dow Statistically and Economically?”, Financial
   Analysts Journal 53(4); O'Higgins i Downes (1991),
   „Beating the Dow”. Wynik publikacji: 10 spółek z 30 w DJIA o najwyższej stopie dywidendy, kupionych po równo na
   koniec roku i trzymanych rok, biło DJIA o ok. 3 pkt rocznie (1946–1995), ale po korekcie o ryzyko, koszty i podatki
   przewaga malała — to sprawdzian, czy cokolwiek zostało. Reguła: na zamknięciu ostatniej sesji roku stopa dywidendy
   = suma dywidend wypłaconych (dzień ex) w ostatnich 12 miesiącach / cena zamknięcia, liczona dla 30 spółek należących
   wtedy do DJIA; kupno 10 najwyższych po równo, trzymanie do ostatniej sesji następnego roku, potem rebalans; zawsze
   100% w akcjach. Odporność (z góry): 5 spółek („Small Dogs” — 5 najtańszych z 10, O'Higgins); 20 spółek; skład
   bieżący DJIA zamiast historycznego (pokazuje skrzywienie przetrwania). Porównania: SPY, DIA i równa waga 30 spółek
   DJIA. Rodzina: dochód / stopa dywidendy (wartość przez dywidendę) — dotąd niebadana (inna niż momentum, odwrócenie
   nr 22, niska zmienność nr 4). Zgodna z wnioskami: pełna ekspozycja, 10 pozycji, obrót raz w roku. Dane: dywidendy i
   ceny z Yahoo (darmowe, `Ticker.dividends`); historyczny skład DJIA — brak w kodzie, darmowe źródło: lista zmian
   składu w Wikipedii („Historical components of the Dow Jones Industrial Average”) → dopisane jako U17. Uwagi z góry:
   (1) od 2011 w DJIA zmienia się ok. 1–2 spółek rocznie, więc skład historyczny łatwo odtworzyć ręcznie z datami;
   (2) 15 lat × 10 pozycji = ok. 150 transakcji — warunek ≥ 100 spełniony tylko przy liczeniu każdej pozycji rocznej
   jako transakcji. Dopisana 30.12, parametry z publikacji, bez oglądania wyników na naszych danych.
26. **Spółki wydzielone (spin-off) ze spółek S&P 500, rdzeń SPY + satelita** — Cusatis, Miles i Woolridge (1993),
   „Restructuring through Spinoffs: The Stock Market Evidence”, Journal of Financial Economics 33(3); McConnell i
   Ovtchinnikov (2004), „Predictability of Long-Term Spinoff Returns”, Journal of Investment Management 2(3). Wynik
   publikacji: spółki wydzielone (i ich spółki-matki) mają w ciągu 3 lat od wydzielenia istotnie wyższe zwroty niż
   porównywalne spółki (u Cusatisa i in. ok. +30 pkt w 36 miesięcy dla wydzielonych), efekt skupiony w spółkach
   przejmowanych później; McConnell i Ovtchinnikov potwierdzają go na nowszych danych. Reguła: kapitał domyślnie w SPY;
   na zamknięciu pierwszej sesji normalnego obrotu spółki wydzielonej ze spółki należącej wtedy do S&P 500 — kupno tej
   spółki za 5% wartości portfela (ze sprzedaży SPY), trzymanie 36 miesięcy (756 sesji), potem powrót do SPY; najwyżej
   20 pozycji naraz; bez stopów; przejęcie w trakcie = zamknięcie po ostatniej cenie. Odporność (z góry): trzymanie
   12 miesięcy; wejście po 21 sesjach (po okresie przymusowej sprzedaży przez fundusze indeksowe spółki-matki); bez
   rdzenia SPY (reszta w BIL). Porównania: SPY i równa waga S&P 500. Rodzina: restrukturyzacje / wydzielenia spółek
   (dotąd niebadana; inna niż przepływy indeksowe nr 20 — tu zdarzenie korporacyjne zmieniające firmę). Zgodna z
   wnioskami: rdzeń SPY (pełna ekspozycja), mało pozycji, kilka–kilkanaście wejść rocznie, trzymanie latami (niski
   obrót). Dane: notowania z Yahoo (darmowe); lista wydzieleń ze spółek S&P 500 z datami pierwszej sesji — BRAK w
   kodzie: darmowe źródła to formularze Form 10-12B w EDGAR (sec.gov) i listy w Wikipedii → dopisane jako U18. Uwagi z
   góry: (1) w 2011–2026 wydzieleń ze spółek S&P 500 jest ok. 5–15 rocznie, więc warunek ≥ 100 transakcji jest na
   granicy; (2) spółki wydzielone często trafiają same do S&P 500 — to nie jest wybór pod przetrwanie, bo lista
   wydzieleń powstaje z daty zdarzenia, nie z dzisiejszego składu. Dopisana 31.12, parametry z publikacji, bez
   oglądania wyników na naszych danych.

Zasada kolejki: najwyżej jedna nowa hipoteza dziennie; nowe hipotezy dopisuje się tylko z literatury, z parametrami
z publikacji, bez oglądania wyników na naszych danych; każda wydłuża rejestr prób i podnosi poprzeczkę następnym.

Wyniki już zbadane (odrzucone): trend SEPA (DD), pullback, mean reversion akcji, ORB, momentum spółek 12-1 (v2),
GEM, GTAA, RSI2 na ETF, rotacja ETF GPW, trend wieloaktywowy (nr 12), bliskość szczytu 52 tyg. (nr 5), odwrócenie krótkoterminowe (nr 6), efekt Halloween (nr 13), premia za ogłoszenie wyników (nr 14), zwrot nocny (nr 15), cykl FOMC (nr 17), VIX a styl (nr 19), usunięte z S&P 500 (nr 20), Fed a sektory (nr 21).

## 5. Zasady zawodowe, których system pilnuje sam

- Brak udowodnionej przewagi = brak handlu („nie handluj” to też decyzja).
- Parametry zapisane przed testem; wynik nie zmienia progów.
- Każda transakcja w dzienniku z oceną: zasady tak/nie, emocja, błąd.
- Na żywo tylko po bramce + 30 dniach papieru zgodnych z badaniem + Twoim potwierdzeniu każdego zlecenia.
