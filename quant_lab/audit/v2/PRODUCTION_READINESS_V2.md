# PRODUCTION READINESS V2 — czy system jest gotowy?

Tryb: wyłącznie PAPER TRADING. Żaden moduł nie składa prawdziwych zleceń. Limity ryzyka nie zostały poluzowane (V2-I3
dodatkowo blokuje NaN/inf/tekst w limitach).

## Odpowiedź krótka

**Nie jest gotowy do niczego poza dalszym testem na papierze.** Powody, od najważniejszego:

1. **Brak udowodnionej przewagi.** 0 z 12 głównych portfeli przechodzi walidację (walk-forward, purged CV, DSR,
   PBO, koszty ×2/×3/×5). Żaden nie bije gotówki. Modele ML są gorsze od prognozy naiwnej (Brier skill < 0, także po
   poprawce V2-M6). Szczegóły: AUDIT_V2.md, STRATEGY_ATTRIBUTION.md, MODEL_IMPROVEMENTS.md.
2. **Test 72 h nie został zaliczony, bo nie został jeszcze uruchomiony u Karola.** Kod nie pozwala go zaliczyć
   wcześniej: od V2-I5 wymaga też pracy (≥ 95% udanych cykli, udane audyty, świeże dane ≤ 3 h), a liczenie zaczyna
   się od ostatniego błędu. Krótkie przebiegi w tej sesji nie są testem 72 h.
3. **Nowy zbiór końcowy (holdout) nie został oceniony.** Pieczęć v1 unieważniona (V2-M3: granica wypadła godzinę
   przed pieczętowaniem). Pieczęć v2: granica 2026-12-23 00:00 UTC, ocena jednorazowa po 720 świecach, nie
   wcześniej niż 2027-01-22.
4. **Forward na żywo jest za krótki,** żeby cokolwiek z niego wnioskować (FORWARD_PERFORMANCE.md). Lustro L2 dla
   głównych portfeli nie ma jeszcze ani jednego zlecenia, bo od jego włączenia portfele główne nic nie kupiły ani nie
   sprzedały.
5. **Otwarte zgłoszenia audytu** (BUG_TRACKER_V2.md, „Zgłoszenia otwarte”), w tym jedno do decyzji Karola: blokada
   zakupów przy ryzyku krachu ≥ 61 działa tylko w trybie defensywnym, a GUARDRAILS.md opisuje ją bez tego warunku.

## Lista kontrolna

| Warunek | Stan | Dowód |
|---|---|---|
| Testy automatyczne | zielone; pokrycie ≥ 85% (pełne liczby w AUDIT_V2.md, pkt 29) | `python -m pytest -q -p no:cacheprovider quant_lab/tests --cov --cov-config=quant_lab/.coveragerc --cov-fail-under=85` |
| Błędy krytyczne P0-1…P0-5 | naprawione, odtworzone testami przed poprawką | BUG_TRACKER_V2.md |
| Niezależny audyt (5 obszarów) | 26 zgłoszeń naprawionych (25 z testem odtwarzającym, V2-M6 z ponownym pomiarem); reszta opisana jako otwarta | BUG_TRACKER_V2.md, pkt 28 |
| Weryfikacja z czystego klonu | AUDIT_V2.md, pkt 29 | SHA podany tam |
| Rentowność po kosztach | **nie** | walidacja 0/12 |
| Test 72 h | **nie uruchomiony** | — |
| Holdout v2 | **czeka na dane** (od 2027-01-22) | `holdout_seal_v2.json` |
| Źródła SEC (Form 4, 13F) | **wymagają** zmiennej `QUANT_LAB_SEC_UA` z danymi kontaktowymi Karola (wymóg SEC); bez niej źródło zgłasza „niedostępne” | SOURCES_AND_INVESTORS.md |
| Wypowiedzi polityków USA | **brak oficjalnego, darmowego źródła**; zaznaczone jako niedostępne, nie udawane | SOURCES_AND_INVESTORS.md |
| Kopiowanie inwestorów | 0/30 kwalifikuje się; uczciwa ocena (sprzed okna selekcji) dla większości niemożliwa przez limit historii API | SOURCES_AND_INVESTORS.md |
| Prawdziwe zlecenia | **zablokowane i poza zakresem** | GUARDRAILS.md |

## Jak uruchomić test 72 h u siebie

Polecenia z wcześniejszej odpowiedzi (docker compose) pozostają aktualne. Po zmianach z tego audytu:
- po przywróceniu kopii bazy handel jest wstrzymany do decyzji człowieka:
  `python -m quant_lab --home <katalog> resume --confirm` (tylko z terminala, odmowa w automacie);
- wynik testu: `python -m quant_lab --home <katalog> soak` — „zaliczony” dopiero po 72 h nieprzerwanej, udanej pracy.

## Czego ten raport nie twierdzi

- Nie twierdzi, że system zarabia ani że zarobi.
- Nie twierdzi, że test 72 h przeszedł.
- Nie traktuje danych syntetycznych ani krótkiego forwardu jako dowodu rentowności.
