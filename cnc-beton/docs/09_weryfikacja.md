# 09. Niezależna weryfikacja obliczeń (generowane: `python calc/weryfikacja.py`)

docs/02 sprawdza składniki osobno. Tu ta sama maszyna policzona **pełnym łańcuchem** od końca narzędzia do
posadzki i **drugą metodą** (bryły sztywne 3D, MES). Nic tu nie jest pomiarem. Założenia spoza `parametry.py`
(sztywność kółek osiowo, frezarki bocznie, stołu Z, gumy stopek) są te same co w `cnc-drewno` i są losowane w
Monte Carlo (rozdz. 5).

## 1. Pełny łańcuch na końcu narzędzia – wariant B (Fxy 30 N, Fz 30 N)

**X** – łącznie 94 N/mm, ugięcie **0,320 mm** (docs/02 liczy z tego 0,079 mm):

| element | k [N/mm] | ugięcie [mm] | udział |
|---|---:|---:|---:|
| wózek X – obrót wokół pionu (ramię frez–nakrętka 158) | 399 | 0,075 | 23 % |
| napęd X | 421 | 0,071 | 22 % |
| wózek X – pochylenie (baza 100, ramię 147) | 462 | 0,065 | 20 % |
| szyny Y bocznie (2 szt., 910 mm, stopka środkowa) | 662 | 0,045 | 14 % |
| stół Z bocznie [oszac.] | 1500 | 0,020 | 6 % |
| stopki – ścinanie gumy (6) [oszac.] | 1608 | 0,019 | 6 % |
| frezarka + uchwyt bocznie [oszac.] | 2000 | 0,015 | 5 % |
| narzędzie fi 6, wysięg 20 | 4771 | 0,006 | 2 % |
| kółka wózków Y osiowo (8) | 8000 | 0,004 | 1 % |

**Y** – łącznie 118 N/mm, ugięcie **0,255 mm** (docs/02 liczy z tego 0,116 mm):

| element | k [N/mm] | ugięcie [mm] | udział |
|---|---:|---:|---:|
| wózek X – przechył (rzędy kółek 101,2 mm, tor 2080) | 473 | 0,063 | 25 % |
| wózki Y – pochylenie (jak docs/02) | 665 | 0,045 | 18 % |
| napęd Y (2 śruby) | 761 | 0,039 | 15 % |
| belka – zginanie poziome | 1333 | 0,022 | 9 % |
| stół Z bocznie [oszac.] | 1500 | 0,020 | 8 % |
| stopki – ścinanie gumy (6) [oszac.] | 1608 | 0,019 | 7 % |
| belka – skręcanie | 1760 | 0,017 | 7 % |
| frezarka + uchwyt bocznie [oszac.] | 2000 | 0,015 | 6 % |
| wózek X – kółka osiowo (4) | 4000 | 0,007 | 3 % |
| narzędzie fi 6, wysięg 20 | 4771 | 0,006 | 2 % |

**Z** – łącznie 218 N/mm, ugięcie **0,138 mm** (docs/02 liczy z tego 0,048 mm):

| element | k [N/mm] | ugięcie [mm] | udział |
|---|---:|---:|---:|
| wózek X – przechył od Fz·e (e = 128, rzędy 101,2) | 629 | 0,048 | 35 % |
| wózki Y – pochylenie od Fz·e | 884 | 0,034 | 25 % |
| wózek X – kółka promieniowo (docs/02) | 2000 | 0,015 | 11 % |
| belka – skręcanie od Fz·e | 2341 | 0,013 | 9 % |
| frezarka osiowo / uchwyt (docs/02) | 3000 | 0,010 | 7 % |
| wózki Y – kółka promieniowo (docs/02) | 4000 | 0,007 | 5 % |
| szyny Y pionowo (2 szt.) | 5916 | 0,005 | 4 % |
| belka – zginanie pionowe | 6375 | 0,005 | 3 % |
| stół Z (docs/02) | 50000 | 0,001 | 0 % |
| stopki – ściskanie gumy (6) [oszac.] | 122564 | 0,000 | 0 % |

| oś | docs/02 (składniki, które liczy) | pełny łańcuch | tolerancja | wynik |
|---|---:|---:|---|---|
| X | 0,079 | 0,320 + ½ luzu 0,047 | ≤ 0,50 (TOL_BOK) | TAK |
| Y | 0,116 | 0,255 + ½ luzu 0,048 | ≤ 0,50 | TAK |
| Z | 0,048 | 0,138 | ≤ 0,30 (TOL_GLEBOKOSC) | TAK |

Siła dopuszczalna w XY (ugięcie + ½ luzu ≤ 0,50 mm): **42,4 N** – zapas +41 % względem B.

**Czego brakowało w docs/02:**

- **Y: przechył wózka X na torze** (przed K1: tor 2040, rzędy kółek tylko 61,2 mm) – był największym składnikiem Y,
  w docs/02 rozdz. 3 nie występuje (liczona jest belka i wózki Y). Od rewizji K1 baza ma tor 2080 (rzędy 101,2 mm).
- **Z: przechył wózka X i skręcanie belki od Fz·e** (narzędzie 128 mm przed belką) – docs/02 rozdz. 4 liczy Fz
  tak, jakby działała w osi belki. Skutek: grawer płytszy niż w docs/02; korekta głębokości po T-G2 (docs/06)
  kompensuje część stałą, zmiana Fz wzdłuż litery zostaje.
- **X: obrót wózka X wokół pionu i pochylenie** (Fx 158 mm przed nakrętką X) oraz **ścinanie gumy stopek**.
- **Napęd: łożysko KP08 i silnik** – docs/02 rozdz. 5 liczy tylko rdzeń i nakrętkę. Silnik Y przy 17,5 % prądu (wymóg poślizgu, docs/04) ma 3184 N/mm – mniej niż rdzeń śruby.
- Szyny Y: rozpiętość między podporami 455 mm (stopki środkowe – rewizja K1); śruby: 890 mm (Y) i 700,7 mm (X) między osiami łożysk z `geometria.py` (do K1 obliczenia miały 760 i 720 mm).

## 2. Druga metoda: bryły sztywne 3D

Każde kółko (promieniowo K, osiowo Kax) i każda nakrętka jako osobna sprężyna w położeniu z CAD; macierz 12×12.
Zastępuje wzory b²K/h² w łańcuchu; reszta łańcucha bez zmian.

| oś | położenie narzędzia | wzory [N/mm] | bryły [N/mm] | łańcuch [mm] | z bryłami [mm] |
|---|---|---:|---:|---:|---:|
| X | środek | 139 | 174 | 0,320 | 0,277 |
| Y | środek | 193 | 265 | 0,255 | 0,212 |
| Z | środek | 288 | 318 | 0,138 | 0,128 |
| X | brzeg pola +200 | 139 | 174 | 0,320 | 0,277 |
| Y | brzeg pola +200 | 193 | 246 | 0,255 | 0,221 |
| Z | brzeg pola +200 | 288 | 313 | 0,138 | 0,129 |

Model brył daje we wszystkich osiach ugięcie nie większe niż łańcuch (najwyżej o 17 % mniej –
rozkład sił między kółkami, przy torze 2080 rzędy kółek są dalej od siebie). Łańcuch szeregowy jest więc
ostrożniejszy i to on wyznacza F_dop; kółka promieniowo jak w docs/02 – bez napięcia wstępnego.

## 3. MES belki i szyny zamiast wzorów

| przypadek | wzór [mm/N] | MES [mm/N] | różnica |
|---|---:|---:|---:|
| belka, siła w środku (ugiecie_belki_srodek) | 2.7302e-04 | 2.7302e-04 | +0.00 % |
| belka, siła w a = 402 (ugiecie_belki_x) | 2.5561e-04 | 2.5561e-04 | +0.00 % |
| szyna Y pionowo, siła w środku | 3.5004e-03 | 3.5004e-03 | +0.00 % |

## 4. Siły, silniki i poślizg ramy

- Wariant B (30 N) odpowiada energii skrawania **u ≈ 5,6 J/mm³** przy przejeździe z rozdz. 1
  (0,5 × 6 mm, 600 mm/min). docs/02 podaje zakres 2–25 J/mm³ ze środkiem 8 → przy u = 8 siła ~43 N, czyli
  B nie jest „typowy”, tylko w dolnej połowie zakresu. Dlatego Monte Carlo losuje Fxy 15–60 N.
- **BŁĄD (poprawiony): reguła „silnik utknie przed poślizgiem” (docs/02 rozdz. 9) liczyła siłę silnika tylko z
  momentem przy 75 obr/min** (93 N przy 24,2 % prądu = 470 mA). Przy postoju
  albo bardzo wolnym ruchu silnik trzyma momentem trzymającym: **123 N > poślizg 116 N** – rama
  mogła zsunąć się pierwsza (np. narzędzie zaczepi przy wjeździe w materiał).
  Poprawka (U4, wprowadzona w `mechanika.przyczepnosc` i docs/04): prąd Y = 0,8 × poślizg / siła z momentu
  trzymającego = 18,3 % → **350 mA** (w dół) → utknięcie statyczne 89 N. Zapas momentu na B: 1,93 (było 2,59); wariant C w osi Y silnik zatrzyma – C tylko z nadzorem siły.
- **Rama może ruszyć obrotem – tego docs/02 nie liczy.** Poślizg wyżej to przesunięcie całej ramy (116 N = μ·N). Siła skrawania działa w miejscu frezu, więc daje też moment względem pionu
  i rama rusza obrotem wokół jednej ze stopek przy mniejszej sile. Oszacowanie (`wspolczynnik_obrotu`: równy
  nacisk na 6 stopek, frez w narożniku pola X 240 Y -388, najgorszy kierunek siły, obrót wokół
  stopki X -398 Y 467): **78 N = 67 %** siły z przesunięcia; dla siły wzdłuż Y 101 N, wzdłuż X 88 N. Skutki:
  - nadzór i CAM liczą od tej wartości: F_dop pracy = min(łańcuch 42,4 N, ½·78,0 N) = **39,0 N**, wstrzymanie przy **62,4 N** (0,8 × 78,0 N);
  - silniki Y utykają przy 89 N – nadal poniżej siły ruszenia w kierunku Y (101 N), ale zapas wynosi 0,89 zamiast założonych 0,8;
  - silnik X przy 1200 mA utyka przy 153 N – **powyżej** siły ruszenia w kierunku X (88 N) i powyżej samego przesunięcia (116 N). Reguła „silnik utknie, zanim rama się przesunie” obejmuje tylko oś Y; przy zakleszczeniu frezu w ruchu X ruszy rama. **Do decyzji** (docs/19 R15): prąd X albo kotwienie.
  Rozkład nacisku na stopki zależy od położenia balastu i wózka, więc to oszacowanie: **NIEZWERYFIKOWANE**,
  rozstrzyga próba obrotowa (ciągnięcie przy frezie w narożniku pola, docs/15 rozdz. 4a).
- Prędkość krytyczna śruby Y (890 mm): 931 obr/min; 3000 mm/min = 375 obr/min = 40 % prędkości krytycznej – bezpieczne.

## 5. Monte Carlo

3000 losowań (log-jednostajnie): sztywności jak w tabeli, Fxy 15–60 N, Fz/Fxy 0,5–1,0, μ zapylonej posadzki 0,25–0,50, tarcie wózków 0,6–2× założenia, luz mechaniczny w zakresach katalogowych. Balast 22,7 kg.

| parametr | zakres |
|---|---|
| `K_KOLKO_POM` | 500 – 2000 |
| `K_KOLKO_OSIOWO` | 500 – 2000 |
| `K_FREZARKA_BOK` | 1000 – 4000 |
| `K_STOL_Z_BOK` | 750 – 3000 |
| `K_NAKRETKA_POM` | 300 – 1200 |
| `K_LOZYSKO_KP08` | 1000 – 4000 |
| `K_FREZARKA_OS` | 1500 – 6000 |
| `G_GUMA` | 0,4 – 1,0 |

| wielkość | P5 | mediana | P95 |
|---|---:|---:|---:|
| ugięcie X [mm] | 0,174 | 0,340 | 0,679 |
| ugięcie Y [mm] | 0,138 | 0,266 | 0,527 |
| ugięcie Z [mm] | 0,047 | 0,105 | 0,238 |
| luz X [mm] | 0,049 | 0,070 | 0,094 |

| wynik | prawdopodobieństwo |
|---|---:|
| XY w tolerancji 0,50 mm | **72 %** |
| Z (ugięcie od Fz) ≤ 0,30 mm | **99 %** |
| siła > ½ siły poślizgu ramy (zapas < 2) | **4 %** |
| XY w tolerancji, gdy Fxy ≤ 30 N (B i lżej) | 100 % |
| XY w tolerancji przy posuwie ograniczonym do Fxy ≤ F_dop nominalnej (42,4 N) – sztywności nadal losowe | **79 %** |

## 6. Co bym poprawił – policzone tym samym łańcuchem

| kod | zmiana | X / Y / Z [mm] | luz maks. X [mm] | F_dop [N] | zapas vs B | P(XY) MC | P(Z) MC | koszt [USD] | sprawdza |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| przed | 7db979a przed poprawką prądu Y (470 mA) | 0,485 / 0,378 / 0,272 | 0,094 | 28,0 | -7 % | 44 % | 76 % | — | — |
| przed K1 | 7db979a – przed rewizją K1 (tor 2040, bez stopek środkowych) | 0,485 / 0,379 / 0,272 | 0,094 | 28,0 | -7 % | 44 % | 76 % | — | — |
| U1 | tylko tor X 2080 | 0,485 / 0,264 / 0,185 | 0,094 | 28,0 | -7 % | 44 % | 94 % | w BOM (R1b) | T-M1 |
| U2 | tylko 2 stopki środkowe | 0,320 / 0,369 / 0,225 | 0,094 | 36,7 | +22 % | 64 % | 86 % | w BOM (R5, R4b) | T-M2 |
| **baza** | baza po rewizji K1: tor X 2080 + 2 stopki środkowe (parametry.py) | 0,320 / 0,255 / 0,138 | 0,094 | 42,4 | +41 % | 72 % | 99 % | w BOM | T-M1, T-M2 |
| U3 | baza + podkładka falista przy KP08 (napięcie łożyska) | 0,320 / 0,255 / 0,138 | 0,079 | 43,1 | +44 % | 73 % | 99 % | NIE WYCENIONE | T-M3 |
| U5 | nadzór mocy frezarki: posuw ograniczony tak, by Fxy ≤ F_dop i ≤ ½ poślizgu (docs/10) | | | | | | | ~15–30 (szac.) | T-N1, T-N2 |

U4 (prąd Y 350 mA) jest wprowadzone do docs/02 i docs/04 – kosztuje trochę sztywności napędu Y (silnik
przy mniejszym prądzie jest miększy), stąd różnica między dwoma pierwszymi wierszami.

**Od rewizji K1 baza = U1 + U2** (CAD, DXF, BOM, model 1:1). F_dop bazy **42,4 N** wobec siły przejazdu z docs/02 przy typowym u = 8 J/mm³: **43,2 N** – baza mieści się w tolerancji przy typowym betonie **tylko po obniżeniu posuwu**. Dlatego posuw ustawia się tak, by Fxy ≤ F_dop pracy (39,0 N – mniejsza z F_dop bazy i połowy siły ruszenia ramy z obrotem, rozdz. 4): przy u = 8 J/mm³ i głębokości przejazdu 0,5 mm posuw ≤ **542 mm/min** (docs/02 zakłada 600). Twarde kruszywo (u do 25 J/mm³) – posuw ≤ 173 mm/min albo płytsze przejazdy. U3 tylko gdy T-M3 pokaże luz > 0,08 mm. U5 (nadzór mocy frezarki, docs/10) – jedyna ochrona przed lokalnym wzrostem siły 2–3×, której konstrukcja nie da. Wszystko to obliczenia – **NIEZWERYFIKOWANE** pomiarem (T-M1, T-M2, T-F1).

## 7. Wniosek

| co | wynik | rozstrzyga |
|---|---|---|
| XY w B przed K1 (7db979a) | X 0,485 + ½ luzu 0,047 mm → **nie mieści się** w 0,50; F_dop 28,0 N (-7 % vs B). docs/02 pomijało największe składniki | T-M1, T-M2 |
| XY w B – baza po K1 (tor 2080 + stopki) | X 0,320 + ½ luzu 0,047 mm → mieści się; F_dop 42,4 N (+41 % vs B); typowe u = 8 J/mm³ → 43,2 N: posuw ≤ 542 mm/min | T-M1, T-M2, T-F1 |
| Z w B (baza) | 0,138 mm zamiast 0,048 mm z docs/02 – płytszy grawer; część stała korygowana po T-G2, zmiana Fz wzdłuż litery wchodzi w TOL_GLEBOKOSC_PP | T-G2 |
| belka, szyny (wzory) | MES zgodny | — |
| reguła prądu Y | silnik statycznie silniejszy niż poślizg – **poprawione (350 mA)** | T-B1 |
| siła B | odpowiada u ≈ 5,6 J/mm³ – dolna połowa zakresu; twarde kruszywo przekracza F_dop | T-F1 |
