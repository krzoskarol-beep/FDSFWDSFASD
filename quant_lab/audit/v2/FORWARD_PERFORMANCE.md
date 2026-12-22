# FORWARD PERFORMANCE — okres forward na żywych danych (PAPER)

**Okres jest za krótki, żeby cokolwiek z niego wnioskować.** Około doby rynku, jeden kierunek ruchu, decyzje wielu
portfeli silnie ze sobą skorelowane. Ten raport opisuje, co się wydarzyło, i nie jest dowodem skuteczności. Nie jest
też testem 72 h: ten nie był jeszcze uruchomiony u Karola.

## Skąd dane

- Cykle godzinowe `hourly --extras --no-evolve` na prawdziwych danych rynkowych, w tej sesji, ze stałej kopii kodu
  **423efc4**. Kopia jest stała, żeby poprawki z audytu nie mieszały się z zapisem forward. Kod forward nie zawiera
  więc poprawek z pkt 28 (e0e8a56 … 0d820b7).
- Ostatni cykl: 2026-12-22 03:06 UTC (kod wyjścia 0). Ostatnia świeca: 2026-12-22 02:00 UTC.
- Podsumowanie policzone na kopii bazy: `PYTHONPATH=. python quant_lab/audit/scripts/v2_forward_summary.py <kopia>`.
  Wyniki decyzji przeliczone bieżącym kodem, czyli z symetrycznym wynikiem sprzedaży (V2-M5).

## Portfele główne (12 × 6000 USD)

Okno: od pierwszej decyzji portfeli głównych (2026-12-21 02:00 UTC) do ostatniej świecy (2026-12-22 02:00 UTC).

| | Wynik w oknie |
|---|---|
| 12 portfeli razem | **−0,80%** (71 423,34 z 72 000 USD) |
| gotówka | 0,00% |
| BTC kup-i-trzymaj | −0,37% |
| ETH kup-i-trzymaj | +0,38% |
| koszyk kup-i-trzymaj | −0,98% |

Kapitał na koniec okna (USD):

| M01 | M02 | M03 | M04 | M05 | M06 | M07 | M08 | M09 | M10 | M11 | M12 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 6000,00 | 5922,46 | 5922,26 | 5922,83 | 5960,14 | 5933,06 | 5949,23 | 5946,23 | 5904,47 | 6000,00 | 5995,76 | 5966,90 |

- 95 decyzji i 94 wykonania, z czego 75 w pierwszej godzinie (otwarcie pozycji).
- M01 i M10 nic nie kupiły. Pozostałe są na minusie.
- Wszystkie portfele są gorsze od gotówki. W tym oknie wypadły lepiej niż koszyk, ale gorzej niż BTC i ETH.

## Wszystkie decyzje (portfele główne i laboratoryjne): wynik po czasie

703 decyzje, 1954 rozliczone wyniki, 0 braków ceny. Wynik bez kosztów; średni koszt podany osobno.

| Horyzont | n | Średni wynik | Trafność | MFE | MAE | Koszt |
|---|---|---|---|---|---|---|
| 1 h | 684 | +36,7 bps | 72,1% | +63,5 bps | −23,1 bps | 12,3 bps |
| 4 h | 628 | +51,3 bps | 70,9% | +121,0 bps | −45,4 bps | 12,3 bps |
| 12 h | 564 | **−42,4 bps** | 34,8% | +163,4 bps | −183,8 bps | 12,4 bps |
| 24 h | 78 | **−117,5 bps** | 20,5% | +111,6 bps | −327,2 bps | 12,2 bps |

Odczyt:
- Dodatnie wyniki 1 h i 4 h odwracają się na 12 h i 24 h. Decyzje pochodzą głównie z kilku godzin z jednym
  krótkim ruchem rynku, który potem się cofnął. To ruch rynku, a nie trafność.
- Na 24 h jest tylko 78 rozliczonych decyzji, wszystkie z pierwszych godzin. Korelacji „oczekiwany ↔ zrealizowany
  wynik” jeszcze nie da się policzyć (wymaga ≥ 20 wcześniejszych wyników 24 h na decyzję).
- Wcześniejsza wersja tego zestawienia (MODEL_IMPROVEMENTS, pkt 14) liczyła sprzedaż wypukłym wzorem. Liczby tutaj są
  po poprawce.

## Lustro L2 (pkt 6)

- Lustro na żywych księgach zleceń zostało włączone po wykonaniu nr 652. Od tej chwili portfele główne złożyły
  **jedno** zlecenie: M09 sprzedaż AVAX 2026-12-22 02:00 UTC (wyjście z pozycji).
- Lustro je **odrzuciło (`no_l2_position`)**: konto L2 nie miało tej pozycji, bo została kupiona przed włączeniem
  lustra. Lustro odtwarza tylko transakcje od swojego startu i nie przejmuje pozycji otwartych wcześniej.
- **Skutek: porównania „model vs L2” dla portfeli głównych dziś nie ma, bo nie ma żadnej pary wykonań.** To
  ograniczenie metody, zapisane jako otwarte. Rozwiązania: zasilić konta L2 pozycjami modelu w chwili startu (po
  cenach z księgi) albo liczyć porównanie tylko dla pozycji otwartych po starcie. Wybór należy do Karola, bo zmienia
  zasady porównania.
- Pokrycie L2 dla historii (411 wykonań bez księgi) opisuje L2_EXECUTION_VALIDATION.md. Nie było uzupełniane wstecz.

## Czego ten raport nie twierdzi

- Że system zarabia. W tym oknie wszystkie portfele są pod kreską i gorsze od gotówki.
- Że dodatnie wyniki 1–4 h są przewagą.
- Że test 72 h przeszedł.
