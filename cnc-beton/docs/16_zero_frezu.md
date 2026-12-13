# 16. Automatyczne zero frezu diamentowego – czujnik długości, podkładka, garb pod frezem

Kod: `autolevel/dlugosc_frezu.py` (pomiar, kalibracja, sesja), `autolevel/grbl_maszyna.py` (ten sam pomiar przez port grblHAL), `autolevel/wejscia.py` (garb pod frezem). Pomiar na maszynie: komenda `python -m autolevel pomiar-frez` (rozdz. 5).
Testy: `tests/test_dlugosc_frezu.py` (23), `tests/test_wejscia.py`. Kolizje: `cad/akcesoria.py` →
`cad/out/kolizje_akcesoria.md`. Elektryka: docs/13. **Czujnik nie jest zbudowany – wszystko NIEZWERYFIKOWANE na
sprzęcie** (T-L1, T-L2).

## 1. Podział pracy

| co | czym | wynik |
|---|---|---|
| kształt posadzki | sonda boczna (rozłożona), siatka 25 mm | mapa Z wyzwolenia = s + c_p |
| odniesienie rozłożenia sondy | ta sama sonda, to samo rozłożenie – dotyk podkładki odniesienia | zp_pod = h_pod + c_p |
| długość frezu | mechaniczny czujnik długości (tłoczek + mikrołącznik SPDT); frez nie musi przewodzić; **sonda schowana** | z_cz = h_cz + L |
| stała stanowiska | kalibracja trzpieniem wzorcowym (rozdz. 4) | D = h_pod − h_cz |

`oz = (zp_pod − z_cz) − D = c_p − L` – powierzchnia dla frezu = mapa − oz. Wyprowadzenie jest w nagłówku modułu,
a test losowych geometrii w `test_wyprowadzenie_oz_dla_losowych_geometrii`. Skutki:
- **wymiana frezu** → tylko `zmierz_frez`, mapa zostaje (`Sesja.wymiana_frezu`);
- **przestawienie ramy** albo ponowne rozłożenie sondy → mapa i zp_pod są nieważne (`Sesja.nowa_rama`). Potrzebne
  są nowy skan i nowy dotyk podkładki. Ponowny pomiar frezu nie jest potrzebny.

## 2. Gdzie stoją akcesoria i dlaczego tak

Osłona ze szczotką (R 45 mm) przy grawerze omiata pas 45 mm wokół pola. Frez sięga tylko 10 mm poza pole (po
stronie −X do 70 mm, bo tam stoi, gdy sonda mapuje krawędź −X). Wysoki czujnik w zasięgu frezu zawsze trafia
pod osłonę albo pod frez przy skanie krawędzi pola. Rozwiązanie sprawdzone w `geometria.akcesoria_bilans()`
i `cad/akcesoria.py` (18 położeń pracy, wynik OK):

| akcesorium | położenie G54 | wysokość nad posadzką | dlaczego tam | najmniejszy zapas |
|---|---|---|---|---|
| czujnik długości (Ø16, tłoczek) | X −66, Y 300 | wierzch 12 mm | frez sięga (X ≥ −70); osłona przy grawerze na skraju marginesu X −10 kończy się na −55 (czujnik od −58); przy skanie krawędzi −X frez przejeżdża nad nim (koniec frezu 15 mm nad posadzką, gdy sonda jej dotyka) | 3,0 mm (frez nad czujnikiem przy skanie) |
| podkładka odniesienia (trzpień Ø6 S6 czołem do góry) | X 462, Y 300 | 8 mm | sięga tylko sonda (do X 470); osłona przy frezie na skraju okna X 410 kończy się na 455 | 4,0 mm |
| wzorzec poślizgu S7 (posadzka, VHB) | X 461, Y 100 ±1 | 10 mm | jw.; kopułka Ø10 stopki sondy dotyka skosu 3,5 mm bliżej wierzchu niż jej oś – styk zostaje na skosie | 1,46 mm (styk na skosie) |
| drugi wzorzec S7b (obrót ramy, docs/15 rozdz. 5) | X 461, Y 560 ±1 | 10 mm | jak S7; Y 560 to 460 mm od S7 (baza do kąta obrotu), sonda sięga do Y 610 (zapas 43 mm), odstęp od podkładki 245 mm | 4,0 mm (osłona na skraju okna X 410) |

Wsporniki czujnika i podkładki: płaskownik Al nisko (Z 3–7 mm) i pion przy wewnętrznym licu szyny Y z dystansem
5 mm, jak wspornik stopki środkowej. Płyty wózków Y jeżdżą po zewnętrznej stronie szyny. Pierwsza wersja z pionem
na zewnętrznym licu kolidowała z płytą wózka Y (wykryte w `cad/akcesoria.py`).

**Rysunek kontrolny** (korpus, tłoczek, kapturek, wspornik) jest generowany z tych samych liczb:
`python cad/czujnik_dlugosci.py` → `cad/dxf/czujnik_dlugosci_wspornik.dxf` (dwa rzuty, 2 × Ø3,4 na M3, bez rozwinięcia do cięcia)
i `docs/img/czujnik_dlugosci.png` (widok boczny). Model kolizji (`cad/akcesoria.py`) ma korpus, tłoczek
i kapturek jako osobne bryły.

**Ograniczenia:**
- frez nie może schodzić poniżej Z 15 w pasie G54 X < −10. Pliki CAM i tak tnie się tylko nad mapą (`correct.py`),
  ale ręczny jog operatora tego nie pilnuje;
- czujnik, podkładka i wzorzec są w złożeniu 1:1 i w teście ruchu (docs/19 pkt 7, M1/M5), ale zakaz
  schodzenia frezu poniżej Z 15 w pasie X < −10 dotyczy operatora (jog), nie programów: test ruchu zjeżdża
  na Z −3 w oknie pola, a kolizje akcesoriów sprawdzają położenia, w których maszyna naprawdę pracuje.

## 3. Czujnik długości – wymagania konstrukcyjne

- Tłoczek Ø6 h6 (S1) w dwóch tulejkach brązowych 6×10×10 (S2), kapturek hartowany pod frez.
- Mikrołącznik SPDT (S5, Omron SS-5GL2) leży obok tłoczka, uruchamiany kołnierzem.
- Skok od przełączenia do twardego oporu ≥ 6,5 mm. Zakres szukania = okno wysięgu ±1,5 mm + 2 × 1 mm nadmiaru
  = 5 mm < skok − 1 mm (`Stanowisko.sprawdz`). Dlatego nawet przy zwartym NC frez nie dojdzie do twardego oporu.
- Wysięg frezu ustawia się suwmiarką od czoła nakrętki tulei, nominał ±1 mm (okno ±1,5 mm).
- Ochrona przed pyłem: kapturek nachodzi na korpus (labirynt), otwór odwadniający w dół. Czyszczenie: docs/17.
- Podłączenie: NC na wejście sondy przez przełącznik PRACA/POMIAR, NO na GPIO26 (docs/13).

## 4. Kalibracja D (raz; powtórka po uderzeniu w czujnik albo przy niezgodnej kontroli)

Podkładka leży poza zasięgiem frezu, więc D liczy się przez wspólny punkt P (`kalibruj_przez_punkt`):
1. Blok 1-2-3 (P1) położyć na posadzce w polu. Sonda rozłożona.
2. Sonda dotyka podkładki: `zp_pod`. Sonda dotyka wierzchu bloku: `z_sonda_p`.
3. Sonda schowana, trzpień wzorcowy (S6) w tulei, przełącznik na POMIAR. Pomiar trzpienia na czujniku daje
   `z_cz_wzorca` (ten sam program pomiaru co w rozdz. 5; przy pierwszej kalibracji D wartość odczytuje się
   z przebiegu pomiaru i zapisuje do pliku kalibracji – osobnej komendy kalibracji D nie ma).
4. Trzpień nad blokiem, szczelinomierz 0,10 mm. Zjazd krokiem 0,01 mm, aż szczelinomierz zacznie stawiać opór
   (próba bibułki): `z_trz_p`.
5. Drugi komplet: sonda rozłożona ponownie, trzpień wyjęty i włożony, blok w innym miejscu. Oba D mają się
   zgadzać ≤ 0,02 mm (`TOL_D`), inaczej BladPomiaru NIESPOJNY.
6. Wynik zapisać (`alcnc-czujnik/1`), łącznie z `z_cz_wzorca`.

**Kontrola** (przed zmianą i po każdym uderzeniu w czujnik): trzpień wzorcowy na czujniku.
`kontrola_czujnika`: |Δ| > 0,02 mm → KALIBRACJA. Czujnik przesunięty albo zużyty – praca zablokowana.

## 5. Pomiar frezu (po każdej wymianie)

1. STOP (K1 odpada – frezarka bez napięcia), wymiana frezu, wysięg suwmiarką.
2. START, przełącznik **POMIAR**: przekaźnik frezarki rozłączony sprzętowo, wejście sondy na NC czujnika.
3. Pomiar komendą (zapisuje wynik do sesji; `--x/--y/--z-cz-nom` podać, gdy G53 tłoczka po bazowaniu
   różni się od domyślnego stanowiska – T-L1):

   ```bash
   python -m autolevel pomiar-frez --port /dev/ttyACM0 --sesja sesja.json --narzedzie "frez fi6"
   ```

   Sam pomiar (`zmierz_frez` przez adapter grblHAL):
   - przed każdym ruchem sprawdza wejścia: POMIAR, wrzeciono stoi, stan styków;
   - dojazd G38.3 nad czujnik (za długi frez zatrzyma się na tłoczku, nie na korpusie);
   - dotyk szybki, potem **dwa dotknięcia wolne**; rozrzut ≤ 0,010 mm;
   - powrót na z_bezp.
4. Przerwania – frez zawsze wraca na z_bezp:

| kod | przyczyna |
|---|---|
| BLOKADA | przełącznik w PRACA albo wrzeciono pracuje (przed i w trakcie) |
| PRZERWA | przerwany przewód NC albo SA1 nie przełączył toru sondy |
| NIESPOJNY | zwarty NC, przerwa NO, dwa dotknięcia różnią się > 0,010 mm, szybki vs wolny > 0,30 mm |
| ZABLOKOWANY | tłoczek wciśnięty przed pomiarem (pył) |
| BRAK_SYGNALU | brak przełączenia w zakresie (za krótki frez, brak frezu) |
| POZA_ZAKRESEM | przełączenie poza oknem wysięgu (za długi frez) |

5. Przełącznik na **PRACA**, sonda zostaje schowana; komenda zapisała wynik do sesji (`Sesja.nowy_frez`)
   i od tej chwili `Sesja.oz` znów działa. Tę sesję podaje się potem jako `--kalibracja` w `nadzor uruchom`.

## 6. Garb pod frezem, którego boczna sonda nie widzi

Mapa interpoluje między węzłami (25 mm). Garb mniejszy niż oczko może leżeć dokładnie pod punktem wejścia frezu,
a sonda stoi 60 mm obok. `autolevel/wejscia.py`:
- przed zadaniem sonda mierzy **każdy punkt wejścia frezu w materiał** (`program_wejsc`);
- |pomiar − mapa| > 0,15 mm → zadanie zablokowane, zagęszczenie siatki wokół punktu;
- przejazdy G0 dostają zapas na nieznany garb między węzłami (`zapas_przejazdu` = max nachylenie × oczko / 2).

Garbu wzdłuż rowka między punktami wejścia sonda nie mierzy. Ogranicza go gęstość mapy i test T-G2 (zakres
głębokości na literze ≤ 0,50 mm).

## 7. Testy fizyczne

- **T-L1**: 30 pomiarów tego samego frezu (σ ≤ 0,005 mm); kalibracja D 2× (≤ 0,02 mm); oz przed i po wymianie
  frezu na ten sam, a potem na inny frez. Grawer kontrolny: różnica średniej głębokości ≤ 0,10 mm (docs/14
  etap 5).
- **T-L2**: każda usterka z tabeli rozdz. 5 wywołana fizycznie (odpięty NC, zworka na NC, odpięty wspólny,
  zablokowany tłoczek, brak frezu, SA1 w PRACA, wrzeciono włączone ręcznie). Oczekiwany kod przerwania i powrót
  na z_bezp: 8/8.
- **T-E8**: wejścia GPIO26/27 – czysty stan przy 100 przełączeniach (docs/13 rozdz. 5).
