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
| pasek GT2 10 mm (jak LowRider V4) | 0,259 / 0,214 / 0,032 | 0,10–0,13 / 0,12–0,15 | 7,4 N (53 % B) | 63,95 | nie mieści B |
| **śruba Tr8x8 (jak PR #17)** | **0,113 / 0,116 / 0,032** | 0,03–0,11 / 0,03–0,11 | 17,3 N | 147,22 | **TAK** (luz – pomiar T-3) |
| hybryda Y pasek / X śruba | 0,113 / 0,214 / 0,032 | 0,03–0,11 / 0,12–0,15 | 8,2 N | 115,42 | nie |

Ugięcie liczone **na końcu frezu** (łańcuch: frez, frezarka, stół Z, wózek X – pochylenie i przechył,
belka, wózki Y, napęd, szyny, podkładki), nie na belce. Napisy V-bitem (A, 2,2 N) mieszczą się w
każdym wariancie – różnicę robi luz.

**Rama i materiał bez rysowania blatu** (`docs/03`): rama i materiał na wspólnej płycie ofiarnej
MDF 4'×4' na macie; rama dociśnięta 2 ściskami do płyty → pełny prąd. Bez ścisków (rama na dużym
arkuszu) – prąd Y 13 %, X 26 %: oś utknie przy ~43 N, zanim rama zsunie się (53 N przy μ 0,3).

**Pole** (`cad/out/kolizje.md`): narożniki 400 × 600 osiągalne dla frezu i sondy, **0 kolizji w
36 położeniach** (materiał 0/19/40 mm, osłona, sonda, stopki środkowe, jarzmo nad torem 2080).

**Ustawienie Z** (`docs/04`, `docs/05`): krążek NC → Z0, test płaskości 5 punktów → tryb płaski z
blokadami. Mapa opcjonalnie: siatka 25 mm + test między węzłami nad obszarem zadania (garb między
węzłami: błąd 0,392 → 0,067 mm; 0/20 fałszywych alarmów).

**Testy**: `make testy` → **40 passed** (krążek, tryb płaski, test między węzłami, CLI, mechanika, BOM).

## Koszt (ceny USA 2026-12-03/04; linki i statusy: `bom/BOM.md`)

| pozycja | USD |
|---|---:|
| **części maszyny – rekomendacja** | **1070,29** (w tym 52,39 szacowane/niejednoznaczne) |
| opcja: sonda do mapy | +60,39 |
| pomocnicze (bloki 1-2-3, MDF, mata, ściski, taśma + CA) | 93,00 (szacunki) |
| bezpieczeństwo (półmaska P100) | 27,99 |
| **wysyłka** – osobno, szacunek niesprawdzony | 15–40 |
| **odciąg** – osobno: filtr HEPA do odkurzacza 5 gal (+ odkurzacz, jeśli brak ~70) | 22,99 |

**Cel 600–750 USD się nie spina** (+320 USD). Konkretne pozycje zamiast naciągania kosztorysu
(`bom/BOM.md`): tańsza frezarka Ø65 (−100,52), pręty i rura lokalnie (−39), bez PETG (−13) →
**917 USD** bez utraty tolerancji; tor 2040 z zapasowej sztaby i bez łańcucha (−55) → 862 USD tylko
dla napisów; pasek (−83) → 779 USD przy ~½ wydajności B. E-stop, przekaźnik, osłona i odciąg nie są
na liście cięć. 750 USD wymaga części już posiadanych (frezarka, zasilacz, silniki).

## Pierwszy krok budowy – próba jednej osi (X) bez skrawania

`docs/06`: tor 2080 na rurze na dwóch klockach, wózek X, śruba Tr8x8, jeden silnik, SKR Pico, E-stop.
Pomiar tarcia, siły utknięcia vs prąd, luzu, sztywności napędu i wózka. Koszt **389 USD** części,
które zostają w maszynie, + ~35 USD narzędzi pomiarowych. Wynik decyduje, czy kupować resztę (681 USD).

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
| `bom/bom.csv`, `bom/BOM.md` | BOM z linkami, sumy, cięcia, zakup etapu 1 |
| `cad/model.py` | edytowalny model CadQuery (wczytuje model betonu, lista `ZMIANY`) |
| `cad/out/*.step` | STEP: praca na desce 19 mm, ustawianie Z krążkiem, sonda rozłożona |
| `cad/dxf/*.dxf`, `cad/out/szablony_1do1.pdf`, `docs/img/plaska_*.png` | części płaskie: DXF, szablony wiercenia 1:1, rysunki |
| `calc/mechanika_drewno.py` | obliczenia |
| `alw/` | krążek, tryb płaski, test między węzłami, CLI `python -m alw` |
| `scripts/sim_drewno.py` | raport symulacji |

```
make wszystko     # obliczenia, BOM, symulacja, testy (numpy, matplotlib, ezdxf, pytest)
make cad          # + cadquery: STEP, DXF, kolizje, rysunki
```
