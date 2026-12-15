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
4. **Mały kapitał i całe akcje to ukryty koszt.** Przy 10 000 zł (ok. 2 400 $) i 20 spółkach średnio tylko 81%
   kapitału było w akcjach (v11). Strategie wielu spółek są z góry upośledzone; u brokera z akcjami ułamkowymi
   problem znika, ale wtedy trzeba to zapisać w specyfikacji przed badaniem.
5. **Wielokrotne testowanie podnosi poprzeczkę.** Najlepszy Sharpe spodziewany z czystego przypadku przy 56 próbach
   to ok. 0,58 rocznie; sam SPY miałby Deflated Sharpe ok. 0,85, czyli też poniżej 0,95. Bramka jest celowo surowa:
   strategia musi być wyraźnie lepsza, nie „trochę”.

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
