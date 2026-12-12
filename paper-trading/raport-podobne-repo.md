# Raport: elementy z otwartych repo w market_monitor

Data: 2026-12-07. Gałąź: `ccr-dd61f7c2-i1g2kn` (PR #18, draft). Bramka bez zmian: ≥ 100 transakcji, PF ≥ 1,3, EV > 0, DD ≤ 15%.

Atrybucje: [`market_monitor/THIRD_PARTY.md`](../market_monitor/THIRD_PARTY.md).

## Co wzięliśmy i dlaczego

| Źródło | Licencja | Element | Po co |
|---|---|---|---|
| antekipod-pixel/wig20-constituents | MIT/CC0 | skład WIG20 2020–2025 (`data/wig20.csv`) | uczciwość GPW: PIT zamiast samej bieżącej listy |
| zachisit/july-backtester | MIT (pomysł) | block-bootstrap Monte Carlo | uczciwsze DD (serie strat) — `mc_dd_block` obok IID |
| RyanJHamby/stock-screener | MIT (pomysł) | 8. kryterium RS vs SPY; Weinstein stage 2 na SPY | cięcie słabych wejść / reżim ostrzejszy niż SMA200 |
| sam-bateman/trading-orb | MIT (pomysł) | filtr wolumenu OR ≥ 1,2× | ORB w badaniu bez „pustych” wybić |
| wegar-2/pystooq | MIT (wzorzec) | URL Stooq z `d1`+`d2` | zgodność zapasu z typowym klientem Stooq |
| freqtrade (tylko pomysł) | GPL-3.0 | pauza po N stratach | własny `cooldown_*` w `PortfolioPolicy` |
| plainbook (tylko pomysł) | PolyForm | koszt złamanej zasady w R | `stats.rule_break_cost_r` |
| nautilus (tylko pomysł) | LGPL | jeden kod badania i papieru | już: `strategies.py` / `filters.py` — bez zmian kodu |

## Czego nie wzięliśmy i dlaczego

| Źródło | Powód |
|---|---|
| polakowo/vectorbt | licencja niejasna (`NOASSERTION`); ciężka zależność; nasza siatka parametrów jest mała |
| freqtrade / nautilus / plainbook — kod | GPL / LGPL / PolyForm — tylko pomysły, własna implementacja |
| july VIX heatmap | wymaga VIX; mamy już SPY SMA200 + stage 2 |
| stock-screener pełna szerokość rynku (phase% wszystkich spółek) | kosztowne na każdym dniu WFA; stage 2 na SPY daje podobny sygnał reżimu taniej |
| trading-orb model kosztów $0.005 | nasze koszty USA są już bardziej konserwatywne |
| QuantConnect Lean / zipline | zbędny silnik — nie poprawia bramki ani uczciwości w naszym SQLite |

## Tabela przed / po (USA, zszyty sprawdzian)

„Przed” = baza i najlepsze warianty z poprzedniej kontroli (commit `4d36395` / raport z 21:06 UTC). „Po” = to samo badanie po dopięciu elementów (ten przebieg, 21:56 UTC).

| Wariant | Skąd | Transakcje | PF | EV R | DD | CAGR | vs SPY +15,8% |
|---|---|---:|---:|---:|---:|---:|---|
| baza (przed=po) | — | 560 | 1,33 | +0,194 | 26,4% | +4,3% | przegrywa |
| reżim + ATR (przed) | — | 572 | 1,28 | +0,218 | 17,7% | +3,7% | przegrywa |
| wybór w oknie (przed) | — | 860 | 1,50 | +0,254 | 16,8% | +6,9% | przegrywa |
| Weinstein stage 2 | stock-screener | 518 | 1,36 | +0,202 | 19,1% | +3,5% | przegrywa |
| **pauza po 3 stratach** | freqtrade idea | **569** | **1,56** | **+0,283** | **16,6%** | **+6,7%** | przegrywa |
| szablon 8 + RS | stock-screener | 541 | 1,49 | +0,270 | 18,9% | +6,2% | przegrywa |
| szablon 8 + RS + reżim | stock-screener | 558 | 1,54 | +0,295 | 16,8% | +6,1% | przegrywa |
| wybór w oknie (po) | — | 736 | 1,52 | +0,274 | 17,1% | +6,7% | przegrywa |

Żaden wariant **nie przeszedł bramki**. Najbliżej limitu DD 15%: **pauza po 3 stratach (16,6%)** i szablon 8+RS+reżim (16,8%).

### Okno po oknie — baza vs pauza (skrót lat trudnych)

| Sprawdzian | Baza DD / EV | Pauza DD / EV |
|---|---|---|
| 2020 | 21,3% / −0,43 R | 17,6% / −0,39 R |
| 2022 | 15,7% / −0,02 R | 5,0% / −0,08 R |
| 2024 | 11,5% / +0,40 R | 7,6% / +0,53 R |

Pełne tabele: `kontrola-obsuniecia.md`.

## GPW — uczciwość PIT

Po włączeniu WIG20 point-in-time (od 2020-03-20):

- przy 10 000 zł nadal **0 transakcji** (wszystkie stawki),
- pierwsze transakcje od **12 000 zł** przy 0,39% bez progu wartości (286 transakcji, PF 2,44, DD 12,2% — status tylko informacyjny),
- część komórek, które wcześniej wyglądały na „dopuszczone” przy niższych stawkach, po PIT wypada z progów (np. 0,29% / 12k) — to efekt uczciwszego uniwersum, nie zmiękczenia bramki,
- 5 spółek historycznych WIG20 bez notowań Yahoo/Stooq w tej sesji (CCC, LTS, PGN, PLY, SPL) — zaraportowane jako luka pokrycia.

## Werdykt

1. **Handlu nie włączam.** Bramka dalej czerwona dla wszystkich wariantów USA.
2. Największy zysk z audytu podobnych repo to **uczciwość** (WIG20 PIT, block-bootstrap MC, jaśniejsze atrybucje) i **lekko niższe DD** (pauza 16,6%, RS+reżim 16,8%) — wciąż powyżej 15%.
3. Żaden skopiowany filtr nie przebija SPY (+15,8% CAGR w PLN).
4. ORB z filtrem 1,2× wolumenu jest w siatce badania; nie zmienia werdyktu trendu SEPA.

## Commity / testy

- Commit: `0073744` na `ccr-dd61f7c2-i1g2kn` (PR #18, draft).
- Poprzednie na tej gałęzi: `8b36393` (cykl dnia), `8803bbe` (audyt kontroli).
- Testy lokalnie: `python -m pytest market_monitor/tests -q` → **203 passed** (w tym `test_borrowed_ideas.py`).
- CI: workflow `Monitor rynku – testy`.
