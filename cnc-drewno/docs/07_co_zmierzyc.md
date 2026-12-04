# 07. Co policzone, co zasymulowane, co trzeba zmierzyć

Żadna liczba w tym katalogu nie jest pomiarem. Poniżej rozdzielenie trzech kategorii i lista
pomiarów, które zamieniają założenia na dane (każdy wpisuje się do `parametry.py`, potem
`make wszystko` przelicza docs/02, BOM, symulację i testy).

## Policzone (modele uproszczone, `calc/mechanika_drewno.py` → docs/02)

| wynik | wartość | najsłabsze założenie |
|---|---|---|
| siły skrawania A / B / C | 2,2 / 14,1 / 56,3 N | energia właściwa drewna u = 0,1–0,2 J/mm³ (T-4) |
| ugięcie na końcu frezu, B, śruba, 2080, 6 stopek | X 0,113, Y 0,116, Z 0,032 mm | sztywność frezarki w obejmie 2000 N/mm i stołu Z 1500 N/mm – oszacowania (T-3d) |
| pasek GT2 10 w tych samych warunkach | X 0,259, Y 0,214 mm – poza tolerancją | EA paska 12–20 kN (tabela wrażliwości w docs/02) |
| luz (lost motion) śruba / pasek | 0,03–0,11 / 0,10–0,15 mm | tarcie wózków 3 N X, 6 N Y (T-1); luz nakrętki POM z katalogu |
| przyczepność ramy bez zacisków | poślizg przy 53 N (μ 0,3) | μ podkładek (T-2) |
| prąd trybu bez zacisków | Y 13 %, X 26 % | liniowość momentu przy małym prądzie (T-1b / P-2) |
| zwis szyn pod bramą ze stopkami środkowymi | 0,017 mm (bez: 0,180) | stopki dokręcone do kontaktu (T-3c) |
| koszt części maszyny | 1070,29 USD (52 USD szacunków) | ceny z 2026-12-03/04; wysyłka 15–40 USD niesprawdzona |

## Zasymulowane (`scripts/sim_drewno.py` → docs/05, `pytest` 36 testów)

- logika makra krążka, warunek „zakres ≤ h − 1”, brak krążka / puste gniazdo → ALARM, blokady G38.5,
  limit głębokości (blat), znacznik podwójnej obróbki;
- tryb płaski: błąd głębokości 0,007 mm na płaskiej płycie (bez ugięć), decyzja testu 5 punktów;
- mapa: garb między węzłami 0,392 → 0,067 mm po teście; 0/20 fałszywych alarmów przy szumie 0,01 mm;
- granica wykrywalności: zalecana siatka 25 mm + test nad zadaniem; garb h 0,4/σ 8 mm zostaje niewykryty;
- CAD: pole 400 × 600 z sondą i osłoną osiągalne, 0 kolizji w 36 położeniach (model uproszczony:
  bryły prostopadłościenne, bez przewodów i łańcucha).

## Do zmierzenia (kolejność = kolejność budowy)

| id | co | gdzie użyte | metoda | etap |
|---|---|---|---|---|
| **T-1a** | tarcie wózka X (i później Y) | luz sprężysty 2·F/k | waga hakowa, nakrętka odpięta | 1 (docs/06 P-1) |
| **T-1b** | siła utknięcia vs prąd | tryb bez zacisków | waga hakowa, 26/50/70 % | 1 (P-2) |
| **T-3a** | luz X / Y | TOL_LUZ 0,10 | czujnik, ±1 mm | 1 (P-3), 2 dla Y |
| **T-3b** | sztywność napędu i wózka X | łańcuch ugięcia | czujniki + 50 N | 1 (P-4…P-6) |
| **T-2** | μ podkładek na **tym** blacie i na MDF | przyczepność, prąd trybu bez zacisków | rama na blacie, waga hakowa ciągnie poziomo za poprzeczkę, 5× | 2 |
| T-2b | siła ścinania taśmy + CA | mocowanie materiału | deska A4 na MDF, waga hakowa | 2 |
| **T-3c** | zwis szyn Y pod bramą | płaskie Z bez mapy | krążek w 3 położeniach Y bramy, ta sama pozycja materiału | 2 |
| **K-1** | wysokość krążka h | makro Z0 | blok 1-2-3 + papier 0,05 (docs/04) | 2 |
| K-2 | powtarzalność krążka | test płaskości | 20× Z0 w jednym punkcie | 2 |
| **T-3d** | ugięcie na końcu frezu (cała maszyna) | weryfikacja docs/02 rozdz. 3 | czujnik na trzpieniu frezu, 14 N i 30 N w X, Y, Z | 3 |
| **T-4** | moc skrawania (u drewna) | siły A/B/C | watomierz na frezarce: bieg jałowy vs rowek B w dębie i sosnie | 3 |
| T-5 | odciąg | docs/09 | przepływ na króćcu (anemometr na wylocie albo test worka), obserwacja pyłu latarką | 3 |
| T-6 | blokady sprzętowe | docs/04 rozdz. 1 | lampka w gnieździe przekaźnika zamiast frezarki: krążek / sonda / wtyk pracy / puste gniazdo / E-stop | 2 |
| T-7 | napis próbny | całość | V-bit 60°, napis 1 mm w sklejce, 24 punkty głębokości (metoda jak w betonie, docs/06 PR #17) | 3 |

Etap 1 = próba jednej osi (docs/06), etap 2 = rama + brama bez frezarki, etap 3 = z frezarką.

Kryteria T-7: odchyłka głębokości od zadanej ≤ 0,10 mm w 90 % punktów (TOL_Z), szerokość rowka
V 60° ≤ 1,155 × 0,10 mm od projektu, położenie liter ≤ 0,20 mm (TOL_XY).
