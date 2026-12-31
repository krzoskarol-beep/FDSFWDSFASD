# Wnioski z badań — czego nauczyło nas 56 prób

Plik prowadzony codziennie (rutyna 22:37, krok 6): po każdym badaniu 1–3 zdania, co z wyniku wynika dla następnych
hipotez. Wnioski kierują **wyborem rodziny** kolejnych hipotez, nigdy parametrami (te zawsze z literatury, zapisane
przed obejrzeniem danych). Papierowy trening, nie porada inwestycyjna.

Stan 15.12.2026: rejestr `rejestr-prob.json` — 56 prób, **żadna nie przeszła bramki**. Okres 2011–2026, koszty
jak w badaniu głównym, wynik w PLN i w USD.

## Wnioski ogólne

1. **SPY jest bardzo trudny do pobicia po kosztach w latach 2011–2026.** Hossa prowadzona przez największe spółki:
   każda strategia, która odchodziła od pełnej ekspozycji na S&P 500 (gotówka, obligacje, mniej spółek), traciła
   na zysku więcej, niż zyskiwała na obsunięciu. SPY: ok. +13% rocznie w USD, obsunięcie 34%.
2. **Strategie obronne zmniejszają obsunięcie, ale nie poprawiają wyniku na jednostkę ryzyka.** Zmienność docelowa
   na SPY (v8, Sharpe 0,84 vs 0,82, DSR 0,85) była najbliżej; trend wieloaktywowy (v10), niska zmienność (v11), GEM
   i GTAA dały mniej zysku przy podobnym albo gorszym Sharpe. Tę samą redukcję ryzyka daje prostsza mieszanka SPY
   + krótkie obligacje.
3. **Sygnały wyboru spółek mają przewagę brutto, którą zjadają koszty i gotówka.** PEAD (+1,1% na sygnał), podwyżki
   rekomendacji (+1,5%), Berkshire 13F (+2,3% na kwartał) — po kosztach, przy ograniczonej liczbie pozycji i
   gotówce między sygnałami przegrywają z SPY. Liczone względem SPY w tym samym czasie (v9) — wynik ujemny.
   Rodzina „trend/momentum na spółkach” jest wyczerpana: momentum 12-1 (v2) i bliskość szczytu 52 tyg. (v12, brutto
   ok. 6% rocznie w PLN) przegrywają z SPY nawet przed kosztami — tu nie ma przewagi do zjedzenia.
   Odwrócenie krótkoterminowe (v13) ma drobną przewagę brutto (ok. +0,3% na transakcję), ale tygodniowa rotacja
   kosztuje ok. 5 pkt rocznie — strategie o wysokim obrocie na spółkach z góry przegrywają z kosztami.
4. **Mały kapitał i całe akcje to ukryty koszt.** Przy 10 000 zł (ok. 2 400 $) i 20 spółkach średnio tylko 81%
   kapitału było w akcjach (v11). Strategie wielu spółek są z góry upośledzone; u brokera z akcjami ułamkowymi
   problem znika, ale wtedy trzeba to zapisać w specyfikacji przed badaniem.
5. **Wielokrotne testowanie podnosi poprzeczkę.** Najlepszy Sharpe spodziewany z czystego przypadku przy 57 próbach
   to ok. 0,58 rocznie; sam SPY miałby Deflated Sharpe ok. 0,85, czyli też poniżej 0,95. Bramka jest celowo surowa:
   strategia musi być wyraźnie lepsza, nie „trochę”. Od 17.12 rejestr liczy też 405 reguł laboratorium strategii
   (razem 462 próby, 463 z v13): próg przypadku na tym samym okresie rośnie z ok. 0,58 do ok. 0,76 Sharpe'a rocznie.

## Co z tego wynika dla nowych hipotez

- Szukać rozwiązań **z pełną ekspozycją na rynek akcji** (sezonowość, przesunięcie w czasie, dobór momentu na SPY),
  a nie z długimi okresami w gotówce.
- Preferować **niski obrót** (koszty) i **mało pozycji albo ETF** (problem całych akcji).
- Każda nowa hipoteza z **innej rodziny** niż ostatnio odrzucone, żeby uczyć się o różnych mechanizmach, a nie
  testować warianty tej samej idei (to byłoby strojenie pod dane).

## Dziennik wniosków (po każdym badaniu)

- 15.12 — nr 4, niska zmienność (v11): mniejsze obsunięcie, ale zysk o połowę niższy od SPY i niższy Sharpe;
  anomalia niskiej zmienności nie zadziałała w hossie spółek wzrostowych. Następne: inne rodziny (sezonowość,
  premia za ogłoszenie wyników, zwrot nocny).
- 15.12 wieczór — trening i forward: w dniu spadku SPY o 1,3% portfele treningowe straciły mniej tylko dlatego, że
  ~70% kapitału leży w gotówce; część w akcjach (wybór „jakość” i „wieloryby”) spadła tyle co rynek lub więcej, a
  najmocniej spółka o wysokiej zmienności (HOOD). To potwierdza wniosek ogólny: porównywać trzeba przy pełnej
  ekspozycji. Dla wyboru rodzin: po sezonowości i zdarzeniach kalendarzowych (13–15) warto sprawdzić rodzinę
  „jakość / fundamenty”, do której jest już darmowe źródło z datą publikacji (U13).
- 16.12 — nr 5, bliskość szczytu 52 tyg. (v12): 1501 transakcji, PF 1,25, w USD +2,4% rocznie vs SPY +13,2%,
  Deflated Sharpe 0,09; przegrywa z SPY nawet przed kosztami i przy przeskalowaniu do pełnej ekspozycji, odporność 0/4.
  Wniosek: koniec z wariantami momentum na spółkach (v2, v12) — kolejne hipotezy z innych rodzin (sezonowość 13,
  zdarzenia 14, pora dnia 15, fundamenty 16). Trening: portfele „analitycy” i „zbieg” prowadzą dzięki jednej branży
  (półprzewodniki/pamięci) — przy ocenie portfeli trzeba patrzeć na koncentrację sektorową, nie tylko na wynik.
- 17.12 — nr 6, odwrócenie krótkoterminowe (v13): 6368 transakcji, PF 1,04, w USD −0,1% rocznie vs SPY +13,4%,
  Deflated Sharpe 0,00 przy 463 próbach (od dziś rejestr liczy też 405 reguł laboratorium). Brutto ok. 7,3% w PLN —
  efekt jest, ale koszty tygodniowej rotacji zabierają ok. 5 pkt rocznie, a i brutto jest za SPY. Wniosek dla rodzin:
  odpada wszystko z wysokim obrotem na pojedynczych spółkach (podobnie spodziewamy się po zwrocie nocnym, nr 15);
  pierwszeństwo mają pomysły z pełną ekspozycją i niskim obrotem — sezonowość (13), fundamenty (16), cykl FOMC (17,
  nowa, rodzina makro). Trening: dzień silnego odbicia SPY wygrały portfele skupione w półprzewodnikach — to beta
  sektora, nie dowód wyboru spółek. Forward v1 bez zamkniętych transakcji — za wcześnie na porównanie.
- 18.12 — nr 13, efekt Halloween (v14): w USD +7,0% rocznie vs SPY +13,3% i mieszanka 50/50 SPY/SHY +7,4%,
  DD 33,7% (tyle co SPY, bo krach Covid wypadł w „dobrym” półroczu), Deflated Sharpe 0,24 przy 464 próbach,
  95 transakcji < 100. Na naszych danych SPY zarabiał też w „złym” półroczu (+1,07%/mies. vs +1,30%), więc
  wyjście z rynku na pół roku kosztuje ok. 6 pkt rocznie. Wniosek: sezonowość, która wyłącza ekspozycję, ma ten
  sam problem co filtry reżimu — w długiej hossie przegrywa przez czas w gotówce; a obsunięcia nie zmniejsza,
  jeśli krach trafi w sezon. Rodziny sezonowe (przełom miesiąca nr 2, Halloween nr 13) zamknięte. Następne:
  fundamenty (16, 18 — wspólne dane U13), cykl FOMC (17), zdarzenia (14).
- 21.12 — bez badania hipotezy: dzień poszedł na dwa błędy źródła składu S&P 500 (nowa kolumna, potem zmiana nazwy
  pliku i przepisanie historii sprzed 2019 r. na tickery z dnia notowania). Wniosek: dane zewnętrzne mogą zmienić się
  bez ostrzeżenia, a to zmienia uniwersum wstecznie — raporty nowych badań muszą zapisywać wersję źródła (U15), a
  starszych wyników nie przeliczamy pod nowe dane. Nowa hipoteza 19 z dotąd niebadanej rodziny opcji / zmienności
  implikowanej (rotacja wartość/wzrost sygnałem VIX), zgodnie z wnioskami: ETF, zawsze pełna ekspozycja.
- 22.12 — bez badania hipotezy (ulepszenie dnia = błąd znaleziony dziś): yfinance przy odmowie Yahoo (401 „Invalid
  Crumb”) loguje błąd i oddaje pustą tabelę, a my liczyliśmy to jak sukces. Wniosek ogólny dla danych: „brak
  wyników” i „błąd pobrania” trzeba rozróżniać jawnie, inaczej raport po cichu opiera się na starych danych. Trening:
  przewaga portfeli opartych na jednym sektorze zniknęła w dwa dni — potwierdza, że oceniamy tylko przy kontroli
  koncentracji. Nowa hipoteza 20 z rodziny przepływów funduszy indeksowych (odbicie po usunięciu z S&P 500), z
  rdzeniem SPY, żeby zachować pełną ekspozycję.
- 23.12 — hipoteza 14 (premia za ogłoszenie wyników) odrzucona: przed kosztami +0,47% na sygnał w ok. 7 sesji, czyli
  tyle co zwykły dryf rynku; po kosztach i przy 4347 transakcjach PF 1,00, w USD −2,1% rocznie vs SPY +13,6%. Czwarta
  odrzucona hipoteza oparta na kalendarzu zdarzeń spółek (PEAD, podwyżki, Halloween, premia wyników): efekty z
  literatury sprzed 2010 r. na naszych danych 2011–2026 nie przeżywają kosztów. Kolejne rodziny: makro/polityka
  pieniężna (nr 21), przepływy indeksowe (nr 20), fundamenty (nr 16, 18) — z pełną ekspozycją i niskim obrotem;
  strategie o wysokim obrocie zdarzeniowym odkładamy.
- 24.12 — hipoteza 15 (zwrot nocny SPY) odrzucona: premia nocna na naszych danych istnieje (2011–2026: same noce
  +302%, same sesje +92%), ale to tylko +3,7 pb na noc — mniej niż koszt jednej strony (10 pb); nawet bez kosztów
  +9,1% rocznie w USD < SPY +13,6%, bo w dzień kapitał leży bezczynnie. Wniosek ogólny: rozbijanie trzymania SPY na
  kawałki (pora dnia, kalendarz, sezon) traci na kosztach i na czasie poza rynkiem — rodzina „wyjście z rynku na
  część czasu” jest zamknięta. Forward: korekta notowań Yahoo zablokowała test (U16) — dane źródłowe zmieniają się
  wstecz, więc zapisane wykonania muszą być faktami, a nie wynikiem ponownego przeliczenia.
- 28.12 — hipoteza 17 (parzyste tygodnie cyklu FOMC) odrzucona: przed kosztami pobyty w SPY dają +0,23% (trafność
  61%), ale 25 pobytów rocznie po 40 pb kosztu zjada cały zysk, a poza próbą autorów (2017–2026) efekt jest słabszy
  niż samo trzymanie SPY. Drugi z rzędu dowód (po nr 15), że rodzina „SPY tylko przez część czasu” przegrywa z SPY
  na kosztach i na czasie poza rynkiem — kolejne hipotezy z tej rodziny (np. nr 21 rotacja wg Fed) oceniamy
  ostrzej: muszą być zawsze w pełni w akcjach. Następne rodziny: sezonowość przekrojowa (nr 23), fundamenty (16, 18
  — czekają na U13), przepływy indeksowe (nr 20).
- 29.12 — hipoteza 19 (rotacja wartość/wzrost sygnałem VIX) odrzucona: sygnały VIX po kosztach przegrały z
  zwykłym 50/50 IWD/IWF (−1 566 $ łącznie, PF 0,82), a 50/50 i tak minimalnie przegrało z SPY. Wniosek ogólny:
  timing stylu krótkimi sygnałami (10 sesji) ma ten sam problem co timing rynku — obrót ~11× rocznie zjada małą
  przewagę. Rodzina „zmienność implikowana jako sygnał krótkoterminowy” zamknięta; z kolejki zostają rodziny
  wolnoobrotowe: przepływy indeksowe (20), długie odwrócenie (22), sezonowość przekrojowa (23), splity (24),
  fundamenty (16, 18 — U13).
- 30.12 — hipoteza 20 (odbicie po usunięciu z S&P 500) odrzucona: pozycje dały względem SPY +0,87% przed i +0,22%
  po kosztach w 60 sesji — efekt istnieje, ale jest za mały, by przy 5% kapitału na pozycję podnieść wynik całości
  (+13,3% vs SPY +13,5% w USD). Lekcja o danych: badania na spółkach usuniętych z indeksu wymagają sprawdzenia, czy
  ticker w Yahoo to wciąż ta sama spółka (pierwszy przebieg kupował CPWR po 0,003 $) — 62% usunięć nie ma notowań.
  Rodzina „przepływy indeksowe” bez przewagi po kosztach; kolejne: polityka Fed (21), długie odwrócenie (22),
  sezonowość przekrojowa (23), splity (24), dywidendy (25).
- 31.12 — hipoteza 21 (rotacja sektorów wg polityki Fed) odrzucona: w USD remis z SPY (+10,5%) przy większym
  obsunięciu (63%), bo „łagodzenie” 2007–2015 trzymało finanse przez kryzys 2008 — sygnał makro o kilku zmianach na
  dekadę to w praktyce kilka dużych zakładów, a nie przewaga statystyczna (21 transakcji). Wniosek dla rodzin: makro
  z rzadkim sygnałem nie da się zweryfikować bramką (za mało prób); lepiej rodziny z wieloma niezależnymi zdarzeniami
  i niskim obrotem na zdarzenie (splity 24, wydzielenia 26, dywidendy 25).
