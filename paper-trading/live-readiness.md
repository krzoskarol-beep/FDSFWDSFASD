# Gotowość do handlu na żywo — ZABLOKOWANE

Repozytorium służy wyłącznie do handlu papierowego. To papierowy trening, nie porada inwestycyjna. Historyczne
oczekiwania dla v1 nie są dowodem, że zamrożone parametry dają zysk.

## Blokada w kodzie (nie tylko w tym dokumencie)

- Brak jakiegokolwiek połączenia z brokerem: w kodzie nie ma bibliotek brokerskich ani adresów ich API. Potwierdzone
  zlecenie to tylko bilet tekstowy do ręcznego wpisania (`market_monitor/modes.py`), a test
  `test_blokada_live.py` pilnuje, że tak zostanie.
- Włączenie trybu live (`tryb … live`), potwierdzenie zlecenia (`potwierdz ID`) i wznowienie po wyłączniku (`resume`)
  przechodzą przez `market_monitor/blokada_live.py`. Ten moduł odmawia, gdy proces uruchomił automat: CI, GitHub
  Actions albo sesja lub rutyna Claude Code. Odmawia też bez interaktywnego terminala i bez dokładnej frazy
  „TAK <akcja>”. Blokada siedzi w funkcjach (`modes.set_mode`, `modes.confirm`, `killswitch.resume`), więc obejście
  CLI jej nie wyłącza. Komenda kończy się wtedy kodem 2 i niczego nie zmienia.
- Tryb live wymaga dodatkowo dopuszczenia przez bramkę badania, ≥ 30 dni handlu papierowego, zgodności wyniku
  papierowego ze sprawdzianem i nieaktywnego wyłącznika (`modes.live_eligibility`). Dziś żadna strategia nie przeszła
  bramki.
- Panel `control_center` działa tylko lokalnie (127.0.0.1), tylko do odczytu, i zawsze pokazuje `live_ready: false`.

## Zanim w ogóle można by mówić o handlu na żywo

- Pełny zestaw testów regresyjnych zielony, w tym: wypełnienia z luką, wypełnienia częściowe, nieaktualne dane
  i granice sesji.
- Niezależne odtworzenie v1 na danych z danego momentu (point-in-time). Muszą zawierać spółki wycofane z obrotu, zdarzenia
  korporacyjne i kursy walut ze znacznikami czasu.
- Porównanie zwrotów netto poza próbą z benchmarkami o tym samym zaangażowaniu i ryzyku. Uwzględnienie wielokrotnego
  testowania (Deflated Sharpe z rejestru prób) i podwyższonych kosztów.
- Zamiast odtwarzanej wstecz powtórki forward: dziennik zleceń i wykonań tylko do dopisywania, ze znacznikami czasu.
  Stan musi przetrwać między przebiegami. Dziennik obserwacji (`observations.sqlite` + archiwum
  `paper-trading/forward/obserwacje.jsonl` z łańcuchem skrótów SHA-256) jest pierwszym krokiem. Rejestruje
  obserwacje rekonstrukcji, nie wykonane zlecenia.
- Adapter piaskownicy konkretnego brokera:
  - idempotentne identyfikatory zleceń;
  - uzgadnianie zleceń i pozycji;
  - kalendarze giełd;
  - ograniczona wielkość zlecenia;
  - wyłącznik;
  - odrzucanie nieaktualnych kwotowań;
  - odtwarzanie po restarcie;
  - wyraźna zgoda człowieka.
- Sprawdzenie wykonania papierowego i „w cieniu” z zapisami brokera. Trzeba wykazać brak zdublowanych zleceń
  i bezpieczne zatrzymanie (fail-closed) przy zerwaniu połączenia.
- Niezależny przegląd limitów ryzyka i ograniczeń rachunku. Żadnych prawdziwych zleceń, dopóki wszystkie bramki nie
  przejdą. Decyzja należy wyłącznie do Karola.

## Zakres zmian w PR #19

- Przyczynowe wykonanie ORB: tylko świece zakończone przed decyzją.
- Kompletność uniwersum dla forward: blokada przy braku danych.
- Tryb wejścia `already_filled` z migracją bazy.
- Dziennik obserwacji z niezależnym archiwum.
- Badanie trendu wieloaktywowego: odrzucone.
- Blokada live w kodzie.

PR nie daje integracji z brokerem ani zgody na uruchomienie.
