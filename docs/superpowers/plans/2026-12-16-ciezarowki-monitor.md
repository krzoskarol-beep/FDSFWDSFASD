# Monitor ofert Cascadia — plan wdrożenia

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Program `python -m truck_monitor`, który 2× dziennie w GitHub Actions pobiera oferty Cascadii od 3 dealerów, filtruje, ocenia i zapisuje stan, CSV, historię cen i raport.

**Architecture:** Pakiet `truck_monitor/`: model `Oferta` + wspólne ekstraktory tekstu, jeden moduł na źródło (`zrodla/premier.py`, `syverson.py`, `fyda.py`), `magazyn.py` (porównanie ze stanem, zapis plików), `raport.py`, `__main__.py` (CLI). Testy offline na prawdziwych kopiach stron w `truck_monitor/tests/fixtures/`.

**Tech Stack:** Python 3.12+, requests, beautifulsoup4, pytest; GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-16-ciezarowki-monitor-design.md`

## Global Constraints
- Zależności tylko `requests`, `beautifulsoup4` (+`pytest` w testach), wersje jak w głównym `requirements.txt`.
- Filtry domyślne: `MAX_CENA=70000` (pierwotnie 60000, podniesione 16.12; aktualny opis w README), `MAX_PRZELOZENIE=2.41`, nieznane przełożenie dopuszczone, tylko sleeper, model Cascadia; nadpisywalne zmiennymi środowiskowymi.
- Pauza 1–3 s między żądaniami (`PAUZA_MIN`/`PAUZA_MAX`), jawny User-Agent.
- Pliki wynikowe w `truck_monitor/dane/`: `stan.json`, `oferty.csv` (UTF-8 z BOM, separator `;` — Excel PL), `historia_cen.csv`, `RAPORT.md`.
- Teksty dla użytkownika po polsku.

## Review Focus
- Źródło zwraca błąd/0 ofert → jego oferty nie mogą trafić do „zniknęła” (test w Task 3).
- „Call for price” / brak ceny → oferta zapisana z ceną pustą, nie odrzucana przez filtr ceny, nie wywraca programu (Task 2).
- Ta sama oferta widziana dwa razy w jednym skanie (np. Fyda listuje egzemplarz w dwóch oddziałach) → jedna pozycja (Task 3, deduplikacja po kluczu).
- Day cab na liście Premier (brak „Sleeper” w Body Type) → odrzucony przez filtr (Task 2).
- Wyjątek w jednym źródle (zmiana HTML) → pozostałe źródła działają, błąd w raporcie (Task 4).

---

### Task 1: Model oferty, ekstraktory, filtr i ocena

**Files:** Create `truck_monitor/__init__.py`, `truck_monitor/model.py`, `truck_monitor/config.py`, `truck_monitor/requirements.txt`; Test `truck_monitor/tests/test_model.py`

**Interfaces — Produces:**
- `@dataclass Oferta(zrodlo, id, tytul, rok:int|None, cena:int|None, przebieg:int|None, silnik, km:int|None, skrzynia, przelozenie:float|None, apu:str, dealer, lokalizacja, telefon, link, opis)` + `klucz -> f"{zrodlo}:{id}"`; `apu ∈ {"baterie","spalinowe","tak","brak/nieznane"}`.
- `wyciagnij_przelozenie(tekst) -> float|None`, `rodzaj_apu(tekst) -> str`, `liczba(tekst) -> int|None`.
- `Filtr(max_cena, max_przelozenie, nieznane_przelozenie_ok)`; `pasuje(o: Oferta, f: Filtr) -> bool`; `ocena(o) -> int` (0–100).
- `config.filtr_z_env() -> Filtr`, `config.PAUZA`.

- [x] Test: `wyciagnij_przelozenie("2.16 Rear Axle Ratio")==2.16`, `("Rear Axle Ratio: 2.15")==2.15`, `("2.85 Rear End Ratio")==2.85`, `("Ratio2.28")==2.28`, `("12,000# Front Axle")is None`.
- [x] Test: `rodzaj_apu("ParkSmart Electric APU")=="baterie"`, `("APU: Battery")`, `("Thermo King TriPac APU")=="spalinowe"`, `("Carrier APU")=="spalinowe"`, `("APU: Diesel")=="spalinowe"`, `("Working APU")=="tak"`, `("Fridge")=="brak/nieznane"`.
- [x] Test `pasuje`: cena 60 001 → False; cena None → True; przełożenie 2.85 → False; None → True gdy `nieznane_przelozenie_ok`.
- [x] Test `ocena`: baterie+2.28+2022+$54k > spalinowe+2.64+2019+$59k; wynik w 0–100.
- [x] Implementacja, `pytest truck_monitor/tests/test_model.py -q` → PASS, commit.

### Task 2: Źródła (Premier, Syverson, Fyda)

**Files:** Create `truck_monitor/http.py`, `truck_monitor/zrodla/{__init__,premier,syverson,fyda}.py`; Test `truck_monitor/tests/test_zrodla.py`; fixtures już w `tests/fixtures/`.

**Interfaces — Produces:**
- `http.Klient(pauza=(1,3)).tekst(url) -> str` (requests.Session, UA, timeout 30 s, `raise_for_status`).
- Każdy moduł: `parsuj_*(...)` czyste funkcje na tekście + `pobierz(klient, filtr) -> list[Oferta]`.
- `premier.parsuj_liste(md) -> (list[str] ścieżki .md, następna_strona: str|None)`; `premier.parsuj_szczegoly(md, url) -> Oferta|None` (None dla nie-sleepera); URL listy z `price_max`.
- `syverson.parsuj_liste(html) -> list[Oferta]` (tylko Cascadia/CA1xx z „Sleeper” w tytule).
- `fyda.parsuj_liste(html) -> (list[Oferta], liczba_stron:int)`; tylko model CASCADIA.
- `zrodla.ZRODLA: dict[str, Callable]`.

- [x] Test Premier: lista fixture → 24 ścieżki, następna strona `page=2`; szczegóły `premier_SMJ4500.md` → cena 53999, przebieg 658969, przełożenie 2.15, apu "baterie", dealer "Premier Truck Group of Knoxville", telefon "(865) 824-2400", lokalizacja "Knoxville, TN"; `premier_SMC0313.md` → apu "spalinowe", km 400; tekst z „Body Type: Day Cab” → None.
- [x] Test Syverson: oferta stock R46910 → cena 72900, przełożenie 2.16, apu "baterie", przebieg 475405; oferta R46936 („Call for price”) → cena None, przełożenie 2.28; brak day cabów w wyniku.
- [x] Test Fyda: stock 370820 → cena 119900, przełożenie 2.28, apu "baterie", lokalizacja "Youngstown OH", przebieg 347737; brak modeli M2; liczba_stron 6.
- [x] Implementacja, testy PASS, commit.

### Task 3: Magazyn — porównanie i zapis

**Files:** Create `truck_monitor/magazyn.py`; Test `truck_monitor/tests/test_magazyn.py`

**Interfaces — Produces:** `aktualizuj(stan: dict, oferty: list[Oferta], udane_zrodla: set[str], teraz: str) -> (nowy_stan, zdarzenia: list[dict])`; zdarzenia `typ ∈ {"nowa","zmiana_ceny","zniknela","wrocila"}`; `zapisz(katalog, stan, zdarzenia)` → `stan.json`, `oferty.csv`, dopisuje `historia_cen.csv`; `wczytaj(katalog) -> dict`.

- [x] Test: pusta → 2 oferty = 2× "nowa"; cena 59 900→55 900 = "zmiana_ceny" z `stara`/`nowa`; oferta nieobecna, źródło udane → "zniknela", aktywna=False; źródło nieudane → brak zdarzenia, nadal aktywna; duplikat klucza w wejściu → 1 pozycja.
- [x] Test `zapisz`: CSV zaczyna się BOM, separator `;`, tylko aktywne; historia dopisywana, nie nadpisywana.
- [x] Implementacja, testy PASS, commit.

### Task 4: Raport, CLI, Windows, workflow, README

**Files:** Create `truck_monitor/raport.py`, `truck_monitor/__main__.py`, `truck_monitor/README.md`, `Ciezarowki.cmd`, `.github/workflows/ciezarowki.yml`; Test `truck_monitor/tests/test_raport_cli.py`

**Interfaces — Produces:** `raport.zbuduj(stan, zdarzenia, bledy: dict[str,str], teraz) -> str`; `__main__.main(argv) -> int` z opcjami `--dane DIR`, `--zrodla premier,syverson,fyda`, `--wymagaj ZRODLO` (kod 2 gdy dane źródło dało 0 ofert lub błąd).

- [x] Test raportu: sekcje „Nowe oferty”, „Obniżki cen”, „Top 15 aktywnych”, „Błędy źródeł”; obniżka pokazuje „$59,900 → $55,900”.
- [x] Test CLI z podmienionymi źródłami (monkeypatch `ZRODLA`): jedno źródło rzuca wyjątek → kod 0, pliki zapisane, błąd w RAPORT.md; `--wymagaj` dla źródła z błędem → kod 2.
- [x] Workflow: `schedule` (`23 11,23 * * *`), `workflow_dispatch`, `pull_request` (paths `truck_monitor/**`, workflow). Job `testy` (pytest); job `skan` (needs testy): `python -m truck_monitor --wymagaj premier`; na PR upload artefaktu `dane/`, na harmonogramie/ręcznie commit `truck_monitor/dane` i push (`permissions: contents: write`, `concurrency`).
- [x] `Ciezarowki.cmd` wzorem `Monitor.cmd`; README po polsku.
- [x] Testy PASS, commit, push, draft PR.
