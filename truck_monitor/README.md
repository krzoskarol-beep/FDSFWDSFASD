# Monitor ofert Freightliner Cascadia

Trzy razy dziennie (ok. 6:23, 14:23 i 22:23 czasu polskiego zimą) GitHub sam przegląda strony dealerów, wybiera
używane Cascadie 126 ze sleeperem do $70 000 (DD15, DT12, rocznik od 2021, od 400 HP, dobre przełożenie)
i zapisuje wynik w tym repozytorium.

## Gdzie patrzeć

W folderze [`truck_monitor/dane/`](dane/):

| Plik | Co w nim jest |
|------|---------------|
| `RAPORT.md` | Najważniejsze: **status źródeł**, **nowe oferty**, **obniżki cen** („$59,900 → $55,900”), **potwierdzone** oferty i osobno te, które **wymagają weryfikacji**, oraz które zniknęły. Najlepsze na górze. |
| `oferty.csv` | Wszystkie aktywne oferty do Excela (otwiera się dwuklikiem, kolumny po polsku). Kolumna `kategoria` = potwierdzona / do weryfikacji, `do_sprawdzenia` mówi czego brakuje. |
| `historia_cen.csv` | Dziennik: kiedy oferta się pojawiła, zmieniła cenę, zniknęła albo wróciła. |
| `stan.json`, `zrodla.json` | Pamięć programu (oferty i ostatnie skany źródeł), nie trzeba otwierać. |

Raport z każdego przebiegu widać też w zakładce **Actions → Ciężarówki Cascadia → (przebieg) → Summary**, a pliki
z każdego przebiegu (także nieudanego) — w **Artifacts** tego przebiegu (przez 30 dni).
Żeby dostawać powiadomienie, kliknij na GitHubie **Watch → Custom → Commits** lub obserwuj plik `RAPORT.md` w aplikacji GitHub.

## Potwierdzone i do weryfikacji

Oferta, której znana cecha łamie filtr (np. DD13, Cascadia 116, 2019 r., 370 HP), jest pomijana.
Jeśli ogłoszenie **nie podaje** wymaganej informacji (rocznika, modelu 126, silnika, skrzyni, mocy, ceny
lub przełożenia), oferta nie przepada — trafia do sekcji **„Wymagają weryfikacji”** z listą braków, żeby
zadzwonić i dopytać. Tam trafiają też oferty, których źródło nie potwierdziło w ostatnim skanie.
Przy każdej ofercie jest data ostatniego potwierdzenia.

Ten sam pojazd (ten sam **VIN**) wystawiony u kilku dealerów to jedna pozycja z linkami do pozostałych ogłoszeń.

## Status źródeł

| Status | Znaczenie |
|--------|-----------|
| pełny | Przejrzane wszystkie strony listy i karty ofert. Tylko po pełnym skanie oferta może zostać oznaczona jako zniknięta. |
| częściowy | Część stron nie odpowiedziała (lub osiągnięto limit stron). Oferty, których nie widać, **nie** są oznaczane jako sprzedane. Na GitHubie pojawia się ostrzeżenie. |
| nieudany | Strona nie odpowiedziała albo nie dała żadnej oferty. Nic nie jest dezaktywowane. |
| wyłączony | Źródło pominięte w skanie (patrz Fyda niżej). |

W raporcie jest też data **ostatniego pełnego skanu** każdego źródła.

## Punkty (0–100)

| Cecha | Punkty |
|-------|--------|
| APU | na baterie 30 · spalinowe 20 · „jakieś APU” 15 · brak 0 |
| Przełożenie | ≤ 2.28 → 25 · ≤ 2.41 → 18 · ≤ 2.64 → 5 · nieznane 8 |
| Rocznik | 3 pkt za każdy rok po 2016, maks. 20 |
| Cena | im taniej, tym więcej, maks. 15 |
| Przebieg | im mniej, tym więcej, maks. 10 |

APU na baterie to m.in. ParkSmart, Dometic, EPU/eAPU, **Thermo King TriPac EV**, **Bergstrom NITE**; spalinowe
to Thermo King / TriPac (bez „EV”), Carrier ComfortPro, RigMaster, Green APU. „No APU” = brak.

## Źródła

- **Premier Truck Group** — kilkadziesiąt oddziałów w całych USA (TX, TN, OK, MO, …), główne źródło.
- **Dave Syverson Truck Centers** — Minnesota (blisko Illinois).
- **Fyda Freightliner** (Ohio / Pensylwania / Kentucky) — **niedostępna**: strona nie odpowiada skanerowi
  (blokuje automaty), więc źródło jest **wyłączone** w skanie domyślnym i w harmonogramie. W raporcie ma
  status „wyłączony”. Parser zostaje (testy na zapisanej kopii strony); ręcznie: `--zrodla premier,syverson,fyda`.

TruckPaper, AuctionTime i Mansfield też blokują automaty, więc ich nie ma.

## Zmiana filtrów

W ustawieniach repozytorium (**Settings → Secrets and variables → Actions → Variables**) albo lokalnie jako
zmienne środowiskowe:

| Zmienna | Domyślnie | Znaczenie |
|---------|-----------|-----------|
| `MAX_CENA` | 70000 | górna cena w $ (jedna wartość w kodzie, harmonogramie i tu — pilnuje tego test) |
| `MAX_PRZELOZENIE` | 2.41 | najwyższe akceptowane przełożenie mostu |
| `NIEZNANE_PRZELOZENIE_OK` | 1 | `0` = odrzucaj oferty bez podanego przełożenia (zamiast „do weryfikacji”) |
| `MIN_ROK` / `MAX_ROK` | 2021 / 0 | zakres roczników (`0` = bez górnej granicy) |
| `MODEL` | 126 | wariant Cascadii (`116` lub `126`; puste = dowolny) |
| `SILNIK` | DD15 | wymagany silnik (puste = dowolny) |
| `SKRZYNIA` | DT12 | wymagana skrzynia (puste = dowolna) |
| `MIN_KM` / `MAX_KM` | 400 / 0 | zakres mocy w HP (`0` = bez górnej granicy) |

## Ręcznie

- **Na GitHubie:** Actions → „Ciężarówki Cascadia — monitor ofert” → **Run workflow**.
- **Na Windows:** dwuklik `Ciezarowki.cmd` w głównym folderze. Wyniki trafiają do `truck_monitor\dane-lokalne\`
  (osobno od chmury) i otwierają się same w Excelu i Notatniku.
- **Terminal:** `python -m truck_monitor` (domyślnie `premier,syverson`).

Kod wyjścia: `0` — wynik zapisany (także przy skanie częściowym); `2` — źródło z `--wymagaj` miało skan
nieudany (wynik i tak zapisany). W harmonogramie błąd skanu nie blokuje archiwum ani zapisu do repozytorium —
przebieg jest oznaczany jako nieudany dopiero na końcu.

## Dla programisty

```
pip install -r truck_monitor/requirements.txt
python -m pytest truck_monitor/tests -q     # testy działają bez internetu (zapisane kopie stron)
```

Nowy dealer: moduł w `truck_monitor/zrodla/` z funkcją `pobierz(klient, filtr) -> Skan` i wpis w
`zrodla/__init__.py`. Błąd pierwszej strony = wyjątek (skan nieudany); każdy późniejszy błąd dopisz do
`Skan.problemy` (skan częściowy). Linki zamieniaj na pełne adresy (`urljoin`), VIN wpisuj do `Oferta.vin`.
Program robi 1–3 s przerwy między zapytaniami i przedstawia się jako prywatny monitor.
