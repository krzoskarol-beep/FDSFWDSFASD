# 03. Autolevel – co istnieje, czego brakuje, jak używać

## Sprawdzenie gotowych narzędzi (stan kodu źródłowego na 2026-12-03)

| wymaganie | bCNC (AutoLevel) | ioSender 2.0.48 (Height map) |
|---|---|---|
| sonda przesunięta w X/Y względem frezu | **brak** – sonduje dokładnie w X,Y punktu siatki | jest (ProbeOffsetX/Y, od 2025) |
| sonda mechaniczna (G38.2 na wejściu probe) | tak | tak |
| siatka niejednorodna / zagęszczanie lokalne | nie (siatka równomierna) | nie (siatka równomierna) |
| zachowanie poza mapą | **przycina do krawędzi** (po cichu) | `InterpolateZ` zwraca **MaxHeight** bez offsetu (po cichu) |
| walidacja mapy (punkty odstające, nachylenie, dryft) | brak | brak |
| przejazdy płasko nad maksimum mapy | częściowo | częściowo |
| ochrona przed podwójną korektą | brak | brak |
| blokada wrzeciona przy rozłożonej sondzie | brak | brak |
| weryfikacja mapy po przestawieniu ramy | brak | brak |
| platforma | Python/Tk | Windows (.NET) |

Wniosek: **ioSender zostaje** do ruchu ręcznego, bazowania, `$#` i wysyłania plików; **mapy wysokości
ioSender NIE włączamy** (podwójna korekta). Brakujący moduł to `autolevel/` – tylko to, czego brakuje.
Mapę zapisaną w ioSender (`.map`) można zaimportować (`wczytaj-iosender`) – przejdzie tę samą walidację.

## Konwencje

- XY punktów mapy = miejsca na betonie (współrzędne końca frezu, G54). Program sondy podjeżdża
  narzędziem do (x − dx, y − dy), żeby stopka sondy stanęła w (x, y).
- `z_wyzw` = Z narzędzia (G54) w chwili wyzwolenia sondy (wolny, drugi dotyk). Mapa nie zależy od frezu.
- Kalibracja frezu (po każdej wymianie) – **wariant ręczny (zapasowy)**: frez dotyka betonu przez
  szczelinomierz w 1–3 punktach wewnątrz mapy → `oz = z_mapy(P) − (z_frezu − f)`. Powtarzalność
  rozkładania sondy nie wpływa na głębokość (test `test_powtarzalnosc_rozkladania_sondy_nie_wplywa_na_glebokosc`).
  **Metoda docelowa to czujnik długości i plik sesji (docs/16)** – `nadzor uruchom` przyjmuje jako
  `--kalibracja` zarówno plik tego wariantu ręcznego, jak i sesję czujnika.
- Plik z CAM: Z = 0 na powierzchni betonu, Z < 0 głębokość, mm, G90, G17, układ G54, bez M6.

## Przebieg pracy

```
python -m autolevel siatka --x0 0 --x1 400 --y0 0 --y1 600 --krok 100 -o mapa0.json   # poziomowanie, kontrola
python -m autolevel siatka --zadanie logo.nc --krok 25 -o mapa0.json                  # gęsto nad zadaniem
python -m autolevel program-sondy mapa0.json -o sonda.nc
#  ioSender: podnieś Z, ROZŁÓŻ sondę, wyślij $# (do logu), uruchom sonda.nc, zapisz konsolę do log.txt
python -m autolevel wczytaj-log mapa0.json log.txt -o mapa.json      # walidacja + propozycja zagęszczenia
#  punkt odstający? oczyść, zmierz ponownie:
python -m autolevel program-punktow mapa.json --punkty "200,300" -o p.nc
python -m autolevel scal-pomiar mapa.json plog.txt --punkty "200,300" -o mapa.json
python -m autolevel zageszczenie mapa.json -o mapa_g.json --program dosonduj.nc        # gdy proponowane
#  SCHOWAJ sondę
python -m autolevel program-kalibracji mapa.json --punkty "100,100;110,110;100,120" -o kal.nc
python -m autolevel kalibracja-narzedzia mapa.json --pomiary "100,100,15.12;..." --szczelinomierz 0.10 -o kal.json
#  tuż przed frezowaniem (i po każdym potrąceniu ramy): rozłóż sondę
python -m autolevel weryfikacja-program mapa.json -o wer.nc
python -m autolevel weryfikacja-sprawdz mapa.json wlog.txt -o wer.json
#  SCHOWAJ sondę
python -m autolevel koryguj logo.nc --mapa mapa.json --kalibracja kal.json --weryfikacja wer.json -o logo_al.nc
```

### Ścieżka docelowa na maszynie

Powyższy przebieg przygotowuje mapę i weryfikację. Gotowego pliku po `koryguj` **nie wysyła się
ioSenderem do pracy pod nadzorem**: docelowo zadanie uruchamia nadzór (docs/10), który sam dzieli plik
z CAM na sekcje, koryguje każdą z osobna (z `G10` ze skanu) i mierzy wzorzec poślizgu między sekcjami:

```bash
python -m autolevel pomiar-frez --port /dev/ttyACM0 --sesja sesja.json   # długość frezu z czujnika (docs/16)
python -m nadzor uruchom --port /dev/ttyACM0 --czujnik /dev/ttyACM1 --plik logo.nc \
    --mapa mapa.json --kalibracja sesja.json --weryfikacja wer.json
```

`koryguj` zostaje do pracy na sucho, podglądu wyniku i symulacji. ioSender dalej służy do ruchu ręcznego,
bazowania i `$#` przy skanie – nie do wysyłania skorygowanego zadania.
## Reguły bezpieczeństwa w kodzie (każda ma test)

| reguła | gdzie | test |
|---|---|---|
| brak ekstrapolacji: cięcie poza mapą = błąd; ruch ≥ 2 mm nad powierzchnią, który wychodzi poza mapę, idzie na **Z = z_max** (posadzka tam niezmierzona – `h_max` z mapy nic o niej nie mówi), zjazd dopiero nad mapą | `correct.z_dla`, `correct.g0`, `heightmap.z_interp` | `test_ciecie_poza_mapa_blad_przejazd_poza_mapa_ok`, `test_przejazd_poza_mapa_na_z_max_nie_wjezdza_w_posadzke`, `test_powrot_z_poza_mapy_zjezdza_dopiero_nad_mapa`, `test_brak_ekstrapolacji` |
| przejazd G0 w XY tylko ≥ 2 mm nad powierzchnią, wewnątrz mapy płasko nad jej **maksimum**, najpierw w górę | `correct.g0` | `test_przejazdy_g0_nad_maksimum_mapy`, `test_przejazd_ponizej_min_wysokosci_to_blad` |
| brak podwójnej korekty: znacznik `ALCNC-CORRECTED`; G49 i przywrócenie G54 z chwili skanu | `correct.przetworz/naglowek` | `test_podwojna_korekta_odrzucona`, `test_naglowek_kasuje_offsety_i_przywraca_g54` |
| kody zmieniające układ/jednostki/narzędzie/sondowanie w pliku zadania = błąd | `correct.linia` | `test_kody_zabronione` (21 przypadków) |
| **frezowanie nie rusza, dopóki sonda nie jest schowana**: na początku pliku (po podniesieniu Z) i przed każdym M3/M4 `G91 G38.5 Z1` – przy rozłożonej sondzie grblHAL daje ALARM 4 przed jakimkolwiek przejazdem w dół; po teście `G0 Z-1` wraca na poprzednią wysokość | `correct.blokada_sondy` | `test_blokada_sondy_przed_kazdym_m3_m4`, `test_wiele_m3_nie_podnosi_z_ponad_z_max`, `test_rozlozona_sonda_blokuje_wrzeciono` |
| ruch roboczy bez posuwu `F` z pliku zadania = błąd (F z testu sondy jest modalne); `M3`/`M4` bez dodatnich obrotów `S` = błąd (`S` może stać we wcześniejszej linii) | `correct.ruch`, `correct.linia` | `test_ruch_roboczy_bez_f_to_blad`, `test_obroty_s_wymagane_i_modalne` |
| początek pliku w dowolnej kolejności `G0 Z` / `G0 X Y` / `M3` (różne postprocesory): do pierwszego XY frez zostaje wysoko | `correct.g0` | `test_kolejnosc_poczatku_z_roznych_postprocesorow`, `test_brak_zjazdu_w_nieznanym_xy` |
| drugi poziom: łącznik S_stow w łańcuchu zasilania frezarki (sprzęt) | docs/05 | T-E3 (fizyczny) |
| przerwanie przy błędzie sondy: ALARM, brak kontaktu, zła liczba raportów, XY nie ten punkt, dotyk szybki ≠ wolny | `probe_log.punkty_z_logu` | `test_log_*`, `test_brak_kontaktu_w_logu`, `test_zacieta_sonda_alarm5_frez_nad_betonem` |
| zakres szukania ≤ \|dz\| − 1: zacięta sonda nie wbije frezu | `probe_program.sprawdz_bezpieczenstwo` | `test_zakres_szukania_nie_pozwala_wbic_frezu` |
| mapa: brak punktów, NaN, dryft powtórki > 0,05, zakres > 12, nachylenie > 5 %, punkty odstające > 0,6 mm | `heightmap.waliduj` | `test_mapa.py` |
| weryfikacja po przestawieniu ramy (5 punktów, tol 0,10) wymagana przez `koryguj`; wynik starszy niż 60 min (`max_wiek_weryfikacji_min`) albo starszy niż mapa nie dopuszcza korekty | `verify` | `test_weryfikacja_po_przestawieniu_ramy`, `test_cli_od_skanu_do_pliku`, `test_weryfikacja_mapy.py` |

## Ograniczenia (wynik symulacji, docs/07)

- Mapa widzi tylko punkty siatki: lokalny garb σ 40 mm między węzłami 100 mm daje błąd 0,5 mm i
  **przechodzi walidację**. Dlatego nad samym zadaniem siatka 25 mm (`siatka --zadanie ... --krok 25`).
- Przesunięcia ramy w XY (bez zmiany Z) weryfikacja nie wykryje – oznacz położenie stopek taśmą
  i sprawdź przed frezowaniem.
- Plik musi zaczynać się od podniesienia Z, ale sondę rozkłada/chowa operator: przed rozłożeniem
  zawsze podnieś Z (ramię sondy sięga 15 mm poniżej frezu).
