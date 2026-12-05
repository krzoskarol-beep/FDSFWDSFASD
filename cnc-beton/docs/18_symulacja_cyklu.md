# 18. Symulacja działania programów – pełny cykl

Wygenerowane przez `python scripts/symulacja_cyklu.py --md docs/18_symulacja_cyklu.md` (deterministyczne; test: `tests/test_symulacja_cyklu.py`). **Symulacja** na modelach z `autolevel/sim.py`, `autolevel/dlugosc_frezu.py` (SimCzujnik) i `nadzor/wirtualny.py` – na sprzęcie NIEZWERYFIKOWANE. Geometria (wysięg 40 mm, stopka sondy 55 mm pod wózkiem, czujnik G53 −100, podkładka G53 −110) to wartości przyjęte do symulacji, nie pomiary.

**Wsad i program na PC.** Wsadem sterownika zostaje grblHAL (docs/04): generowanie kroków w czasie rzeczywistym, krańcówki, E-stop i sonda to dojrzały projekt open source (GPL), rozwijany od lat; własny wsad to miesiące pracy i ryzyko w najbardziej krytycznej warstwie. Własny jest program na PC – moduły `autolevel` i `nadzor`, których przebieg pokazuje ten dokument; rozmawiają z grblHAL zwykłym protokołem szeregowym (`python -m nadzor uruchom --port …`). Model językowy dostaje wyłącznie tekst po zadaniu (scenariusz F).

## A. Normalny cykl na nierównej posadzce
Posadzka: nierówna: pochylenie 0.4%, falowanie ±0.5 mm/λ900, garb 0.8 mm σ40. Zadanie: napis BETON + okrąg, głębokość 0.8 mm, obszar X 50…386, Y 150…490 mm.
1. Skan sondą: siatka 16×16 = 256 pkt co 25 mm; Z wyzwolenia 14.235…15.907 mm; walidacja mapy: OK.
2. Kalibracja czujnika długości trzpieniem wzorcowym + szczelinomierz 0.10 mm: D = -10.002 mm (geometria symulacji: -10.000).
3. Dotyk podkładki sondą w tym samym rozłożeniu: zp_pod = -55.000 (G53).
4. Pomiar frezu na czujniku: dotknięcia [-59.9988, -59.9982], rozrzut 0.0006 mm; oz = 15.000 mm (oczekiwane C_P − L = 15.000).
5. Punkty wejścia frezu: 9 pkt (54 linii G-code sondy); max |Δ| względem mapy 0.020 mm (próg 0.15) -> OK, zadanie dozwolone.
6. Korekta + grawer: 881 linii po korekcie, Z wyj. -1.36…5.91; głębokość dna 0.787…0.812 mm w 4583 próbkach, max błąd 0.013 mm -> OK.
   Porównanie – ten sam program bez mapy (Z0 w jednym punkcie): głębokość 0.241…1.693 mm.

## B. Wymiana frezu – mapa zostaje, mierzy się tylko długość
1. Po wymianie, przed pomiarem: oz -> BladPomiaru FREZ (zadanie nie wystartuje).
2. Nowy frez (wysięg +0.50 mm): z_cz -59.498, oz = 14.500 mm (zmiana -0.500).
3. Grawer nowym frezem, ta sama mapa: głębokość 0.787…0.812, max błąd 0.013 mm. Ze starym oz (bez pomiaru) byłoby 1.287…1.312 mm.

## C. Nadzór: wysyłanie sekcjami z kontrolą wzorca na posadzce (wirtualny grblHAL + moc)
- bez poślizgu: koniec = zakonczone, sekcje 3/3, przesunięcie wzorca po sekcjach [mm]: (-0.002;-0.002), (+0.002;+0.002), (-0.004;-0.004); siła maks. 27.6 N (F_dop 42.4 N), nadpisanie posuwu mediana 100 %; wrzeciono po końcu: stoi.
- poślizg ramy X +0,40 mm w 1. sekcji: koniec = poslizg, sekcje 1/3, przesunięcie wzorca po sekcjach [mm]: (+0.398;-0.002); siła maks. 27.6 N (F_dop 42.4 N), nadpisanie posuwu mediana 100.0 %; wrzeciono po końcu: stoi.
  Zdarzenie: POŚLIZG RAMY – STOP – po sekcji 1/3: wzorzec przesunięty o X +0.398, Y -0.002 mm; kolejne sekcje NIE wysłane. Wymagane: kontrola balastu i stopek, $H, nowe G54, skan, pomiar podkładki; sekcja do oceny
  Sesja po poślizgu: BladPomiaru MAPA – wymagany nowy skan i dotyk podkładki.

## D. Usterka czujnika długości: przerwany przewód NC
Wynik: BladPomiaru PRZERWA: start: wejście sondy otwarte bez wciśnięcia czujnika – przerwany przewód NC albo przełącznik PRACA/POMIAR nie przełączył toru sondy. Frez skończył na Z -2.0 (Z bezpieczny -2.0); najniżej Z -2.0; tłoczek nie wciśnięty poza punkt przełączenia: 0.000 mm.

## E. Garb między węzłami siatki pod punktem wejścia frezu
Garb 0,6 mm σ 4 mm w (120.5;218.8) – środek oczka siatki. Walidacja mapy: OK (mapa garbu nie widzi). Pomiar punktów wejścia: BLOKADA – (120.5;218.8) Δ +0.592 mm garb.

## F. Tekst dla modelu językowego (po zadaniu, tylko odczyt)
Wnioski reguł deterministycznych (1):
- Pomiar: energia skrawania u ≈ 4.998 J/mm³ z dziennika – wpisać do parametrów tego materiału i przeliczyć obliczenia (`make wszystko`).
Prompt: 1115 znaków; nie jest nigdzie wysyłany. Model może tylko proponować – zatwierdza człowiek.
