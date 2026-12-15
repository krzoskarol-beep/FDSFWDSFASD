### Dane historyczne i osobny sprawdzian

`python -m market_monitor.history_lab --out paper-history` odbudowuje bazę
`research.sqlite` z roczników FOMC, dokumentów prezydenckich Federal Register i
historycznego VIX Cboe. Można ustawić `--start` i `--end` (od 2015 r.).
Workflow **Archiwa i trening papierowy** sprawdza dane co godzinę (również w weekend);
uruchomienie PR sprawdza parsery i barierę między treningiem a testem bez sieci.
Źródła i skróty pobranych treści są w bazie. Surowe ceny VIX nie są publikowane
w repozytorium ani w artefakcie.

Hipoteza do oceny: czy same daty oficjalnych ogłoszeń poprawiają prognozę skoku
VIX w 5 sesji wobec modelu opartego na historii VIX. To nie prognoza cen akcji
ani rentowności strategii. Dane z samą datą wchodzą najwcześniej w następnej
sesji. Trening używa tylko wyników domkniętych przed 2024 r.; test od 2024 r.
odrzuca nakładające się okna. Raport porównuje prostą częstość, model VIX
i model VIX plus zdarzenia. Wynik historyczny pozostaje oddzielony od dziennika
zbieranego na bieżąco. Błąd kanału lub niepełna paginacja zatrzymują budowę,
zamiast ogłaszać kompletną bazę. Nie przełącza strategii i nie składa zleceń.

Baza przechowuje przedział VIX, wcześniejszą zmianę, zmienność i dzień, w którym
wynik stał się znany. Ponowny trening bez internetu:

    python -m market_monitor.history_lab --fit-db paper-history/research.sqlite --out paper-history

Zamrożony publiczny pakiet początkowy (zdarzenia i wyliczone cechy, bez surowych
notowań) znajduje się w `paper-trading/archives/research-seed.sqlite.gz`.
CI przed pobieraniem jakichkolwiek danych odtwarza osobno trening z tego pliku
i publikuje wynik w artefakcie `paper-seed-training`. W pliku obok jest SHA-256
oraz pierwotny wynik. Cotygodniowy odświeżany artefakt nie zmienia tej próbki.


Co godzinę runner odtwarza ostatni poprawny stan. Bez nowej zamkniętej sesji
nie pobiera archiwów i nie powtarza treningu. Jeśli świeży VIX jeszcze nie
dotarł, nadchodząca kontrola może spróbować ponownie, bez tworzenia prognozy ze
starej ceny. Przy nowej sesji model badawczy uczy się tylko wtedy, gdy doszły
nowe rozliczone etykiety; cofnięta lub niepełna historia odrzuca aktualizację.
Model w JSON może raportować prawdopodobieństwo zmiany VIX wyłącznie na papierze.
Nie jest kwalifikacją strategii ani sygnałem zakupu akcji.
