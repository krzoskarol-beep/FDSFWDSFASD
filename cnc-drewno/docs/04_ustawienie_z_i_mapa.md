# 04. Ustawienie Z na drewnie: krążek (domyślnie) i mapa (opcja do płyt nierównych)

Narzędzia: `python -m alw …` (z katalogu `cnc-drewno`), opcja mapy dodatkowo
`python -m autolevel …` z wersji do betonu (`cd ../cnc-beton`). Wynik symulacji: docs/05.
Sender: ioSender (log konsoli zapisany do pliku – tak jak w PR #17, docs/03 i 04 betonu).

## 1. Okablowanie gniazda czujnika GX16 (płyta wózka X)

Jedno gniazdo 4-pin, trzy wtyki. Wejście sondy grblHAL odwrócone (`$6=1`): **obwód otwarty =
„wyzwolona”**. Piny 3-4 są w szeregu w pętli zezwolenia przekaźnika frezarki:
`24 V → E-stop NC → GX16 pin 3 … pin 4 → wyjście wrzeciona SKR Pico → cewka/wejście przekaźnika (E3)`.

| wtyk w gnieździe | piny 1-2 (wejście sondy) | piny 3-4 (zezwolenie frezarki) | skutek |
|---|---|---|---|
| **krążek NC** (K1) | styk krążka NC – zamknięty, otwiera się przy dotknięciu | **rozwarte** | frezarka nie ruszy (sprzęt); `G38.2` działa |
| **sonda wychylna** (opcja) | trzpień NC + S_dep szeregowo (jak PR #17) | S_stow (zamknięty tylko po schowaniu) | rozłożona sonda = frezarka nie ruszy |
| **wtyk pracy** (zaślepka GX16 z mostkiem 3-4) | rozwarte = „wyzwolona” | **zwarte** | jedyny stan, w którym frezarka może ruszyć |
| nic / zerwany przewód | rozwarte = „wyzwolona” | rozwarte | `G38.2` → ALARM 4 przed ruchem; frezarka nie ruszy |

Dodatkowo każdy plik z `przygotuj` (i z `koryguj` przy mapie) ma na początku i przed każdym M3/M4
`G91 G38.5 Z1`: przy wpiętym krążku albo rozłożonej sondzie wejście jest „niewyzwolone”, a G38.5
wymaga stanu wyzwolonego na starcie → ALARM 4, zanim ruszy wrzeciono (blokada programowa i
sprzętowa niezależnie). E-stop przerywa pętlę zezwolenia i zatrzymuje osie – nie podlega cięciom.

## 2. Płaskie drewno – Z0 krążkiem (zawsze pierwszy krok)

Kalibracja jednorazowa **K-1**: wysokość krążka w stanie wyzwolenia. Frez nad stalowym blokiem
1-2-3: dotknięcie frezem bloku z papierem 0,05 mm → Z1; krążek na bloku, `G38.2` → Z2;
`h = Z2 − Z1 + 0,05`. Średnia z 5 pomiarów, wpisać `--h`. Warunek bezpieczeństwa (sprawdzany w
kodzie): **zakres szukania ≤ h − 1 mm** – jeśli krążka nie ma pod frezem, frez zatrzyma się co
najmniej 1 mm nad materiałem (test `test_brak_krazka_pod_frezem_frez_nie_dotyka_materialu`).

Procedura:

1. Rama i materiał zamocowane (docs/03), osie zbazowane (`$H`, obie strony Y osobno).
2. `python -m alw --h 25.03 z0 -o z0.nc` (raz; plik do ioSender jako makro).
3. Krążek wpiąć w gniazdo, położyć na materiale pod frezem, frez opuścić ręcznie 2–8 mm nad krążek,
   **frezarka wyłączona** (i tak nie ruszy – piny 3-4). Makro: `G38.2` szybko, odskok 1 mm,
   `G38.2` wolno 25 mm/min, `G10 L20 P1 Z h`, podniesienie 5 mm, M0.
4. Test płaskości (1 min): `python -m alw plaskosc-program --zadanie napis.nc -o plask.nc` → w
   ioSender najpierw `$#` (log), potem program – w 5 punktach (4 narożniki obszaru zadania + środek)
   przekłada się krążek pod frez (M0). Log → `python -m alw plaskosc-ocen --zadanie napis.nc log.txt`.
   - rozrzut ≤ 0,10 mm → **jedno Z0 wystarcza**;
   - więcej → mapa (rozdz. 3) albo wyrównanie materiału (podkładki pod deskę, przestawienie).
5. `python -m alw przygotuj napis.nc --grubosc 19 --podklad -o napis_ok.nc` – sprawdza zakres,
   głębokość (z płytą ofiarną ≤ grubość + 0,5 mm; bez niej ≤ grubość − 1 mm), dodaje znacznik,
   G49 i blokady G38.5. Plik już przygotowany jest odrzucany (brak podwójnej obróbki).
6. Wyjąć krążek, wpiąć **wtyk pracy**, uruchomić odciąg, plik `napis_ok.nc`.

Uwaga z symulacji (docs/05 rozdz. 1): deska klinowa (0,2 mm na 400 mm) daje rozrzut 0,27 mm i błąd
głębokości 0,14 mm przy jednym Z0 – test 5 punktów to wychwytuje. Test 5 punktów nie widzi garbu
między punktami – stąd rozdz. 3.

## 3. Płyta nierówna – opcjonalna mapa z testem między węzłami

Sonda wychylna (S1–S5, rysunki `wspornik_sondy`, `ramie_sondy`) jak w PR #17; offset +60 mm w X.
Kalibracja offsetu sondy i narzędzia – jak w betonie (`../cnc-beton/docs/04`, rozdz. D).

**Siatka** (wynik docs/05 rozdz. 3 – mapa 100 mm z lokalnym zagęszczaniem **nie** wystarcza dla
garbów węższych niż ~σ 20 mm):

- **zawsze siatka 25 mm tylko nad obszarem zadania** + test między węzłami; dla napisu 200 × 400 mm
  to 153 punkty, ~20 min;
- mapa 100 mm całej płyty – tylko jako przegląd (czy płyta jest wichrowata);
- przed pomiarem powierzchnię pod napisem oczyścić i obejrzeć: garb węższy niż odstęp punktów
  (kropla kleju, przyklejony wiór) jest niewidoczny dla każdej siatki.

Kroki (z `cnc-beton`, a test z `cnc-drewno`):

```
cd ../cnc-beton
python -m autolevel siatka --zadanie napis.nc --margines 10 --krok 25 -o mapa.json
python -m autolevel program-sondy mapa.json -o sonda.nc          # ioSender: $#, potem plik; log -> log1.txt
python -m autolevel wczytaj-log mapa.json log1.txt -o mapa.json
python -m autolevel sprawdz mapa.json                              # walidacja węzłów (odstające -> scal-pomiar)
cd ../cnc-drewno
python -m alw miedzywezly-program mapa.json --zadanie napis.nc -o test.nc      # log -> log2.txt
python -m alw miedzywezly-ocen mapa.json log2.txt --zadanie napis.nc \
       --program-powtorki powt.nc -o mapa2.json
#   złe punkty -> powt.nc (ponowny pomiar, log3.txt); wiór/pył znika, prawdziwy garb się powtarza:
python -m alw miedzywezly-ocen mapa.json log2.txt --zadanie napis.nc --powtorka log3.txt -o mapa2.json
#   jeśli mapa2 zagęszczona:
python -m alw brakujace-program mapa2.json -o brak.nc             # log -> log4.txt
python -m alw brakujace-wczytaj mapa2.json log4.txt -o mapa2.json
#   powtórz miedzywezly-* na mapa2.json aż „OK”, potem kalibracja narzędzia i koryguj (jak w betonie)
```

Test: punkty w środkach komórek i środkach krawędzi, porównanie pomiaru z interpolacją dwuliniową,
tolerancja 0,05 mm. Zły punkt jest mierzony ponownie: powtarza się → prawdziwa nierówność
(zagęszczenie – nowe linie siatki przechodzą przez punkt testowy, więc jego pomiar staje się
węzłem), nie powtarza się → zakłócenie (wiór), mapa bez zmian. Symulacja: 0/20 fałszywych alarmów
przy szumie ±0,01 mm (docs/05).

## 4. Co jest policzone, a co trzeba zmierzyć

| wielkość | stan | test |
|---|---|---|
| logika makra, blokady, przygotuj, test między węzłami | symulacja + 36 testów (`pytest`) | — |
| wysokość krążka h | **do zmierzenia** | K-1 |
| powtarzalność krążka | **do zmierzenia** (katalog: ~0,01 mm) | K-2: 20× Z0 w tym samym miejscu, σ ≤ 0,01 |
| zwis szyn ze stopkami środkowymi 0,017 mm | obliczenie | T-3c: czujnik na krążku, brama Y −378 / 0 / 222 |
