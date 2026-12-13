# 17. Serwis: czyszczenie, części zużywalne, wymiany

Interwały są **szacunkami projektowymi – NIEZWERYFIKOWANE**. Rzeczywiste interwały ustala się z dziennika
pierwszych 50 h pracy (zużycie frezów, luz, przepływ odciągu). Przed każdą czynnością serwisową: STOP, wyłącznik
Q1, wtyczka wyjęta. Hamulec Z jest wtedy zaciągnięty, a przeciwwaga trzyma wózek.

## 1. Czyszczenie (pył krzemionkowy)

| kiedy | co | jak | nie wolno |
|---|---|---|---|
| po każdym zadaniu | posadzka, stopki, rama | odkurzacz klasy M/H (X1), ssawka szczelinowa; potem ściereczka wilgotna | zamiatanie na sucho, sprężone powietrze, dmuchawa |
| po każdym zadaniu | czujnik długości (kapturek, labirynt), podkładka, wzorce S7 i S7b | odkurzacz + pędzel; tłoczek wcisnąć 5× palcem – ma wracać bez zacięć; inaczej ZABLOKOWANY przy następnym pomiarze | smar na tłoczku (wiąże pył) |
| po każdym zadaniu | sonda boczna: stopka, trzpień, ramię | odkurzacz; 10 rozłożeń i schowań na sucho | olej |
| co 20 min pracy i na koniec | filtr odciągu | otrząsanie mechanizmem odkurzacza; pomiar przepływu (T-P1) | otwieranie zbiornika w pomieszczeniu bez półmaski |
| co tydzień (szac.) | szyny i kółka V (POM), śruby Tr8, śruba kulowa Z | odkurzacz, ściereczka; śruby trapezowe na sucho albo smar PTFE na sucho | smar stały na śrubach trapezowych |
| co tydzień (szac.) | skrzynka elektryczna z zewnątrz, dławnice | odkurzacz; oględziny przewodów w łańcuchu i przy wózkach | otwieranie skrzynki pod napięciem |

Worek i filtr odkurzacza wymienia się w półmasce P100. Worek zamyka się w worku foliowym. Odpad traktuje się
jak pył budowlany zawierający krzemionkę (przepisy lokalne).

## 2. Części zużywalne

| część | BOM | objaw zużycia / kryterium wymiany | interwał (szac.) |
|---|---|---|---|
| frez diamentowy | – (narzędzie) | dłuższy czas / większa moc z nadzoru (docs/10), postrzępione krawędzie rowka; po wymianie **tylko pomiar frezu** (docs/16) | wg dziennika |
| szczotka osłony | W4 | szczelina > 3 mm do posadzki przy Z = 0, widoczny pył spod szczotki | 20–50 h |
| filtr odciągu | X1 | przepływ po otrząsaniu < 90 CFM (T-P1) | wg producenta |
| kółka V POM (Y, X) | N1 | luz wózka po regulacji mimośrodem, płaskie miejsca, T-M3 > 0,10 mm | 200 h |
| nakrętki antyluzowe Tr8 | N4 | luz osi > 0,10 mm mimo dociągnięcia (T-M3) | 200 h |
| gumy stopek | R5 | twardnienie, pęknięcia, pył wbity w gumę; próba ciągnięcia < 106 N (docs/15) | co 3 miesiące oględziny |
| taśma VHB wzorców S7 i S7b | S7 | wzorzec nie trzyma się posadzki – nowa taśma przy każdym nowym miejscu | każde ustawienie |
| mikrołączniki sondy / czujnika / krańcówek | S5, E5 | nieciągłe przełączanie, T-S1 / T-L1 poza progiem | wg testów |
| sprężyna przeciwwagi Z | N11 | niewyważenie > 2 × 0,5 N po regulacji (docs/04 D.7); producent podaje 3000 cykli wysuwu dla tej sprężyny | sprawdzać co miesiąc; wymiana po 3000 pełnych cyklach Z (licznik `serwis.json` aktualizowany przez `nadzor uruchom`: droga Z z raportów stanu / (2 × skok Z)) |
| hamulec Z | N9b | test opadania > 0,1 mm (docs/04 D.7) | co miesiąc test |
| szczotki silnika frezarki | W1 | wg instrukcji Makita | wg producenta |

## 3. Wymiany wymagające uwagi

- **Wyjęcie frezarki z obejmy**: przy wyłączonym zasilaniu hamulec Z jest zaciągnięty. Bez ciężaru frezarki
  przeciwwaga ciągnie wózek w górę siłą do 21,6 N (docs/02). Przed zwolnieniem obejmy podeprzeć wózek klinem
  na ograniczniku. Nie włączać zasilania bez frezarki albo bez masy zastępczej 1,6 kg.
- **Wymiana sprężyny przeciwwagi**: wózek oparty na ograniczniku dolnym. Taśmę sprężyny odpinać trzymając ją
  ręką – zwija się z siłą ~35 N (rękawice). Po wymianie wyważenie: docs/04 D.7.
- **Po uderzeniu w czujnik długości albo podkładkę**: kontrola trzpieniem wzorcowym (docs/16 rozdz. 4); przy
  |Δ| > 0,02 mm ponowna kalibracja D.
- **Po wymianie mikrołącznika sondy bocznej**: T-S1 (powtarzalność) i T-E2/T-E3 (stany i blokada frezarki).
- **Po każdej zmianie w skrzynce elektrycznej**: testy T-E1…T-E8 z docs/06 przed zasileniem frezarki
  (etap 3 odbioru, docs/14). Zmiana w łańcuchu bezpieczeństwa wymaga ponownej oceny specjalisty.
