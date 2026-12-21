# AI Quant Lab

Laboratorium badawcze działające równolegle do papierowego tradingu (rozdziały 23–40 specyfikacji).
**Kapitał wyłącznie symulacyjny**: 100 wariantów × 6000 USD i 12 głównych portfeli × 6000 USD.
Pakiet nie zawiera kodu brokera; żaden wynik ani poziom gotowości nie uruchamia prawdziwego handlu.
Zasady bezpieczeństwa: [GUARDRAILS.md](GUARDRAILS.md). Stan wymagań i dowody:
[paper-trading/quant-lab/MACIERZ-WYMAGAN.md](../paper-trading/quant-lab/MACIERZ-WYMAGAN.md).

## Uruchomienie

```bash
pip install -r quant_lab/requirements.txt
export QUANT_LAB_HOME=~/quant-lab          # baza, kopie, raporty, logi (domyślnie quant_lab/store, poza git)
python -m quant_lab init                   # baza, 100 wariantów, 12 głównych portfeli
python -m quant_lab hourly --ws 45 --extras --news   # pełny cykl godzinowy
python -m quant_lab serve                  # dashboard: http://127.0.0.1:8766/dashboard.html
python -m pytest quant_lab/tests           # testy bez sieci
```

Inne polecenia: `data`, `ws`, `backtest`, `forward`, `evolve`, `audit`, `health`, `backup`, `restore`,
`counterfactual`, `report [--preview]`, `dashboard`, `explain <Decision ID>`, `similar <symbol>`,
`readiness`, `status`, `evidence`.

Na GitHub Actions cykl działa co godzinę (`.github/workflows/quant-lab.yml`), stan przechodzi między
przebiegami jako artefakt, a raport dzienny powstaje w pierwszym cyklu po 19:00 America/Chicago.

## Cykl godzinowy

1. Blokada `run.lock`; pozostawiona przez przerwany przebieg → incydent `restart_recovery` i wznowienie
   od zapisanego stanu każdej strategii (bez ponownego liczenia historii, bez dublowania transakcji).
2. Dane: jeden silnik dla wszystkich strategii (`market_data.py`). Świece 1h z Binance (dane publiczne),
   zapasowo Binance.US, Coinbase, Yahoo; luki uzupełniane z innego źródła; zmiana formatu API → incydent
   i przełączenie źródła. WebSocket (Coinbase/Binance/Kraken) → surowe wiadomości i świece 1m. Księga zleceń,
   funding i open interest (Kraken Futures), dane makro dzienne (Yahoo), kanały RSS instytucji.
3. Kontekst wspólny dla 112 portfeli: Crash Risk, ryzyko manipulacji, Opportunity Score, reżim makro,
   sentyment wiadomości — wszystko przyczynowe (wartość w t tylko z danych do t, dane dzienne dostępne
   dopiero po zamknięciu dnia).
4. Krok forward: decyzja na zamknięciu świecy t, wykonanie na otwarciu t+1 z prowizją, spreadem, wpływem
   na cenę i limitem udziału w wolumenie (wykonania częściowe); stopy z luką cenową, trailing stop;
   równoległa księga z podwojonymi kosztami. Każda decyzja ma Decision ID i pełny zapis informacji.
5. Reakcje rynku na wiadomości, kontrfakty (osobna baza `experiments.sqlite`), audyt księgowy,
   zasoby, codziennie badania (walidacja progów Crash Risk, wyprzedzanie rynków, polityki obronne)
   i kopia zapasowa, co tydzień backtest + gotowość + ranking i ewolucja + eksperyment ochrony zysku.
6. Raport (po 19:00 Chicago) i dashboard.

## Moduły

| Plik | Rozdział | Zawartość |
|---|---|---|
| `strategies/` | 23 | 10 rodzin × 10 wariantów, 12 głównych portfeli, sygnały, limity sektorowe |
| `simulator.py`, `execution.py` | 23, 39 | symulacja zdarzeniowa wspólna dla backtestu i forward |
| `evolution.py`, `metrics.py` | 24 | ranking, Deflated Sharpe, ewolucja 20/30/30/20, dziennik zmian parametrów |
| `protection.py` | 25 | ochrona zysku A–H |
| `counterfactual.py` | 26 | scenariusze alternatywne i koszt typów błędów |
| `detectors.py` | 27, 28, 31 | okazje, manipulacja, Crash Risk z walidacją progów |
| `macro.py` | 29 | reżim, rotacja, zmiany korelacji, test Grangera z potwierdzeniem |
| `news.py` | 30 | oficjalne kanały, klasyfikacja, nowość, reakcje 1m–7d, uczenie wpływu |
| `allocation.py` | 32 | 7 metod alokacji, limity sektorów, ENB, decyzja o realokacji po kosztach |
| `agents.py` | 33 | 12 agentów, wagi z trafności poza próbą, korekta zależności, weto |
| `auditor.py` | 34 | audyt godzinny i odtworzenie z dziennika |
| `health.py` | 35 | zasoby, watchdog, kopie, weryfikacja i odtworzenie |
| `memory.py` | 36 | wyjaśnienie decyzji i podobne sytuacje historyczne |
| `readiness.py` | 37 | poziomy 0–5 z dowodami |
| `report.py`, `dashboard.py` | 38 | raport dzienny (20 sekcji), panel na komputer i telefon |
| `evidence.py` | 39 | eksport dowodów: zapytania SQL na bazie i wyniki |
