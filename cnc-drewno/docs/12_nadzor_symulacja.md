# 12. Nadzór pracy – symulacja (generowane: `python -m nadzor raport`)

Wirtualny grblHAL (`../cnc-beton/nadzor/wirtualny.py`) + materiał + czujnik mocy frezarki; nadzór
(`../cnc-beton/nadzor/nadzorca.py`, wspólny z betonem) steruje tylko przez `!`, nadpisanie posuwu 0x91/0x92 i zatrzymanie strumienia. Program: wariant B, 4 rowki
300 mm frezem 1/4" na 2 mm, 1500 mm/min. F_dop i współczynniki z docs/02.
**To symulacja – nie pomiar.** Model mocy: P = P_jałowy + u·MRR/η + szum 3 W.

| id | scenariusz | koniec | czas [s] | siła maks. [N] | czas > F_dop [s] | posuw (mediana) | u z dziennika | reakcja nadzoru |
|---|---|---|---:|---:|---:|---:|---:|---|
| S1 | sosna u 0,08 – praca normalna | zakonczone | 76,9 | 12,7 | 0,0 | 100 % | 0,080 | — |
| S2 | dąb u 0,15 – bez nadzoru (tylko zapis) | zakonczone | 76,9 | 22,6 | 47,8 | 100 % | 0,150 | — |
| S3 | dąb u 0,15 – z nadzorem | zakonczone | 111,0 | 21,6 | 1,8 | 60 % | 0,150 | 6,1 s POSUW; 6,7 s POSUW; 7,4 s POSUW … |
| S4 | sęk u 0,35 Ø20 mm w trzecim rowku, czujnik 10 Hz | wstrzymane | 50,8 | 49,5 | 0,0 | 100 % | 0,080 | 50,8 s WSTRZYMANIE |
| S5 | ten sam sęk, czujnik 1 Hz (gniazdko z pomiarem) | zakonczone | 76,9 | 13,2 | 0,0 | 100 % | 0,080 | — |
| S6 | frez złamany od linii 10 | wstrzymane | 27,6 | 12,7 | 0,0 | 100 % | 0,079 | 27,6 s WSTRZYMANIE |
| S7 | ALARM:1 po linii 9 (krańcówka / E-stop) | alarm | 24,2 | 12,7 | 0,0 | 100 % | 0,080 | 24,2 s STOP |
| S8 | Pn:P w trakcie pracy od linii 8 (krążek w gnieździe) | wstrzymane | 18,2 | 12,7 | 0,0 | 100 % | 0,080 | 18,2 s WSTRZYMANIE |
| S9 | czujnik mocy przestaje odpowiadać po 10 s (dąb) | zakonczone | 111,0 | 21,6 | 1,8 | 70 % | 0,148 | 6,1 s POSUW; 6,7 s POSUW; 7,4 s POSUW … |
| S10 | zgubione kroki X +0,30 mm po linii 10 – kontrola po zadaniu | zakonczone | 117,3 | 12,7 | 0,0 | 100 % | 0,080 | X: −0,303 mm WYKRYTE; Z: −0,003 mm OK |

## Co z tego wynika

- **Twarde drewno (S2 → S3):** bez nadzoru siła przekracza F_dop przez 48 s (maks. 23 N, czyli ugięcie poza tolerancją 0,20 mm). Z nadzorem posuw schodzi do 60 %, przekroczenie trwa 1,8 s (czas reakcji), zadanie trwa 111 zamiast 77 s.
- **Sęk (S4 vs S5):** czujnik 10 Hz (przekładnik prądowy) wstrzymuje przy 50 N; gniazdko z pomiarem 1 Hz sęka **nie widzi** (maks. 13 N) – nadaje się tylko do trendu (gatunek drewna, tępienie frezu), nie do zdarzeń krótszych niż ~2 s.
- **Złamany frez (S6):** wykryty po 2 s braku mocy przy G1 poniżej wierzchu – tylko gdy oczekiwana moc skrawania > 4σ szumu (B tak; napisy V-bitem A – nie, ich moc to pojedyncze waty).
- **Alarm, sonda (S7, S8):** zatrzymanie strumienia / wstrzymanie natychmiast; to dubluje blokady sprzętowe, nie zastępuje ich.
- **Awaria czujnika (S9):** adaptacja wyłączona, posuw zostaje na ostatnim bezpiecznym poziomie, praca kończy się normalnie.
- **Zgubione kroki (S10):** w trakcie pracy niewidoczne (MPos = pozycja zadana, silniki bez enkoderów); wykryte po zadaniu przez porównanie punktu zadziałania krańcówki X i krążka Z przed/po (rozdzielczość ~0,005 mm przy 3 mm/min).

