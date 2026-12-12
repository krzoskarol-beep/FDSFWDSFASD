# Pełna analiza spółek z raportu brokerskiego (notowania do 2026-12-09)

Analiza osobista, poza systemem: **nie jest poradą inwestycyjną i nie przeszła bramki walidacji**. Metoda i progi werdyktu w nagłówku `analiza_spolek.py` (ustalone przed uruchomieniem).

## Podsumowanie

| Spółka | Kurs $ | Od 1.01 | Od szczytu | Wycena pes. / baz. / opt. $ | Baz. vs kurs | Wzrost wymagany przez cenę | 12 mies.: szansa zysku / +20% / −20% | Werdykt |
|---|---:|---:|---:|---|---:|---:|---|---|
| MU (Micron Technology, Inc.) | 739.08 | +159% | -39% | 191 / 643 / 1478 | -13% | +19.9%/rok | 52% / 42% / 35% | **OMIJAJ** |
| NVDA (NVIDIA Corporation) | 132.82 | -29% | -44% | 28 / 59 / 113 | -56% | +21.8%/rok | 59% / 44% / 23% | **OMIJAJ** |
| STX (Seagate Technology Holdings PLC) | 537.92 | +96% | -51% | 65 / 173 / 367 | -68% | +26.7%/rok | 54% / 41% / 32% | **OMIJAJ** |
| WDC (Western Digital Corporation) | 315.12 | +83% | -58% | 26 / 108 / 262 | -66% | +34.7%/rok | 55% / 42% / 32% | **OMIJAJ** |
| AMAT (Applied Materials, Inc.) | 325.98 | +27% | -55% | 107 / 146 / 201 | -55% | +15.0%/rok | 56% / 41% / 26% | **OMIJAJ** |
| ORCL (Oracle Corporation) | 99.35 | -48% | -60% | — / — / — | — | —/rok | 60% / 47% / 25% | **OMIJAJ** |
| LRCX (Lam Research Corporation) | 191.72 | +13% | -56% | 52 / 75 / 110 | -61% | +17.6%/rok | 58% / 44% / 26% | **OMIJAJ** |
| NEM (Newmont Corporation) | 114.58 | +16% | -15% | 39 / 96 / 198 | -17% | +15.0%/rok | 57% / 40% / 23% | **OMIJAJ** |
| SNDK (Sandisk Corporation) | 93.42 | +215% | -68% | 33 / 121 / 285 | +30% | +15.1%/rok | 51% / 45% / 42% | **OMIJAJ** |
| EOG (EOG Resources, Inc.) | 150.11 | +47% | -9% | 119 / 148 / 175 | -2% | +2.8%/rok | 63% / 34% / 10% | **TRZYMAJ / OBSERWUJ** |
| COP (ConocoPhillips) | 136.12 | +50% | -11% | 103 / 129 / 156 | -5% | +3.4%/rok | 61% / 34% / 13% | **TRZYMAJ / OBSERWUJ** |

Wzrost wymagany przez cenę = o ile rocznie przez 10 lat musi rosnąć średni wolny przepływ gotówki z ostatnich lat, żeby dzisiejszy kurs był uczciwy (przy 9% oczekiwanej stopie zwrotu).

## MU — Micron Technology, Inc. (Technology)

- Kurs 739.08 $; od 1.01 +159%; od szczytu 52 tyg. -39%; trend spadkowy (pod SMA200); zmienność 89%/rok.
- C/Z prognozowany 3.6, bieżący 8.9; analitycy: średnia rekomendacja 1.37 (45), cel +96%.
- Wolny przepływ gotówki (mld $): 2023: -6.1, 2024: 0.1, 2025: 1.7, 2026: 59.0; stopa FCF 7.0%; dług netto -38.3 mld $.
- Wycena DCF: pesymistyczny 191 $ (-74%); bazowy 643 $ (-13%); optymistyczny 1478 $ (+100%).
- Monte Carlo 12 mies.: mediana +4%, 90% wyników od -65% do +209%; szansa zysku 52%, ≥ +20% 42%, ≤ −20% 35%.
- Historia spółki po podobnym obsunięciu (44 przypadków): po 6 mies. mediana +2% (zysk w 52%); po 12 mies. mediana +5% (zysk w 51%, 43 przypadków).
- **Werdykt: OMIJAJ.**

## NVDA — NVIDIA Corporation (Technology)

- Kurs 132.82 $; od 1.01 -29%; od szczytu 52 tyg. -44%; trend spadkowy (pod SMA200); zmienność 53%/rok.
- C/Z prognozowany 8.0, bieżący 14.0; analitycy: średnia rekomendacja 1.66 (59), cel +77%.
- Wolny przepływ gotówki (mld $): 2023: 3.8, 2024: 27.0, 2025: 60.9, 2026: 96.7; stopa FCF 3.0%; dług netto -51.5 mld $.
- Wycena DCF: pesymistyczny 28 $ (-79%); bazowy 59 $ (-56%); optymistyczny 113 $ (-15%).
- Monte Carlo 12 mies.: mediana +12%, 90% wyników od -47% do +130%; szansa zysku 59%, ≥ +20% 44%, ≤ −20% 23%.
- Historia spółki po podobnym obsunięciu (26 przypadków): po 6 mies. mediana +13% (zysk w 58%); po 12 mies. mediana +34% (zysk w 65%, 26 przypadków).
- **Werdykt: OMIJAJ.**

## STX — Seagate Technology Holdings PLC (Technology)

- Kurs 537.92 $; od 1.01 +96%; od szczytu 52 tyg. -51%; trend spadkowy (pod SMA200); zmienność 80%/rok.
- C/Z prognozowany 8.4, bieżący 28.2; analitycy: średnia rekomendacja 1.50 (24), cel +81%.
- Wolny przepływ gotówki (mld $): 2023: 0.6, 2024: 0.7, 2025: 0.8, 2026: 3.1; stopa FCF 2.5%; dług netto 2.2 mld $.
- Wycena DCF: pesymistyczny 65 $ (-88%); bazowy 173 $ (-68%); optymistyczny 367 $ (-32%).
- Monte Carlo 12 mies.: mediana +6%, 90% wyników od -60% do +181%; szansa zysku 54%, ≥ +20% 41%, ≤ −20% 32%.
- Historia spółki po podobnym obsunięciu (10 przypadków): po 6 mies. mediana +8% (zysk w 60%); po 12 mies. mediana +46% (zysk w 80%, 10 przypadków).
- **Werdykt: OMIJAJ.**

## WDC — Western Digital Corporation (Technology)

- Kurs 315.12 $; od 1.01 +83%; od szczytu 52 tyg. -58%; trend spadkowy (pod SMA200); zmienność 86%/rok.
- C/Z prognozowany 7.9, bieżący 10.5; analitycy: średnia rekomendacja 1.50 (24), cel +81%.
- Wolny przepływ gotówki (mld $): 2023: -1.2, 2024: -0.8, 2025: 1.3, 2026: 3.5; stopa FCF 3.0%; dług netto -0.5 mld $.
- Wycena DCF: pesymistyczny 26 $ (-92%); bazowy 108 $ (-66%); optymistyczny 262 $ (-17%).
- Monte Carlo 12 mies.: mediana +7%, 90% wyników od -60% do +181%; szansa zysku 55%, ≥ +20% 42%, ≤ −20% 32%.
- Historia spółki po podobnym obsunięciu (16 przypadków): po 6 mies. mediana +35% (zysk w 81%); po 12 mies. mediana +77% (zysk w 94%, 16 przypadków).
- **Werdykt: OMIJAJ.**

## AMAT — Applied Materials, Inc. (Technology)

- Kurs 325.98 $; od 1.01 +27%; od szczytu 52 tyg. -55%; trend spadkowy (pod SMA200); zmienność 67%/rok.
- C/Z prognozowany 13.1, bieżący 25.1; analitycy: średnia rekomendacja 1.45 (35), cel +71%.
- Wolny przepływ gotówki (mld $): 2022: 4.6, 2023: 7.6, 2024: 7.5, 2025: 5.7; stopa FCF 2.2%; dług netto -1.5 mld $.
- Wycena DCF: pesymistyczny 107 $ (-67%); bazowy 146 $ (-55%); optymistyczny 201 $ (-38%).
- Monte Carlo 12 mies.: mediana +8%, 90% wyników od -51% do +132%; szansa zysku 56%, ≥ +20% 41%, ≤ −20% 26%.
- Historia spółki po podobnym obsunięciu (7 przypadków): po 6 mies. mediana +32% (zysk w 100%); po 12 mies. mediana +56% (zysk w 100%, 7 przypadków).
- **Werdykt: OMIJAJ.**

## ORCL — Oracle Corporation (Technology)

- Kurs 99.35 $; od 1.01 -48%; od szczytu 52 tyg. -60%; trend spadkowy (pod SMA200); zmienność 62%/rok.
- C/Z prognozowany 9.0, bieżący 15.2; analitycy: średnia rekomendacja 1.49 (41), cel +129%.
- Wolny przepływ gotówki (mld $): 2023: 8.5, 2024: 11.8, 2025: -0.4, 2026: -23.7; stopa FCF -7.6%; dług netto 124.3 mld $.
- Wycena DCF: pesymistyczny — $ (—); bazowy — $ (—); optymistyczny — $ (—).
- Monte Carlo 12 mies.: mediana +15%, 90% wyników od -53% do +170%; szansa zysku 60%, ≥ +20% 47%, ≤ −20% 25%.
- Historia spółki po podobnym obsunięciu (7 przypadków): po 6 mies. mediana -8% (zysk w 29%); po 12 mies. mediana -29% (zysk w 33%, 6 przypadków).
- **Werdykt: OMIJAJ.**

## LRCX — Lam Research Corporation (Technology)

- Kurs 191.72 $; od 1.01 +13%; od szczytu 52 tyg. -56%; trend spadkowy (pod SMA200); zmienność 72%/rok.
- C/Z prognozowany 15.6, bieżący 28.6; analitycy: średnia rekomendacja 1.38 (30), cel +85%.
- Wolny przepływ gotówki (mld $): 2023: 4.7, 2024: 4.3, 2025: 5.4, 2026: 4.9; stopa FCF 2.0%; dług netto -1.8 mld $.
- Wycena DCF: pesymistyczny 52 $ (-73%); bazowy 75 $ (-61%); optymistyczny 110 $ (-42%).
- Monte Carlo 12 mies.: mediana +11%, 90% wyników od -53% do +139%; szansa zysku 58%, ≥ +20% 44%, ≤ −20% 26%.
- Historia spółki po podobnym obsunięciu (6 przypadków): po 6 mies. mediana +16% (zysk w 83%); po 12 mies. mediana +64% (zysk w 83%, 6 przypadków).
- **Werdykt: OMIJAJ.**

## NEM — Newmont Corporation (Basic Materials)

- Kurs 114.58 $; od 1.01 +16%; od szczytu 52 tyg. -15%; trend wzrostowy (nad SMA200); zmienność 50%/rok.
- C/Z prognozowany 11.5, bieżący 13.3; analitycy: średnia rekomendacja 1.62 (15), cel +16%.
- Wolny przepływ gotówki (mld $): 2022: 1.1, 2023: 0.1, 2024: 3.0, 2025: 7.3; stopa FCF 6.1%; dług netto -2.7 mld $.
- Wycena DCF: pesymistyczny 39 $ (-66%); bazowy 96 $ (-17%); optymistyczny 198 $ (+73%).
- Monte Carlo 12 mies.: mediana +8%, 90% wyników od -45% do +106%; szansa zysku 57%, ≥ +20% 40%, ≤ −20% 23%.
- Historia spółki po podobnym obsunięciu (84 przypadków): po 6 mies. mediana +0% (zysk w 50%); po 12 mies. mediana +7% (zysk w 63%, 82 przypadków).
- **Werdykt: OMIJAJ.**

## SNDK — Sandisk Corporation (Technology)

- Kurs 93.42 $; od 1.01 +215%; od szczytu 52 tyg. -68%; trend spadkowy (pod SMA200); zmienność 115%/rok.
- C/Z prognozowany 2.6, bieżący 6.1; analitycy: średnia rekomendacja 1.48 (24), cel +153%.
- Wolny przepływ gotówki (mld $): 2023: -0.9, 2024: -0.5, 2025: -0.1, 2026: 11.5; stopa FCF 10.8%; dług netto -4.6 mld $.
- Wycena DCF: pesymistyczny 33 $ (-65%); bazowy 121 $ (+30%); optymistyczny 285 $ (+205%).
- Monte Carlo 12 mies.: mediana +1%, 90% wyników od -87% do +627%; szansa zysku 51%, ≥ +20% 45%, ≤ −20% 42%.
- **Werdykt: OMIJAJ.**

## EOG — EOG Resources, Inc. (Energy)

- Kurs 150.11 $; od 1.01 +47%; od szczytu 52 tyg. -9%; trend wzrostowy (nad SMA200); zmienność 30%/rok.
- C/Z prognozowany 8.8, bieżący 9.7; analitycy: średnia rekomendacja 2.42 (29), cel +11%.
- Wolny przepływ gotówki (mld $): 2022: 6.1, 2023: 5.2, 2024: 5.8, 2025: 3.5; stopa FCF 4.4%; dług netto 5.0 mld $.
- Wycena DCF: pesymistyczny 119 $ (-20%); bazowy 148 $ (-2%); optymistyczny 175 $ (+17%).
- Monte Carlo 12 mies.: mediana +8%, 90% wyników od -26% do +62%; szansa zysku 63%, ≥ +20% 34%, ≤ −20% 10%.
- Historia spółki po podobnym obsunięciu (71 przypadków): po 6 mies. mediana +5% (zysk w 62%); po 12 mies. mediana +9% (zysk w 67%, 69 przypadków).
- **Werdykt: TRZYMAJ / OBSERWUJ.**

## COP — ConocoPhillips (Energy)

- Kurs 136.12 $; od 1.01 +50%; od szczytu 52 tyg. -11%; trend wzrostowy (nad SMA200); zmienność 32%/rok.
- C/Z prognozowany 12.0, bieżący 14.3; analitycy: średnia rekomendacja 2.03 (28), cel +13%.
- Wolny przepływ gotówki (mld $): 2022: 18.2, 2023: 8.7, 2024: 8.0, 2025: 7.2; stopa FCF 4.5%; dług netto 16.5 mld $.
- Wycena DCF: pesymistyczny 103 $ (-25%); bazowy 129 $ (-5%); optymistyczny 156 $ (+15%).
- Monte Carlo 12 mies.: mediana +8%, 90% wyników od -29% do +69%; szansa zysku 61%, ≥ +20% 34%, ≤ −20% 13%.
- Historia spółki po podobnym obsunięciu (88 przypadków): po 6 mies. mediana +7% (zysk w 64%); po 12 mies. mediana +13% (zysk w 65%, 86 przypadków).
- **Werdykt: TRZYMAJ / OBSERWUJ.**

## Ograniczenia

- DCF jest tak dobry jak założenia: stały wzrost 0/5/10% i średni FCF z najwyżej 5 lat. Dla firm w gwałtownej zmianie (np. pamięci po boomie AI) przyszłość może być zupełnie inna niż średnia.
- Monte Carlo przenosi zmienność, nie kierunek — szanse wzrostu bliskie 60% wynikają z założonego 8% dryfu.
- Historia spółki to kilka–kilkanaście przypadków: wskazówka, nie statystyka.
- Liczba akcji = kapitalizacja / kurs z Yahoo (bilans bywa sprzed podziału akcji — tak było z SNDK).
- System (50 prób od 2011) nie znalazł sposobu wyboru spółek, który po kosztach bije S&P 500 w PLN.
