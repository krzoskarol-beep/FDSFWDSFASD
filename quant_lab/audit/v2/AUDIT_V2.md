# AUDIT V2 — raport zbiorczy

Audytowana wersja: **bf7661f**. Prace: gałąź `claude/jolly-babbage-ct5ogo`, PR #41. Wszystko w trybie PAPER: żaden
moduł nie składa prawdziwych zleceń, limity ryzyka nie zostały zmienione.

## Werdykt

**Systemu nie da się dziś uznać za rentowny. Nie ma też dowodu, że ma przewagę.**
- 0 z 12 głównych portfeli przechodzi walidację. Żaden nie ma dodatniego wyniku po kosztach ×2 w okresie
  deweloperskim, oprócz M10, który prawie nie handluje (+0,04%).
- Żaden nie bije gotówki.
- Przyczyny są zmierzone, nie zgadywane (pkt 9–13):
  - Strata pochodzi z sygnałów, nie z kosztów: 9 z 11 aktywnych portfeli traci już przed kosztami.
  - Rynek w danych spadał: BTC −53%, koszyk −67% w 2 latach.
  - Strategie łapią 44–83% spadków i tylko 4–50% wzrostów.
  - 10 z 12 portfeli wyłączył limit obsunięcia 35% i od tego czasu stoją w gotówce. Ochrona kapitału zadziałała.
- „Brak championa” jest wynikiem poprawnym: żaden model ML nie przeszedł kryteriów, więc żaden nie jest używany.

## Status 29 punktów

| Pkt | Temat | Status | Dowód | Commit |
|---|---|---|---|---|
| 1 | Limit ekspozycji po cenie wykonania | naprawiony, test przed poprawką | BUG_TRACKER_V2 P0-1 | 4dfe610 |
| 2 | Nieaktualne zlecenia oczekujące | naprawiony, test przed poprawką | P0-2 | 4dfe610 |
| 3 | Wyciek ML przy wspólnej luce | naprawiony, test przed poprawką | P0-3, ML_LEAKAGE_REPORT | 4dfe610, 38fabfd |
| 4 | Wyłącznik awaryjny w l2.PaperExchange | naprawiony, test przed poprawką | P0-4 | 4dfe610 |
| 5 | Podwójne użycie płynności L2 | naprawiony, test przed poprawką | P0-5 | 4dfe610 |
| 6 | Forward na żywych księgach L2 | działa; poprawione po audycie (V2-E5…E8); dla portfeli głównych 0 zleceń L2 od włączenia (brak transakcji) | L2_EXECUTION_VALIDATION, FORWARD_PERFORMANCE | 38fabfd, e0e8a56 |
| 7 | 411 wykonań bez L2 — przyczyny, % weryfikacji | wyjaśnione; bez uzupełniania wstecz | L2_EXECUTION_VALIDATION | 38fabfd |
| 8 | Kontrola dostawców danych | działa | data_quality.py | 38fabfd |
| 9 | Atrybucja per strategia | zrobione | STRATEGY_ATTRIBUTION | 5e1538e |
| 10 | Ablacje | zrobione (ML, wiadomości, wieloryby, filtry, wyjścia, częstotliwość) | STRATEGY_ATTRIBUTION | 5e1538e |
| 11 | Reżimy i przejścia | zrobione; „kryzys płynności”: 0 godzin w danych | STRATEGY_ATTRIBUTION | 5e1538e |
| 12 | Nowe rodziny + różnorodność | 6 rodzin, wszystkie ujemne — nie wchodzą do portfeli | STRATEGY_ATTRIBUTION | 5e1538e |
| 13 | NO TRADE | zrobione; zmniejsza straty, nie daje zysku; niewłączone | STRATEGY_ATTRIBUTION | 5e1538e |
| 14 | Dziennik decyzji z wynikami 1h…7d | działa w każdym cyklu | MODEL_IMPROVEMENTS | 567889c |
| 15 | Kontrfakty | zrobione (stop, ochrona, opóźnienie, obrót) | STRATEGY_ATTRIBUTION | 5e1538e |
| 16 | Pamięć błędów i sukcesów | działa; „potwierdzone” tylko z walidacją rozłączną | MODEL_IMPROVEMENTS | 567889c |
| 17 | Champion–challenger | zachowane; dziś brak championa | MODEL_IMPROVEMENTS | 567889c |
| 18 | Kalibracja | zrobione; oba modele gorsze od prognozy naiwnej | MODEL_IMPROVEMENTS | 567889c |
| 19 | Dryf, zależności, automatyczne wycofanie | zrobione, testowane | MODEL_IMPROVEMENTS | 567889c |
| 20 | Źródła publiczne, data zdarzenia ≠ publikacji | zrobione; politycy USA i SEC opisane niżej | SOURCES_AND_INVESTORS | 8b687e9 |
| 21 | Ranking inwestorów | zrobione, poprawione po audycie (V2-D1/D2); 0/30 do kopiowania | SOURCES_AND_INVESTORS | 8b687e9, 491bb51, 0d820b7 |
| 22 | Pełny backtest | zrobione (12 portfeli, po P0) | niżej; dowody/audit-v2-etap6-walidacja.md | etap 6 |
| 23 | WF, purged CV, MC 10k, bootstrap, DSR, PBO, koszty ×2/×3/×5 | zrobione, kryteria bez zmian | jw. | etap 6 |
| 24 | Nowy nietknięty holdout | **pieczęć v1 unieważniona (V2-M3); v2 zapieczętowana, ocena nie wcześniej niż 2027-01-22** | holdout_seal_v2.json, holdout.py | etap 6, c2d6771 |
| 25 | Benchmarki: BTC, ETH, zrównoważony, trend, gotówka | zrobione, ten sam symulator i koszty | niżej | etap 6 |
| 26 | Test 72 h | **nie zaliczony — nie został jeszcze uruchomiony u Karola** | PRODUCTION_READINESS_V2 | — |
| 27 | Pulpit: moduły, straty, prognozy, dane, uczenie, ulepszenia, L2, odniesienia | zrobione | dashboard_v2.py | etap 6 |
| 28 | Niezależny audyt (5 subagentów) | 26 zgłoszeń naprawionych (25 z testem przed poprawką), reszta otwarta i opisana | BUG_TRACKER_V2, pkt28_tests_before_after.txt | e0e8a56, 58ccf76, 18ba9f5, c2d6771, 0d820b7 |
| 29 | Weryfikacja z czystego klonu | **zrobione na opublikowanym `e29085c`: 346 passed, pokrycie 90,03%** | sekcja niżej | e29085c |

## Pkt 22–23. Walidacja po poprawkach P0

Pełne wyniki i surowy zapis: `paper-trading/quant-lab/dowody/audit-v2-etap6-walidacja.md`.
- **0/12 zaliczonych** (wcześniej też 0/12).
- Poprawki P0 zmieniły wynik deweloperski o najwyżej 0,14 pp (M08). Naprawione błędy dotyczyły przypadków
  brzegowych: przekroczenie limitu przy luce cenowej, nieaktualne zlecenie, płynność L2. Nie zmieniły głównej ścieżki
  backtestu.
- DSR ≤ 0,004 dla wszystkich portfeli przy 195 próbach.
- PBO 0,26–0,85; tam, gdzie liczba wariantów na to pozwala.
- Walk-forward: najwyżej 40% dodatnich okien.

## Pkt 25. Punkty odniesienia (ten sam symulator, te same koszty)

Parametry ustalone przed uruchomieniem (`validation.py`):
- portfel zrównoważony: 50% równych wag kryptowalut + 50% gotówki, rebalans co tydzień;
- prosty trend: równe wagi kryptowalut powyżej średniej 50-dniowej, rebalans co dobę.

| Okres | Gotówka | BTC | ETH | Koszyk | Zrównoważony | Prosty trend (koszty ×1 / ×5) |
|---|---|---|---|---|---|---|
| deweloperski (2025-01 → 2026-06) | 0% | −33,6% | −50,0% | −58,1% | −30,2% | −53,8% / −74,5% |
| stary zamrożony (2026-06 → 2026-12, już oglądany) | 0% | −29,6% | −14,3% | −20,7% | −8,2% | **+17,4% / +4,8%** |
| całość | 0% | −53,1% | −57,1% | −67,2% | −36,3% | −45,7% / −73,3% |

Wnioski:
- Większość głównych portfeli straciła mniej niż kup-i-trzymaj, ale tylko dlatego, że limit obsunięcia przeniósł je
  do gotówki. Żaden nie pobił gotówki.
- Prosty trend był dodatni tylko w ostatnich 6 miesiącach, a w całości stracił 46%. To nie jest przewaga, tylko
  jeden korzystny okres. Nie jest dodawany jako strategia.

## Pkt 24. Nowy, nietknięty zbiór końcowy

Stary zbiór zamrożony (ostatnie 25%) przestał być nietknięty: oglądała go walidacja etapu 5 i atrybucja tego audytu.

**Korekta po niezależnym audycie ML (V2-M3).** Pierwsza pieczęć (`holdout_seal.json`) miała granicę 2026-12-22
00:00 UTC, ale powstała o 01:05, czyli po zamknięciu pierwszej świecy zbioru. Kod sprawdzał tylko „granica > ostatnia
świeca w bazie”, a baza była o kilka godzin opóźniona. Zbioru nikt nie oceniał, ale warunek „dane jeszcze nie
istnieją” nie był spełniony, więc pieczęć v1 jest unieważniona. Zostaje w repozytorium jako ślad. Obowiązuje
`holdout_seal_v2.json` (zapieczętowana 2026-12-22 02:23 UTC, `seal_sha` b5cc859e591654f4):
- granica **2026-12-23 00:00 UTC**, w przyszłości w chwili pieczętowania (kod wymaga tego od teraz);
- skróty konfiguracji 12 głównych portfeli;
- ocena dopiero po 720 świecach (≥ 30 dni, nie wcześniej niż 2027-01-22), jednorazowa. Dostęp zapisywany przed
  obliczeniem: w tabeli tylko do dopisywania i w pliku `holdout_seal_v2_access.jsonl` obok pieczęci (repozytorium),
  więc nowa baza nie daje drugiej oceny;
- portfel zmieniony po zapieczętowaniu nie jest oceniany.

Pieczęć jest w historii git, więc nie da się jej po cichu przesunąć (`test_holdout_*`).

## Pkt 28. Niezależny audyt

Pięć osobnych subagentów (wykonanie, księgowość, infrastruktura, ML, dane) dostało kod i zadanie znalezienia błędów
w swoim obszarze, bez moich wniosków. Każde zgłoszenie, które naprawiłem, najpierw odtworzyłem testem na
niezmienionym kodzie (33 testy czerwone, 2 testy-strażniki zielone), potem poprawka, potem 35/35 zielonych.
Zapis: `pkt28_tests_before_after.txt`. Lista i otwarte zgłoszenia: BUG_TRACKER_V2.md.

| Obszar | Naprawione | Commit | Najważniejsze |
|---|---|---|---|
| wykonanie | 8 (V2-E1…E8) | e0e8a56 | filtr manipulacji działał tylko w trybie defensywnym; stop w lustrze L2 na księdze z końca świecy; rozmiar lustra z przyszłego kapitału |
| księgowość | 3 (V2-K1…K3) | 58ccf76 | audytor sam „naprawiał” każdą rozbieżność i wznawiał handel; `INSERT OR REPLACE` omijał ochronę tylko-do-dopisywania |
| infrastruktura | 7 (V2-I1…I7) | 18ba9f5 | niewycofana transakcja SQLite po wyjątku; NaN w limitach ryzyka; test 72 h zaliczany samym czasem; baza w obrazie Docker |
| ML | 6 (V2-M1…M6) | c2d6771 | DSR zawyżony przez wariancję z sąsiadów; podgląd zbioru zamrożonego bez śladu; pieczęć holdoutu po czasie |
| dane | 3 (V2-D1…D3) | 0d820b7 | ranking inwestorów oceniał kopię na okresie selekcji; obsunięcie bez przepływów kapitału |

Audytor ML nie znalazł wycieku przyszłości w cechach, etykietach ani podziałach.

Wpływ na wnioski: wszystkie poprawki działają w stronę ostrożności (wyższy próg DSR, więcej blokad, mniej
automatycznych wznowień). Werdykt się nie zmienia: brak udowodnionej przewagi.

Do decyzji Karola: blokada zakupów przy ryzyku krachu ≥ 61 działa dziś tylko w trybie defensywnym, a GUARDRAILS.md
opisuje ją bez tego warunku. Nie zmieniałem tego sam, bo zmienia to działanie portfeli w trakcie testu forward.

## Pkt 29. Weryfikacja z czystego klonu

Na dokładnie opublikowanym commicie, pobranym z GitHuba (nie z lokalnego katalogu):
- commit `e29085c607a859454d225649892eb4bee98f2230` (gałąź `claude/jolly-babbage-ct5ogo`, PR #41);
- `git clone` → `git checkout e29085c…` → nowe venv (Python 3.13.18) → `pip install -r quant_lab/requirements.txt pytest pytest-cov`:
  34 s;
- pełny zestaw: **346 passed, 0 failed, pokrycie 90,03%** (próg 85%), 593 s;
- CI GitHuba dla 11cad26 (ten sam kod; e29085c zmienia tylko raporty): tests, docker, cycle — zielone.

Ten zapis dodaje osobny commit, który zmienia tylko ten plik (`git diff e29085c -- quant_lab` pokazuje wyłącznie
`audit/v2/AUDIT_V2.md`).

## Polecenia

```
python -m pytest -q -p no:cacheprovider quant_lab/tests --cov --cov-config=quant_lab/.coveragerc --cov-fail-under=85
PYTHONPATH=. python quant_lab/audit/scripts/v2_stage6_validation.py <kopia lab.sqlite>
PYTHONPATH=. python quant_lab/audit/scripts/v2_stage3_attribution.py <kopia lab.sqlite>
PYTHONPATH=. python quant_lab/audit/scripts/v2_stage3_regimes_families.py <kopia lab.sqlite>
PYTHONPATH=. python quant_lab/audit/scripts/v2_calibration.py <kopia lab.sqlite>
```
