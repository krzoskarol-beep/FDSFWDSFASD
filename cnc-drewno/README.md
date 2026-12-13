# Grawerka CNC do drewna – wariant przenośny (na bazie cnc-beton, PR #17)

Przenośna, skręcana maszyna portalowa z **otwartym spodem**, stawiana na blacie albo dużej płycie.
Pole **400 × 600 mm w jednym ustawieniu, także z zamontowaną sondą i osłoną odciągu**.
Zastosowanie: napisy (V-carve) i płytkie frezowanie w drewnie.

![model](docs/img/model_drewno_izo.png)

> **Status: projekt + obliczenia + symulacja + CAD. Nic nie zostało kupione ani zbudowane.**
> Co jest policzone, co zasymulowane, a co trzeba zmierzyć: `docs/07_co_zmierzyc.md`.
> Wersja do betonu (`../cnc-beton`) nie jest nadpisywana – ten katalog ją importuje.

## Rekomendowana konstrukcja (jedna)

Rama 2040 i belka stalowa z PR #17, **napęd śrubowy Tr8x8 w X i Y**, **tor X 2080**, **6 stopek**
(2 środkowe podpierają szyny Y) z podkładkami, **krążek NC do Z0** w gnieździe GX16 blokującym
frezarkę, Makita RT0701C w obejmie 65 mm z osłoną ze szczotką, SKR Pico + grblHAL, E-stop i
przekaźnik zasilania frezarki. Sonda wychylna do mapy – opcja dla płyt nierównych.

## Wyniki

**Pasek czy śruba** (te same założenia: wariant B = frez 1/4", rowek 2 mm, 1500 mm/min, 14,1 N;
tolerancja: ugięcie + ½ luzu ≤ 0,20 mm, luz ≤ 0,10 mm) – `docs/02` rozdz. 4:

| napęd | ugięcie na końcu frezu X / Y / Z [mm] | luz X / Y [mm] | maks. siła w tolerancji | koszt napędu [USD] | wynik |
|---|---|---|---:|---:|---|
| pasek GT2 10 mm (jak LowRider V4) | 0,295 / 0,214 / 0,032 | 0,10–0,13 / 0,12–0,15 | 6,5 N (46 % B) | 63,95 | nie mieści B |
| **śruba Tr8x8 (jak PR #17)** | **0,148 / 0,116 / 0,032** | 0,03–0,09 / 0,03–0,09 | 14,5 N | 147,22 | **TAK** (zapas 3 %) |
| hybryda Y pasek / X śruba | 0,148 / 0,214 / 0,032 | 0,03–0,09 / 0,12–0,15 | 8,2 N | 115,42 | nie |

Ugięcie liczone **na końcu frezu** (łańcuch: frez, frezarka, stół Z, wózek X – pochylenie, obrót wokół
pionu i przechył, belka, wózki Y, napęd, szyny, podkładki), nie na belce. Napisy V-bitem (A, 2,2 N) mieszczą się w
każdym wariancie – różnicę robi luz.

**Niezależna weryfikacja** (`docs/10`): to samo policzone inną metodą.

- **Model brył sztywnych 3D** (każde kółko i nakrętka osobno) **wykrył brakujący człon:** obrót wózka X
  wokół pionu. Fx działa 158 mm przed nakrętką X. Ugięcie X po poprawce: 0,113 → **0,148 mm**.
- **Sprzęgło z BOM:** to typ spiralny, bez luzu. Luz maks. 0,11 → 0,09 mm.
- **Zapas wariantu B:** 3 %.
- **MES belki i szyn:** zgodny ze wzorami (< 0,1 %).
- **Monte Carlo** po niepewnych sztywnościach i drewnie: napisy (A) mieszczą się w **96 %** losowań,
  frezowanie B tylko w **52 %**. Decyduje energia skrawania drewna (korelacja 0,93), nie konstrukcja.
  Wniosek: posuw dopasowany do drewna (CAM albo nadzór).

**Nadzór pracy i AI** (`docs/11`, `docs/12`): nadzór `nadzor/` czyta raport grblHAL i moc frezarki.

- **Reguły w trakcie pracy:** zwalnia posuw (do 50 %, nigdy ponad 100 %), wstrzymuje przy sęku,
  złamanym frezie, aktywnej sondzie, alarmie albo błędzie.
- **Po zadaniu:** wykrywa zgubione kroki przez porównanie krańcówki i krążka przed i po.
- **Symulacja (dąb):** przekroczenie siły 48 s → 1,8 s.
- **Model językowy:** tylko po pracy. Analizuje dziennik i proponuje zmiany CAM do zatwierdzenia;
  w pętli sterowania go nie ma.

**Rama i materiał bez rysowania blatu** (`docs/03`): rama i materiał na wspólnej płycie ofiarnej
MDF 4'×4' na macie; rama dociśnięta 2 ściskami do płyty → pełny prąd. Bez ścisków (rama na dużym
arkuszu) – prąd Y 13 %, X 26 %: oś utknie przy ~43 N, zanim rama zsunie się (53 N przy μ 0,3).

**Pole** (`cad/out/kolizje.md`): narożniki 400 × 600 osiągalne dla frezu i sondy, **0 kolizji w
42 położeniach** (materiał 0/19/40 mm, osłona, sonda, stopki środkowe, jarzmo nad torem 2080).

**Test kolizji w Blenderze** (`make blender` → `cad/out/kolizje_blender.md`, animacja
`cad/out/blender/cnc-drewno_ruch.blend`, rendery `docs/img/blender_*.png`): cały ruch po trajektorii –
5079 położeń, BVH + objętość wspólna Boolean EXACT, 3 klatki kontrolne z kolizją celową (wszystkie
wykryte). Znalazł 2 błędy, których nie widziała kontrola narożników: **schowana sonda wjeżdżała we
wspornik stopki środkowej** (rama na materiale, frez X +240, Y 0: 460 mm³) i **śruba Y 985 mm z listy
cięcia wchodziła 45 mm w silnik** (model miał 900 mm). Poprawki: stopka pod osią szyny (kątownik 2",
+26,99 USD), śruba 930 mm (model 1:1). W rewizji V2 sprawdź prześwity z cad/out/przeswity.md oraz trzy wyjątki płyta–prowadnica
szczelinomierzem przy montażu (T-K1, docs/07).

**Model 1:1** (`make szczegoly` → `docs/13_model_1do1.md`, `cad/out/grawerka_1do1.step.zip`,
`cad/out/blender_1do1/model_1do1.blend`): każda śruba, nakrętka, podkładka i dystans, materiał każdego detalu,
jednostka centralna i trasy przewodów; kontrola montażowa w 9 położeniach + krańcówki. Poprawki: śruby Y 930 /
X 685 mm, dystanse 5 mm (4 + 1) pod wspornikiem stopki (śruba kółka), płyta narożna 57,5 mm (koło Y przy Y max), E6 2 szpule.

**Ustawienie Z** (`docs/04`, `docs/05`): krążek NC → Z0, test płaskości 5 punktów → tryb płaski z
blokadami. Mapa opcjonalnie: siatka 25 mm + test między węzłami nad obszarem zadania (garb między
węzłami: błąd 0,392 → 0,067 mm; 0/20 fałszywych alarmów).

**Testy**: `make testy` → **78 passed** (krążek, tryb płaski, test między węzłami, CLI, mechanika, BOM, weryfikacja, nadzór).

## Koszt (ceny USA 2026-12-03/04; linki i statusy: `bom/BOM.md`)

| pozycja | USD |
|---|---:|
| **części maszyny – rekomendacja** | **1171,97** (w tym 111,58 szacowane/niejednoznaczne; +27,99 druga szpula E6 po modelu 1:1) |
| opcja: sonda do mapy | +60,39 |
| pomocnicze (bloki 1-2-3, MDF, mata, ściski, taśma + CA) | 93,00 (szacunki) |
| bezpieczeństwo (półmaska P100) | 27,99 |
| **wysyłka** – osobno, szacunek niesprawdzony | 15–40 |
| **odciąg** – osobno: filtr HEPA do odkurzacza 5 gal (+ odkurzacz, jeśli brak ~70) | 22,99 |

**Cel 600–750 USD się nie spina** (+422 USD). Konkretne pozycje zamiast naciągania kosztorysu
(`bom/BOM.md`): tańsza frezarka Ø65 (−100,52), pręty i rura lokalnie (−39), bez PETG (−13) →
**1019 USD** bez utraty tolerancji; tor 2040 z zapasowej sztaby i bez łańcucha (−55) → 964 USD tylko
dla napisów; pasek (−113) → 851 USD przy ~½ wydajności B. E-stop, przekaźnik, osłona i odciąg nie są
na liście cięć. 750 USD wymaga części już posiadanych (frezarka, zasilacz, silniki).

## Pierwszy krok budowy – próba jednej osi (X) bez skrawania

`docs/06`: tor 2080 na rurze na dwóch klockach, wózek X, śruba Tr8x8, jeden silnik, SKR Pico, E-stop.
Pomiar tarcia, siły utknięcia vs prąd, luzu, sztywności napędu i wózka. Koszt **418 USD** części,
które zostają w maszynie, + ~35 USD narzędzi pomiarowych. Wynik decyduje, czy kupować resztę (753 USD).

## Pliki

| ścieżka | zawartość |
|---|---|
| `docs/00_zrodla.md` | Handibot, Bridge, CNC4060, LowRider V4, Compass – licencje, co wzięto, co zmieniono |
| `docs/01_co_z_pr17.md` | co zachowane, uproszczone, zmienione względem betonu |
| `docs/02_obliczenia.md` | siły, masy, łańcuch ugięcia na końcu frezu, pasek vs śruba, przyczepność, Z, pole (generowane) |
| `docs/03_mocowanie_i_pole.md` | unieruchomienie ramy i materiału, pole z sondą i osłoną |
| `docs/04_ustawienie_z_i_mapa.md` | krążek, okablowanie GX16, test płaskości, mapa z testem między węzłami |
| `docs/05_symulacja.md` | symulacja (generowane), granica wykrywalności garbu |
| `docs/06_proba_jednej_osi.md` | najtańsza próba osi X bez skrawania |
| `docs/07_co_zmierzyc.md` | policzone / zasymulowane / do zmierzenia |
| `docs/08_lista_ciecia.md` | lista cięcia i wiercenia (generowane) |
| `docs/09_pyl_bezpieczenstwo.md` | pył drewna, odciąg, E-stop |
| `docs/10_weryfikacja.md` | niezależna weryfikacja: bryły sztywne 3D, MES, Kienzle, Monte Carlo, ulepszenia (generowane) |
| `docs/11_nadzor_ai.md` | czy AI może obsługiwać sterownik: reguły w pętli, model językowy po pracy, czujnik mocy |
| `docs/12_nadzor_symulacja.md` | 10 scenariuszy nadzoru na wirtualnym grblHAL (generowane) |
| `docs/13_model_1do1.md` | model 1:1: części i materiały, złączne, jednostka centralna, przewody, krańcówki (generowane) |
| `bom/bom.csv`, `bom/BOM.md` | BOM z linkami, sumy, cięcia, zakup etapu 1 |
| `cad/model.py` | edytowalny model CadQuery (wczytuje model betonu, lista `ZMIANY`) |
| `cad/out/*.step` | STEP: praca na desce 19 mm, ustawianie Z krążkiem, sonda rozłożona |
| `cad/out/kolizje_blender.md`, `cad/out/blender/*.blend` | test kolizji w Blenderze: cały ruch, prześwity, animacja (skrypty w `../cnc-beton/cad/blender/`) |
| `cad/dxf/*.dxf`, `cad/out/szablony_1do1.pdf`, `docs/img/plaska_*.png` | części płaskie: DXF, szablony wiercenia 1:1, rysunki |
| `calc/mechanika_drewno.py` | obliczenia |
| `calc/weryfikacja.py` | druga metoda + Monte Carlo → docs/10 |
| `nadzor/` | parser raportu grblHAL, strumień z liczeniem znaków, reguły nadzoru, wirtualny grblHAL, analiza dziennika, CLI `python -m nadzor` |
| `alw/` | krążek, tryb płaski, test między węzłami, CLI `python -m alw` |
| `scripts/sim_drewno.py` | raport symulacji |

```
make wszystko     # obliczenia, BOM, symulacja, weryfikacja, nadzór, testy (numpy, matplotlib, ezdxf, pytest)
make cad          # + cadquery: STEP, DXF, kolizje, rysunki
make blender      # + Blender jako moduł (Python 3.11: pip install bpy): kolizje w całym ruchu, BPY=ścieżka do pythona
make szczegoly    # + cadquery: model 1:1 (śruby, materiały, elektronika, przewody) -> docs/13
make blender-1do1 # model 1:1 w Blenderze: rendery, .blend, kolizje w ruchu
make film         # film MP4 z animacji ruchu
```
