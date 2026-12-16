# Monitor ofert Freightliner Cascadia

Dwa razy dziennie (ok. 12:23 i 0:23 czasu polskiego zimą) GitHub sam przegląda strony dealerów, wybiera
używane Cascadie ze sleeperem do $60 000 z dobrym przełożeniem i zapisuje wynik w tym repozytorium.

## Gdzie patrzeć

W folderze [`truck_monitor/dane/`](dane/):

| Plik | Co w nim jest |
|------|---------------|
| `RAPORT.md` | Najważniejsze: **nowe oferty**, **obniżki cen** („$59,900 → $55,900”), **Top 15**, które oferty zniknęły i które strony nie odpowiedziały. Najlepsze na górze. |
| `oferty.csv` | Wszystkie aktywne oferty do Excela (otwiera się dwuklikiem, kolumny po polsku). |
| `historia_cen.csv` | Dziennik: kiedy oferta się pojawiła, zmieniła cenę, zniknęła albo wróciła. |
| `stan.json` | Pamięć programu, nie trzeba otwierać. |

Raport z każdego przebiegu widać też w zakładce **Actions → Ciężarówki Cascadia → (przebieg) → Summary**.
Żeby dostawać powiadomienie, kliknij na GitHubie **Watch → Custom → Commits** lub obserwuj plik `RAPORT.md` w aplikacji GitHub.

## Punkty (0–100)

| Cecha | Punkty |
|-------|--------|
| APU | na baterie 30 · spalinowe 20 · „jakieś APU” 15 · brak 0 |
| Przełożenie | ≤ 2.28 → 25 · ≤ 2.41 → 18 · ≤ 2.64 → 5 · nieznane 8 |
| Rocznik | 3 pkt za każdy rok po 2016, maks. 20 |
| Cena | im taniej, tym więcej, maks. 15 |
| Przebieg | im mniej, tym więcej, maks. 10 |

## Źródła

- **Premier Truck Group** — kilkadziesiąt oddziałów w całych USA (TX, TN, OK, MO, …), główne źródło.
- **Dave Syverson Truck Centers** — Minnesota (blisko Illinois).
- **Fyda Freightliner** — Ohio / Pensylwania / Kentucky.

TruckPaper, AuctionTime i Mansfield blokują automaty, więc ich nie ma. Jeśli jedna strona nie odpowie, jej
oferty **nie są** oznaczane jako sprzedane — błąd trafia do sekcji „Błędy źródeł” w raporcie.

## Zmiana filtrów

W ustawieniach repozytorium (**Settings → Secrets and variables → Actions → Variables**) albo lokalnie jako
zmienne środowiskowe:

| Zmienna | Domyślnie | Znaczenie |
|---------|-----------|-----------|
| `MAX_CENA` | 60000 | górna cena w $ |
| `MAX_PRZELOZENIE` | 2.41 | najwyższe akceptowane przełożenie mostu |
| `NIEZNANE_PRZELOZENIE_OK` | 1 | `0` = odrzucaj oferty bez podanego przełożenia |

## Ręcznie

- **Na GitHubie:** Actions → „Ciężarówki Cascadia — monitor ofert” → **Run workflow**.
- **Na Windows:** dwuklik `Ciezarowki.cmd` w głównym folderze. Wyniki trafiają do `truck_monitor\dane-lokalne\`
  (osobno od chmury) i otwierają się same w Excelu i Notatniku.
- **Terminal:** `python -m truck_monitor --zrodla premier,syverson,fyda`

## Dla programisty

```
pip install -r truck_monitor/requirements.txt
python -m pytest truck_monitor/tests -q     # testy działają bez internetu (zapisane kopie stron)
```

Nowy dealer: moduł w `truck_monitor/zrodla/` z funkcją `pobierz(klient, filtr) -> list[Oferta]` i wpis w
`zrodla/__init__.py`. Program robi 1–3 s przerwy między zapytaniami i przedstawia się jako prywatny monitor.
