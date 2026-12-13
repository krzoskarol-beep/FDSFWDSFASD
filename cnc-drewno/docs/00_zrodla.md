# 00. Źródła, licencje i co z nich wzięto

Zasada: **z żadnego projektu nie skopiowano plików** (CAD, kodu, rysunków, tekstów). Wzięte są
rozwiązania (idee konstrukcyjne, układ, wymiary katalogowe części kupnych), przeliczone na nowo
w `calc/`, narysowane od zera w `cad/` i opisane własnymi słowami. Idee nie podlegają prawu
autorskiemu, ale źródło podaję przy każdej z nich (kolumna „skąd” w `bom/bom.csv`, lista
`ZMIANY` w `cad/model.py` i ta tabela). Repozytoria sprawdzone lokalnie (git clone) 2026-12-03/04.

| projekt | licencja (sprawdzona w repo) | co wzięto | co zmieniono i dlaczego | czego świadomie NIE wzięto |
|---|---|---|---|---|
| **Handibot** – [handibot-hardware](https://github.com/Handibot/handibot-hardware) (ShopBot, ost. commit 2016-10) | README: „open source hardware”, **brak pliku licencji** → traktuję jako materiał poglądowy, bez kopiowania czegokolwiek | (1) rama z otwartym spodem stawiana na materiale lub obok niego; (2) płytka Z-zero na wejściu sondy jako jedyne ustawienie Z na płaskim; (3) gumowe stopki, żeby nie przesuwać i nie rysować; (4) osłona ze szczotką wokół frezu | (2) → krążek **NC** zamiast płytki z krokodylkiem: zerwany przewód = „wyzwolona” = ALARM zamiast wjazdu frezem; gniazdo GX16 blokuje frezarkę, póki krążek jest wpięty (docs/04). (3) → podkładki pod 6 stopkami + policzone μ i tryb ograniczonego prądu (docs/02 rozdz. 5). (1) → rama ma stopki regulowane zamiast płaskiej podstawy: stoi na płycie ofiarnej razem z materiałem | rama Handibota (blacha gięta), napęd, wymiary – mały obszar 6"×8", nie skaluje się do 400 × 600 |
| **Handibot Bridge Edition / Large Sheet Tool** – [handibot.support](https://www.handibot.support/products/large-sheet-tool) | strona produktu, brak plików konstrukcyjnych | sposób pracy: narzędzie stoi na arkuszu, a nie arkusz na stole | **pole 400 × 600 w jednym ustawieniu**: Bridge pracuje przestawianiem narzędzia na mostach (kafelkowanie) – tu jest pełna brama na szynach Y z obu stron; nie poszerzam konstrukcji Handibota (zgodnie z zadaniem: belka 680 mm z płytą wózka X na kółkach liczona od zera, docs/02 rozdz. 3) | kafelkowanie i ponowne bazowanie między kafelkami (błąd złożenia > tolerancja napisu) |
| **CNC4060** – [Shkolik/CNC4060](https://github.com/Shkolik/CNC4060) (FreeCAD) | **MIT** (© 2021 Andrew) | (1) brama na profilu wyższym niż 2040 – szerszy rozstaw rzędów kółek wózka X; (2) łańcuch przewodów na osi Y; (3) złącza lotnicze przy ruchomych zespołach | (1) → **tor X 2080** na tej samej rurze stalowej co PR #17; rozstaw rzędów kółek 101,2 mm zamiast 61,2 – przechył wózka X spada 2,7× (docs/02 rozdz. 3a). (3) → jedno gniazdo GX16 4-pin, które rozróżnia krążek, sondę i „wtyk pracy” i wpina się w pętlę zezwolenia frezarki | podstawa stołowa CNC4060 (zabudowany stół) – tu ma być otwarty spód; śruby kulowe XY (koszt) |
| **LowRider V4** – [docs.v1e.com/lowrider](https://docs.v1e.com/lowrider/) (V1 Engineering) | **CC BY-NC-SA 4.0** (dokumentacja i pliki) – nic nie skopiowano, więc warunki NC/SA nie dotyczą tego repo; źródło podane | (1) pasek GT2 10 mm na kole 16T, silniki na wózkach – jako **kandydat** napędu; (2) **osobne bazowanie obu stron bramy** (dwie krańcówki Y, auto-squaring); (3) tanie części katalogowe | (1) policzony na tych samych założeniach co śruba (docs/02 rozdz. 4) i **odrzucony**: na końcu frezu 0,26 mm w X przy B, luz sprężysty do 0,13 mm. (2) → przyjęte: grblHAL z osią Y ganged i dwiema krańcówkami (E5) | konstrukcja LowRidera (brama na płycie stołu, rury EMT, części drukowane) – wymaga stołu |
| **Compass** (handheld CNC) – [haikusw/handheld-cnc](https://github.com/haikusw/handheld-cnc) | **CERN-OHL-W v2** (cad, pcb), **GPL v3** (kod), **CC BY-SA 4.0** (treść); © Cameron Chaney | (1) zwarta głowica – wszystko przy osi frezu; (2) prowadzenie przewodów klipsami na ramie | (1) → gniazdo czujnika na płycie wózka X przy frezarce, krótkie przewody. (2) → klipsy z PETG na torze X (M2), łańcuch tylko na Y | ręczne przesuwanie i korekcja z kamery – tu osie są automatyczne; żadnych plików CAD/PCB ani kodu |
| **PR #17 (cnc-beton)** – to repo | to samo repo | rama, belka, wózki, napęd śrubowy, elektronika, autolevel – **importowane, nie kopiowane** (docs/01) | patrz docs/01 | — |

## Uwagi licencyjne praktyczne

- Jeśli ktoś będzie chciał dołożyć plik STL/STEP z LowRidera (np. zacisk paska), to wchodzi
  licencja CC BY-NC-SA 4.0: tylko niekomercyjnie i z tą samą licencją dla pochodnych – trzeba to
  wtedy oznaczyć w katalogu z plikiem.
- Pliki Compass (CERN-OHL-W) wolno modyfikować i rozpowszechniać; zmiany w samych plikach Compass
  muszą zostać udostępnione na tej licencji.
- CNC4060 (MIT): wolno wziąć pliki FreeCAD; wymagane zachowanie noty o prawach autorskich.
