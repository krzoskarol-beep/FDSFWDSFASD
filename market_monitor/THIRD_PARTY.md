# Kod i dane zewnętrzne

Elementy wzięte z otwartych repozytoriów (tylko MIT / Apache / CC0) albo napisane od nowa na podstawie pomysłu.

| Źródło | Licencja | Co wzięliśmy | Gdzie u nas |
|---|---|---|---|
| [antekipod-pixel/wig20-constituents](https://github.com/antekipod-pixel/wig20-constituents) | MIT (kod), CC0 (dane) | historyczny skład WIG20 2020–2025 (CSV) | `data/wig20.csv`, `universe.py` |
| [zachisit/july-backtester](https://github.com/zachisit/july-backtester) | MIT | pomysł block-bootstrap Monte Carlo (własna implementacja) | `research.monte_carlo_dd` |
| [RyanJHamby/stock-screener](https://github.com/RyanJHamby/stock-screener) | MIT | 8. kryterium szablonu (RS vs indeks) i filtr „stage 2” Weinsteina na SPY — własny kod | `swing.py`, `strategies.py`, `research.py` |
| [sam-bateman/trading-orb](https://github.com/sam-bateman/trading-orb) | MIT | filtr wolumenu wybicia ≥ 1,2× średniej (własny kod) | `strategies.OpeningRangeBreakout` |
| [wegar-2/pystooq](https://github.com/wegar-2/pystooq) | MIT | wzorzec URL Stooq z `d1`/`d2` (weryfikacja naszego zapasu) | `datastore.stooq_daily` |

## Tylko pomysły (bez kopiowania kodu)

| Źródło | Licencja | Pomysł | Nasza realizacja |
|---|---|---|---|
| freqtrade/freqtrade | GPL-3.0 | cooldown po serii strat, max drawdown protection | `PortfolioPolicy.cooldown_*` + istniejący wyłącznik |
| nautechsystems/nautilus_trader | LGPL | ten sam kod strategii w badaniu i papierze | już: `strategies.py` / `filters.py` |
| stop-loss-enjoyer/plainbook | PolyForm Shield | koszt złamanej zasady w R | `stats.rule_break_cost_r` |
| polakowo/vectorbt | niejasna (NOASSERTION) | szybkie siatki | **nie wzięte** — licencja niepewna, nasza siatka jest mała |

Plik licencji danych WIG20: `data/WIG20_LICENSE.txt`.
