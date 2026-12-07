# Dziennik papierowego tradingu

**Kapitał startowy:** 10 000 zł (wirtualne)
**Zasady:** gra jednodniowa · ryzyko maks. 100 zł na pozycję · maks. 200 zł straty dziennie · maks. 2 transakcje dziennie · wszystko zamknięte przed końcem sesji
**Koszty (symulowane):** GPW 0,39% prowizji od wartości transakcji (min. 5 zł) · USA: zakładamy subkonto USD (jednorazowe przewalutowanie już zrobione), prowizja 0,1% w każdą stronę + poślizg 0,02 USD na akcję
**Kto decyduje:** Claude, samodzielnie, na podstawie danych 5-minutowych z Yahoo Finance (przez Alexandria). Decyzje zapisywane z godziną, zanim znany jest wynik.
**Wykonanie (symulacja zleceń):** wejście zleceniem stop powyżej szczytu pierwszych 15 minut. Po wejściu od razu stop-loss i zlecenie z limitem na cel (OCO). Jeśli w tej samej 5-minutowej świecy zostaną dotknięte i stop, i cel, liczymy stop (wariant pesymistyczny). Pozycja zamykana po cenie rynkowej o 21:45.
**Kurs USD/PLN do przeliczeń:** 4,12

---

## Pon. 7.12.2026

### Plan
| # | Spółka | Kierunek | Warunek wejścia | Stop | Cel |
|---|---|---|---|---|---|
| 1 | Atende (ATD) | kupno | wybicie szczytu pierwszych 15–30 min, kurs nad VWAP | dołek pierwszych 15–30 min | 1R / 2R / 16:50 |
| 2 | SentinelOne (S) | kupno | wybicie szczytu pierwszych 15 min, kurs nad 31,89 USD i VWAP | dołek pierwszych 15 min | 1R / 2R / 21:45 |
| 3 | DocuSign (DOCU) | kupno | jak S, ale nad 88,27 USD | dołek pierwszych 15 min | 1R / 2R / 21:45 |
| 4 | Benefit Systems (BFT) | kupno warunkowe | powrót nad VWAP i wyższy dołek | dołek dnia (ok. −100 zł) | piątkowe zamknięcie |

S i DOCU traktujemy jako jedną pozycję: wybieramy silniejszą w pierwszych 15 minutach.
**Nie kupować:** NVDA, AVGO, MOD, BHF, LPP, banki GPW, mikrospółki ±50%.
**Filtr dnia:** QQQ spada o więcej niż 1,5% → brak pozycji na kupno w USA.

### Sesja GPW: przegląd o 14:40 (bez transakcji)
Rano nikt nie podejmował decyzji, więc poranne okazje NIE są liczone. Nie wpisujemy niczego wstecz.
- **Atende (ATD):** otwarcie 5,62 zł, szczyt pierwszych 15 minut 5,78 nigdy nie został przebity. Kurs spadł do 4,68–4,80 zł (ok. −15% od otwarcia, z dużym wolumenem). Warunek wejścia nie wystąpił, więc filtr ochronił przed stratą ✅
- **Benefit (BFT):** dołek 6 320 zł w pierwszych 15 minutach, potem powrót nad VWAP i wyższe dołki, maksimum 6 845. Schemat odbicia zadziałał, ale rano nikt nie decydował, więc nie jest liczony. Wejście o 14:40 (1 akcja, około 6 780 zł) pominięte: koszty ok. 53 zł w obie strony przy ryzyku ok. 100 zł dają zbyt słaby stosunek zysku do ryzyka.

### Sesja USA: dane przed otwarciem (14:40)
- DOCU: piątek O 87,69 / H 93,34 / L 86,21 / C 88,28. Przed otwarciem 89,86 (+1,8%).
- S: piątek O 29,21 / H 32,30 / L 28,65 / C 31,89.
- O 15:46 Claude sprawdza pierwsze 15 minut sesji i QQQ, a potem składa zlecenia albo rezygnuje z handlu.

### Transakcje (wpisujemy na bieżąco)
| Godz. wejścia | Spółka | Liczba akcji | Wejście | Stop | Godz. wyjścia | Wyjście | Wynik brutto | Koszty | Wynik netto (zł) | Uwagi |
|---|---|---|---|---|---|---|---|---|---|---|
| | | | | | | | | | | |

### Podsumowanie dnia
- Wynik netto: —
- Saldo konta: 10 000 zł
- Trafność planu: —
- Wnioski: —
