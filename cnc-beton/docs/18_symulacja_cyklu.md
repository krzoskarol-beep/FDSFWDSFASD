# 18. Symulacja działania programów – pełny cykl

Wygenerowane przez `python scripts/symulacja_cyklu.py --md docs/18_symulacja_cyklu.md` (deterministyczne; test: `tests/test_symulacja_cyklu.py`). **Symulacja** na modelach z `autolevel/sim.py`, `autolevel/dlugosc_frezu.py` (SimCzujnik) i `nadzor/wirtualny.py` – na sprzęcie NIEZWERYFIKOWANE. Geometria (wysięg 40 mm, stopka sondy 55 mm pod wózkiem, punkt przełączenia czujnika G53 −100) to wartości przyjęte do symulacji, nie pomiary; położenia i wysokości czujnika, podkładki i wzorca są z `geometria.py` (jak w modelu CAD i docs/16).

**Wsad i program na PC.** Wsadem sterownika zostaje grblHAL (docs/04): generowanie kroków w czasie rzeczywistym, krańcówki, E-stop i sonda to dojrzały projekt open source (GPL), rozwijany od lat; własny wsad to miesiące pracy i ryzyko w najbardziej krytycznej warstwie. Własny jest program na PC – moduły `autolevel` i `nadzor`, których przebieg pokazuje ten dokument; rozmawiają z grblHAL zwykłym protokołem szeregowym (`python -m nadzor uruchom --port …`). Model językowy dostaje wyłącznie tekst po zadaniu (scenariusz F).

**Błędy znalezione tą symulacją (poprawione, testy regresji):** (1) nagłówek programu sondy zjeżdżał na Z przejazdu w bieżącym XY – po dotyku podkładki stopka usiadłaby na podkładce (`test_naglowek_nie_zjezdza_w_biezacym_xy_po_dotyku_podkladki`); (2) program po korekcie wykonywał pierwsze „G0 Z5” z CAM w bieżącym XY – po pomiarze frezu to miejsce nad czujnikiem długości (wierzch 12 mm), frez zjechałby na 5,9 mm (`test_brak_zjazdu_w_nieznanym_xy`, `tests/test_cykl_blender.py`). Teraz zjazd dopiero nad pierwszym punktem programu.

**W Blenderze:** `make blender-cykl` -> `cad/out/blender_cykl/grawerka_cykl.blend` – model 1:1 jedzie po ruchu scenariusza A (skan, podkładka, punkty wejścia, czujnik, grawer), posadzka w kolorach wysokości, punkty mapy, rowki, tablica stanu. Otwórz, Numpad 0 (widok kamery), Spacja (odtwarzanie).

![skan](img/cykl_skan.jpg)
![czujnik](img/cykl_czujnik.jpg)
![grawer](img/cykl_grawer.jpg)

## A. Normalny cykl na nierównej posadzce
Posadzka: nierówna: pochylenie 0.4%, falowanie ±0.5 mm/λ900, garb 0.8 mm σ40. Zadanie: napis BETON + okrąg, głębokość 0.8 mm, obszar X 50…386, Y 150…490 mm.
1. Skan sondą: siatka 16×16 = 256 pkt co 25 mm; Z wyzwolenia 14.235…15.907 mm; walidacja mapy: OK.
2. Ta sama sonda, to samo rozłożenie – dotyk podkładki X 462 Y 300: Z frezu 22.999 (G54) -> zp_pod = -49.001 (G53; geometria -49.000).
3. Punkty wejścia frezu (sonda jeszcze rozłożona): 9 pkt (56 linii G-code); max |Δ| względem mapy 0.014 mm (próg 0.15) -> OK, zadanie dozwolone.
4. Sonda schowana. Kalibracja czujnika długości (raz, przy uruchomieniu: trzpień wzorcowy + szczelinomierz 0.10 mm): D = -4.002 mm (geometria symulacji: -4.000).
5. Pomiar frezu na czujniku X -66 Y 300: dotknięcia [-59.9988, -59.9982], rozrzut 0.0006 mm; oz = 14.999 mm (oczekiwane C_P − L = 15.000).
6. Korekta + grawer: 884 linii po korekcie, Z wyj. -1.36…60.00; głębokość dna 0.786…0.811 mm w 4583 próbkach, max błąd 0.014 mm -> OK.
   Porównanie – ten sam program bez mapy (Z0 w jednym punkcie): głębokość 0.241…1.693 mm.

## B. Wymiana frezu – mapa zostaje, mierzy się tylko długość
1. Po wymianie, przed pomiarem: oz -> BladPomiaru FREZ (zadanie nie wystartuje).
2. Nowy frez (wysięg +0.50 mm): z_cz -59.498, oz = 14.499 mm (zmiana -0.500).
3. Grawer nowym frezem, ta sama mapa: głębokość 0.786…0.811, max błąd 0.014 mm. Ze starym oz (bez pomiaru) byłoby 1.286…1.311 mm.

## C. Nadzór: wysyłanie sekcjami z kontrolą wzorca na posadzce (wirtualny grblHAL + moc)
- bez poślizgu: koniec = zakonczone, sekcje 3/3, przesunięcie wzorca po sekcjach [mm]: (-0.001;-0.001), (-0.001;-0.001), (-0.000;-0.000); siła maks. 27.6 N (F_dop 39.0 N), nadpisanie posuwu mediana 100 %; wrzeciono po końcu: stoi.
- poślizg ramy X +0,40 mm w 1. sekcji: koniec = poslizg, sekcje 1/3, przesunięcie wzorca po sekcjach [mm]: (+0.399;-0.001); siła maks. 27.6 N (F_dop 39.0 N), nadpisanie posuwu mediana 100.0 %; wrzeciono po końcu: stoi.
  Zdarzenie: POŚLIZG RAMY – STOP – po sekcji 1/3: wzorzec przesunięty o X +0.399, Y -0.001 mm; w punkcie X 150 Y 60 przesunięcie X +0.399, Y -0.001 mm; kolejne sekcje NIE wysłane. Wymagane: kontrola balastu, stopek i wzorców, $H, nowe G54, skan, pomiar podkładki; sekcja do oceny
  Sesja po poślizgu: BladPomiaru MAPA – wymagany nowy skan i dotyk podkładki.
- obrót ramy 0,05° wokół wzorca S7, tylko S7: koniec = zakonczone, sekcje 3/3, przesunięcie wzorca po sekcjach [mm]: (-0.001;-0.001), (-0.001;-0.001), (-0.000;-0.000); obrót wg wzorców [°]: +0.0000, +0.0000, +0.0000; największe przesunięcie w narożnikach obszaru cięcia [mm]: 0.001, 0.001, 0.000; siła maks. 27.6 N (F_dop 39.0 N), nadpisanie posuwu mediana 100 %; wrzeciono po końcu: stoi.
- obrót ramy 0,05° wokół wzorca S7, wzorce S7 i S7b: koniec = poslizg, sekcje 1/3, przesunięcie wzorca po sekcjach [mm]: (-0.001;-0.001); obrót wg wzorców [°]: +0.0512; największe przesunięcie w narożnikach obszaru cięcia [mm]: 0.267; siła maks. 27.6 N (F_dop 39.0 N), nadpisanie posuwu mediana 100 %; wrzeciono po końcu: stoi.
  Zdarzenie: POŚLIZG RAMY – STOP – po sekcji 1/3: wzorzec przesunięty o X -0.001, Y -0.001 mm, obrót ramy +0.0512°; w punkcie X 150 Y -240 przesunięcie X +0.267, Y -0.001 mm; kolejne sekcje NIE wysłane. Wymagane: kontrola balastu, stopek i wzorców, $H, nowe G54, skan, pomiar podkładki; sekcja do oceny
  Sesja po poślizgu: BladPomiaru MAPA – wymagany nowy skan i dotyk podkładki.

## D. Usterka czujnika długości: przerwany przewód NC
Wynik: BladPomiaru PRZERWA: start: wejście sondy otwarte bez wciśnięcia czujnika – przerwany przewód NC albo przełącznik PRACA/POMIAR nie przełączył toru sondy. Frez skończył na Z -2.0 (Z bezpieczny -2.0); najniżej Z -2.0; tłoczek nie wciśnięty poza punkt przełączenia: 0.000 mm.

## E. Garb między węzłami siatki pod punktem wejścia frezu
Garb 0,6 mm σ 4 mm w (120.5;218.8) – środek oczka siatki. Walidacja mapy: OK (mapa garbu nie widzi). Pomiar punktów wejścia: BLOKADA – (120.5;218.8) Δ +0.592 mm garb.

## F. Tekst dla modelu językowego (po zadaniu, tylko odczyt)
Wnioski reguł deterministycznych (1):
- Pomiar: energia skrawania u ≈ 4.996 J/mm³ z dziennika – wpisać do parametrów tego materiału i przeliczyć obliczenia (`make wszystko`).
Prompt: 1115 znaków; nie jest nigdzie wysyłany. Model może tylko proponować – zatwierdza człowiek.
