# 11. Nadzór pracy – symulacja (generowane: `python -m nadzor raport`)

Wirtualny grblHAL (`nadzor/wirtualny.py`) + beton + czujnik mocy frezarki + wzorzec na posadzce; nadzór
(`nadzor/nadzorca.py`) steruje tylko przez `!`, nadpisanie posuwu 0x91/0x92 i zatrzymanie strumienia.
Program: wariant B, 4 rowki 150 mm frezem diamentowym fi 6 na 0,5 mm, 600 mm/min.
F_dop = 28,0 N (pełny łańcuch ugięć z docs/09, ≤ ½ poślizgu ramy), wstrzymanie powyżej 56,0 N.
**To symulacja – nie pomiar.** Model mocy: P = P_jałowy + u·MRR/η + szum 3 W.

| id | scenariusz | koniec | czas [s] | siła maks. [N] | czas > F_dop [s] | posuw (mediana) | u z dziennika | reakcja nadzoru |
|---|---|---|---:|---:|---:|---:|---:|---|
| S1 | jastrych / zaprawa u 4 – praca normalna | zakonczone | 87,3 | 22,2 | 0,0 | 100 % | 4,00 | — |
| S2 | beton u 8 – bez nadzoru (tylko zapis) | zakonczone | 87,3 | 43,8 | 59,6 | 100 % | 8,00 | — |
| S3 | beton u 8 – z nadzorem | zakonczone | 133,2 | 42,3 | 2,0 | 60 % | 8,00 | 7,9 s POSUW; 8,5 s POSUW; 9,2 s POSUW … |
| S4 | ziarno granitu fi 16 (u 15) w 3. rowku, czujnik 10 Hz | wstrzymane | 57,5 | 80,6 | 0,0 | 100 % | 5,00 | 57,5 s WSTRZYMANIE |
| S5 | to samo ziarno, czujnik 1 Hz (gniazdko z pomiarem) | zakonczone | 87,3 | 27,4 | 0,0 | 100 % | 5,01 | — |
| S6 | frez wysunięty z tulejki / złamany od linii 10 | wstrzymane | 31,2 | 27,6 | 0,0 | 100 % | 5,00 | 31,2 s WSTRZYMANIE |
| S7 | ALARM:1 po linii 9 (krańcówka / E-stop) | alarm | 25,9 | 27,6 | 0,0 | 100 % | 5,00 | 25,9 s STOP |
| S8 | Pn:P od linii 8 (sonda opuszczona albo zwarcie przewodu) | wstrzymane | 22,9 | 27,6 | 0,0 | 100 % | 5,00 | 22,9 s WSTRZYMANIE |
| S9 | czujnik mocy przestaje odpowiadać po 10 s (beton u 8) | zakonczone | 133,2 | 42,3 | 2,0 | 80 % | 7,99 | 7,9 s POSUW; 8,5 s POSUW; 9,2 s POSUW … |
| S10 | zgubione kroki Y +0,30 mm po linii 10 – kontrola po zadaniu | zakonczone | 180,2 | 27,6 | 0,0 | 100 % | 5,00 | krańcówka X −0,003; krańcówka Y −0,304; krążek Z 0,005; wzorzec X 0,000, Y 0,300 mm → ZGUBIONE KROKI |
| S11 | poślizg ramy X +0,40 mm po linii 10 – kontrola po zadaniu | zakonczone | 180,2 | 27,6 | 0,0 | 100 % | 5,00 | krańcówka X −0,003; krańcówka Y −0,004; krążek Z 0,000; wzorzec X 0,400, Y 0,000 mm → POŚLIZG RAMY |

## Co z tego wynika

- **Zwykły beton u 8 (S2 → S3):** przejazd z docs/02 daje 44 N, czyli ponad F_dop – bez nadzoru przez 60 s skrawania rowek wychodzi poza tolerancję 0,5 mm. Z nadzorem posuw schodzi do 60 %, przekroczenie trwa 2,0 s (czas reakcji), zadanie trwa 133 zamiast 87 s. Wniosek dla CAM: dla betonu u ≈ 8 posuw ~350 mm/min albo przejście 0,3 mm.
- **Ziarno granitu (S4 vs S5):** czujnik 10 Hz wstrzymuje od razu po wejściu frezu w ziarno (siła 81 N > 56 N); gniazdko 1 Hz ziarna **nie widzi** (zapisane maks. 27 N, a rzeczywista siła przez ~1,6 s to ~81 N – blisko progu, przy którym silniki Y utykają, 91 N). Do betonu czujnik ≥ 10 Hz jest warunkiem, nie opcją.
- **Frez wysunięty (S6):** wykryty po 2 s braku mocy. W betonie sygnał jest silny (oczekiwane ≥ 100 W przy u ≥ 2), więc reguła działa także dla lekkich przejść – inaczej niż napisy V-bitem w drewnie.
- **Alarm, sonda (S7, S8):** zatrzymanie natychmiast. Pn:P w trakcie pracy oznacza, że sonda autolevel (stopka 15 mm poniżej frezu) jest opuszczona albo przewód zwiera – dalsza praca wbiłaby ją w posadzkę.
- **Awaria czujnika (S9):** adaptacja wyłączona, posuw zostaje na ostatnim bezpiecznym poziomie.
- **Zgubione kroki (S10) i poślizg ramy (S11):** w trakcie pracy niewidoczne. Po zadaniu: krańcówki widzą tylko zgubione kroki (jadą razem z ramą); **poślizg ramy widzi wyłącznie wzorzec przyklejony do posadzki** (skosy 45° → przesunięcie XY zamienia się na zmianę wysokości dotyku sondy). Oba razem rozróżniają przyczynę: krańcówka przesunięta → kroki; krańcówki w porządku, wzorzec przesunięty → rama.

