# Dowody działania AI Quant Lab (rozdz. 39)

Wszystkie pliki pochodzą z rzeczywistego przebiegu laboratorium 2026-12-21 na prawdziwych danych rynkowych
(Binance, Coinbase WebSocket, Yahoo, oficjalne kanały instytucji). Niczego nie dopisano ręcznie.

| Plik | Co zawiera | Jak powstał |
|---|---|---|
| `odczyty-bazy.md` | zapytania SQL do bazy laboratorium i ich wyniki (ceny, WebSocket, księga, decyzje, wykonania, prowizje, częściowe wypełnienia, trailing stop, modele, backtesty, ranking, poziomy, audyt, kopie, wiadomości, łańcuch skrótów) | `python -m quant_lab evidence --out ...` |
| `decyzja-D-dd349215e74845d5.json` | pełny zapis decyzji forward (M02, kupno DOGE): głosy 12 agentów, dowody, źródła, warunki unieważnienia, skrót migawki | `python -m quant_lab explain D-dd349215e74845d5` |
| `podobne-sytuacje-BTC.json` | wyszukiwanie podobnych sytuacji dla BTC: liczba, mediana po kosztach, najgorszy wynik, obsunięcie | `python -m quant_lab similar BTC` |
| `dashboard-komputer.png`, `dashboard-telefon.png` | dashboard na ekranie komputera i iPhone 13 | Playwright (Chromium) na `dashboard.html` |
| `testy-2026-12-21.txt` | wynik pełnego zestawu testów | `python -m pytest quant_lab/tests -q` |

Pełne artefakty z GitHub Actions (baza, raporty, zrzuty, logi) są w zakładce Actions repozytorium, przy każdym
przebiegu workflow „Quant Lab (cykl godzinowy)” — przechowywane 90 dni.
