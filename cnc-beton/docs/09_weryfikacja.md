# 09. Niezależna weryfikacja obliczeń (generowane: `python calc/weryfikacja.py`)

docs/02 sprawdza składniki osobno. Tu ta sama maszyna policzona **pełnym łańcuchem** od końca narzędzia do
posadzki i **drugą metodą** (bryły sztywne 3D, MES). Nic tu nie jest pomiarem. Założenia spoza `parametry.py`
(sztywność kółek osiowo, frezarki bocznie, stołu Z, gumy stopek) są te same co w `cnc-drewno` i są losowane w
Monte Carlo (rozdz. 5).

## 1. Pełny łańcuch na końcu narzędzia – wariant B (Fxy 30 N, Fz 30 N)

**X** – łącznie 62 N/mm, ugięcie **0,485 mm** (docs/02 liczy z tego 0,254 mm):

| element | k [N/mm] | ugięcie [mm] | udział |
|---|---:|---:|---:|
| szyny Y bocznie (2 szt., 910 mm) | 149 | 0,201 | 41 % |
| wózek X – obrót wokół pionu (ramię frez–nakrętka 158) | 399 | 0,075 | 15 % |
| napęd X | 421 | 0,071 | 15 % |
| wózek X – pochylenie (baza 100, ramię 147) | 462 | 0,065 | 13 % |
| stopki – ścinanie gumy (4) [oszac.] | 1072 | 0,028 | 6 % |
| stół Z bocznie [oszac.] | 1500 | 0,020 | 4 % |
| frezarka + uchwyt bocznie [oszac.] | 2000 | 0,015 | 3 % |
| narzędzie fi 6, wysięg 20 | 4771 | 0,006 | 1 % |
| kółka wózków Y osiowo (8) | 8000 | 0,004 | 1 % |

**Y** – łącznie 79 N/mm, ugięcie **0,378 mm** (docs/02 liczy z tego 0,116 mm):

| element | k [N/mm] | ugięcie [mm] | udział |
|---|---:|---:|---:|
| wózek X – przechył (rzędy kółek 61,2 mm, tor 2040) | 173 | 0,174 | 46 % |
| wózki Y – pochylenie (jak docs/02) | 665 | 0,045 | 12 % |
| napęd Y (2 śruby) | 767 | 0,039 | 10 % |
| stopki – ścinanie gumy (4) [oszac.] | 1072 | 0,028 | 7 % |
| belka – zginanie poziome | 1156 | 0,026 | 7 % |
| stół Z bocznie [oszac.] | 1500 | 0,020 | 5 % |
| belka – skręcanie | 1676 | 0,018 | 5 % |
| frezarka + uchwyt bocznie [oszac.] | 2000 | 0,015 | 4 % |
| wózek X – kółka osiowo (4) | 4000 | 0,007 | 2 % |
| narzędzie fi 6, wysięg 20 | 4771 | 0,006 | 2 % |

**Z** – łącznie 110 N/mm, ugięcie **0,272 mm** (docs/02 liczy z tego 0,094 mm):

| element | k [N/mm] | ugięcie [mm] | udział |
|---|---:|---:|---:|
| wózek X – przechył od Fz·e (e = 128, rzędy 61,2) | 230 | 0,131 | 48 % |
| szyny Y pionowo (2 szt.) | 571 | 0,053 | 19 % |
| wózki Y – pochylenie od Fz·e | 884 | 0,034 | 12 % |
| wózek X – kółka promieniowo (docs/02) | 2000 | 0,015 | 6 % |
| belka – skręcanie od Fz·e | 2229 | 0,013 | 5 % |
| frezarka osiowo / uchwyt (docs/02) | 3000 | 0,010 | 4 % |
| belka – zginanie pionowe | 3663 | 0,008 | 3 % |
| wózki Y – kółka promieniowo (docs/02) | 4000 | 0,007 | 3 % |
| stół Z (docs/02) | 50000 | 0,001 | 0 % |
| stopki – ściskanie gumy (4) [oszac.] | 81709 | 0,000 | 0 % |

| oś | docs/02 (składniki, które liczy) | pełny łańcuch | tolerancja | wynik |
|---|---:|---:|---|---|
| X | 0,254 | 0,485 + ½ luzu 0,047 | ≤ 0,50 (TOL_BOK) | NIE |
| Y | 0,116 | 0,378 + ½ luzu 0,048 | ≤ 0,50 | TAK |
| Z | 0,094 | 0,272 | ≤ 0,30 (TOL_GLEBOKOSC) | TAK |

Siła dopuszczalna w XY (ugięcie + ½ luzu ≤ 0,50 mm): **28,0 N** – zapas -7 % względem B.

**Czego brakowało w docs/02:**

- **Y: przechył wózka X na torze 2040** (rzędy kółek tylko 61,2 mm) – największy składnik Y, w docs/02 rozdz. 3
  nie występuje (liczona jest belka i wózki Y). To ten sam człon, który w wersji do drewna przesądził o torze 2080.
- **Z: przechył wózka X i skręcanie belki od Fz·e** (narzędzie 128 mm przed belką) – docs/02 rozdz. 4 liczy Fz
  tak, jakby działała w osi belki. Skutek: grawer płytszy niż w docs/02; korekta głębokości po T-G2 (docs/06)
  kompensuje część stałą, zmiana Fz wzdłuż litery zostaje.
- **X: obrót wózka X wokół pionu i pochylenie** (Fx 158 mm przed nakrętką X) oraz **ścinanie gumy stopek**.
- **Napęd: łożysko KP08 i silnik** – docs/02 rozdz. 5 liczy tylko rdzeń i nakrętkę. Silnik Y przy 17,5 % prądu (wymóg poślizgu, docs/04) ma 3184 N/mm – mniej niż rdzeń śruby.
- Opis w docs/02 rozdz. 4 „szyny Y … rozpiętość 820” – liczba w kodzie to 910 (PRZESTRZEN_PODPOR_Y); tylko opis.

## 2. Druga metoda: bryły sztywne 3D

Każde kółko (promieniowo K, osiowo Kax) i każda nakrętka jako osobna sprężyna w położeniu z CAD; macierz 12×12.
Zastępuje wzory b²K/h² w łańcuchu; reszta łańcucha bez zmian.

| oś | położenie narzędzia | wzory [N/mm] | bryły [N/mm] | łańcuch [mm] | z bryłami [mm] |
|---|---|---:|---:|---:|---:|
| X | środek | 139 | 137 | 0,485 | 0,489 |
| Y | środek | 113 | 135 | 0,378 | 0,336 |
| Z | środek | 160 | 258 | 0,272 | 0,202 |
| X | brzeg pola +200 | 139 | 137 | 0,485 | 0,489 |
| Y | brzeg pola +200 | 113 | 130 | 0,378 | 0,345 |
| Z | brzeg pola +200 | 160 | 255 | 0,272 | 0,203 |

Model brył potwierdza łańcuch w X i Y (różnice z rozkładu sił między kółkami); w Z łańcuch jest ostrożniejszy
(kółka promieniowo liczone jak w docs/02 – bez napięcia wstępnego).

## 3. MES belki i szyny zamiast wzorów

| przypadek | wzór [mm/N] | MES [mm/N] | różnica |
|---|---:|---:|---:|
| belka, siła w środku (ugiecie_belki_srodek) | 2.7302e-04 | 2.7302e-04 | +0.00 % |
| belka, siła w a = 402 (ugiecie_belki_x) | 2.5561e-04 | 2.5561e-04 | +0.00 % |
| szyna Y pionowo, siła w środku | 3.5004e-03 | 3.5004e-03 | -0.00 % |

## 4. Siły, silniki i poślizg ramy

- Wariant B (30 N) odpowiada energii skrawania **u ≈ 5,6 J/mm³** przy przejeździe z rozdz. 1
  (0,5 × 6 mm, 600 mm/min). docs/02 podaje zakres 2–25 J/mm³ ze środkiem 8 → przy u = 8 siła ~43 N, czyli
  B nie jest „typowy”, tylko w dolnej połowie zakresu. Dlatego Monte Carlo losuje Fxy 15–60 N.
- **BŁĄD (poprawiony): reguła „silnik utknie przed poślizgiem” (docs/02 rozdz. 9) liczyła siłę silnika tylko z
  momentem przy 75 obr/min** (91 N przy 23,6 % prądu = 470 mA). Przy postoju
  albo bardzo wolnym ruchu silnik trzyma momentem trzymającym: **120 N > poślizg 114 N** – rama
  mogła zsunąć się pierwsza (np. narzędzie zaczepi przy wjeździe w materiał).
  Poprawka (U4, wprowadzona w `mechanika.przyczepnosc` i docs/04): prąd Y = 0,8 × poślizg / siła z momentu
  trzymającego = 17,8 % → **350 mA** (w dół) → utknięcie statyczne 89 N. Zapas momentu na B: 1,93 (było 2,59); wariant C w osi Y silnik zatrzyma – C tylko z nadzorem siły.
- Prędkość krytyczna śruby Y: 1277 obr/min (docs/02) – sprawdzone drugim wzorem, zgodne; 3000 mm/min bezpieczne.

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
| ugięcie X [mm] | 0,268 | 0,499 | 0,968 |
| ugięcie Y [mm] | 0,195 | 0,390 | 0,816 |
| ugięcie Z [mm] | 0,093 | 0,205 | 0,465 |
| luz X [mm] | 0,049 | 0,070 | 0,094 |

| wynik | prawdopodobieństwo |
|---|---:|
| XY w tolerancji 0,50 mm | **44 %** |
| Z (ugięcie od Fz) ≤ 0,30 mm | **76 %** |
| siła > ½ siły poślizgu ramy (zapas < 2) | **4 %** |
| XY w tolerancji, gdy Fxy ≤ 30 N (B i lżej) | 85 % |

## 6. Co bym poprawił – policzone tym samym łańcuchem

| kod | zmiana | X / Y / Z [mm] | luz maks. X [mm] | F_dop [N] | zapas vs B | P(XY) MC | P(Z) MC | koszt [USD] | sprawdza |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| przed | docs/02 przed poprawką prądu Y (470 mA) | 0,485 / 0,377 / 0,272 | 0,094 | 28,0 | -7 % | 44 % | 76 % | 0 | — |
| — | docs/02 + U4: prąd Y 350 mA (wprowadzone) | 0,485 / 0,378 / 0,272 | 0,094 | 28,0 | -7 % | 44 % | 76 % | 0 | T-B1 |
| U1 | tor X 2080 (jak cnc-drewno) | 0,485 / 0,264 / 0,185 | 0,094 | 28,0 | -7 % | 44 % | 94 % | ~+41 (z BOM drewna) | T-M1 |
| U2 | 2 stopki środkowe pod szynami Y (jak cnc-drewno) | 0,321 / 0,369 / 0,225 | 0,094 | 36,8 | +23 % | 64 % | 86 % | ~+12 (szac.) | T-M2 |
| U3 | podkładka falista przy KP08 (napięcie łożyska) | 0,485 / 0,378 / 0,272 | 0,079 | 28,5 | -5 % | 45 % | 76 % | ~5 (szac.) | T-M3 |
| U1+U2 | tor 2080 + stopki środkowe | 0,321 / 0,255 / 0,138 | 0,094 | 42,4 | +41 % | 72 % | 99 % | ~+53 | T-M1, T-M2 |
| U5 | nadzór mocy frezarki: posuw ograniczony tak, by Fxy ≤ F_dop i ≤ ½ poślizgu (docs/10) | | | | | | | ~15–30 (szac.) | T-N1, T-N2 |

U4 (prąd Y 350 mA) jest już wprowadzone do docs/02 i docs/04 – kosztuje trochę sztywności napędu Y (silnik
przy mniejszym prądzie jest miększy), stąd różnica między dwoma pierwszymi wierszami.

Rekomendacja: **U1 + U2** – te same zmiany co w wersji do drewna; X wraca do tolerancji z zapasem, Z do
TOL_GLEBOKOSC z zapasem. U3 tylko gdy T-M3 pokaże luz > 0,08 mm. U5 – jedyna ochrona przed twardym kruszywem
(siła rośnie lokalnie 2–3×), której konstrukcja nie da.

## 7. Wniosek

| co | wynik | rozstrzyga |
|---|---|---|
| XY w B (pełny łańcuch) | X 0,485 + ½ luzu 0,047 mm → **nie mieści się** w 0,50; F_dop 28,0 N (-7 % vs B). docs/02 pomijało największe składniki | T-M1, T-M2 |
| XY po U1 + U2 | F_dop 42,4 N (+41 %) | T-M1, T-M2 |
| Z w B | 0,272 mm zamiast 0,094 mm z docs/02 – płytszy grawer; część stała korygowana po T-G2, zmiana Fz wzdłuż litery wchodzi w TOL_GLEBOKOSC_PP | T-G2 |
| belka, szyny (wzory) | MES zgodny | — |
| reguła prądu Y | silnik statycznie silniejszy niż poślizg – **poprawione (350 mA)** | T-B1 |
| siła B | odpowiada u ≈ 5,6 J/mm³ – dolna połowa zakresu; twarde kruszywo przekracza F_dop | T-F1 |
