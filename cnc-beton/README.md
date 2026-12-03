# Grawerka CNC do betonu – prototyp budżetowy

Przenośna maszyna portalowa do grawerowania logo i napisów w istniejącej, utwardzonej posadzce
betonowej: pole **400 × 600 mm**, otwarty spód, stoi na posadzce na regulowanych stopkach
z gumą i balaście (bez wiercenia), ~16 kg bez balastu. Autolevel mechaniczną sondą wychylną.

![model](docs/img/model_izo.png)

> **Status: projekt + obliczenia + symulacja. Maszyna nie została zbudowana ani uruchomiona.**
> Wszystkie liczby oznaczone „obliczenia” lub „symulacja” wymagają potwierdzenia testami z `docs/06`.

## Koszt (ceny USA sprawdzone 2026-12-03, szczegóły i linki: `bom/BOM.md`)

| pozycja | USD |
|---|---:|
| **maszyna** (rama, napęd, frezarka Makita RT0701C, elektronika, sonda) | **984,61** (w tym 52,39 szacowane) |
| wariant z tańszą frezarką AVID POWER Ø65 | 884,09 |
| pomocnicze (bloki 1-2-3, worki balastu) | 29,00 |
| bezpieczeństwo (półmaska P100 3M 6291 – filtry) | 27,99 |
| wysyłka (poza Amazon) – szacunek, niesprawdzony | 15–40 |
| odciąg pyłu z filtrem HEPA i otrząsaniem | pożyczony 0 · wynajem 144/dzień · kupno DWV012 799 |

**Cel 600–750 USD nie jest osiągnięty – uczciwy koszt to ~985 USD.** Różnicę robią elementy wynikające
z obliczeń: śruby Tr8x8 zamiast paska (pasek ugina się 0,3–0,6 mm przy sile nominalnej), stół Z
ze śrubą kulową (sztywność Z = głębokość), belka z rury stalowej (2040 skręca się o 0,69 mm),
sprzętowa blokada frezarki (przekaźnik + E-stop 2 NC) i frezarka z korpusem Ø65. Rozbicie: `bom/BOM.md`,
rozdział „Dlaczego ponad cel”.

## Wyniki

**Testy programowe**: `make testy` → **92 passed** (moduł autolevel, korekcja G-code, sonda, mapa,
symulacja przebiegu, spójność obliczeń mechanicznych).

**Symulacja** (`docs/07_symulacja.md`, napis „BETON” + okrąg, głębokość 0,8 mm) – max |błąd głębokości|:

| scenariusz | błąd [mm] |
|---|---:|
| płaska / pochylona 1 % × −0,5 % | 0,005 |
| pochylona **bez** korekty | rowek 0…3,4 mm |
| nierówna, garb w węźle, zagęszczona siatka | 0,040 |
| garb **między** węzłami siatki 100 mm | **0,515** – ograniczenie, stąd siatka 25 mm nad zadaniem |
| ten sam garb, siatka 25 mm | 0,061 |
| szum sondy σ 0,01 | 0,015 |
| błąd kalibracji frezu +0,10 | 0,100 (1:1) |

**Obliczenia** (`docs/02_obliczenia.md`, siła nominalna 30 N): ugięcie belki 0,089 mm, sztywność Z
326 N/mm (0,092 mm), zapas momentu NEMA 17 ≥ 2,2, zapas na poślizg ramy z balastem 1,41
(wariant ciężki C, posadzka zapylona). Kolizje modelu: brak w 10 skrajnych położeniach (`cad/out/kolizje.md`).

Model symulacji nie obejmuje ugięć, luzów, zużycia diamentu ani drgań – to sprawdzają testy fizyczne.

## Największe ryzyko

**Rzeczywiste siły i moc skrawania diamentem w twardym kruszywie.** Wszystkie wymiary są dobrane do
siły 30 N (wariant B). W wariancie C (80 N) zapas na poślizg ramy spada do 1,41, ugięcia rosną ~2,7×,
a moc przekracza możliwości frezarki 710 W; zużycie diamentu zmienia głębokość w trakcie zadania.
Tego nie da się policzyć – trzeba zmierzyć.

## Pierwszy krok budowy

**Test T-F1 + T-B1 przed zakupem reszty:** kupić tylko pozycje W1–W4 i B1 z BOM (frezarka, obejma, frezy
diamentowe, osłona ze szczotką, półmaska P100 – razem 273 USD, wszystkie i tak wchodzą do maszyny),
pożyczyć odciąg HEPA, wagę hakową i watomierz. Frezarka w obejmie na sztywnym stojaku
nad płytą chodnikową: przejazdy 0,3/0,5 mm przy 300/600 mm/min → siła boczna, moc, zużycie frezu,
pył spod szczotki. Ten sam dzień: tarcie stopki z gumą o docelową posadzkę (czystą i zapyloną).
Jeśli Fxy ≤ 30 N i μ ≥ 0,35 – kupować resztę wg BOM; jeśli nie – zmienić parametry przejazdu albo
balast/wymiary (wejścia w `parametry.py`, przeliczenie `make wszystko`).

## Mapa plików

| ścieżka | zawartość |
|---|---|
| `parametry.py` | wszystkie wymiary i założenia – jedno źródło dla obliczeń, CAD i testów |
| `calc/mechanika.py` → `docs/02_obliczenia.md` | siły, masy, ugięcia, pasek vs śruba, momenty, przekoszenie, przyczepność |
| `autolevel/` | brakujący moduł: siatka, program sondy, log, walidacja mapy, kalibracja frezu, weryfikacja, korekcja Z, symulator |
| `tests/` | 92 testy pytest |
| `scripts/sim_raport.py` → `docs/07_symulacja.md` | symulacja przebiegu na powierzchniach płaskiej/pochylonej/nierównej |
| `cad/model.py` | edytowalny model parametryczny (CadQuery) → `cad/out/*.step`, kontrola kolizji |
| `cad/plaskie.py` | płyty: DXF (`cad/dxf/`), rysunki z wymiarami, szablony 1:1 PDF, lista cięcia (`docs/08`) |
| `bom/bom.csv` → `bom/BOM.md` | BOM: cena, ilość, link, data, status ceny, zamienniki |
| `docs/01` | koncepcja i decyzje |
| `docs/03` | autolevel: porównanie z bCNC/ioSender, przebieg pracy, reguły bezpieczeństwa |
| `docs/04` | montaż, elektryka, ustawienia grblHAL, kalibracja, lista kontrolna |
| `docs/05` | bezpieczeństwo: E-stop, blokady, pył krzemionkowy (OSHA Tabela 1) |
| `docs/06` | plan testów fizycznych z tolerancjami i metodą pomiaru |

## Uruchomienie

```bash
cd cnc-beton
pip install -r requirements.txt      # numpy, matplotlib, ezdxf, pytest
make wszystko                        # obliczenia, BOM, symulacja, testy
pip install cadquery && make cad     # model 3D, STEP, DXF, rysunki, kolizje
python -m autolevel --help           # narzędzie autolevel (przebieg: docs/03)
```
