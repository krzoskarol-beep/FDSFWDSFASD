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
| **maszyna** (rama, napęd, frezarka Makita RT0701C, elektronika, sonda) | **1012,60** (w tym 52,39 szacowane; +27,99 druga szpula E6 po modelu 1:1) |
| wariant z tańszą frezarką AVID POWER Ø65 | 912,08 |
| pomocnicze (bloki 1-2-3, worki balastu) | 29,00 |
| bezpieczeństwo (półmaska P100 3M 6291 – filtry) | 27,99 |
| wysyłka (poza Amazon) – szacunek, niesprawdzony | 15–40 |
| odciąg pyłu z filtrem HEPA i otrząsaniem | pożyczony 0 · wynajem 144/dzień · kupno DWV012 799 |

**Cel 600–750 USD nie jest osiągnięty – uczciwy koszt to ~1013 USD.** Różnicę robią elementy wynikające
z obliczeń: śruby Tr8x8 zamiast paska (pasek ugina się 0,3–0,6 mm przy sile nominalnej), stół Z
ze śrubą kulową (sztywność Z = głębokość), belka z rury stalowej (2040 skręca się o 0,69 mm),
sprzętowa blokada frezarki (przekaźnik + E-stop 2 NC) i frezarka z korpusem Ø65. Rozbicie: `bom/BOM.md`,
rozdział „Dlaczego ponad cel”.

**Zalecane ulepszenia z weryfikacji (`docs/09`, poza powyższą sumą, ceny szacowane):** tor X 2080 zamiast 2040
(~+41) i 2 stopki środkowe pod szynami Y (~+12) → razem **~+53 USD**; opcjonalny nadzór mocy (przekładnik
10 Hz + Pico + adapter, wzorzec na posadzce) ~40–50 USD (`docs/10` rozdz. 6).

## Wyniki

**Testy programowe**: `make testy` → **123 passed** (moduł autolevel, korekcja G-code, sonda, mapa,
symulacja przebiegu, spójność obliczeń mechanicznych, niezależna weryfikacja, nadzór pracy).

**Niezależna weryfikacja** (`docs/09_weryfikacja.md`, obliczenia – nie pomiar): pełny łańcuch podatności od
końca frezu do posadzki + model brył sztywnych 3D + MES + Monte Carlo. docs/02 liczyło składniki osobno
i pominęło największe: przechył wózka X na torze 2040 (Y), przechył od Fz × 128 mm wysięgu (Z), obrót wózka X
i ścinanie gumy stopek (X), silnik i łożysko w napędzie. Przy 30 N: **X 0,49 / Y 0,38 / Z 0,27 mm** (docs/02:
0,25 / 0,12 / 0,09); X + ½ luzu = 0,53 mm > 0,5 → **F_dop = 28 N**, czyli 7 % mniej niż wariant B. Monte Carlo
(siła 15–60 N, sztywności ×½…×2): XY w tolerancji 44 %, Z 76 %. Po U1 + U2 (tor 2080 + stopki środkowe):
F_dop 42 N, XY 72 %, Z 99 %. **Poprawiony błąd bezpieczeństwa:** reguła „silnik Y utknie przed poślizgiem
ramy” liczyła tylko moment w ruchu; przy postoju silnik trzymał 120 N > poślizg 113 N. Prąd Y
470 → **350 mA** (docs/02 rozdz. 9, docs/04).

**Nadzór pracy grblHAL** (`docs/10_nadzor_ai.md`, symulacja `docs/11`): reguły w pętli (moc frezarki → siła →
nadpisanie posuwu/wstrzymanie, alarm, sonda w trakcie pracy, frez wysunięty, czujnik martwy) i model
językowy **tylko po pracy, tylko propozycje**. Typowy beton u 8 przy 600 mm/min = 44 N: bez nadzoru 60 s
poza tolerancją, z nadzorem 2 s. Poślizg ramy wykrywa wyłącznie wzorzec ze skosami 45° na posadzce
(krańcówki jadą razem z ramą): 0,40 mm wstrzyknięte → 0,400 odczytane.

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

**Test kolizji w Blenderze** (`make blender` → `cad/out/kolizje_blender.md`, animacja
`cad/out/blender/cnc-beton_ruch.blend`, rendery `docs/img/blender_*.png`): cały ruch po trajektorii –
1783 położenia (obwód okna na dwóch wysokościach Z, raster X/Y, ruch Z, sonda), BVH + objętość wspólna
Boolean EXACT, 4 klatki kontrolne z kolizją celową (wszystkie wykryte). Znalazł **śrubę Y 985 mm na liście
cięcia (docs/08), która wchodziła 45 mm w silnik Y** – model miał 900 mm, a para silnik–śruba była
pominięta; teraz 930 mm ze sprzęgłem w modelu (model 1:1, docs/12). **KP08 – płyta wózka Y przy Y max: 0,5 mm** → KP08 przesunięte
(3,9 mm). Po poprawkach: 0 kolizji, 4 pary ruchome z prześwitem 1,15–1,44 mm (UWAGA – szczelinomierz, T-K1).

**Model 1:1** (`make szczegoly` → `docs/12_model_1do1.md`, `cad/out/grawerka_1do1.step.zip`,
`cad/out/blender_1do1/model_1do1.blend`): każda śruba, nakrętka i podkładka (ISO, długość z typoszeregu), materiał
każdego detalu, jednostka centralna (SKR Pico, zasilacz, IoT Relay, E-stop, listwa, dławnice) i trasy przewodów.
Kontrola montażowa w położeniu odniesienia i w 8 położeniach skrajnych + test krańcówek. Znalazł m.in.: śruba Y
930 mm, X 685 mm, kątowniki nakrętek, **dolne koło Y wjeżdżające 2,8 mm w płytę narożną przy Y max** (płyta
skrócona do 57,5 mm – wcześniej maskowane regułą „koło–płyta”), przewód E6 18,4 m > 1 szpula (+27,99 USD).

Model symulacji nie obejmuje ugięć, luzów, zużycia diamentu ani drgań – to sprawdzają testy fizyczne.

## Największe ryzyko

**Rzeczywiste siły i moc skrawania diamentem w twardym kruszywie.** Wszystkie wymiary są dobrane do
siły 30 N (wariant B). W wariancie C (80 N) zapas na poślizg ramy spada do 1,41, ugięcia rosną ~2,7×,
a moc przekracza możliwości frezarki 710 W; zużycie diamentu zmienia głębokość w trakcie zadania.
Tego nie da się policzyć – trzeba zmierzyć. Pełny łańcuch (docs/09) pokazuje, że już wariant B jest na
granicy tolerancji XY, a typowy beton (u ≈ 8) daje ~44 N – bez U1 + U2 albo nadzoru siły (posuw ~350 mm/min)
rowek wyjdzie poza 0,5 mm. Drugie ryzyko: niezauważony poślizg ramy – prąd Y 350 mA + wzorzec na posadzce.

## Pierwszy krok budowy

**Test T-F1 + T-B1 przed zakupem reszty:** kupić tylko pozycje W1–W4 i B1 z BOM (frezarka, obejma, frezy
diamentowe, osłona ze szczotką, półmaska P100 – razem 273 USD, wszystkie i tak wchodzą do maszyny),
pożyczyć odciąg HEPA, wagę hakową i watomierz. Frezarka w obejmie na sztywnym stojaku
nad płytą chodnikową: przejazdy 0,3/0,5 mm przy 300/600 mm/min → siła boczna, moc, zużycie frezu,
pył spod szczotki. Ten sam dzień: tarcie stopki z gumą o docelową posadzkę (czystą i zapyloną).
Z tego samego przejazdu energia skrawania u z mocy (T-N1) – od niej zależy F_dop (docs/09). Jeśli Fxy ≤ 28 N (F_dop z pełnego łańcucha; z U1 + U2 – 42 N) i μ ≥ 0,35 – kupować resztę wg BOM razem z U1 + U2; jeśli nie – zmienić parametry przejazdu albo
balast/wymiary (wejścia w `parametry.py`, przeliczenie `make wszystko`).

## Mapa plików

| ścieżka | zawartość |
|---|---|
| `parametry.py` | wszystkie wymiary i założenia – jedno źródło dla obliczeń, CAD i testów |
| `calc/mechanika.py` → `docs/02_obliczenia.md` | siły, masy, ugięcia, pasek vs śruba, momenty, przekoszenie, przyczepność |
| `autolevel/` | brakujący moduł: siatka, program sondy, log, walidacja mapy, kalibracja frezu, weryfikacja, korekcja Z, symulator |
| `calc/weryfikacja.py` → `docs/09_weryfikacja.md` | niezależna weryfikacja: pełny łańcuch, bryły sztywne, MES, Monte Carlo, ulepszenia z kosztem |
| `nadzor/` → `docs/10`, `docs/11` | nadzór pracy grblHAL (moduły wspólne z `cnc-drewno`), wirtualny sterownik, wzorzec poślizgu ramy |
| `tests/` | 123 testy pytest |
| `scripts/sim_raport.py` → `docs/07_symulacja.md` | symulacja przebiegu na powierzchniach płaskiej/pochylonej/nierównej |
| `cad/model.py` | edytowalny model parametryczny (CadQuery) → `cad/out/*.step`, kontrola kolizji |
| `cad/blender/` → `cad/out/kolizje_blender.md` | test kolizji w Blenderze: eksport siatek i kinematyki z modelu, cały ruch, prześwity, animacja `.blend` (też dla `cnc-drewno`) |
| `cad/szczegoly.py`, `cad/czesci_1do1.py` → `docs/12` | model 1:1: śruby, materiały, elektronika, przewody, krańcówki, STEP, Blender (`cad/blender/szczegolowy.py`; też dla `cnc-drewno`) |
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
make wszystko                        # obliczenia, weryfikacja, BOM, symulacja, nadzór, testy
pip install cadquery && make cad     # model 3D, STEP, DXF, rysunki, kolizje
make blender BPY=python3.11          # Blender jako moduł (pip install bpy): kolizje w całym ruchu
make szczegoly                       # model 1:1: śruby, materiały, elektronika, przewody -> docs/12
make blender-1do1 BPY=python3.11     # model 1:1 w Blenderze: rendery, .blend, kolizje w ruchu
make film BPY=python3.11             # film MP4 z animacji ruchu (Workbench)
python -m autolevel --help           # narzędzie autolevel (przebieg: docs/03)
python -m nadzor prompt S3           # tekst dla modelu językowego z dziennika (tylko propozycje, docs/10)
```
