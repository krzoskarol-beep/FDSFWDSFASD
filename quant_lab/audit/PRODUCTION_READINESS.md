# Gotowość produkcyjna (paper trading)

Stan na 2026-12-21 (etap 10). **System nie jest uznany za gotowy do pracy 24/7**: pierwsza próba testu 72 h jest niezaliczona
(przestój maszyny sesji 2859 s); potrzebna nowa próba na trwałym hoście. Wszystkie operacje są wyłącznie papierowe; w kodzie nie ma ścieżki składania prawdziwych zleceń (moduł L2
używa wyłącznie publicznych ksiąg zleceń i kont `paper_*`).

| Obszar | Stan | Dowód / brak |
|---|---|---|
| Poprawność księgowa | gotowe | etap 1 i 2: testy, uzgadnianie salda, łańcuch skrótów wykonań |
| Powtarzalność wyników | gotowe od `19988b6` | B11 — `test_reproducibility.py` (4 procesy) |
| Ochrona kapitału | gotowe | etap 3 |
| Walidacja przed awansem | gotowe | etap 5 — obecnie 0/15 strategii zalicza bramkę |
| Źródła danych | częściowo | etap 6: SEC wymaga `QUANT_LAB_SEC_UA`; ETF kreacje i on-chain niedostępne |
| Cykl godzinowy | usługa `python -m quant_lab service` (cykl w osobnym procesie z limitem czasu); także CI (`quant-lab.yml`, cron „17 * * * *” na gałęzi domyślnej) i ręcznie | log cyklu 09:30 UTC |
| Docker Compose laboratorium | gotowe | `quant_lab/deploy/` (Dockerfile, docker-compose.yml): obraz zbudowany i uruchomiony w tym środowisku; kontenery `healthy`; pulpit 200, `/lab.sqlite` 404 |
| Heartbeat, monitoring opóźnień, autostart | gotowe | `service.py`: puls co ≤ 60 s, opóźnienia p50/p95 dostawców i wiek świecy; `restart: unless-stopped` + jednostka systemd; `kill -9` usługi (także w trakcie cyklu) → samoczynny restart, incydent `restart_recovery`, kolejny cykl ok |
| Backup i odtworzenie | gotowe | codzienna kopia z weryfikacją (B18); przy starcie: `PRAGMA integrity_check`, przy uszkodzeniu odtworzenie z najnowszej poprawnej kopii (uszkodzony plik zachowany) — scenariusz 16 |
| Test ciągłości 72 h | **NIEZALICZONY (próba 1)** | start 2026-12-21 10:05:42 UTC; maszyna sesji zrestartowana przez środowisko 11:19:31 → 12:07:10 UTC (przestój 2859 s > 2592 s dopuszczalne). Po restarcie Dockera usługa wstała sama (`restart: unless-stopped`), audyt ok. Ta sesja nie zapewnia ciągłości — test trzeba przeprowadzić na trwałym hoście (instrukcja niżej) |
| Pulpit (telefon + komputer) | gotowe | etap 9: 14 sekcji, tylko odczyt; serwer udostępnia wyłącznie stronę i `/health` (B17) |
| Instalacja od zera | gotowe | czysty klon + venv + README: instalacja 22 s, pierwszy pełny cykl 928 s, 250 passed (2026-12-21) |
| Pokrycie testami ≥ 85% | gotowe | 89,41% kodu produkcyjnego, 250 testów; próg sprawdzany w CI (`--cov-fail-under=85`) |

Nierozwiązane problemy: patrz `BUG_REPORT.md` (U1–U3) i `AUDIT_PROGRESS.md`.

## Uruchomienie na trwałym hoście

```bash
git clone <repozytorium> && cd <repozytorium>
docker compose -f quant_lab/deploy/docker-compose.yml up -d --build
docker compose -f quant_lab/deploy/docker-compose.yml ps          # oba kontenery „healthy”
docker compose -f quant_lab/deploy/docker-compose.yml exec lab python -m quant_lab soak   # postęp testu 72 h
```

Pulpit nasłuchuje tylko na 127.0.0.1:8766 hosta. Dostęp z telefonu: przez VPN lub tunel SSH, nie przez otwarty port.
Za proxy TLS z własnym urzędem certyfikacji: `docker build --secret id=extra_ca,src=<ca.crt> …` (patrz Dockerfile).
