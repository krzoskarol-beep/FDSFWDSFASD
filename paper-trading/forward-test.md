# Test forward — strategia v1 (papier)

Zamrożony wariant: **Trend SEPA USA — pauza po 3 stratach + 0,5% ryzyka**.
Wybrany przez Karola (największy bufor DD + najwięcej transakcji wśród wariantów liczbowo dopuszczonych).

## Co jest zamrożone

Plik: [`frozen/strategia-v1.yaml`](frozen/strategia-v1.yaml) (hash SHA-256 w polu `content_hash`).

| Element | Wartość |
|---|---|
| Rynek | USA (S&P 500 point-in-time) |
| Strategia | Trend + wybicie z bazy (SEPA) |
| Świeca | baza 20, wyjście SMA50, stop 3,5×ATR14 |
| Portfel | ryzyko **0,5%**, max 5 pozycji, pauza po **3** stratach na **5** sesji |
| Koszty | 0,1% + 0,02 USD/akcję na stronę |
| Kapitał | 10 000 zł |
| `freeze_date` | **2026-12-07** — forward liczy tylko wejścia **po** tej dacie |
| Stop testu | DD forward > 15% **lub** po ≥ 20 tx PF < 1,0 |

Parametrów po zamrożeniu **nie stroimy**. Edycja YAML wymaga świadomego `python -m market_monitor.forward rehash`.

Oczekiwanie z badania (zszyty sprawdzian): 565 tx, PF ≈ 1,38, EV ≈ +0,18 R, DD ≈ 11,4%.

## Jak uruchomić (Karol)

Z katalogu repozytorium:

```bash
# 1) Codzienny przebieg: dane Yahoo → sygnały → symulacja fills → dziennik
python -m market_monitor.monitor

# 2) Stan
python -m market_monitor.forward status

# 3) Raport tygodniowy (PL) vs badanie i vs SPY
python -m market_monitor.forward weekly
```

Bez pobierania (gdy pamięć już aktualna):

```bash
python -m market_monitor.monitor --offline
```

[Instrukcja startu, STOP, kopii i odzyskiwania](../market_monitor/README.md#szybki-start-monitora-usa)

## Pliki po przebiegu

- panel na komputer i telefon `paper-trading/forward/panel.html`
- archiwum wykonań, sald i obserwacji `paper-trading/forward/obserwacje.jsonl` (w CI `obserwacje-ci.jsonl`)

- dziennik SQLite: `paper-trading/forward/journal.sqlite`
- stan JSON: `paper-trading/forward/state.json`
- raport: `paper-trading/forward/tydzien-RRRR-MM-DD.md`

## Kiedy pierwsze wyniki

- Zamrożenie: **2026-12-07**.
- Pierwsze możliwe wejście: sesja USA **po** tej dacie (od **2026-12-08**).
- Kupno pojawia się w historii wykonań zaraz po symulowanym wejściu. Licznik zamkniętych transakcji rośnie dopiero po sprzedaży.
- Raport tygodniowy ma sens po pierwszym zamknięciu albo po tygodniu pustych sesji (wtedy widać „0 tx”).

## GitHub Actions

Workflow: `.github/workflows/forward-paper.yml`

- `workflow_dispatch` — ręczne uruchomienie (działa też z gałęzi PR).
- `schedule` (cron 22:00 UTC) — **tylko na domyślnej gałęzi**. Zmiany z PR #19 wejdą do harmonogramu po scaleniu.

Workflow używa wbudowanego tokenu GitHub z prawem odczytu poprzedniego artefaktu. Odtwarza stan oraz
archiwum obserwacji CI na tej samej gałęzi. Brak dostępu do poprzedniego artefaktu zatrzymuje zadanie.
Notowania są zapisywane w osobnej pamięci podręcznej. Symulacja działa wyłącznie w trybie papierowym.

## Czego nie robi ten tryb

- nie składa prawdziwych zleceń,
- nie luzuje bramki badania (≥100 tx, PF≥1,3, EV>0, DD≤15%),
- nie zmienia zamrożonych parametrów,
- nie łączy się z brokerem.
