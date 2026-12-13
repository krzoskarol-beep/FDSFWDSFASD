# 10. Czy AI może obsługiwać sterownik, szukać błędów w trakcie pracy i ulepszać? (beton)

**Krótko:** tak, ale w dwóch warstwach – tak samo jak w wersji do drewna (`../cnc-drewno/docs/11`).

1. **W trakcie pracy:** proste, deterministyczne reguły (`nadzor/`). Działają lokalnie, co 0,1 s, dają się
   przetestować. Mogą tylko zwolnić posuw, wstrzymać pracę albo przestać wysyłać G-code.
2. **Po pracy:** model językowy (Claude albo inny) czyta podsumowanie dziennika i **proponuje** zmiany
   CAM i czynności obsługowe. Każdą propozycję zatwierdza człowiek.

Modelu językowego **nie ma w pętli sterowania**. E-stop, przekaźnik frezarki, blokada sondy i odciąg pyłu
zostają bez zmian i działają bez komputera.

Kod: moduły wspólne z drewnem w `nadzor/` (protokół grblHAL, strumień z liczeniem znaków, reguły, wirtualny
grblHAL z usterkami, analiza dziennika); tylko dla betonu: `nadzor/scenariusze.py` (ustawienia z
`calc/weryfikacja.py`, wzorzec na posadzce) i `nadzor/__main__.py`. Symulacja 11 scenariuszy:
`docs/11_nadzor_symulacja.md`. Testy: `tests/test_nadzor.py`. **Nic nie było uruchomione na prawdziwym
sterowniku.**

## 1. Dlaczego nie „AI steruje maszyną”

| wymaganie pętli sterowania | model językowy | reguła w `nadzor/` |
|---|---|---|
| reakcja < 0,5 s (ziarno granitu fi 16 przy 600 mm/min to ~1,6 s) | odpowiedź w sekundach, zmienna | 0,1–0,3 s (raport 10 Hz + mediana z 3 odczytów) |
| ta sama sytuacja → ta sama decyzja | nie gwarantuje | tak, sprawdzają to testy |
| da się udowodnić, czego NIE zrobi | nie | test: tylko `?`, `!`, 0x91/0x92, nadpisanie posuwu ≤ 100 % (`test_nadzor_tylko_zwalnia_i_wstrzymuje`) |
| działa bez sieci (posadzka w hali, piwnicy) | zwykle nie | tak |

## 2. Co nadzór robi w trakcie pracy

| reguła | wejście | warunek | akcja | scenariusz (docs/11) |
|---|---|---|---|---|
| R1 alarm | odpowiedź `ALARM:n` | zawsze | strumień zatrzymany, opis alarmu w dzienniku | S7 |
| R2 błąd | odpowiedź `error:n` | zawsze | `!`, strumień zatrzymany; linie wysłane przed błędem zostają w buforze grblHAL, więc operator **nie wznawia** (`~`), tylko resetuje | `test_error_mowi_ze_nie_wolno_wznawiac` |
| R2b sonda | `Pn` w raporcie | **brak `P`** przy pracującej frezarce. Schowana sonda rozwiera obwód (S_dep, `$6=1`), więc `Pn:P` ma być widoczne przez całe zadanie (T-E2); brak P = sonda rozłożona albo przewód zwarty do GND | `!` – stopka sondy jest 15 mm pod frezem, dalsza praca wbije ją w posadzkę | S8, `test_rozlozona_sonda_wstrzymuje_zaraz_po_starcie_wrzeciona` |
| R3 siła | moc frezarki → siła | F > F_dop (39,0 N) | nadpisanie posuwu −10 % (co ≥ 0,6 s, najniżej 50 %) | S3 |
| R3 siła | jw. | F > 62,4 N albo F > 1,2·F_dop przy posuwie 50 % | `!` wstrzymanie | S4 |
| R4 powrót | jw. | F < 0,7·F_dop przez 2 s, **tylko w trakcie skrawania** | +10 %, najwyżej 100 % | S3 |
| R5 brak skrawania | moc + raport (G1, Z < 0, wrzeciono) | brak mocy przez 2 s | `!` – frez wysunięty z tulejki / złamany | S6 |
| R6 czujnik | brak odczytu > 1 s | — | adaptacja wyłączona, posuw nie rośnie | S9 |

**Skąd F_dop = 39,0 N.** To mniejsza z dwóch granic (`weryfikacja.f_dop_pracy`):
- dokładność: siła, przy której pełny łańcuch ugięć na końcu frezu + ½ luzu = 0,5 mm (TOL_BOK, `docs/09`
  rozdz. 1) dla konstrukcji bazowej (tor X 2080 + stopki środkowe; przegląd K1) – 42,4 N;
- rama: ½ siły, przy której rama rusza **obrotem** wokół stopki, gdy frez pracuje w narożniku pola – ½ × 78 N
  (`docs/09` rozdz. 4). Sam poślizg bez obrotu to 116 N i ta granica (58 N) by nie wiązała; obrót wiąże.

Wstrzymanie przy 0,8 × 78 N = 62,4 N (`f_stop_pracy`), poniżej siły, przy której utykają silniki Y (89 N).
Wszystko to **obliczenia**: siłę ruszenia ramy potwierdza dopiero T-B1 (przesunięcie ≥ 106 N i próba obrotowa
≥ 78 N, docs/15), a sztywność T-M1 – po pomiarze `ustawienia()` przelicza F_dop z ZAL. Silnik X przy 1200 mA
utyka dopiero przy 153 N, czyli powyżej obu sił ruszenia ramy – otwarte, docs/19 R15.

**Skąd siła.** F = (P − P_jałowy)·η / v_c · √(1 + k_r²) – ten sam model co docs/02 rozdz. 1 (k_szczyt = 1:
frez diamentowy ma wiele ziaren w styku, siła nie pulsuje jak przy dwóch ostrzach). Test
`test_sila_z_mocy_zgodna_z_docs02` sprawdza, że u = 5,6 J/mm³ daje 30 N (wariant B).

- W betonie sygnał mocy jest silny: przejazd B to ~170 W mechanicznie (~280 W na wejściu), szum 3 W.
  Reguły działają przy każdym realnym przejeździe, inaczej niż napisy V-bitem w drewnie.
- P_jałowy i η trzeba **skalibrować** (T-N1). Z tego samego dziennika wychodzi zmierzona energia u – to
  liczba, od której zależy cały wynik docs/09 (wariant B to u ≈ 5,6; typowy beton ~8).

**Wynik symulacji (beton u 8 – typowy, docs/11, liczby generowane):** przejazd z docs/02 (600 mm/min) daje 44 N –
ponad F_dop 39,0 N.

- bez nadzoru: 60 s skrawania powyżej F_dop (S2);
- z nadzorem: posuw schodzi do 80 %, przekroczenie trwa 0,3 s, zadanie trwa 104 s zamiast 87 s (S3);
- wniosek dla CAM: beton u ≈ 8 – posuw ≤ 542 mm/min, kruszywo granitowe u ≈ 25 – ≤ 173 mm/min.

## 3. Poślizg ramy – ryzyko, którego drewno nie ma

Maszyna stoi na posadzce na gumie i balaście. Jeśli siła przekroczy siłę poślizgu (116 N, zapylona posadzka),
cała rama przesuwa się razem z krańcówkami. Grblhal tego nie widzi, krańcówki nie widzą, sondowanie Z na
płaskiej posadzce też nie.

| warstwa | co robi | gdzie |
|---|---|---|
| zapobieganie 1 | prąd silników Y 350 mA: silnik utyka (89 N) przed poślizgiem (116 N) także przy postoju | docs/02 rozdz. 9, docs/04, poprawka z docs/09 rozdz. 4 |
| zapobieganie 2 | nadzór: wstrzymanie przy 62,4 N, posuw w dół od 39,0 N | R3 |
| wykrycie (po zadaniu albo co N rowków) | **wzorzec na posadzce**: kostka stalowa ze skosami 45° przyklejona taśmą dwustronną poza polem; 3 sondowania Z (wierzch, skos X, skos Y) przed i po, **stopką sondy bocznej** (frez stoi 60 mm obok i 15 mm wyżej; sondę rozkłada się na czas pomiaru, a nadzór sprawdza w raporcie, że po pomiarze znów jest schowana). Na skosie 45° przesunięcie o d zmienia wysokość dotyku o d; wierzch odejmuje podniesienie ramy | `scenariusze.py: WzorzecPosadzki, pomiar_wzorca, przesuniecie_ramy`, S11; dwa wzorce (S7, S7b) i obrót ramy: `ruch_ramy`, docs/15 rozdz. 5 |
| rozróżnienie | krańcówki przesunięte → zgubione kroki (S10); krańcówki bez zmian, wzorzec przesunięty → rama (S11) | `uruchom()` |

W symulacji wstrzyknięte 0,40 mm poślizgu w X wyszło jako 0,400 mm, a krańcówki pokazały −0,003 mm.
Sonda autolevel ma offset XY względem frezu, ale ten sam przed i po – różnica jest poprawna. Powtarzalność
sondy (T-S1, σ ≤ 0,01 mm) daje rozdzielczość ~0,02 mm. Skos wymaga końcówki sondy kulistej albo stożkowej;
płaska stopka na skosie mierzy krawędź – do sprawdzenia w T-N3.

## 4. Czego nadzór NIE widzi

- **Zgubionych kroków i poślizgu w trakcie pracy** – tylko po zadaniu (rozdz. 3). Kontrolę wzorca można
  wstawić co kilka rowków (3 sondowania ≈ 30 s). Wykrywanie w trakcie wymaga enkoderów (~+60–100 USD za
  oś, szacunek – nie w rekomendacji).
- **Ziarna kruszywa przy czujniku 1 Hz** (S5): gniazdko z pomiarem mocy uśrednia ~1 s, a ziarno fi 16 mija
  w 1,6 s – w zapisie widać 27 N, w rzeczywistości było 81 N. **Do betonu przekładnik prądowy ≥ 10 Hz.**
- **Zużycia diamentu jako zmiany głębokości** – moc rośnie powoli (u rośnie), co nadzór pokaże w trendzie
  między zadaniami, ale skrócenia frezu nie zmierzy. To robi kalibracja frezu z docs/03 przed zadaniem.
- **Pyłu krzemionkowego** – odciąg klasy M i półmaska P100 (docs/05) są obowiązkowe niezależnie od nadzoru.
  Nadzór nie wie, czy odciąg działa (osobny czujnik przepływu – poza zakresem; T-P1).

## 5. Co może model językowy (po pracy, tylko propozycje)

`python -m nadzor prompt S3` składa tekst dla modelu: podsumowanie dziennika (czas, siła maksymalna, czas
ponad F_dop, nadpisanie posuwu, zmierzone u, zdarzenia), wnioski reguł (np. „CAM: posuw dla tego materiału
350 mm/min zamiast 600”), kontekst maszyny i zasady:

- tylko propozycje; nie wolno proponować wyłączenia E-stopu, osłony, odciągu, blokad sondy ani limitu głębokości;
- każda liczba musi wynikać z danych albo być oznaczona jako założenie;
- gdy danych brakuje, model wskazuje pomiar do wykonania.

Model nie dostaje dostępu do portu szeregowego. Nadzór ani analiza niczego nie zapisują do `parametry.py`.

Gdzie model faktycznie pomaga: tabela posuwów dla posadzek (u z kolejnych dzienników), wzrost u między
zadaniami = tępienie frezu, przegląd G-code z CAM, zestawienie pomiarów T-x do `parametry.py`, które potem
przelicza `make wszystko`.

## 6. Sprzęt do nadzoru (opcja – poza kosztorysem maszyny)

| element | po co | koszt [USD] |
|---|---|---|
| komputer ze strumieniem (posiadany laptop) | nadzór + strumień G-code | 0 |
| przekładnik prądowy SCT-013-030 + RP2040 (Pico), 20 Hz przez USB | moc frezarki do R3–R5 | ~15 (szac., niesprawdzone) |

Protokół czujnika (od 2026-12-06 sterownik jest w repozytorium: `nadzor/czujnik.py`): RP2040 wysyła
przez USB-CDC jedną próbkę na linię – moc w watach jako liczbę (np. `183.4`), docelowo 20 Hz; linie
od `#` to komentarze. Komputer niczego do czujnika nie wysyła. Przeliczenie prądu na moc kalibruje się
watomierzem (T-N1); zamilknięcie czujnika nadzór wykrywa po czasie próbki (reguła R6). Uruchomienie:
`python -m nadzor uruchom --port /dev/ttyACM0 --czujnik /dev/ttyACM1 …`; bez `--czujnik` start wymaga
świadomego `--bez-czujnika`. Każde uruchomienie zapisuje dziennik JSONL i aktualizuje licznik serwisu
`serwis.json` (droga Z i cykle sprężyny przeciwwagi z docs/17).
| zamknięty adapter z rozdzielonymi żyłami (przewodu sieciowego się nie rozbiera) | żeby objąć jedną żyłę | ~15 (szac.) |
| wzorzec: kostka stalowa ~20×20×10 ze skosami 45° (frezowana/szlifowana albo kupna) + taśma, 2 szt. (S7, S7b) | wykrycie poślizgu i obrotu ramy | ~10–20 za sztukę (szac.) |

## 7. Pierwsze uruchomienie na sprzęcie (kolejność; nic z tego nie było wykonane)

1. Lampka zamiast frezarki w gnieździe przekaźnika, E-stop sprawdzony (T-E1).
2. `python -m nadzor uruchom --bez-czujnika` na pliku bez skrawania (potem to samo z `--czujnik`): strumień bez `error`, ręczne opuszczenie
   sondy przy „wrzecionie ON” → `!` (R2b).
3. T-N1: kalibracja mocy – P_jałowy, potem przejazd B w płycie chodnikowej → η, u. Wpisać do `Ustawienia`.
4. Przejazdy B z ręką na E-stopie; porównać nadpisanie posuwu z S3.
5. T-N3: wzorzec – 10× pomiar bez ruszania ramy (rozrzut), potem rama przesunięta o znane 0,5 mm (czujnik
   zegarowy) → odczyt wzorca.

## 8. Ograniczenia modelu symulacji

- brak przyspieszeń w wirtualnym grblHAL; brak utykania silników (siła powyżej 89 N jest tylko zapisana);
- materiał nie pamięta zebranej warstwy – stąd w symulacji jedno przejście 0,5 mm na rowek;
- moc = u·MRR, szum gaussowski 3 W; ziarno kruszywa jako koło stałego u.

Liczby z docs/11 pokazują, **czy reguły robią to, co mają**, a nie jak zachowa się prawdziwa Makita w betonie.
