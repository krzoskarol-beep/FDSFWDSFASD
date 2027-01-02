# Monitor ofert ciężarówek (Freightliner Cascadia) — projekt

## Po co
Właściciel szuka używanej Cascadii 126 (sleeper, DD15 + DT12, do $70 000, z APU, przełożenie 2.15–2.41) w USA.
Dobre oferty znikają w kilka dni. Program ma sam, trzy razy dziennie, przeglądać dealerów,
zapisywać oferty i pokazywać, co nowego i co potaniało — bez włączonego komputera.

## Cele
- Skan 3× dziennie w GitHub Actions; wyniki commitowane do repo (`truck_monitor/dane/`).
- Ręczne uruchomienie na Windows dwuklikiem (`Ciezarowki.cmd`) i z linii poleceń.
- Pliki: `oferty.csv` (aktywne oferty, otwieralne w Excelu), `historia_cen.csv`
  (nowa / zmiana ceny / zniknęła), `RAPORT.md` (nowości i obniżki, od najlepszej), `stan.json` (stan programu).
- Ocena punktowa: APU na baterie > spalinowe > nieznane; przełożenie 2.15–2.28 najlepiej;
  niższa cena i przebieg, nowszy rocznik = więcej punktów.
- Filtry w jednym miejscu (zmienne środowiskowe): cena max 70 000 (podniesiona 16.12 z pierwotnego limitu),
  przełożenie max 2.41, rocznik od 2021, Cascadia 126, DD15, DT12, moc od 400 HP, tylko sleeper.
  Brak którejś z tych informacji w ogłoszeniu nie odrzuca oferty — trafia ona do kategorii „wymaga weryfikacji”.
- Ten sam VIN u kilku dealerów = jedna oferta.
- Fyda Freightliner jest niedostępna dla skanera — źródło wyłączone domyślnie (parser zostaje).

## Nie-cele
- TruckPaper, AuctionTime, M&T, Facebook — blokują zwykłe skrypty; poza zakresem.
- Brak powiadomień push/e-mail (raport w repo wystarczy na start).

## Anty-cele
- Fałszywe „zniknięcia”: oferta jest oznaczana jako zniknięta tylko po **pełnym** skanie wszystkich źródeł,
  które ją pokazywały. Skan częściowy (padła podstrona listy lub karta oferty, limit stron) i nieudany
  (błąd, 0 ofert) niczego nie dezaktywują.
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
