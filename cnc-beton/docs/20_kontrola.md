# Kontrola zmian dla PR 17

**Rewizja V2 na bazie 9f716aa.** Zaktualizowano także geometrię, STEP, dokumentację płyt, BOM i testy ruchu. To projekt do sprawdzenia na prototypie. Przed zamówieniem kompletu części wykonać próbne połączenia poniżej.

## Granice programu

| Profil | Maksymalna głębokość CAM | Dolny Z po korekcji w G54 | Górny Z |
|---|---:|---:|---:|
| Beton | 2 mm | −3 mm | 60 mm |
| Drewno przez cfg_drewno | 20 mm | −20 mm | 35 mm |

To założenia programowe do sprawdzenia dla materiału, zamocowania, długości narzędzia i zera. Limit głębokości dotyczy całego zagłębienia od powierzchni. Nie jest zaleceniem głębokości jednego przejścia. W trybie płaskim dodatkowo działa ochrona blatu. Parametry JSON to max_glebokosc, z_min, z_max oraz x_min, x_max, y_min, y_max. Sprawdzenie obejmuje ścieżkę korektora, poza nim pozostają np. ręczne polecenia oraz osobne cykle pomiarowe. Położenia krańcowe trzeba potwierdzić niezależnie na prototypie.

Polecenie pauzy musi być osobnym blokiem G4 P z czasem nieujemnym. Wspólna linia z M5 powoduje odrzucenie pliku. Kontrola RX obejmuje znak końca linii. Przypadek zawieszenia odtworzono z celowo zmniejszonym buforem, standardowa konfiguracja ma dodatkowy limit długości linii.

## Prześwity

W modelu betonu 11 par miało mniej niż 2 mm poza trzema jawnymi wyjątkami. Były to zbyt małe odstępy, bez przenikania brył. W drewnie występuje 8 z tych 11 par. Wyniki pomiaru powierzchni są w cad/out/przeswity.md obu wariantów. Próg pochodzi z parametry.LUZ_MIN. Strefa ostrzeżenia kończy się 1 mm powyżej progu. Nie dodano wyjątków.

| Pary w betonie | Przed [mm] | Po [mm] | Zmiana i próba odbiorcza |
|---|---:|---:|---|
| 3 przy R6 i N10 | 1,10 | 2,40 | W płytach 6,35 mm fazowanie 90° do Ø13,8 dla łba Ø11,2. Sprawdzić zagłębienie 1,30 mm na próbce z rzeczywistą śrubą oraz długość zazębienia gwintu. |
| 5 przy N1 | ok. 1,5 | 2,45 | Dystans 4 mm + podkładka 1 mm na M3×12. Wycentrować obie części Ø10 na śrubie, sprawdzić osadzenie i pozycję po dokręceniu. |
| 3 przy N4 | ok. 1,5 | 2,28 | 6 pierścieni stalowych Ø7,6/5,3 × 2,5 mm. Zweryfikować rzeczywiste kieszenie, oparcie, nacisk na POM i blokowanie obrotu nakrętki przy pozostających 2,5 mm osadzenia. |

Dystans 8 mm dawał w symulacji tylko 1,8 mm przy rozłożonym ramieniu sondy. Dla 5 mm cel 3 mm przy N1 pozostaje niespełniony. Najmniejszy zapas w poprawianych parach to 0,28 mm. Odchyłki wykonania i ugięcie mogą go wyczerpać. Na prototypie sprawdzić cały zakres, także przy rozłożonej sondzie, oraz osobno trzy wyjątki płyta–tor i płyta–szyny. Nie zwalniać do pracy przy niepotwierdzonych prześwitach. Rysunek DXF wspornika czujnika długości pokazuje rzuty kontrolne. Przed wykonaniem trzeba ustalić sposób połączenia półki z pionem oraz mocowania korpusu.

Symulacja próbkowana obejmuje zadane trajektorie. Nie wszystkie siatki są zamknięte, co ogranicza dokładność operacji Boolean. Pomiar wybranych par na bryłach CAD uzupełnia tę kontrolę. Nie obejmuje tolerancji wykonania, luzów montażowych ani drgań. Ceny pochodzą z projektu, dodatkowe 12 USD za pierścienie to rezerwa bez oferty.

## Powtarzalność

W każdym z dwóch katalogów uruchomić osobno python -m pytest -q tests. Wynik odniesienia bez korekty w docs/07 to 3,4036 mm przed zaokrągleniem. Wersje numpy i matplotlib inne niż w CI mogą przesunąć ostatnią cyfrę o 0,001 mm (3,403 zamiast 3,404). Wzorcem jest wynik `make symulacja` w CI, który porównuje docs/07 z repozytorium. Dla programu próby rowków użyto wirtualnego układu współrzędnych mapy z ujemnym Y. Granice produkcyjne XY pozostały bez zmian.

Analizę dodatkowego obciążenia można odtworzyć w cnc-beton poleceniem python calc/prowadniki.py. Wyniki zawiera docs/21_prowadniki.md.
