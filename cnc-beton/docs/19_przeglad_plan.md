# 19. Przegląd całego projektu: błędy, ulepszenia, plan działania (stan 2026-12-05; aktualizacje: pkt 7–12)

Zakres: `cnc-beton/` i `cnc-drewno/` (PR #17). Pozostałe katalogi repozytorium (`gps-app`, `eq-app`, `scraper`)
to osobne aplikacje i ten przegląd ich nie obejmuje. Niczego nie kupiono i nie uruchomiono sprzętu. Każda liczba
dotycząca maszyny pochodzi z modelu albo z obliczeń. Na fizycznej maszynie nie zmierzono nic, dlatego wszystkie
wartości mechaniczne mają status **NIEZWERYFIKOWANE** do czasu odbioru (docs/14).

## 1. Co sprawdzono i z jakim wynikiem

| kontrola | polecenie | wynik |
|---|---|---|
| testy betonu | `python -m pytest -q` (cnc-beton) | **326** zebrane (308 przechodzi bez cadquery, 18 pominiętych; z cadquery wszystkie), próg pokrycia 90 % |
| testy drewna | `python -m pytest -q` (cnc-drewno) | **78** przechodzi, 0 błędów |
| odtwarzalność wygenerowanych dokumentów | `make obliczenia weryfikacja bom symulacja nadzor` + `git diff` (CI job „testy”) | brak różnic w docs/02, 09, BOM, docs/18… |
| ceny BOM offline | `python bom/sprawdz_ceny.py` | 129 pozycji, 0 błędów, 0 ostrzeżeń, 0 dryfu. Szacowane są nadal: N11, E15–E18, S7, P2 (203,50 USD) |
| lint (ruff F) | `ruff check --select F --ignore F403,F405` | 0 błędów (CI) |
| artefakty modelu 1:1 i cyklu | po `szczegoly.py` + `cykl_do_blendera.py` + `dok_1do1.py` | CI wymaga zgodności `model_1do1.json`, `cykl.json`, `docs/12` z repozytorium (pkt 10) |
| kolizje Blendera (beton) | joby „blender”, „blender_1do1” | uproszczony: **2586** klatek, 0 kolizji; 1:1: **1150** klatek, 0 kolizji, 10 par UWAGA 1–2 mm (kółka V – jak M8) |

## 2. Błędy znalezione i poprawione w tym commicie

| # | miejsce | błąd | poprawka | wpływ na wyniki |
|---|---|---|---|---|
| B1 | `bom/bom.py`, `bom/koszt_pl.py`, `cnc-drewno/scripts/sim_drewno.py`, `tests/test_symulacja.py`, `cnc-drewno/tests/test_krazek_plaski.py` | nieużywane importy | usunięte | brak |
| B2 | `cad/szczegoly.py` (6 miejsc) | nieużywane zmienne lokalne (`MB`, `P`, `ka`, `z1`, `a`), pozostałości po wcześniejszych wersjach | usunięte | brak (prawe strony bez skutków ubocznych) |
| B3 | `cad/blender/szczegolowy.py` | zmienna `duzy` liczona i nieużyta. Komentarz zapowiadał, że długie profile zostaną w tle zbliżeń, ale kod tego nie robił | martwy kod usunięty, zachowanie renderów bez zmian. Zamiar opisany jako ulepszenie U9 | brak |
| B4 | `cad/dok_1do1.py`, `cnc-drewno/calc/mechanika_drewno.py` | f-string bez pól | zwykły napis | brak |
| B5 | `cnc-drewno/nadzor/__main__.py` → `cnc-drewno/docs/12` | dokument wskazywał `nadzor/wirtualny.py` i `nadzor/nadzorca.py`, a w drewnie ich nie ma (pakiet dołącza `../cnc-beton/nadzor`) | ścieżki `../cnc-beton/nadzor/…`, dokument wygenerowany ponownie | tylko tekst |
| B6 | `cad/blender/kolizje.py` → `cad/out/kolizje_blender_1do1.md` (beton i drewno) | opis metody podawał na stałe „frez i sonda mogą zejść niżej”. Model 1:1 dopuszcza też szczotkę osłony, a w betonie wkręt kotwiący | opis tworzony z manifestu (`pod_posadzka_wolno`). Wyjątek `kotwa_wkret` tylko dla betonu, bo drewno nie ma kotwienia | tylko tekst, wyniki kolizji bez zmian |
| B7 | CI | brak kontroli lintu, więc błędy B1–B4 przechodziły niezauważone | krok `ruff check --select F --ignore F403,F405` w obu workflow (ruff 0.16.9) | nowy próg CI |

## 3. Błędy i ryzyka otwarte (nie do usunięcia w kodzie)

| # | priorytet | problem | skutek | co zrobić | źródło |
|---|---|---|---|---|---|
| R1 | **blokuje sprzedaż** | Kategoria zatrzymania przy E-stop. Dziś sterowniki silników zostają zasilone, a grblHAL tylko przestaje wysyłać impulsy | niezgodne z EN 60204-1 / EN ISO 13850 (wymagana kat. 0 albo 1) | przeprojektować: K1 odcina zasilanie sterowników z opóźnieniem (kat. 1). Hamulec i przeciwwaga trzymają Z. Decyzja specjalisty | docs/13 rozdz. „Specjalista”, pkt 2 |
| R2 | **blokuje sprzedaż** | Brak oceny ryzyka EN ISO 12100 i PLr (EN ISO 13849-1). Przekaźnik IoT E3, mikrołączniki S_stow/S_dep i SKR Pico nie są elementami bezpieczeństwa | nie wiadomo, czy blokady osiągają PLr | ocena specjalisty; prawdopodobnie łączniki z wymuszonym rozwarciem albo przekaźnik bezpieczeństwa (koszt dziś nieznany) | docs/13, docs/14 rozdz. 3 |
| R3 | **blokuje sprzedaż** | Zachowanie po odłączeniu komputera (T-E7): czy wrzeciono staje samo | ryzyko pracy bez nadzoru | rozstrzygnąć w etapie 3 docs/14 | docs/13 pkt 4 |
| R4 | **blokuje etap 0** | Skrzynka 230 V | bez przeglądu elektryka nie wolno podać napięcia | elektryk z uprawnieniami: PE, izolacja, RCD | docs/14 etap 0 |
| R5 | wysoki | Brak pomiarów fizycznych. Najważniejsze: T-B1 (tarcie stopki z gumą po posadzce), T-F1 (siła skrawania), T-M (ugięcie i luz), T-P2 (pył respirabilny) | cały zapas obliczeń opiera się na współczynnikach z literatury: **NIEZWERYFIKOWANE** | etapy 1–4 docs/14 w podanej kolejności | docs/06, docs/14 |
| R6 | wysoki | Pomiar pyłu respirabilnego (higienista + laboratorium) | koszt **NIE WYCENIONY**, a bez niego nie ma pracy u klienta | zapytanie ofertowe do laboratorium akredytowanego | README, docs/14 rozdz. 4 |
| R7 | średni | Temperatura a próg poślizgu S7 (`TOL_RAMY` 0,05 mm). Rama aluminiowa rośnie względem betonu o ok. 11·10⁻⁶ 1/K. Wzorzec leży 291 mm w X od środka ramy (G54 461 mm, zero G54 w X −170 mm). Jeśli rama rośnie od środka, daje to 3,2 µm/K, czyli próg przy ≈ 16 K. Jeśli od przeciwnej szyny Y (330 + 291 = 621 mm), daje 6,8 µm/K, czyli ≈ 7 K | możliwy fałszywy alarm poślizgu przy długiej pracy w nieogrzewanej hali. Punkt stały ramy na posadzce jest nieznany: **NIEZWERYFIKOWANE** | w etapie 5 zapisywać temperaturę hali przy każdym pomiarze wzorca. Jeśli dryf rośnie z ΔT, dodać do nadzoru nowy pomiar bazowy po zmianie temperatury | docs/15 pkt 8, `nadzor/sekcje.py` |
| R8 | średni | Mikrołącznik czujnika w modelu 1:1 ma **przybliżone** położenie; rysunek wspornika jest | DXF `cad/dxf/czujnik_dlugosci_wspornik.dxf` i `cad/czujnik_dlugosci.py`; po zbudowaniu czujnika trasować przewód BL | `cad/szczegoly.py`, docs/16 |
| R9 | średni | Koszt maszyny 1579,95 USD przy celu 600–750 USD | cel nieosiągalny bez zmiany wymagań (blokad i odciągu nie wolno ciąć) | ulepszenia U4–U5 i decyzja właściciela: zmienić cel albo zakres | bom/BOM.md „Dlaczego ponad cel” |
| R10 | średni | Kurs NBP z tabeli 171/A/NBP/2026 (2026-09-03), dziś ma 3 miesiące. Ceny PL i USD są ze stanu z grudnia 2026 | koszt PL może się różnić. Bieżący kurs: **NIEZWERYFIKOWANE** (api.nbp.pl zablokowane w tym środowisku) | przed zakupem: nowy kurs w `bom/koszt_pl.py`, ceny potwierdzone w koszyku, `sprawdz_ceny.py --zapisz` | bom/koszt_pl.py |
| R11 | średni | Zamienniki PL/UE z `ceny_pl.csv` nie są w modelu (wymiary, otwory, masa) | po zamianie części model i kolizje mogą nie odpowiadać temu, co zostanie kupione | dla każdej przyjętej zamiany: wymiar w `parametry.py` i ponowne `make szczegoly blender-1do1` | bom/KOSZT_PL.md kolumna „wpływ na model” |
| R12 | niski | Repozytorium bez Git LFS. `.git` ma 265 MB (pliki .blend, STEP, rendery). Przeniesienie jest opisane w README, ale nie włączone: środowisko PR nie ma dostępu do serwera LFS | każdy nowy render powiększa historię na stałe | U7 | – |
| R13 | niski | `cad/` jest poza progiem pokrycia 90 %, bo wymaga CadQuery | regresje w `cad/` łapią tylko joby „cad” i „szczegoly” (wynik kolizji, nie pokrycie) | U8 | `.github/workflows/cnc-beton.yml` |
| R14 | niski | Licencje: grblHAL i ioSender są na GPL | przy sprzedaży z oprogramowaniem trzeba dołączyć źródła i licencję | dołączyć teksty licencji i źródła (lub ofertę źródeł) do dokumentacji sprzedażowej | LICENSE, docs/14 rozdz. 3 (wiersz „licencje”), docs/18 |
| R15 | wysoki | Rama rusza obrotem przy ok. 78 N (67 % siły z przesunięcia, docs/09 rozdz. 4 – oszacowanie przy równym nacisku na stopki). Silnik X przy 1200 mA utyka przy 153 N, czyli powyżej siły ruszenia w kierunku X (88 N) i powyżej samego przesunięcia (116 N). Silniki Y: 89 N wobec 101 N, zapas 0,89 zamiast 0,8 | przy zakleszczeniu frezu w ruchu X rama ruszy, zanim silnik zgubi kroki; reguła „silnik utknie przed poślizgiem” obejmuje tylko oś Y | decyzja właściciela: obniżyć prąd X (`$140`) do wartości z 0,8 × 88 N i sprawdzić zapas momentu, albo kotwienie (docs/15 rozdz. 6) jako warunek pracy w narożnikach; próba obrotowa T-B1 przed decyzją. Nadzór już liczy F_dop 39,0 N i wstrzymanie 62,4 N od 78 N | `weryfikacja.wspolczynnik_obrotu`, docs/09 rozdz. 4 |

## 4. Możliwości ulepszeń (kolejność = stosunek korzyści do pracy)

| # | ulepszenie | korzyść | praca | uwagi |
|---|---|---|---|---|
| U1 | Protokół etapu 0–1 jako plik (formularz CSV albo MD z polami z docs/14) i skrypt, który porównuje wyniki z progami | pomiary trafiają do repozytorium i od razu blokują kolejny etap | mała | progi już są w docs/06 i docs/14 |
| U2 | Wpisanie zmierzonych T-B1, T-F1 i T-M z powrotem do `parametry.py` (μ, K, F) i ponowne obliczenia | koniec z „NIEZWERYFIKOWANE” w docs/02, 09, 15 | mała po pomiarze | `make obliczenia weryfikacja` + testy |
| U3 | Korekta temperaturowa w nadzorze: termometr USB i pomiar wzorca odniesiony do ΔT od pomiaru bazowego (R7) | mniej fałszywych alarmów poślizgu | średnia | dopiero gdy etap 5 pokaże dryf zależny od temperatury |
| U4 | Tańsza frezarka AVID POWER (69,99 USD zamiast 170,51) po sprawdzeniu korpusu Ø65 i bicia | −100,52 USD | mała | bom/BOM.md. Nadal ponad celem (1378 USD) |
| U5 | Ceny z Chin i UE z `bom/KOSZT_PL.md` przenieść do modelu dopiero po próbie jednej osi (R11) | niższy koszt PL bez ryzyka niezgodnych wymiarów | średnia | części mechaniczne kupować po etapie 1, nie wcześniej |
| U6 | Lint stylu: konfiguracja `ruff` w `pyproject.toml` (line-length 120, wyjątki E702/E741 dla wzorów) i stopniowe porządki | czytelność kodu | średnia | ten commit wprowadza tylko kontrolę błędów (F) |
| U7 | Git LFS dla `*.blend`, `*.step.zip`, `*.mp4`, `*.glb` (lista z README), potem rozważyć `*.npz` i rendery w `cad/out` | mniejsza historia, szybsze klonowanie | średnia | wymaga zgody właściciela repozytorium. Przepisanie historii jest poza zakresem PR #17 |
| U8 | Pokrycie `cad/` w jobie „cad” (`pytest --cov=cad` z CadQuery) | regresje geometrii widoczne w liczbach | mała | próg ustawić po pierwszym pomiarze pokrycia |
| U9 | Zbliżenia renderów 1:1: długie profile i szyny zostają jako tło (zamiar martwej zmiennej `duzy`, B3) | czytelniejsze rendery zbliżeń | mała | zmieni pliki .jpg, więc rendery trzeba wygenerować ponownie |
| U10 | Rysunek czujnika długości i wspornika (R8) w DXF, z detalami w modelu 1:1 | pełny model przed zakupem | średnia | – |

## 5. Plan działania

Kolejność wynika z blokad w docs/14. Nie przechodzi się do następnego kroku, dopóki poprzedni nie ma protokołu
z wynikiem spełniającym próg.

| krok | co | kto | warunek przejścia | ulepszenia / ryzyka |
|---|---|---|---|---|
| 0 | Decyzja o celu kosztowym: przyjąć ≈ 1527 USD (≈ 5,7–6,4 tys. zł) albo zmniejszyć zakres | właściciel | decyzja zapisana w README | R9, U4 |
| 1 | Projekt E-stop kat. 1 (K1 odcina sterowniki) i ocena ryzyka EN ISO 12100 / PLr | specjalista ds. bezpieczeństwa maszyn | schemat zatwierdzony, zmiany w docs/13 i BOM | R1, R2 |
| 2 | Zakup części tylko na jedną oś (Y) i skrzynkę elektryczną. Przed zakupem: nowy kurs NBP i ceny w koszyku | właściciel | `sprawdz_ceny.py` bez błędów po `--zapisz` | R10 |
| 3 | Etap 0 docs/14: przegląd elektryczny | elektryk | protokół z pomiarami PE, izolacji, RCD | R4 |
| 4 | Etap 1 docs/14 (luz, bazowanie, krańcówki) oraz T-B1 na docelowej posadzce | wykonawca | luz ≤ 0,10 mm, bazowanie ≤ 0,02 mm, T-B1 ≥ 106 N | R5, U1, U2 |
| 5 | Wyniki do `parametry.py`, przeliczenie, decyzja o zamiennikach PL/Chiny, zakup reszty części | wykonawca + właściciel | testy i CI zielone po aktualizacji | U2, U5, R11 |
| 6 | Etap 2 i 3 docs/14 (ruch bez frezarki, awarie czujników, T-E7) | wykonawca | 100 % reakcji zgodnych z docs/13 | R3 |
| 7 | Etap 4 docs/14: próba na płycie testowej, T-F1, T-P2 z pomiarem pyłu | wykonawca + higienista | Fxy ≤ F_dop, wynik laboratorium | R6 |
| 8 | Etap 5 docs/14 z zapisem temperatury hali przy pomiarach wzorca | wykonawca | progi T-G2…T-G5. Ocena dryfu temperaturowego | R7, U3 |
| 9 | Dokumenty UE (docs/14 rozdz. 3), licencje GPL, ewentualnie LFS i porządki w kodzie | właściciel + specjalista | komplet dowodów przed sprzedażą | R12–R14, U6–U8 |

Kroki 1 i 2 mogą iść równolegle. Kroku 6 nie wolno zacząć bez zatwierdzonego E-stop z kroku 1.

## 6. Czego ten przegląd nie sprawdził

- Od pkt 9–10 joby CadQuery i Blender są w **CI** (9 jobów na push do `cnc-beton/`). To nie zastępuje pomiaru na maszynie.
- `grawerka_1do1.step.zip` nie jest porównywany w CI (job „szczegoly” używa `--bez-step` ze względu na czas); po zmianie geometrii trzeba go zregenerować lokalnie (`make szczegoly` bez `--bez-step`).
- Linki sklepów online (`sprawdz_ceny.py --online`) i bieżący kurs NBP: **NIEZWERYFIKOWANE**.
- Wszystkie wartości mechaniczne, cieplne i pyłowe: **NIEZWERYFIKOWANE** do czasu pomiarów z docs/14.

## 7. Aktualizacja 2026-12-06: braki modelu (po przeglądzie z pkt 1–6)

Przegląd samego modelu (nie kodu procesowego) znalazł martwe punkty kontroli. Stan po poprawkach:

| # | było | jest |
|---|---|---|
| M1 | Czujnik długości, podkładka i wzorzec tylko w modelu uproszczonym; złożenie 1:1 bez nich | `cad/model.py czesci_akcesoriow()` trafia przez `zloz()` do 1:1 i testu ruchu; czujnik ma w 1:1 wspornik ze śrubami i mikrołącznik BL |
| M2 | Skrzynka 1:1: 250×180×110 bez K1/K2, BOM E14 kupuje 300×200×130 | skrzynka 300×200×130 z K1+LADN11, K2, START/STOP, SA1, Q1, F1/F2 na szynie DIN (docs/13); kontrola montażowa 0 kolizji |
| M3 | Balastu nie było w modelu w ogóle | 2 worki w złożeniu. Model wykrył przy tym prawdziwą kolizję: worek na środku poprzeczki wchodził we frezarkę i tor X przy skrajnym Y. Worki przewieszone przez poprzeczki na zewnątrz, w X między stopkami kotwiącymi (docs/15 rozdz. 2 pkt 4); prześwity: `geometria.balast_bilans` |
| M4 | Posadzka nie była bryłą; części pod Z = 0 niewidoczne dla kolizji | posadzka jest bryłą złożenia; wkręty kotew mają jawny styk z posadzką. Nierówności dalej poza modelem (stopki 25–60 mm, przyjęto 35 mm) |
| M5 | Sonda rozłożona w teście ruchu tylko w przejeździe Z 20 (stopka 5 mm nad posadzką) | doszły klatki dotyku: frez Z 15, stopka na posadzce – w modelu uproszczonym i 1:1 |
| M6 | Wąż odciągu poza modelem, przewody wyłączone z ruchu bez śladu w złożeniu | wąż jako sztywna obwiednia z króćca w 1:1 (wchodzi do testu ruchu); przewody dalej statycznie (giętkie) – zapisane w docs/12 |
| M7 | docs/12 bez daty i źródła; docs/19 zamrożone na 2026-12-05 (248 testów) | docs/12 ma stempel generowania (data, commit bazowy, bieżąca liczba funkcji testowych liczona automatycznie) |
| M8 | Prześwity 1,1 mm w ruchu 1:1 przy budżecie błędów ~1 mm | bez zmian geometrii: to cecha układu kółek V (płyta 1,1 mm od ścianki profilu). Zostaje UWAGA do montażu w raporcie Blendera; zawężenie wymagałoby zmiany wózków, nie modelu |

Wyniki po poprawkach (lokalnie, CadQuery zainstalowane doraźnie): kontrola kolizji modelu uproszczonego
14/14 OK, akcesoria 12/12 OK, model 1:1: 244 detale, kolizje montażowe 0 w położeniu odniesienia
i 0 w 8 skrajnych, krańcówki 4/4, eksport Blendera 1:1 przechodzi kinematykę na 969 klatkach z sondą
w dotyku. Sam test ruchu w Blenderze (bpy) nie był tu uruchamiany – nie ma Blendera w tym środowisku;
robi go job CI „blender_1do1". R8 z pkt 3 było już zamknięte wcześniej (rysunek czujnika); M1 domyka
jego obecność w 1:1.

## 8. Aktualizacja 2026-12-06 (2): ścieżka na fizyczny sprzęt

Powtórny audyt kodu procesowego (po pkt 7) znalazł martwe punkty w drodze „na port", niewidoczne
w symulacjach. Stan po poprawkach (testy: `tests/test_sprzet.py`):

| # | było | jest |
|---|---|---|
| S1 | `nadzor uruchom` na porcie brał wzorzec poślizgu z domyślnego (150, 60) świata wirtualnego sterownika; wzorzec stoi w G54 (461, 100) | `nadzor.__main__.wzorzec_z_geometrii()` z `geometria.WZORZEC_G54/WZORZEC_WYM`; test z transportem bez własnego wzorca |
| S2 | Pomiar długości frezu tylko na symulatorze: `MaszynaGrbl` wymagał atrybutów wirtualnego sterownika, komendy na port nie było | `_ruchy` czeka na porcie na `ok` + PRB + świeży status Idle (samo `ok` to tylko przyjęcie do planera), parsowanie raportu bez segmentu Pn/FS nie wywraca odczytu; nowa komenda `python -m autolevel pomiar-frez --port … --sesja …` |
| S3 | Fizyczny czujnik mocy bez sterownika: `uruchom` na porcie wymuszał `--bez-czujnika`, więc reguły siły na maszynie nie działały | protokół w docs/10 rozdz. 6 (linie z mocą w W, 20 Hz), `nadzor/czujnik.py CzujnikSzeregowy`, opcja `--czujnik PORT`; sprzęt dalej poza kosztem maszyny (jak dotąd w docs/10), firmware RP2040 po stronie wykonawcy wg protokołu |
| S4 | Dziennik pracy nie był zapisywany (`zapisz_dziennik` bez wywołania), a obiecywany w docs/17 licznik cykli sprężyny nie istniał | `uruchom` zapisuje dziennik JSONL (na porcie domyślnie `dziennik-<data>.jsonl`) i aktualizuje `serwis.json`: zadania, czas, droga Z z raportów stanu i cykle sprężyny (wymiana po 3000, docs/17) |
| S5 | Liczby w tekstach: README „298 passed / 94 %", kontekst AI „tor X 2040", koszt R9 z poprzedniej regeneracji | 325 passed / 95 %, tor X 2080, koszt zgodny z BOM; liczbę testów w README pilnuje teraz test (zlicza zebrane testy) |

## 9. Aktualizacja 2026-12-07: CI po pkt 7–8 było czerwone

Commity z pkt 7–8 zepsuły 4 joby CI (pytest bez cadquery i 3 testy ruchu w Blenderze). Przyczyny i poprawki:

| # | było | jest |
|---|---|---|
| C1 | Bez cadquery pytest zbierał 313 testów zamiast 325 (`importorskip` na poziomie modułu w `test_plaskie.py` i `test_akcesoria_cad.py`), więc test liczby testów w README padał w jobie „testy” | `pytestmark = skipif(...)`: testy CAD są zawsze zbierane, a bez cadquery tylko pomijane – 325 w obu konfiguracjach |
| C2 | Test ruchu prowadził frez z Z −3 po całym oknie, także po pasie −X dla skanu, gdzie stoi czujnik długości; sonda jechała na Z 20 przez podkładkę i wzorzec (8 i 10 mm wysokości) | trajektoria jak prawdziwy cykl: Z dół tylko w polu ± MARGINES, siatka sondy nad polem sondowania, przejazd nad akcesoriami na `geometria.Z_PRZEJAZD_AKCESORIA` (30, to samo co `scripts/symulacja_cyklu.py`) |
| C3 | **Prawdziwa kolizja:** osłona (R 45) przy skrawaniu na skraju marginesu (G54 X −10) wchodziła 1 mm w czujnik długości (X −62, R 8); bilans liczył tylko krawędź pola X 0, a nic nie zabrania programowi z CAM skrawać w marginesie | czujnik w G54 X −66 (frez dalej sięga osi tłoczka, X ≥ −70); prześwit osłony 3 mm; `akcesoria_bilans` liczy od X −MARGINES; nowy DXF wspornika (półka 73 mm) |
| C4 | Model 1:1: mikrołącznik czujnika wystawał od +X (w stronę pola) poza obrys korpusu i wchodził w szczotkę osłony; brak styku sonda × posadzka przy dotyku | mikrołącznik z boku +Y korpusu, 1 mm od półki wspornika (położenie dalej przybliżone); `STYKI_1DO1` ma `sonda_* × posadzka` 0,01 mm jak `cad/model.py` |
| C5 | Drewno: klatki dotyku sondy kładły stopkę na desce bez styku na liście | `cnc-drewno/cad/model.py STYKI`: sonda × materiał 0,01 mm (dotyk stopki) |

Wyniki lokalnie (Blender 5.0.1 jako `bpy`, cadquery): beton uproszczony OK (2586 klatek, 0 par < 2 mm poza listą luzów), beton 1:1 OK (1150 klatek), drewno OK (6333 klatki), scena cyklu się buduje; pytest beton 325 passed (z cadquery i bez), drewno 78 passed; `make cad`, akcesoria i `szczegoly.py beton` bez kolizji, krańcówki 4/4. Na budowie: czujnik długości ustawić na X −66 (docs/04 pkt 12, docs/16).

## 10. Aktualizacja 2026-12-07: artefakty w repozytorium = kod

Po C3 geometria czujnika (X −66) była w `geometria.py` i w Blenderze z CI, ale **commitowane** `cykl.json`, `docs/12` i stary STEP 1:1 w git nadal pokazywały −62 lub liczby sprzed regeneracji.

| Działanie | pliki |
|---|---|
| `dok_1do1.py` liczy testy przez pytest (jak README), nie `def test_` | `docs/12_model_1do1.md` |
| Regeneracja cyklu symulacji | `cad/out/blender_cykl/cykl.json` (`akcesoria.czujnik_dlugosci.xy` = `CZUJNIK_DL_G54`) |
| Test regresji | `tests/test_cykl_blender.py::test_cykl_json_w_repozytorium_zgodny_z_geometria` |
| Job „szczegoly” w CI | po `--bez-step`: `dok_1do1.py`, `cykl_do_blendera.py`, `git diff --exit-code` na `model_1do1.json`, `cykl.json`, `docs/12` |
| STEP 1:1 | poza CI (`--bez-step`); po zmianie geometrii: `python cad/szczegoly.py beton` (bez flagi) → `cad/out/grawerka_1do1.step.zip` |

## 11. Aktualizacja 2026-12-07 (2): inspekcja „z boku” – odciąg, przewody, maszt; przegląd gałęzi `cursor/grawerka-poprawki-1816`

Inspekcja modelu 1:1 w widokach ortogonalnych (jak inspektor na odbiorze), potem scalenie z commitami z gałęzi
`cursor/grawerka-poprawki-1816` (pkt 7–10) i ich przegląd. Niczego nie kupiono i nie uruchomiono sprzętu.

### 11.1 Znalezione w modelu i poprawione

| # | było | jest |
|---|---|---|
| I1 | Króciec odciągu kończył się w powietrzu; po M6 (pkt 7) wąż to sztywna obwiednia 200 mm w górę i 170 mm w −X – dalej bez podparcia, bez połączenia z odkurzaczem, a giętki wąż w rzeczywistości opadłby na materiał | **maszt** w przednim prawym narożniku (`parametry.MASZT`): słup 2040 × 1000 (5. sztaba R1), ramię 300 (reszta poprzeczki), 2 balansery sprężynowe M1. Wąż z króćca 70 mm w górę, przez siodło (luźny pierścień) na lince balansera głowicy, do opaski na słupie (380 mm), po posadzce do odkurzacza. Gałąź ma stałą długość 1,10 m; siodło 860 → 510 mm w 8 położeniach skrajnych (skok 350 mm) |
| I2 | Pętle przewodów głowicy i bramy stały w powietrzu jako łuki bez podparcia | wiązka głowicy (silnik Z, krańcówka Z, sonda) opaskami do węża, frezarka 230 V po drugiej stronie węża; wiązka bramy przez siodło balansera 2 (skok 221 mm, gałąź 1,16 m) do słupa i po posadzce |
| I3 | Przewody przenikały części: krańcówka Y L przez sprzęgło X, wałek silnika X, wspornik i płytę wózka; sonda i krańcówka Z przez pokrywę silnika Z; 24 V przez ściankę skrzynki; krańcówka X przez wspornik i płytę; przewód frezarki przez jej pokrywę. Nic tego nie sprawdzało | nowe trasy + `kontrola_przewodow` (odcinek po odcinku, objętość wspólna > 0,5 mm³) w położeniu odniesienia i w 8 skrajnych – wynik w docs/12, przenikanie = błąd kodu wyjścia |
| I4 | Jedna dławnica PG7 na ~5 przewodów (nie uszczelnia) | 10 dławnic E8 (jedna na przewód) w ściance skrzynki E14 |
| I5 | Otwór dostępowy złącza ślepego w słupie tylko w przedniej ściance – klucz nie dochodzi do łba w rowku tylnej ściany przez dwa rdzenie 2040 | Ø6 × 34 od przedniej ściany przez oba rdzenie (docs/08, wiertarka stołowa) |
| I6 | Po scaleniu z pkt 7: przewód silnika Y L szedł po posadzce przez nowy worek balastu | obejście przed workiem (15 mm odstępu), trasa liczona z bryły worka |
| I7 | BOM bez części zawieszenia | M1 balanser × 2 (Amazon 21,44 USD; PL Satra S-SP501 56,58 zł, linka 1,6 m), M2 opaski 300 × 7,6 (29 szt. z paczki 100); R1 5 szt., R6 36, R9 9, E8 10; lista cięcia ze słupem i ramieniem |

### 11.2 Przegląd zmian z gałęzi `cursor/grawerka-poprawki-1816`

Testy na tej gałęzi przed scaleniem: beton 326 passed, drewno 78 passed, ruff (F) czysty. CI: 8 jobów zielonych,
1 czerwony (szczegoly).

| # | gdzie | problem | poprawka |
|---|---|---|---|
| P1 | `cad/dok_1do1.py _stempel` → job CI „szczegoly” | docs/12 wpisywał hash bieżącego commita i dzisiejszą datę, a CI generuje plik ponownie i porównuje z repozytorium. Zatwierdzony plik ma zawsze hash commita poprzedniego (i datę z dnia generowania), więc ten krok nie mógł przejść – stąd czerwony job na 652582c | stempel bez hasha i daty (liczba testów zostaje) |
| P2 | `autolevel/grbl_maszyna.py MaszynaGrbl._ruchy` (port szeregowy) | flaga „Idle” zapamiętywana na stałe: raport Idle sprzed przyjęcia linii (już w buforze portu) + późniejsze `ok` kończyły czekanie, choć maszyna jeszcze jechała – kolejny ruch pomiaru długości frezu ruszyłby za wcześnie | Idle liczy się tylko z raportu po ostatnim `ok`, Run kasuje flagę; test `test_koniec_ruchu_dopiero_po_idle_nowszym_niz_ok` (padał przed poprawką) |
| P3 | `autolevel/correct.py blokada_sondy` | po teście „sonda schowana” (`G91 G38.5 Z1`) powrót względny `G0 Z-1`. G38.5 kończy się także przed 1 mm (styk zmieni stan w trakcie), wtedy frez zjeżdżał poniżej wysokości sprzed testu | powrót bezwzględny w G90 na zapamiętaną wysokość; test `test_powrot_po_tescie_sondy_bezwzgledny` |
| P4 | `MaszynaGrbl.wejscia`, `nadzor/wirtualny.py` | odczyt wejść przez `M66 P0 L0` oczekiwał odpowiedzi `[PIN:n:0\|1]`, którą wymyślił wirtualny sterownik. W źródłach grblHAL (core, `gcode.c`, `report.c`, sprawdzone 2026-12-07) M66 nie daje odpowiedzi tekstowej: wynik idzie do `sys.var5399` (#5399), a `report_add_realtime(Report_M66Result)` dokłada **jednorazowo** pole `\|In:n` do najbliższego raportu `?` (-1 = wejście niedostępne / czas). Na sprzęcie `pomiar-frez` zawsze by odmówił (BLOKADA – przełącznik „nie w POMIAR”) | **poprawione**: każde M66 osobno, wynik z pierwszego raportu z `\|In:` po tej linii; brak pola albo -1 → `BRAK_M66`, `error:` sterownika → `BLAD_STEROWNIKA` od razu (zamiast 120 s czekania); wirtualny sterownik i fałszywy port mówią jak grblHAL; testy w `tests/test_sprzet.py`. **NIEZWERYFIKOWANE na sprzęcie**: numery portów P0/P1 w mapie płytki (docs/13 rozdz. 5) |
| P5 | `_ruchy` | po poprawce P2 zostawał wyścig: Idle po ostatnim `ok`, zanim planer ruszy | **poprawione w pkt 12 (N1)**: `G4 P0` na końcu każdej grupy linii – grblHAL odsyła jego `ok` dopiero przy pustym planerze |

Pozostałe zmiany z tej gałęzi (posadzka, balast, akcesoria i skrzynka E14 z K1/K2 w 1:1, autolevel: przejazdy poza
mapą na z_max, wymagane F i S, ważność weryfikacji 60 min, krzywizna na siatce nierównomiernej, sekcje z CAM,
zegar nadzoru) przeczytane bez uwag; czasy weryfikacji są w UTC z obu stron (brak przesunięcia strefy).

### 11.3 Otwarte

- Ciężar gałęzi (wąż + wiązka) względem dolnej granicy balansera 0,5 kg, wysuw linki oferty Amazon, wymiary
  korpusu balansera, średnica zewnętrzna węża (P.WAZ_D 40): **NIEZWERYFIKOWANE** (docs/04 A.13 pkt 8–9).
- Masa masztu (~2,2 kg) nie jest doliczona do `m_maszyny` w docs/02 – po stronie bezpiecznej dla poślizgu
  (większa masa = większe tarcie).
- **Wariant drewno – bez zmian** (zgodnie z zasadą nienadpisywania): ma te same przenikania przewodów co beton
  przed I3 (krańcówka Y L, krańcówka X, krańcówka Z, sonda, przewód frezarki, 24 V) i nie ma zawieszenia węża.
  Kontrola przewodów działa tylko z masztem (`D.maszt`), więc w drewnie niczego nie zgłasza.

## 12. Aktualizacja 2026-12-07 (3): analiza całego projektu po maszcie i poprawce M66

Sprawdzone: testy (beton 334, drewno 78), ruff F i dodatkowo reguły błędów (bugbear: 4 ostrzeżenia B023 – fałszywe,
domknięcia są wołane w tej samej iteracji pętli), `make obliczenia weryfikacja bom symulacja nadzor` bez zmian
w plikach generowanych, stare kwoty w dokumentach. Ścieżkę na sprzęt (`nadzor/__main__.py`, `nadzorca.py`,
`sekcje.py`, `strumien.py`, `autolevel/grbl_maszyna.py`, `probe_program.py`) porównałem ze źródłami grblHAL core
(`protocol.c`, `motion_control.c`, `gcode.c`, `report.c`, pobrane 2026-12-07).

### 12.1 Znalezione i poprawione

| # | gdzie | problem | poprawka |
|---|---|---|---|
| N1 | `Nadzorca.wykonaj` / `wyslij`, `MaszynaGrbl._ruchy` | grblHAL odsyła `ok`, gdy linia wejdzie do planera, a cykl rusza dopiero w następnym obiegu pętli głównej (`protocol.c`: `protocol_auto_cycle_start` po przetworzeniu linii). Raport Idle po ostatnim `ok` mógł więc przyjść przed ruchem i `wykonaj` uznawał sekcję za skończoną. Następny krok to pomiar wzorca i polecenie dla operatora | `G4 P0` na końcu: `mc_dwell` woła `protocol_buffer_synchronize`, więc `ok` tej linii przychodzi dopiero przy pustym planerze (`motion_control.c`). W betonie włączone (`Ustawienia.synchronizacja`, `ustawienia()`); zamyka też P5. Test z portem zachowującym się jak grblHAL (`tests/test_sprzet.py`) padał przed poprawką |
| N2 | `sekcje.wykonaj_sekcjami`, `sonda_reczna` | po `M5` przekaźnik E3 odcina tylko zasilanie frezarki, frez wybiega. Polecenie „ROZŁÓŻ sondę” padało zaraz po odjeździe Z, a ręka operatora jest wtedy 60 mm od frezu | po każdej sekcji `G4 P<WYBIEG_FREZARKI_S>` przed pomiarem wzorca, w poleceniu „Frez musi STAĆ”. 10 s to **założenie**: czy RT0701C ma hamulec i ile trwa wybieg – NIEZWERYFIKOWANE; nowy test T-E9 (docs/06). Test kolejności w `tests/test_sprzet.py` |
| N3 | docs/01 | koszt 1478 USD sprzed masztu | 1527 USD (bom/BOM.md) |

### 12.2 Otwarte

- **Drewno ma ten sam wyścig co N1** (wspólny `nadzor/nadzorca.py`, domyślne `Ustawienia.synchronizacja = False`).
  Nie włączyłem tego w drewnie (zasada nienadpisywania wariantu); włączenie to jedna linia w
  `cnc-drewno/nadzor/scenariusze.py` – decyzja właściciela.
- **Wąż odciągu ciągnie maszt.** Odcinek od siodła masztu do odkurzacza wisi na ramie ~1 m nad posadzką.
  Szarpnięcie węża albo przesunięcie odkurzacza daje siłę poziomą na wysokości słupa, której nie ma w bilansie
  poślizgu (docs/09, docs/15) – **NIEZWERYFIKOWANE**. Zalecenie bez zmiany w modelu: wąż od masztu sprowadzić
  na posadzkę przy stopce masztu i tam unieruchomić (obciążnik albo taśma), próbę T-B1 robić z podłączonym wężem.
- Masa masztu (~2,2 kg) nadal poza `calc/mechanika.masy()` – po stronie bezpiecznej dla poślizgu, ale docs/01
  podaje 17,3 kg „do przeniesienia” bez masztu.
- Numery portów `M66 P0/P1` w mapie płytki (docs/13 rozdz. 5, T-E8) – NIEZWERYFIKOWANE.
- Bez zmian: R1–R4 blokują sprzedaż i etap 0, R5 (brak pomiarów), R6 (pomiar pyłu bez ceny), R9 (koszt ponad cel).

### 12.3 Czego ta analiza nie sprawdziła

Wzorów w `calc/` nie wyprowadzałem ponownie (niezależna weryfikacja jest w docs/09). Geometrii CAD nie oglądałem
na nowo (kolizje i przewody pilnuje CI). Cen nie sprawdzałem w sklepach (`sprawdz_ceny.py` bez błędów, ceny
z 2026-12-05/06). Zachowania grblHAL na prawdziwej płytce nie sprawdziłem – tylko kod źródłowy.

## 13. Aktualizacja 2026-12-07 (4): prowadniki kablowe zamiast masztu

Na prośbę właściciela maszt z balanserami i wąż odciągu na wysięgu usunięto z modelu, BOM i dokumentów (pozycje
M1, M2; ostatnia wersja z masztem: commit `5c0cda8` – do przywrócenia w przyszłości). Osłona W4 z króćcem, odciąg
X1/X2 i blokada prądowa odciągu (E12) zostają bez zmian. Przewody ruchome prowadzą teraz dwa łańcuchy R13.

| # | co | jak |
|---|---|---|
| L1 | łańcuch X (głowica: frezarka 230 V, silnik Z, krańcówka Z, sonda) | 15×30 R38 za belką; odcinek dolny na korytku z kątownika 2" (R4c, 678 mm) między płytami wózków Y na 2 kątownikach R9; koniec ruchomy na płytce ze ścinka R3 na jarzmie wózka X (2 śruby kątownika k2) |
| L2 | łańcuch Y (wiązka głowicy + silnik X, krańcówki X, Y R, Y L) | 15×30 R38 na posadzce przy prawej szynie (X 420–460); koniec ruchomy na giętym wsporniku z płaskownika R14 na zewnętrznej ścianie prawej płyty wózka Y (2 × M5), stały na giętym wsporniku R14 w rowku szyny Y (2 × M3, nakrętki T R6b, dystanse R10) |
| L3 | dlaczego 15 × 30, a nie 10 × 15 | 7 × E6 Ø5,2 (21,2 mm² każdy) + przewód frezarki Ø7 (38,5 mm²) = 187 mm² w łańcuchu Y – więcej niż całe wnętrze 10 × 15 (150 mm²); w 15 × 30 zapełnienie 42 %, w łańcuchu X 23 % |
| L4 | model 1:1 | łańcuchy jako bryły (ogniwa, złącza, śruby) w każdym położeniu; trasy przewodów w ich wnętrzu (wiązka Y w 2 warstwach, żeby ominąć łby śrub języków). Kontrola montażowa: 0 kolizji w położeniu odniesienia i w 8 skrajnych; kontrola przewodów: 0 przenikań |
| L5 | BOM | R13 2 × 15,99 USD (Amazon B07QZR6B2H; PL nscnc.pl 44,00 zł), R4c 31,99 USD, R14 33,19 USD, R9 9 → 10, R6b 4 → 10, R10 4 → 6, R1 5 → 4 (5. sztaba znów zapas), E6 do cięcia 22,9 m (2 szpule 30,48 m nadal wystarczą). Maszyna 1579,95 USD (z masztem 1526,66, przed masztem 1478,47) |

Otwarte (NIEZWERYFIKOWANE – do sprawdzenia po dostawie, przed wierceniem wsporników):

- wymiary i otwory końcówek łańcucha (w modelu bryła zastępcza: 2 × M4 ± 16 mm), wymiary zewnętrzne oferty US
  (karta Amazon ich nie podaje; 19 × 40 z karty nscnc.pl);
- konwencja R38 (promień osi czy wewnętrzny) – przy wewnętrznym odstęp odcinków rośnie o ~19 mm;
- przewód frezarki 230 V w jednym łańcuchu z E6 – przegroda według oceny elektryka;
- R38 < 7,5 × Ø przewodu frezarki – trwałość przewodu przy zginaniu;
- odcinek górny łańcucha X bez podparcia do ~240 mm; korytko bez tylnej burty;
- masa łańcuchów, korytka i wsporników poza `calc/mechanika.masy()` (dodaje masę – po stronie bezpiecznej dla
  poślizgu, docs/01 podaje 17,3 kg bez nich);
- wąż odciągu nie jest częścią modelu: jego prowadzenie od króćca do odkurzacza ustala operator (docs/05).
- test ruchu 1:1 w Blenderze: OK w 1150 położeniach, prześwit < 1 mm: 0; nowa para UWAGA 1,5 mm – wspornik stały
  łańcucha Y × łby śrub kółek prawej płyty wózka Y (Y −168, Z dół); sprawdzić szczelinomierzem przy montażu (T-K1),
  w razie styku skrócić pion wspornika albo przesunąć go w Y (razem 11 par 1–2 mm, przed zmianą 10).

## 14. Aktualizacja 2026-12-13: drugi wzorzec poślizgu S7b (obrót ramy)

Powód: jeden wzorzec S7 mierzy ruch tylko własnego punktu. Rama obracająca się wokół stopki blisko S7 (siła
boczna frezu w narożniku pola, docs/09 rozdz. 4) przesuwa narożnik pola bez wykrycia. Obrót wokół punktu
217 mm od S7 zostawia w narożniku pola do 0,206 mm przy kryterium 0,05 mm (obliczenie). Rozstaw kółek 110 mm
(analiza sztywności z 2026-12-13) **nie** jest wprowadzony – decyzja właściciela; oba warianty zostają przy 100 mm.

| # | co | jak |
|---|---|---|
| P1 | położenie | S7b w G54 X 461 ±1, Y 560 ±1 (`geometria.WZORZEC2_G54`, `WZORCE_G54`); baza S7–S7b 460 mm; zasięg sondy w Y zapas 43 mm, odstęp od podkładki 245 mm |
| P2 | oprogramowanie | `nadzor.scenariusze.ruch_ramy`: z przesunięć dwóch wzorców ruch bryły sztywnej (przesunięcie + kąt), przesunięcie w narożnikach obszaru cięcia (`sekcje.obrys_xy`) i w punktach wzorców; STOP przy > 0,05 mm albo przy zmianie odległości między wzorcami > 0,05 mm (pomiary niespójne – wzorzec odklejony); oba wzorce mierzone przy jednym rozłożeniu sondy |
| P3 | symulacja | docs/18 C: obrót 0,05° wokół S7 – sam S7: 3/3 sekcje bez STOP; S7 + S7b: STOP po 1. sekcji, obrót +0,0512°, w narożniku obszaru 0,267 mm |
| P4 | model | S7b w modelu uproszczonym, w 6 nowych położeniach kolizji akcesoriów (18 razem, wszystkie OK, najmniejszy zapas 4,0 mm do osłony na skraju okna), w modelu 1:1 (275 detali, kolizje montażowe 0 w położeniu odniesienia i w 8 skrajnych) i w scenie cyklu Blendera; testu ruchu 1:1 w Blenderze (~1 h) po dodaniu S7b nie powtórzono – S7b stoi poza zasięgiem frezu i osłony wg tabeli kolizji akcesoriów |
| P5 | BOM | S7 × 2 (szacunek 20 USD za sztukę, warsztat – NIEZWERYFIKOWANE); maszyna 1612,55 USD (było 1592,55), stanowisko 2595–2620 USD; PL: maszyna 5 846,39 – 6 502,80 zł |

Otwarte (NIEZWERYFIKOWANE): czas pomiaru dwóch wzorców między sekcjami (szac. 2 × ~40 s); rozrzut pomiaru
kąta na sprzęcie – przy rozrzucie wzorca 0,03 mm (T-N3) i bazie 460 mm kąt ma rozrzut ok. 0,005°, co
w narożniku pola daje ok. 0,05 mm – fałszywe STOP możliwe; T-N3 uzupełnić o obrót ramy o znany kąt.
