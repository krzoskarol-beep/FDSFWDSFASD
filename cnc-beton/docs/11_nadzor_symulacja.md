# 11. Nadzór pracy – symulacja (generowane: `python -m nadzor raport`)

Wirtualny grblHAL (`nadzor/wirtualny.py`) + beton + czujnik mocy frezarki + wzorzec na posadzce; nadzór
(`nadzor/nadzorca.py`) steruje tylko przez `!`, nadpisanie posuwu 0x91/0x92 i zatrzymanie strumienia.
Program: wariant B, 4 rowki 150 mm frezem diamentowym fi 6 na 0,5 mm, 600 mm/min.
F_dop = 39,0 N (mniejsza z: pełny łańcuch ugięć 42,4 N i ½ siły, przy której rama rusza obrotem, 78,0 N – docs/09 rozdz. 4), wstrzymanie powyżej 62,4 N.
**To symulacja – nie pomiar.** Model mocy: P = P_jałowy + u·MRR/η + szum 3 W.

| id | scenariusz | koniec | czas [s] | siła maks. [N] | czas > F_dop [s] | posuw (mediana) | u z dziennika | reakcja nadzoru |
|---|---|---|---:|---:|---:|---:|---:|---|
| S1 | jastrych / zaprawa u 4 – praca normalna | zakonczone | 87,3 | 22,2 | 0,0 | 100 % | 4,00 | — |
| S2 | beton u 8 – bez nadzoru (tylko zapis) | zakonczone | 87,3 | 43,8 | 59,6 | 100 % | 8,00 | — |
| S3 | beton u 8 – z nadzorem | zakonczone | 104,5 | 42,3 | 0,3 | 80 % | 8,00 | 7,9 s POSUW; 9,4 s POSUW |
| S4 | ziarno granitu fi 16 (u 25) w 3. rowku, czujnik 10 Hz | wstrzymane | 57,5 | 134,6 | 0,0 | 100 % | 5,00 | 57,5 s WSTRZYMANIE |
| S5 | to samo ziarno, czujnik 1 Hz (gniazdko z pomiarem) | zakonczone | 87,3 | 27,4 | 0,0 | 100 % | 5,01 | — |
| S6 | frez wysunięty z tulejki / złamany od linii 10 | wstrzymane | 31,2 | 27,6 | 0,0 | 100 % | 5,00 | 31,2 s WSTRZYMANIE |
| S7 | ALARM:1 po linii 9 (krańcówka / E-stop) | alarm | 25,9 | 27,6 | 0,0 | 100 % | 5,00 | 25,9 s STOP |
| S8 | brak Pn:P od linii 8 (sonda rozłożona albo zwarcie przewodu) | wstrzymane | 22,9 | 27,6 | 0,0 | 100 % | 5,00 | 22,9 s WSTRZYMANIE |
| S9 | czujnik mocy przestaje odpowiadać po 10 s (beton u 8) | zakonczone | 104,5 | 42,3 | 0,3 | 90 % | 7,99 | 7,9 s POSUW; 9,4 s POSUW; 10,0 s UWAGA |
| S10 | zgubione kroki Y +0,30 mm po linii 10 – kontrola po zadaniu | zakonczone | 152,2 | 27,6 | 0,0 | 100 % | 5,00 | krańcówka X 0,000; krańcówka Y −0,300; wierzch wzorca Z −0,001; wzorzec X −0,001, Y 0,299 mm → ZGUBIONE KROKI |
| S11 | poślizg ramy X +0,40 mm po linii 10 – kontrola po zadaniu | zakonczone | 152,2 | 27,6 | 0,0 | 100 % | 5,00 | krańcówka X 0,000; krańcówka Y 0,000; wierzch wzorca Z −0,001; wzorzec X 0,399, Y −0,001 mm → POŚLIZG RAMY |

## Co z tego wynika

- **Zwykły beton u 8 (S2 → S3):** przejazd z docs/02 daje 44 N, czyli ponad F_dop – bez nadzoru przez 60 s skrawania rowek wychodzi poza tolerancję 0,5 mm. Z nadzorem posuw schodzi do 80 %, przekroczenie trwa 0,3 s (czas reakcji), zadanie trwa 104 zamiast 87 s. Wniosek dla CAM (calc/weryfikacja.py): dla betonu u ≈ 8 posuw ≤ 542 mm/min, dla kruszywa granitowego u ≈ 25 ≤ 173 mm/min albo płytsze przejście.
- **Ziarno granitu (S4 vs S5):** czujnik 10 Hz wstrzymuje od razu po wejściu frezu w ziarno (siła 135 N > 62 N); gniazdko 1 Hz ziarna **nie widzi** (zapisane maks. 27 N, a rzeczywista siła w ziarnie dochodzi do 135 N; rama rusza przy 78 N z obrotem, 116 N w samym przesunięciu – docs/09). Do betonu czujnik ≥ 10 Hz jest warunkiem, nie opcją. Uwaga: przy 600 mm/min ostatnia próbka przed wstrzymaniem (135 N) jest powyżej siły poślizgu ramy – wstrzymanie nie wyklucza przesunięcia, dlatego po każdym wstrzymaniu obowiązuje kontrola punktu odniesienia na posadzce (docs/15), a w strefie kruszywa posuw z CAM jak wyżej.
- **Frez wysunięty (S6):** wykryty po 2 s braku mocy. W betonie sygnał jest silny (oczekiwane ≥ 100 W przy u ≥ 2), więc reguła działa także dla lekkich przejść – inaczej niż napisy V-bitem w drewnie.
- **Alarm, sonda (S7, S8):** zatrzymanie natychmiast. Schowana sonda autolevel rozwiera obwód (S_dep), więc przez całe zadanie raport ma pokazywać Pn:P (docs/04). Brak P przy pracującej frezarce oznacza, że sonda (stopka 15 mm poniżej frezu) jest rozłożona albo przewód zwiera – dalsza praca wbiłaby ją w posadzkę.
- **Awaria czujnika (S9):** adaptacja wyłączona, posuw zostaje na ostatnim bezpiecznym poziomie.
- **Zgubione kroki (S10) i poślizg ramy (S11):** w trakcie pracy niewidoczne. Po zadaniu: krańcówki widzą tylko zgubione kroki (jadą razem z ramą); **poślizg ramy widzi wyłącznie wzorzec przyklejony do posadzki** (skosy 45° → przesunięcie XY zamienia się na zmianę wysokości dotyku sondy). Oba razem rozróżniają przyczynę: krańcówka przesunięta → kroki; krańcówki w porządku, wzorzec przesunięty → rama.

