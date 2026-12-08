# Plan zawodowy — jak prowadzić to jak pełny etat

Spisany 8.12.2026 na prośbę Karola: „działaj jak zawodowiec, jakbyś miał z tego żyć”.
Papierowy trening, nie porada inwestycyjna.

## 1. Uczciwa matematyka

Zawodowiec zaczyna od rachunku, nie od wykresu.

| Kapitał | Rok jak SPY 2011–2026 (≈ 15,8% w PLN) | Po podatku Belki (19%) | Miesięcznie |
|---:|---:|---:|---:|
| 10 000 zł | 1 580 zł | 1 280 zł | ≈ 107 zł |
| 100 000 zł | 15 800 zł | 12 800 zł | ≈ 1 070 zł |
| 600 000 zł | 94 800 zł | 76 800 zł | ≈ 6 400 zł |

- 15,8% rocznie to wyjątkowo dobre 15 lat (w tym umocnienie dolara). Rozsądne założenie długoterminowe: 7–10% rocznie, z latami −20% i gorszymi.
- Żeby **żyć** z kapitału bezpiecznie (wypłata ok. 4% rocznie, żeby kapitał przetrwał złe lata), 6 000 zł netto miesięcznie (72 000 zł rocznie, ok. 89 000 zł przed Belką) wymaga ok. **2,2 mln zł**.
- Wniosek: przy 10 000 zł trading nie da pensji. Zawodowa droga to: (1) udowodnić przewagę na papierze, (2) mała skala na żywo, (3) dopiero potem więcej kapitału. Do tego czasu dochód z pracy, a kapitał rośnie.

## 2. Struktura portfela (jak u zawodowców)

- **Rdzeń (większość kapitału):** szeroki indeks — jedyna rzecz, która w naszych badaniach biła wszystkie strategie (SPY ≈ 15,8%, równa waga S&P 500 ≈ 14,9% rocznie w PLN 2011–2026).
- **Satelita (mała część):** tylko strategie, które przeszły bramkę i test forward. Dziś: żadna.
- Ryzyko satelity na transakcję 0,5–2% satelity, nie całego kapitału.

## 3. Rytm dnia

| Godzina | Co | Komenda |
|---|---|---|
| 8:37 | odprawa: stan rynku, szerokość, sektory, liderzy | `python -m market_monitor odprawa` |
| 8:37–17:37 | cykl: dane, strategie dopuszczone, limity, alerty | `python -m market_monitor cykl` |
| 14:37 | odprawa przed sesją USA | `python -m market_monitor odprawa` |
| 22:37 | rozliczenie, raport dnia, test forward v1 | `cykl`, `forward run` |
| niedziela | ponowne badanie, raport tygodnia, następna hipoteza z kolejki | `badanie`, `forward weekly` |

## 4. Kolejka hipotez (zapisane z góry — parametry nie będą zmieniane po wyniku)

Każda hipoteza: specyfikacja w `paper-trading/frozen/` przed kodem, ten sam okres 2011–2026, te same koszty,
bramka profilu agresywnego (≥ 100 transakcji, PF ≥ 1,3, EV > 0, obsunięcie ≤ 30%, **pobija SPY w PLN**).
Kolejność wg siły dowodów w literaturze i dostępności danych:

1. **[ZBADANA 8.12 — odrzucona, `raport-sektory.md`] Rotacja sektorowa (11 ETF SPDR).** Co miesiąc 3 sektory o najwyższej średniej zwrotów z 3, 6 i 12 miesięcy,
   tylko gdy SPY > SMA200 (inaczej gotówka). Wejście na otwarciu po ostatniej sesji miesiąca, stop 15%,
   ryzyko 2% na pozycję, maks. 3 pozycje. Źródło: Moskowitz i Grinblatt (1999) — momentum branż.
2. **Efekt przełomu miesiąca (SPY).** Kupno na zamknięciu przedostatniej sesji miesiąca, sprzedaż na zamknięciu
   3. sesji następnego miesiąca, stop 5%, ryzyko 2%. Źródło: Ariel (1987), McConnell i Xu (2008).
3. **Dryf po wynikach (PEAD), S&P 500.** Kupno na otwarciu sesji po raporcie, gdy zaskoczenie EPS > +5%
   i luka wzrostowa > 2%; wyjście po 20 sesjach albo na stopie 2×ATR14; ryzyko 1%. Źródło: Bernard i Thomas (1989).
   Ograniczenie danych: Yahoo daje historię zaskoczeń tylko z kilku lat — wynik będzie miał krótszy okres i to zostanie
   napisane wprost.

Wyniki już zbadane (odrzucone): trend SEPA (DD), pullback, mean reversion akcji, ORB, momentum spółek 12-1 (v2),
GEM, GTAA, RSI2 na ETF, rotacja ETF GPW.

## 5. Zasady zawodowe, których system pilnuje sam

- Brak udowodnionej przewagi = brak handlu („nie handluj” to też decyzja).
- Parametry zapisane przed testem; wynik nie zmienia progów.
- Każda transakcja w dzienniku z oceną: zasady tak/nie, emocja, błąd.
- Na żywo tylko po bramce + 30 dniach papieru zgodnych z badaniem + Twoim potwierdzeniu każdego zlecenia.
