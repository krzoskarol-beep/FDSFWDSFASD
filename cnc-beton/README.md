# Grawerka CNC do betonu – prototyp budżetowy
**Przed budową zobacz [nowe ograniczenia i weryfikację 11 par](docs/20_kontrola.md) oraz [analizę prowadników](docs/21_prowadniki.md).**

Przenośna maszyna portalowa do grawerowania logo i napisów w istniejącej, utwardzonej posadzce
betonowej: pole **400 × 600 mm**, otwarty spód, stoi na posadzce na regulowanych stopkach
z gumą i balaście (bez wiercenia; gdy zlecenie wymaga – 4 zdejmowane stopki kotwiące wkręcane w posadzkę, docs/15 rozdz. 6), 17,3 kg bez balastu (obliczone). Autolevel mechaniczną sondą wychylną.

![model](docs/img/model_izo.png)

> **Status: projekt, obliczenia, CAD i symulacja. Maszyna nie została zbudowana ani uruchomiona.**
> Wszystko oznaczone „obliczenia”, „model” lub „symulacja” jest **NIEZWERYFIKOWANE** do czasu testów
> z `docs/06` w kolejności odbioru z `docs/14`. Zielone CI nie jest deklaracją zgodności ani dowodem, że maszyna działa.

## Koszt (ceny USA, `bom/BOM.md` generowane z `bom/bom.csv`; kontrola cen: `bom/sprawdz_ceny.py`)

Ceny **sprawdzone** (odczytane w sklepie, z datą) są oddzielone od **szacunków**. Niczego nie kupiono.

| pozycja | sprawdzone [USD] | szacunki [USD] |
|---|---:|---:|
| **maszyna**: rama (tor X 2080, stopki środkowe), napęd, frezarka Makita RT0701C z osłoną odciągu, elektronika z blokadami (K1, LADN11, przekaźnik prądowy odciągu, PRCD), sonda, czujnik długości, 2 wzorce poślizgu (S7, S7b), przeciwwaga Z, 2 prowadniki kablowe 15×30 R38 (łańcuch X i Y, korytko, wsporniki), złączne z numerami | 1377,05 | 235,50 |
| **razem maszyna** | **1612,55** | |
| odciąg klasy M/HEPA (kupno DWV012) | 799,00 | – |
| narzędzia montażowe i pomiarowe, półmaska P100, bloki 1-2-3 i balast | 158,56 | 10,00 |
| dostawa | – | 15–40 |
| pomiar pyłu respirabilnego (higienista + laboratorium) | – | **NIE WYCENIONE** |
| **stanowisko** | **2334,61** | **260,50–285,50** → **2595–2620** |
| opcja kotwienia (R11 kątownik stalowy, R12 wkręty do betonu – tylko gdy zlecenie wymaga, poza sumami) | 82,58 | – |

Cel 600–750 USD nie jest osiągnięty. Poprzednia wersja podawała 984,61 USD (stan przed modelem 1:1) i 1012,60 USD
(po drugiej szpuli przewodu). Obie kwoty są nieaktualne. Jedyna obowiązująca kwota jest w `bom/BOM.md`, a w tym
pliku jest przepisana z niego. Różnicę robią: konstrukcja bazowa po przeglądzie K1, ~312 elementów złącznych
rozpisanych z numerami, sprzętowy łańcuch bezpieczeństwa (docs/13), przeciwwaga Z (W6) i czujnik długości frezu
(docs/16). Blokad i odciągu nie wolno ciąć dla ceny.

### Koszt w Polsce (`bom/KOSZT_PL.md` generowane z `bom/ceny_pl.csv` przez `bom/koszt_pl.py`)

Ceny brutto z VAT 23 % ze sklepów PL, każda z linkiem i datą 2026-12-05 (prowadniki R13, kątownik korytka R4c, płaskownik R14: 2026-12-07). Niczego nie kupiono, koszyków nie
sprawdzano. Ceny sprawdzone są oddzielone od niejednoznacznych, od przeliczeń z USD/EUR (kurs NBP z 2026-09-03 –
bieżący NIEZWERYFIKOWANE) i od szacunków. Dostawa to szacunek: liczba sklepów × 9,99–26 zł.

| zakres | sprawdzone [zł] | razem z niepewnymi, przeliczeniami, szacunkami i dostawą [zł] |
|---|---:|---:|
| **maszyna** | 4334,07 | **5772–6428** |
| **stanowisko** (+ odkurzacz klasy M 2970 zł, narzędzia, półmaska, bloki 1-2-3, balast) | 8092,38 | **9766–10550** |
| opcja kotwienia (kątownik 60×60×5, 8 wkrętów Eurotec 7,5×60, wiertło SDS-plus Ø6 – poza sumami) | 78,40 | **78,40** + dostawa; młotowiertarka nie w BOM |

Zamiany w UE zmieniają model, a ich wpływ jest NIEZWERYFIKOWANY. Należą do nich: płyty 6,0 mm PA11 zamiast
6,35 mm 6061 (−16 % sztywności zginania płyt), stół Z z kołnierzem NEMA23 (adapter bez ceny), sprężyna Z
37,5 N / 38 mm, przekaźnik DIN F&F PK-1P-24V zamiast IoT Power Relay 120 V, przekaźnik prądowy F&F EPP-619
zasilany 230 V, K2 z cewką 230 V i frezarka Makita RT0702C 230 V. Lista z opisem jest w `bom/KOSZT_PL.md`.

Oszczędności (`bom/oszczednosci_pl.csv`, sekcja „Gdzie zaoszczędzić”):
- Odkurzacz klasy M Makita VC3012M zamiast DeWalt: −956 zł, cena w PL sprawdzona.
- Z Chin: kółka V, osłona odciągu, SKR Pico i sprężyna Z. Liczone z VAT, cłem 3 € i opłatą 2 € za każdą pozycję. Daje to razem −528 zł, ale wszystkie te ceny są niejednoznaczne.
- Silniki z magazynu UE i stół Z z Amazon.de nie wychodzą taniej.
- Łańcuch bezpieczeństwa i części 230 V tylko z UE, z oznakowaniem CE.

## Wyniki (wszystko bez maszyny)

| co | wynik | podstawa |
|---|---|---|
| testy programowe | beton **368 zebranych** (pokrycie 94 %, próg w CI 90 %), drewno **78 passed** | `make testy`, CI |
| sztywność, konstrukcja bazowa (tor X 2080 + stopki środkowe) | X 0,32 / Y 0,26 / Z 0,14 mm przy 30 N; **F_dop 42,4 N** z dokładności, do pracy 39,0 N (typowy beton u 8 → posuw ≤ 542 mm/min); Monte Carlo XY 72 % | obliczenia, docs/09 |
| poślizg ramy | przesunie się przy **116 N** (zapylona, μ 0,35 – założenie), a obrotem ruszy już przy ok. **78 N**, gdy frez pracuje w narożniku pola (oszacowanie, docs/09 rozdz. 4); silniki Y przy 350 mA utykają przy 89 N, silnik X przy 1200 mA dopiero przy 153 N (otwarte, docs/19 R15); nadzór zwalnia od 39,0 N i wstrzymuje przy 62,4 N | obliczenia, docs/02, docs/09, docs/15 |
| kotwienie (opcja) | 4 kątowniki 60×60×5 + wkręty do betonu: przy 135 N (szczyt S4) ugięcie ≤ 0,019 mm (kryterium 0,05), docisk M5 z zapasem ×36; nośność wkrętów w posadzce klienta NIEZWERYFIKOWANE – próba 270 N | obliczenia, model, docs/15 rozdz. 6 |
| opadanie Z po zaniku zasilania | przeciwwaga + hamulec: ≤ 0,040 mm w najgorszym przypadku (limit 0,1) | obliczenia, docs/02 |
| kolizje | model uproszczony, akcesoria pomiarowe (18 położeń), model 1:1 (8 położeń skrajnych + krańcówki), ruch w Blenderze; styki zamierzone na jawnej liście; prześwit ≥ 2 mm | model, `cad/out/kolizje*.md`, docs/12 |
| DXF do cięcia | tylko obrys i otwory (otwory „TRASUJ” na osobnej warstwie, niecięte), rysunki z tolerancjami w PDF, kontrola DFM: mostek otwór–krawędź i otwór–otwór ≥ 3 mm | `cad/plaskie.py`, `cad/dxf/`, docs/08 |
| autolevel | błąd głębokości 0,005–0,061 mm na płaskiej, pochylonej i nierównej posadzce (siatka 25 mm); garb między węzłami 100 mm → 0,515 mm, stąd siatka 25 mm i pomiar punktów wejścia | symulacja, docs/07, docs/16 |
| zero frezu | czujnik długości: 6 kodów przerwania, kalibracja przez wspólny punkt, wymiana frezu bez nowej mapy | symulacja, docs/16 |
| nadzór pracy | reguły bez AI (posuw, wstrzymanie, sonda, frez wysunięty); kontrola dwóch wzorców (S7, S7b: przesunięcie i obrót ramy) między sekcjami | symulacja, docs/10, docs/11, docs/15 |

## Największe ryzyko

**Przyczepność ramy do zapylonej posadzki i siła skrawania w kruszywie.** Ziarno granitu daje w symulacji
135 N, a rama rusza przy 116 N (przesunięcie) albo ok. 78 N (obrót, frez w narożniku pola). Obie wartości
pochodzą z założonego μ 0,35. Nadzór wstrzymuje pracę, ale
wstrzymanie nie cofa przesunięcia. Dlatego przesunięcie i obrót ramy wykrywa kontrola wzorców S7 i S7b między sekcjami (docs/15),
a strefę kruszywa trzeba ciąć wolniej. Dopóki T-B1 nie pokaże ≥ 106 N na zapylonej posadzce, maszyna nie
przechodzi dalej (docs/14 etap 2). Gdy posadzka nie daje 106 N, a klient zgadza się na 4 otwory Ø6, rama może być
zakotwiona (docs/15 rozdz. 6) – kontrola wzorców S7 i S7b zostaje.

## Pierwszy krok budowy

**Etap 0–1 z docs/14:**
1. Kupić tylko W1–W4 i B1 (frezarka, obejma, frezy, osłona ze szczotką, półmaska).
2. Pożyczyć odciąg, wagę hakową i watomierz.
3. Frezarka w obejmie na sztywnym stojaku nad płytą chodnikową. Wykonać T-F1 i T-N1: siła, moc, energia u, pył spod szczotki.
4. Tego samego dnia zmierzyć T-B1: próbkę stopki z gumą ciągnąć po docelowej posadzce, czystej i zapylonej.

Progi są ustalone przed próbą (docs/06, „Historia kryteriów”). Zmierzone u i μ wpisuje się do `parametry.py`,
a `make wszystko` przelicza F_dop i posuw.

## Mapa plików

| ścieżka | zawartość |
|---|---|
| `parametry.py` | wszystkie wymiary i założenia – jedno źródło dla obliczeń, CAD i testów |
| `calc/mechanika.py` → `docs/02_obliczenia.md` | siły, masy, ugięcia, pasek vs śruba, momenty, przekoszenie, przyczepność |
| `autolevel/` | brakujący moduł: siatka, program sondy, log, walidacja mapy, kalibracja frezu, weryfikacja, korekcja Z, symulator |
| `calc/weryfikacja.py` → `docs/09_weryfikacja.md` | niezależna weryfikacja: pełny łańcuch, bryły sztywne, MES, Monte Carlo, ulepszenia z kosztem |
| `nadzor/` → `docs/10`, `docs/11` | nadzór pracy grblHAL (moduły wspólne z `cnc-drewno`), wirtualny sterownik, wzorzec poślizgu ramy |
| `tests/` | 368 testów pytest (próg pokrycia 90 % w CI) |
| `scripts/sim_raport.py` → `docs/07_symulacja.md` | symulacja przebiegu na powierzchniach płaskiej/pochylonej/nierównej |
| `cad/model.py` | edytowalny model parametryczny (CadQuery) → `cad/out/*.step`, kontrola kolizji |
| `cad/blender/` → `cad/out/kolizje_blender.md` | test kolizji w Blenderze: eksport siatek i kinematyki z modelu, cały ruch, prześwity, animacja `.blend` (też dla `cnc-drewno`) |
| `cad/szczegoly.py`, `cad/czesci_1do1.py` → `docs/12` | model 1:1: śruby, materiały, elektronika, przewody, krańcówki, STEP, Blender (`cad/blender/szczegolowy.py`; też dla `cnc-drewno`) |
| `cad/plaskie.py` | płyty: DXF (`cad/dxf/`), rysunki z wymiarami, szablony 1:1 PDF, lista cięcia (`docs/08`) |
| `bom/bom.csv` → `bom/BOM.md` | BOM: cena, ilość, link, data, status ceny, zamienniki |
| `bom/ceny_pl.csv` → `bom/KOSZT_PL.md` | koszt w Polsce: ceny brutto PL, przeliczenia, zamiany UE i ich wpływ na model |
| `docs/01` | koncepcja i decyzje |
| `docs/03` | autolevel: porównanie z bCNC/ioSender, przebieg pracy, reguły bezpieczeństwa |
| `docs/04` | montaż, elektryka, ustawienia grblHAL, kalibracja, lista kontrolna |
| `docs/05` | bezpieczeństwo: blokady, pył krzemionkowy (OSHA Tabela 1, pomiar T-P2) |
| `docs/06` | plan testów fizycznych z tolerancjami, metodą pomiaru i historią kryteriów |
| `geometria.py` | wymiary pochodne (jedno źródło dla CAD, DXF, testów i dokumentacji) |
| `cad/akcesoria.py` → `cad/out/kolizje_akcesoria.md` | kolizje czujnika długości, podkładki i wzorca poślizgu |
| `autolevel/dlugosc_frezu.py`, `autolevel/wejscia.py` | czujnik długości frezu, kalibracja, sesja; pomiar punktów wejścia frezu |
| `nadzor/sekcje.py` | praca sekcjami z kontrolą wzorców S7 i S7b (przesunięcie i obrót ramy) |
| `bom/sprawdz_ceny.py`, `bom/ceny_historia.csv` | kontrola cen: wiek, historia, alarm dryfu |
| `docs/13` | schemat elektryczny, części, zachowanie przy awariach, co robi elektryk |
| `docs/14` | odbiór fizyczny: etapy, progi, zatwierdzający, blokady; lista przepisów UE |
| `docs/15` | mocowanie bez wiercenia, warunki nie-startu, pomiar przyczepności; kotwienie (opcja, rozdz. 6) |
| `calc/kotwienie.py` → `docs/15` rozdz. 6 | stopki kotwiące: ugięcie kątownika, docisk M5 i wkrętów, rozszerzalność Al–beton |
| `docs/16` | automatyczne zero frezu diamentowego |
| `docs/17` | serwis, czyszczenie, części zużywalne |
| `docs/18` | symulacja działania programów w pełnym cyklu (skan → podkładka → wejścia → czujnik → grawer → nadzór → awarie) – `python scripts/symulacja_cyklu.py`; to samo w Blenderze: `cad/out/blender_cykl/grawerka_cykl.blend` (`make blender-cykl`) |
| `docs/19` | przegląd całego projektu (2026-12-05): błędy poprawione i otwarte, ulepszenia, plan działania |
| `LICENSE` | licencja projektu i licencje źródeł (grblHAL GPL v3) |

## Uruchomienie

Pliki `.blend` (~15 MB) i `.step.zip` (~3 MB) są na razie zwykłymi plikami w gicie. Przeniesienie do Git LFS
(`git lfs track "*.blend" "*.step.zip" "*.mp4" "*.glb"`) jest przygotowane, ale nie zostało wypchnięte: środowisko,
w którym powstał ten PR, nie ma dostępu do serwera LFS GitHuba. Po włączeniu LFS: `git lfs install && git lfs pull`.

```bash
cd cnc-beton
pip install -r requirements.txt      # numpy, matplotlib, ezdxf, pytest, pyserial (port maszyny i czujnika)
make wszystko                        # obliczenia, weryfikacja, BOM, symulacja, nadzór, testy
pip install cadquery && make cad     # model 3D, STEP, DXF, rysunki, kolizje
make blender BPY=python3.11          # Blender jako moduł (pip install bpy): kolizje w całym ruchu
make szczegoly                       # model 1:1: śruby, materiały, elektronika, przewody -> docs/12
make blender-1do1 BPY=python3.11     # model 1:1 w Blenderze: rendery, .blend, kolizje w ruchu
make blender-cykl BPY=python3.11     # cały cykl pracy w jednej scenie: model 1:1 jedzie po ruchu z symulacji
make film BPY=python3.11             # film MP4 z animacji ruchu (Workbench)
python -m autolevel --help           # narzędzie autolevel (przebieg: docs/03)
python -m autolevel cykl zadanie.nc --sesja sesja.json   # symulator: skan, pomiar frezu, sekcje (docs/16)
python -m nadzor prompt S3           # tekst dla modelu językowego z dziennika (tylko propozycje, docs/10)
python -m autolevel pomiar-frez --port /dev/ttyACM0 --sesja sesja.json   # na maszynie: długość frezu z czujnika do sesji (docs/16)
python -m nadzor uruchom --port /dev/ttyACM0 --czujnik /dev/ttyACM1 --plik zadanie.nc --mapa mapa.json --kalibracja kal.json --weryfikacja wer.json
                                     # na maszynie: sekcje, G10, wzorzec, dziennik i licznik serwisu; operator składa sondę na polecenie
```
