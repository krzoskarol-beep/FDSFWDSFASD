# Monitor ofert ciężarówek (Freightliner Cascadia) — projekt

## Po co
Właściciel szuka używanej Cascadii (sleeper, do $60k, z APU, przełożenie 2.15–2.41) w USA.
Dobre oferty znikają w kilka dni. Program ma sam, dwa razy dziennie, przeglądać dealerów,
zapisywać oferty i pokazywać, co nowego i co potaniało — bez włączonego komputera.

## Cele
- Skan 2× dziennie w GitHub Actions; wyniki commitowane do repo (`truck_monitor/dane/`).
- Ręczne uruchomienie na Windows dwuklikiem (`Ciezarowki.cmd`) i z linii poleceń.
- Pliki: `oferty.csv` (aktywne oferty, otwieralne w Excelu), `historia_cen.csv`
  (nowa / zmiana ceny / zniknęła), `RAPORT.md` (nowości i obniżki, od najlepszej), `stan.json` (stan programu).
- Ocena punktowa: APU na baterie > spalinowe > nieznane; przełożenie 2.15–2.28 najlepiej;
  niższa cena i przebieg, nowszy rocznik = więcej punktów.
- Filtry w jednym miejscu (zmienne środowiskowe): cena max 60 000, przełożenie max 2.41 lub nieznane,
  tylko sleeper, model Cascadia.

## Nie-cele
- TruckPaper, AuctionTime, M&T, Facebook — blokują zwykłe skrypty; poza zakresem.
- Brak powiadomień push/e-mail (raport w repo wystarczy na start).

## Anty-cele
- Fałszywe „zniknięcia”: gdy źródło nie odpowie lub zwróci 0 ofert, jego oferty NIE są oznaczane jako zniknięte.
- Agresywne odpytywanie dealerów: pauza 1–3 s między żądaniami, jawny User-Agent.

## Podejścia
1. **GitHub Actions + pliki w repo (wybrane przez właściciela).** Darmowe, działa bez komputera,
   historia zmian w gicie. Minus: harmonogram działa dopiero po scaleniu do domyślnej gałęzi.
2. Tylko lokalnie na Windows (Harmonogram zadań). Działa tylko gdy komputer jest włączony.
3. Płatna usługa scrapowania (np. Firecrawl) — obejmuje TruckPaper, ale kosztuje i wymaga klucza.

## Źródła
- **Premier Truck Group** — `inventory.md?condition=Used&make=FREIGHTLINER&model=Cascadia&price_max=…`
  (lista, 24/str.), szczegóły `/inventory/<slug>.md` (cena, przebieg, przełożenie, APU, dealer w JSON-LD).
- **Dave Syverson** — lista HTML `used-trucks-for-sale.aspx` (opis z przełożeniem i APU, cena).
- **Fyda Freightliner** — lista HTML DealerSpike `used-freightliner-trucks--xpreownedinventory?make=freightliner&p=N`.
Każde źródło to jeden moduł z funkcją `pobierz(klient) -> list[Oferta]`.

## Decyzje budowniczego (moje)
- Pakiet `truck_monitor/` obok istniejącego `scraper/`; zależności tylko `requests` + `beautifulsoup4`.
- Klucz oferty: `źródło:VIN` lub `źródło:stock`.
- Na PR workflow uruchamia testy i skan na żywo bez commitu (raport jako artefakt);
  na harmonogramie/ręcznie — skan + commit danych.
