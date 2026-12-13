# 11. Czy AI może obsługiwać sterownik, szukać błędów w trakcie pracy i ulepszać?

**Krótko:** tak, ale w dwóch warstwach.

1. **W trakcie pracy:** proste, deterministyczne reguły (`nadzor/`). Działają lokalnie, co 0,1 s, dają się
   przetestować. Mogą tylko zwolnić posuw, wstrzymać pracę albo przestać wysyłać G-code.
2. **Po pracy:** model językowy (Claude albo inny) czyta podsumowanie dziennika i **proponuje** zmiany
   CAM i czynności obsługowe. Każdą propozycję zatwierdza człowiek.

Modelu językowego **nie ma w pętli sterowania**, a E-stop i blokady sprzętowe zostają bez zmian.

Kod: `nadzor/` – scenariusze i CLI drewna; moduły wspólne z wersją do betonu (parser raportu grblHAL,
strumień z liczeniem znaków, reguły, wirtualny grblHAL z usterkami, analiza dziennika) w `../cnc-beton/nadzor/`. Symulacja 10 scenariuszy: `docs/12_nadzor_symulacja.md`. Testy: `tests/test_nadzor.py`.
**Nic nie było uruchomione na prawdziwym sterowniku.**

## 1. Dlaczego nie „AI steruje maszyną”

| wymaganie pętli sterowania | model językowy | reguła w `nadzor/` |
|---|---|---|
| reakcja < 0,5 s (sęk przy 1500 mm/min to ~0,8 s) | odpowiedź w sekundach, zmienna | 0,1–0,3 s (raport 10 Hz + mediana z 3 odczytów) |
| ta sama sytuacja → ta sama decyzja | nie gwarantuje | tak, sprawdzają to testy |
| da się udowodnić, czego NIE zrobi | nie | test: tylko `?`, `!`, 0x91/0x92, a nadpisanie posuwu ≤ 100 % (`test_nadzor_tylko_zwalnia_i_wstrzymuje`) |
| działa bez sieci | zwykle nie | tak |

grblHAL sam planuje ruch i obsługuje krańcówki, E-stop i sondę. Komputer może mu jedynie wysyłać G-code
i bajty czasu rzeczywistego. Nadzór dokłada zabezpieczenie, ale niczego istniejącego nie wyłącza.

## 2. Co nadzór robi w trakcie pracy

| reguła | wejście | warunek | akcja | scenariusz (docs/12) |
|---|---|---|---|---|
| R1 alarm | odpowiedź `ALARM:n` | zawsze | strumień zatrzymany, opis alarmu w dzienniku | S7 |
| R2 błąd | odpowiedź `error:n` | zawsze | `!` (linie za błędną są już w buforze grblHAL), strumień zatrzymany | test `error:22` |
| R3 siła | moc frezarki → siła | F > F_dop | nadpisanie posuwu −10 % (co ≥ 0,6 s, najniżej 50 %) | S3 |
| R3 siła | jw. | F > 2·F_dop albo F > 1,2·F_dop przy posuwie 50 % | `!` wstrzymanie | S4 |
| R4 powrót | jw. | F < 0,7·F_dop przez 2 s, **tylko w trakcie skrawania** | +10 %, najwyżej 100 % | S3 |
| R5 brak skrawania | moc + raport (G1, Z < 0, wrzeciono) | brak mocy przez 2 s, gdy oczekiwana moc > 4σ szumu | `!` – frez złamany, wysunięty z tulejki albo brak materiału | S6 |
| R2b sonda | `Pn:P` w raporcie | sonda aktywna przy pracującej frezarce | `!` – sprawdzić gniazdo GX16 | S8 |
| R6 czujnik | brak odczytu > 1 s | — | adaptacja wyłączona, posuw nie rośnie, reszta reguł działa | S9 |

**Skąd siła.** F = (P − P_jałowy)·η / v_c · k_szczyt · √(1 + k_r²) – ten sam model co w docs/02.
F_dop = 14,5 N również pochodzi z docs/02 (`nadzor/scenariusze.py: ustawienia()`).

- P_jałowy i η trzeba **skalibrować** (T-4: watomierz, bieg jałowy i rowek w znanym drewnie).
  Bez kalibracji reguła R3 jest tylko przybliżona.
- Z tego samego dziennika wychodzi zmierzona energia skrawania u. To jest parametr, który według
  docs/10 decyduje o tym, czy wariant B mieści się w tolerancji.

**Wynik symulacji (dąb, u 0,15):**

- bez nadzoru siła przekracza F_dop przez 48 s (maks. 23 N, ugięcie poza tolerancją);
- z nadzorem posuw schodzi do 60 %, a przekroczenie trwa 1,8 s (czas reakcji);
- zadanie trwa 111 s zamiast 77 s.

## 3. Czego nadzór NIE widzi

- **Zgubionych kroków w trakcie pracy.** Silniki krokowe bez enkoderów: MPos to pozycja zadana, nie
  rzeczywista. Wykrywanie po zadaniu (S10) wygląda tak:
  1. Punkt zadziałania krańcówki X/Y mierzy się wolnym dojazdem `$J` (3 mm/min, odczyt `Pn` co 0,1 s,
     rozdzielczość ~0,005 mm). Wymaga to `$21=0` na czas testu.
  2. Z mierzy się ponownie krążkiem (`G38.2`) w tym samym XY.
  3. Oba pomiary robi się przed zadaniem i po nim. Różnica > 0,05 mm oznacza zgubione kroki.

  W symulacji wstrzyknięte 0,30 mm wyszło jako −0,303 mm. Wykrywanie w trakcie pracy wymaga silników
  z enkoderem (closed-loop, ~+60–100 USD za oś, szacunek). To nie jest w rekomendacji.
- **Sęka przy czujniku 1 Hz.** Gniazdko z pomiarem mocy odświeża się mniej więcej co sekundę i sęka nie
  widzi (S5). Nadaje się tylko do trendu: gatunek drewna, tępienie frezu. Do zdarzeń krótkich potrzebny
  jest przekładnik prądowy próbkowany ≥ 10 Hz (S4).
- **Napisów V-bitem (A).** Moc skrawania to pojedyncze waty, czyli mniej niż szum. Reguły mocy są tam
  ślepe; działają R1, R2 i sonda.
- **Pożaru, pyłu, luźnego materiału.** Tu potrzebny człowiek obok maszyny (docs/09).

## 4. Co może model językowy (po pracy, tylko propozycje)

`python -m nadzor prompt S3` składa tekst dla modelu. Zawiera:

- podsumowanie dziennika (czas, siła maksymalna, czas ponad F_dop, nadpisanie posuwu, zmierzone u, zdarzenia);
- wnioski reguł, np. „CAM: posuw dla tego materiału 900 mm/min zamiast 1500”;
- zasady dla modelu:
  - tylko propozycje;
  - nie wolno proponować wyłączenia E-stopu, osłony, odciągu, blokad sondy ani limitu głębokości;
  - każda liczba musi wynikać z danych albo być oznaczona jako założenie;
  - gdy danych brakuje, model wskazuje pomiar do wykonania.

Model nie dostaje dostępu do portu szeregowego. Nadzór ani analiza niczego nie zapisują do `parametry.py`.

Przykłady pracy, w której model faktycznie pomaga:

- tabela posuwów dla gatunków drewna z kolejnych dzienników;
- przeczytanie ciągu alarmów i wskazanie przyczyny (np. ALARM:1 zawsze na tym samym Y → przewód
  krańcówki w łańcuchu);
- przegląd G-code z CAM przed `alw przygotuj`;
- zestawienie pomiarów T-x do `parametry.py`, które potem przelicza `make obliczenia`.

## 5. Sprzęt do nadzoru (opcja – poza kosztorysem 1125 USD)

| element | po co | koszt [USD] |
|---|---|---|
| komputer ze strumieniem (posiadany laptop / Raspberry Pi 4 jeśli brak) | nadzór + strumień G-code | 0 / ~55 (szac.) |
| przekładnik prądowy SCT-013-030 + RP2040 (Pico) + rezystor/ADC, wysyła W przez USB 20 Hz | moc frezarki do R3–R5 | ~15 (szac., niesprawdzone) |
| rozdzielacz przewodu do cęgów (adapter z rozdzielonymi żyłami, zamknięty) | żeby objąć jedną żyłę bez rozbierania przewodu sieciowego | ~15 (szac.) |
| alternatywa: gniazdko z pomiarem mocy | tylko trend (1 Hz) | ~15–25 (szac.) |

Przekładnik zakłada się na zamknięty adapter. Przewodu sieciowego frezarki się nie rozbiera.

Odczyt podłącza się jako obiekt z metodą `odczyt(t) -> (t, W)`. Ten sam interfejs ma `CzujnikMocy`
w symulacji. `python -m nadzor uruchom` bez czujnika celowo odmawia pracy. Z `--bez-czujnika`
działają tylko R1, R2 i sonda.

## 6. Pierwsze uruchomienie na sprzęcie (kolejność; nic z tego nie było wykonane)

1. Lampka zamiast frezarki w gnieździe przekaźnika (jak T-6), E-stop sprawdzony (P-0).
2. `python -m nadzor uruchom --bez-czujnika` na pliku bez skrawania. Sprawdzić:
   - strumień (brak `error`, równy ruch);
   - wstrzymanie `!` wywołane ręcznie wkładając krążek (R2b).
3. Kalibracja mocy (T-4):
   - P_jałowy, potem rowek B w sośnie → η, u;
   - wartości wpisać do `Ustawienia`.
4. Rowki B w twardym drewnie, ręka na E-stopie. Porównać nadpisanie posuwu z symulacją S3.
5. Kontrola zgubionych kroków po zadaniu (`$21=0` tylko na czas testu, potem z powrotem).

## 7. Ograniczenia modelu symulacji

- brak przyspieszeń w wirtualnym grblHAL;
- moc skrawania liczona z u·MRR (wejście z boku pomijane);
- szum czujnika gaussowski 3 W;
- sęk jako koło stałego u.

Liczby z docs/12 pokazują, **czy reguły robią to, co mają**. Nie mówią, jak zachowa się prawdziwa Makita.
To rozstrzyga krok 3–4 z rozdziału 6.
