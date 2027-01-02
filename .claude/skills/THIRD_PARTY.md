# Skille z zewnętrznych źródeł

Zainstalowane poleceniem `npx skills add <źródło> [--skill <nazwa>] -a claude-code -y --copy`
(narzędzie `skills` od Vercel). Wersje i sumy kontrolne: `skills-lock.json` w katalogu głównym repozytorium.

| Źródło | Licencja | Skille |
|---|---|---|
| https://github.com/anthropics/skills | Apache 2.0, `LICENSE.txt` w katalogu skilla | `canvas-design`, `doc-coauthoring`, `docx`, `frontend-design`, `internal-comms`, `pdf`, `pptx`, `skill-creator`, `theme-factory`, `xlsx` |
| https://github.com/himself65/finance-skills | MIT, `LICENSE-himself65-finance-skills.txt` | `company-valuation`, `discord-reader`, `earnings-preview`, `earnings-recap`, `estimate-analysis`, `etf-premium`, `finance-sentiment`, `fintel-data`, `generative-ui`, `hormuz-strait`, `hyperliquid-reader`, `linkedin-reader`, `opencli-reader`, `options-payoff`, `saas-valuation-compression`, `sepa-strategy`, `startup-analysis`, `stock-correlation`, `stock-liquidity`, `telegram-reader`, `tradingview-mcp`, `tradingview-reader`, `twitter-reader`, `yc-reader`, `yfinance-data` |
| https://github.com/mattpocock/skills | MIT, `LICENSE-mattpocock-skills.txt` | `grill-me` |
| https://github.com/nextlevelbuilder/ui-ux-pro-max-skill | MIT, `LICENSE-nextlevelbuilder-ui-ux-pro-max-skill.txt` | `ui-ux-pro-max` |
| https://github.com/obra/superpowers | MIT, `LICENSE-superpowers.txt` | `brainstorming`, `diagnosing-superpowers`, `dispatching-parallel-agents`, `executing-plans`, `finishing-a-development-branch`, `receiving-code-review`, `requesting-code-review`, `subagent-driven-development`, `systematic-debugging`, `test-driven-development`, `using-git-worktrees`, `using-superpowers`, `verification-before-completion`, `writing-plans`, `writing-skills` |
| https://github.com/tradermonty/claude-trading-skills | MIT, `LICENSE-tradermonty-claude-trading-skills.txt` | `backtest-expert`, `data-quality-checker`, `position-sizer` |
| https://github.com/tw93/Kami | MIT, `kami/LICENSE` | `kami` |
| https://github.com/Jakeschincariol/day-trader-skill | MIT, `LICENSE-jakeschincariol-day-trader-skill.txt` | `trader-timemachine` |
| https://github.com/Viprasol-Tech/trading-strategy-review | MIT, `trading-strategy-review/LICENSE` | `trading-strategy-review` |
| https://github.com/vercel-labs/skills | MIT, `LICENSE-vercel-labs-skills.txt` | `find-skills` |
| własny (to repozytorium) | - | `android-build` |

Zmiany względem oryginałów: w skillach z obra/superpowers odwołania `superpowers:<skill>` zamienione
na `<skill>` (tu skille nie są częścią wtyczki), więc ich suma w `skills-lock.json` może się różnić.
Po `npx skills update` trzeba tę zamianę powtórzyć.

Aktualizacja: `npx skills update -p -y`, potem przejrzyj zmiany (`git diff .claude/skills`),
bo skille działają z uprawnieniami Claude.

Skille tradingowe (dodane 8.12.2026, wybrane z ok. 80 skilli tradermonty i kilku innych repozytoriów):

- Wybrane tylko skille działające bez sieci i bez płatnych kluczy (FMP, FINVIZ, Alpaca), bez składania zleceń.
  Skrypty przejrzane: czytają podany plik, zapisują raport do `--output-dir`, nic więcej.
- W ich instrukcjach ścieżki zaczynają się od `skills/…`; tutaj to `.claude/skills/…`.
- Wynik skilla to druga opinia. Nie zastępuje bramki z `config.py` ani bramki profilu agresywnego
  zapisanej w `paper-trading/frozen/`, nie zmienia progów i nie włącza handlu.
- `trading-strategy-review` kończy się odnośnikami do narzędzi autora; nie są używane.
- Odrzucone: `pre-trade-discipline-gate`, `drawdown-circuit-breaker` (wymagają formatu pamięci
  `trader-memory-core`, nasz system ma własne bezpieczniki), `exit-manager` (domyślne progi 3–5% / 6–10%
  kłócą się z zapisanymi regułami strategii), skille z FMP/FINVIZ (płatne klucze), `alpacahq/alpaca-skills`
  (składanie zleceń u brokera).

`trader-timemachine` (dodany 8.12.2026 na prośbę Karola): 10 000 symulacji reszty sesji z 5-minutowych świec ostatnich
60 dni + ta sama reguła na prawdziwych sesjach. Tylko analiza: pozostałe skille tej paczki (skaner, wejście, wielkość
pozycji, ryzyko, a zwłaszcza `trader-broker` wysyłający zlecenia do Alpaca) celowo NIE są zainstalowane, więc
„przekazanie do /trader-budget” z instrukcji kończy się na analizie. Tylko akcje USA (zamienia „.” na „-” w symbolu,
więc spółki GPW `.WA` nie zadziałają). Dane z nieoficjalnego API Yahoo, bez klucza. Wynik symulacji to nie sygnał:
nie zastępuje bramki i nie włącza handlu. Sprawdzony na danych testowych autora (wynik zgodny z jego opisem).

`ui-ux-pro-max` (dodany 19.12.2026 na prośbę Karola, z posta „14 Claude Skills”; jedyny z tej listy, który dokłada coś
do tego repo): lokalna baza zasad UI/UX (style, palety, czcionki, 141 wskazówek UX, wykresy, dostępność) i skrypt
`scripts/search.py`. Do `panel.html`, `dashboard.html` i ekranów `gps-app` / `eq-app`. Skrypty przejrzane: tylko
biblioteka standardowa Pythona, bez sieci i bez uruchamiania poleceń; zapisują pliki tylko z `--persist` lub `--preview`
(do `--output-dir`). W danych brak ukrytych poleceń. Kopia identyczna z commitem `0e3b53b` źródła. Uwagi:
- Aplikacje Androida używają widoków XML, a baza ma tylko `jetpack-compose`; do nich służy `--domain web`
  (zasady dla aplikacji natywnych, np. cele dotykowe 48 dp).
- Podgląd `--preview` ładuje czcionki z Google Fonts; w panelach offline czcionki osadzaj lokalnie.
- Pozostałe skille z tego źródła (`design`, `brand`, `slides`, `banner-design`, `ui-styling`, `design-system`)
  celowo nie są zainstalowane: dublują `frontend-design` i `canvas-design`.
