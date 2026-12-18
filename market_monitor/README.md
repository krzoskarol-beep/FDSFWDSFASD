# market_monitor — system tradingowy GPW + USA (tryb papierowy)

System bada strategie na prawdziwych notowaniach. Handluje wyłącznie tymi, które przeszły bramkę walidacji
na danych spoza próby (walk-forward, po kosztach).

**Zasada nadrzędna: ochrona kapitału > zysk.** System ma prawo i obowiązek powiedzieć „nie handluj”.
Strategia bez dopuszczenia przez bramkę nie generuje żadnego zlecenia. Dotyczy to ORB, swing, portfela
prognoz i portfeli badanych strategii.

## Kopiowanie publicznych raportów o akcjach USA

`Monitor.cmd --stocks` lub `python -m market_monitor.stock_copy` z katalogu głównego po instalacji
`market_monitor/requirements.txt`. Pierwsze uruchomienie pobiera skorygowane notowania dzienne Yahoo Finance
dla SPY i 153 pozostałych symboli. Może potrwać kilka minut. Ponowienie wykorzystuje pobrane już serie.
`python -m market_monitor.stock_copy --offline` przelicza badanie z zapisanych cen.
Otwórz `paper-trading/stock-copy/panel.html`. Rozwinięcie wiersza pokazuje m.in. dokument zgłoszenia,
dzień wejścia, wyjście i wynik. Szczegóły i dzienne wyceny są w `report.json` w tym samym folderze.
Lokalna pamięć cen, dziennik transakcji i raport pozostają poza Git.

To zamknięte badanie historyczne, według stanu na 30 września 2026 r. To ostatni wspólny
koniec kwartału w pobranych zestawach, w tym Form 4. Wynik nie przechodzi do strategii produkcyjnych.
Program nie kupuje instrumentów, nie pobiera pozycji brokera i nie prowadzi ciągłego monitoringu.
Pozostawia bez zmian istniejące badanie v6 Berkshire z innymi założeniami.

### Interpretacja i odtworzenie

- Dwa zachodzące na siebie okresy, 5 i 10 lat. Osobne 10 000 USD, udziały ułamkowe, gotówka
  bez oprocentowania, bez podatku i dźwigni. Wykonanie na zamknięciu kolejnej sesji po dacie
  dostępności. Koszt 0,15% na każdą stronę łącznie z umownym poślizgiem. Drugi scenariusz
  przesuwa sygnały o 5 sesji i podwaja koszt. Punkt odniesienia to SPY kupiony i sprzedany
  raz w bazowych kosztach. Ostatnia sesja zamyka wszystkie pozycje. Uwzględniamy przeliczenia
  splitów i dywidend przez dostawcę. Korekty historii przez źródło mogą zmienić wynik.
- [SEC 13F](https://www.sec.gov/data-research/sec-markets-data/form-13f-data-sets) od III kw. 2016.
  W `SUBMISSION.tsv` pierwotne 13F-HR do 30.09.2026, połączone po numerze zgłoszenia z INFOTABLE.
  CIK 1067983, 1649339, 1040273, 1061768, 1536411, 1656456 i 1336528.
  W sierpniu 2026 dla Pershing Square użyto 2026053 zgodnie z 13F-NT 0001172661-26-003777.
  Agregacja VALUE w obrębie zgłoszenia po CUSIP dla SH bez PUT/CALL. Trzy największe pozycje
  według wartości (w tym ETF i ADR), remis rozstrzyga CUSIP. Równe części po 1/3, pozostałość
  w gotówce. Na początku okresu kupujemy skład znany przed startem. Co raport pełna sprzedaż
  i odkup, także dla pokrywających się pozycji. Po ponad 120 dniach bez aktualizacji wyjście.
  13F nie ujawnia całej strategii. Dokumenty mogą pomijać pozycje objęte poufnością.
- [SEC Form 4](https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets)
  od III kw. 2016 do III kw. 2026. Pierwotne formularze 4. NONDERIV_TRANS z kodem P, nabycie A,
  opis zawiera Common, Ordinary lub Class A/B, cena razy ilość co najmniej 10 tys. USD na wiersz.
  Grupa CEO to tytuł CEO lub Chief Executive w REPORTINGOWNER. Pozostałe zgłoszenia z członkiem
  rady w polu relacji trafiają do grupy Dyrektorzy. Mogą obejmować transakcje prywatne.
  Jedno zdarzenie na formularz, najpóźniejsza data zakupu jako data źródłowa.
- [Izba Reprezentantów](https://disclosures-clerk.house.gov/FinancialDisclosure) według rocznych
  indeksów 2016–2026, FilingType P, dla Pelosi, Gottheimera i Greene. Uwzględniono jednoznacznie
  odczytane pozycje P z symbolem i kodem ST, w tym małżonka i wykonania opcji. Bez samych opcji.
  Dziesięć starszych skanów Gottheimera z 2017–2018 pominięto. Do dnia złożenia dodano 30 dni
  kalendarzowych, ponieważ indeks nie zawiera dnia publikacji pliku. Jest to bufor modelu.
  Brakujące transakcje i lata sprzed mandatu obniżają czas ekspozycji.
- Wspólna lista 57 symboli dla zakupów z Form 4 i Izby, wybrana z perspektywy końca okresu,
  obciążona błędem przeżywalności (FB oznaczono jako META).
  AAPL ABT ADBE AMD AMZN AVGO AXP BA BABA BAC C CAT CMCSA COST CRM CSCO CVX DIS GE GOOG GOOGL
  GS HD IBM INTC JNJ JPM KO LLY MA MCD META MMM MRK MSFT MU NFLX NKE NVDA ORCL PANW PEP PFE PG
  PYPL QCOM RTX SBUX T TRV TSLA UNH V VZ WFC WMT XOM.
  Maks. pięć pozycji po 20% kapitału w dniu wejścia, jedna na symbol, najwyżej do dostępnej gotówki.
  Wyjście po 63 sesjach. Powtórki tego samego dnia łączymy. Przy remisie kolejność alfabetyczna.
  Nie śledzimy zgłoszonych sprzedaży ani rzeczywistej wielkości pozycji osoby.
- Wejściowe tabele `market_monitor/data/copy_*.csv` zawierają 276 raportów 13F, 482 obserwacje Form 4
  i 525 zakupów z PTR po odfiltrowaniu i deduplikacji. Są to zestawienia wybranych faktów z dokumentów,
  bez adresów domowych i skanów. W 13F znak zapytania przed CUSIP oznacza brak wiarygodnego mapowania
  lub ceny, także dla wycofanych spółek. Udział pozostaje w gotówce, co może zawyżać lub zaniżać wynik.
  Brak wyceny już rozpoznanej pozycji przerywa obliczenia. Nie zastępujemy brakujących akcji kolejnymi.
- Własny zestaw w tym samym formacie można podać przez `--data KATALOG --end RRRR-MM-DD`.
  Uwzględnij w nim historię dziesięciu lat i ostatni znany skład przed początkiem badania.
  Zakres raportów nie aktualizuje się sam. Dane rozliczane są według dnia złożenia lub buforu,
  nigdy według wcześniejszego dnia transakcji. Dobór po fakcie i wielokrotne porównania oznaczają,
  że sam ranking nie potwierdza przyszłej przewagi.

## Krypto LONG i SHORT na wirtualnych 10 000 USD

Na Windows polecenie `Monitor.cmd --perps` tworzy badanie oraz otwiera raport. Pierwszy skan
może potrwać kilkadziesiąt minut. Wznowienie korzysta z zapisanych odpowiedzi. Polecenie
`Monitor.cmd --perps-stream` dodatkowo śledzi wybrane adresy, dopóki działa proces.
W katalogu `paper-trading/crypto-copy/perps/perps-v1/` otwórz `panel.html` dla historii
lub `stream.html` dla bieżącej sesji. Ctrl+C kończy pracę. Każde uruchomienie obserwacji
zaczyna nową sesję i zapisuje oddzielny plik JSON. Program nie wymaga konta ani kluczy.

Po zainstalowaniu zależności z `market_monitor/requirements.txt` możesz też użyć Pythona.

```bash
python -m market_monitor.crypto_study --study proba1 --limit 300
python -m market_monitor.crypto_study --study proba1 --offline
python -m market_monitor.crypto_study --study proba1 --stream
```

- Nowa nazwa tworzy nową próbę. Istniejąca zachowuje daty, próbkę i wybór liderów.
  Parametr limit określa liczbę badanych adresów od 10 do 1000 przy tworzeniu próby.
  Pliki w tym katalogu są lokalne. Aktywny STOP blokuje pobieranie i obserwację.
- Z bieżącej listy Hyperliquid wybieramy obrót miesięczny co najmniej 50 tys. USD,
  równy 20–100 razy wartości konta (przyjmujemy minimum 1000 USD w mianowniku).
  Porządek próby wyznacza SHA-256 adresu. Bieżący skład listy i filtr aktywności wprowadzają
  obciążenie doboru po fakcie. To badanie historyczne z wydzielonym okresem oceny.
- Pierwsze 20 dni służy do rankingu na podstawie wyników symulowanych kopii.
  Kwalifikacja wymaga co najmniej dwóch zyskownych transakcji i zysku netto bez najlepszej.
  Wynik punktowy to zwrot po odjęciu najlepszej transakcji razy udział wygranych,
  podzielony przez sumę maksymalnego obsunięcia i 1 punktu procentowego.
  Raport zawiera do 100 adresów, w tym wyraźnie oznaczone zakwalifikowane.
  Grupa do 10 adresów jest zapisywana przed pobraniem osobnego okna testowego.
- Kolejne 10 dni rozpoczynamy z gotówką, bez wcześniejszych pozycji. Śledzimy wyłącznie
  zmianę kierunku na BTC, ETH, SOL. Lider i wariant zgodności co najmniej 5 adresów
  angażują po 2000 USD na instrument. Remis lub zanik wymaganej większości zamyka pozycję.
  Top 10 ma 200 USD na adres i instrument. Wolne miejsca oznaczają gotówkę.
  Warianty mają osobne salda, bez dopłat i kopiowania dźwigni.
- Dane z publicznego /info wykorzystują agregację częściowych wykonań. Odrzucamy
  nieciągłe historie i odpowiedzi z limitem 2000 w rankingu. W teście dzielimy
  przepełnione okna na krótsze przedziały. Starszych wykonań może brakować mimo tych kontroli.
- Cena wejścia lub wyjścia to otwarcie pierwszej świecy 15-minutowej po minimum minucie.
  Zmiany w obrębie jednego przedziału są łączone. Pozycje końcowe są rozliczane po ostatnim
  zamknięciu. Prowizja wynosi 0,045%, poślizg 0,05% na stronę. W trudniejszym wariancie
  dodajemy 15 minut i podwajamy poślizg. Finansowanie liczymy co godzinę przed nowymi
  wejściami z wykorzystaniem historycznej stawki i ceny z otwarcia zamiast ceny wyroczni.
  Bez podatków, likwidacji i podziału zysków. 1 USDC odpowiada 1 USD.
- WebSocket subskrybuje wyłącznie stan pozycji i najlepsze ceny kupna i sprzedaży.
  Pierwszy odczyt to punkt odniesienia. Symulacja czeka co najmniej 2 sekundy od odebrania
  zmiany i na kolejną świeżą cenę środkową. To minimalne opóźnienie, nie gwarancja.
  Po przerwie program wycofuje oczekujące zdarzenia, zamyka kopie po powrocie pełnego zestawu
  cen i odbudowuje punkt odniesienia. Godzinny funding szacujemy przy użyciu cen środkowych.
  Przy braku stawki sesja zostaje przerwana. Poprzednie sesje pozostają w dziennikach JSON.
  Po zatrzymaniu panel pokazuje ostatnią wycenę. Odczyt co kilka sekund może pominąć krótkie pozycje.

## Kopiowanie portfeli BTC, ETH i SOL w symulacji

Z katalogu głównego uruchom na Windows `Monitor.cmd --crypto` lub użyj Pythona 3.12–3.13.
To odrębne badanie. Nie wymaga konta, klucza, podłączania portfela ani instalowania zależności.

```bash
python -m market_monitor.crypto_copy
python -m market_monitor.crypto_copy --watch
python -m market_monitor.crypto_copy --offline
```

Pierwsze polecenie pobiera ranking, odtwarza 30 dni historii i zapisuje pierwszy pomiar.
Drugie kontynuuje obserwację co 15 minut, dopóki działa proces. Ctrl+C kończy pracę.
Trzecie odtwarza raport z lokalnej bazy bez połączeń z siecią. Otwórz w przeglądarce
`paper-trading/crypto-copy/start/panel.html` i odśwież po kolejnych pomiarach.
Obok są `report.json` i `research.sqlite`. Ten katalog jest pomijany przez Git.
Przy aktywnym STOP monitora działa tylko odczyt offline.

Każde badanie ma stały skład i historię. Do nowej próby użyj np.
`python -m market_monitor.crypto_copy --study proba2 --days 14 --limit 20`.
Zakres to 1–45 dni i 1–40 adresów, domyślnie 30 dni i 32 adresy. Parametry te działają przy tworzeniu badania.
Opcjonalnie zamiast rankingu podaj do 10 razy `--wallet` z publicznym adresem 0x i 40 cyframi hex.
Adresy są przekazywane do publicznego interfejsu odczytu. Nigdy nie wpisuj klucza prywatnego.
Przy wznowieniu podaj tę samą nazwę badania. Jeśli brak kandydatów, sprawdź wykluczenia w raporcie.

### Jak czytać wyniki

- [Ranking Hyperliquid](https://stats-data.hyperliquid.xyz/Mainnet/leaderboard) służy do wstępnego wyboru.
  Próg to 10 tys. USD wartości konta, dodatni zysk tygodniowy, miesięczny i od początku,
  dodatni obrót w tygodniu oraz miesięczny obrót do 30-krotności wartości konta.
  Zwroty za tydzień i miesiąc muszą należeć do (0%, 100%]. Sortowanie malejąco po mniejszej
  z dwóch wartości, czterokrotności zwrotu tygodniowego i zwrotu miesięcznego.
  Ranking to bieżący, nieudokumentowany plik. Historyczny dobór zwycięzców zawyża ocenę strategii.
- [Publiczne /info](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/info-endpoint)
  wymaga HTTP POST także dla odczytu. Moduł dopuszcza historię wykonań, świece, stawki finansowania,
  bieżące pozycje i ceny środkowe. Wyklucza odpowiedzi z limitem 2000 wykonań
  i wykryte luki pozycji. Źródło udostępnia do 10 tys. ostatnich wykonań, więc nie można
  zagwarantować pełnej historii. Brak świec zatrzymuje badanie.
- Każdy portfel ma osobne 100 USD. Symulacja bierze pierwsze przejście do pozycji długiej
  i sprzedaje po jej zamknięciu lub zmianie kierunku. Ignoruje dokładanie, częściowe wyjścia
  i krótkie pozycje. Używa cen kontraktów jako przybliżenia, bez dźwigni, finansowania
  i podatków. Maksymalnie po 20 USD na instrument przy wejściu. Model zakłada 0,1% prowizji
  i 0,1% poślizgu w każdą stronę oraz 10% od zysku na każdej zyskownej transakcji.
  To scenariusz kosztów przyjęty do badania, nie cennik giełdy.
- W historii cena pochodzi z pierwszego otwarcia świecy 15 min co najmniej minutę po sygnale.
  Zmiany przypadające na jedno otwarcie są łączone. Wyłącznie zamknięte świece.
  Otwarte pozycje są wyceniane bez przyszłych kosztów zamknięcia.
- Do obserwacji przechodzi do pięciu aktywnych portfeli według liczby zamknięć, potem wyniku.
  Dla własnej listy przechodzą wszystkie adresy bez błędu historii. Pierwsza próbka ustala stan.
  Kolejne porównują pozycje z poprzednim pomiarem i pobierają cenę środkową po odczycie pozycji.
  Pomijają zmiany między pomiarami. Po przerwie ponad 30 minut nie ma nowych wejść w pierwszej
  próbce, ale program może odnotować zamknięcie. Brak odczytu nie oznacza sprzedaży.
  Obsunięcie mierzone na próbkach może pomijać głębsze spadki. Wynik obserwacji jest
  osobny od historii. Żaden wynik nie dopuszcza strategii do handlu ani nie zmienia portfeli USA.

## Szybki start monitora USA

Monitor symuluje zamrożoną strategię na kolejnych zamkniętych sesjach USA. Wszystkie pozycje,
wykonania i salda są papierowe. Program nie łączy się z brokerem.

1. Na Windows zainstaluj Python 3.13 z programem uruchamiającym `py`. Rozpakuj cały pakiet
   `Monitor-Windows` do własnego katalogu z prawem zapisu.
2. Kliknij `Monitor.cmd`. Pierwsza instalacja i pobranie historii ponad 500 symboli wymagają
   internetu i mogą potrwać kilkadziesiąt minut. Przy limicie Yahoo uruchom później ponownie
   z tego samego katalogu. Program wykorzysta już pobrane notowania.
3. Otworzy się [panel lokalny](http://127.0.0.1:8765/). Jedno uruchomienie przelicza jedną aktualizację.
   Panel odczytuje stan co 30 sekund. Po zakończeniu aktualizacji zamknij serwer przez Ctrl+C.
   Uruchamiaj ponownie po kolejnych sesjach. Przerwanie w trakcie pracy przez Ctrl+C zakłada blokadę STOP.
4. Na telefon przenieś sam plik `paper-trading/forward/panel.html` i otwórz go w przeglądarce.
   Pokazuje ostatni zapis, bez połączenia z komputerem. Raport zawiera historię symulacji.
   Ranking badań jest dostępny po przeprowadzeniu badań w lokalnej bazie.

Na innych systemach użyj środowiska Python 3.13 i poleceń z głównego katalogu projektu.

```bash
python -m pip install -r market_monitor/requirements.txt
python -m market_monitor.monitor --serve
```

Do jednorazowego uruchomienia bez serwera służy `python -m market_monitor.monitor`.
Opcja `--offline` używa lokalnej historii i wyłącza wysyłkę. Opcja `--scheduled` pomija dni
bez nowej zamkniętej sesji. Opcja `--notify` włącza skonfigurowane alerty Telegram i e-mail.
Domyślnie wysyłka jest wyłączona. Nie zapisuj kluczy ani haseł w repozytorium.

### Kontrola i odzyskiwanie

- Sprawdź datę sesji, pokrycie oraz zgodność archiwum. Monitor uwzględnia święta i skrócone
  sesje XNYS oraz czeka 15 minut od zamknięcia. Każda sesja wymaga SPY, USD/PLN i danych
  przynajmniej 90% symboli z aktualnej listy źródłowej. Przy pierwszym pobraniu odrzuca listy
  poniżej 450 symboli. Data ostatniej zmiany składu nie gwarantuje aktualności źródła.
- W razie błędu otwórz panel i sprawdź komunikat. Ostatni poprawny stan może być historyczny.
  Opcjonalna zmienna `FORWARD_QUOTES_DIR` wskazuje katalog z pełnymi seriami zapasowymi,
  np. `SPY.csv` z kolumnami `date,open,high,low,close,adj_close,volume,split` w kolejności dat.
  Monitor sprawdza poprawność serii i zgodność cen z wcześniejszymi notowaniami.
- `Stop-monitor.cmd` lub `python -m market_monitor.forward stop` blokuje lokalne aktualizacje.
  STOP nie zamyka pozycji ani nie zatrzymuje osobnego zadania GitHub Actions. Nie ma automatycznego wznowienia.
- Po zakończeniu pracy skopiuj katalog `paper-trading/forward` na osobny nośnik.
  Po utracie baz przywróć `obserwacje.jsonl` z kopii i uruchom `python -m market_monitor.forward recover`.
  Sprawdź wynik przez `python -m market_monitor.forward status`. Odtworzenie zachowuje blokady.
- `python -m market_monitor.reconcile --export executions.csv` zapisuje wykonania.
  `python -m market_monitor.reconcile --compare demo.csv` sprawdza niezależny plik o tym samym
  układzie i identyfikatorach. Pusta historia nie potwierdza zgodności z rachunkiem demo.

Dla osobnych portfeli strategii dziennych na tym samym rynku obowiązuje wspólny limit planowanego
ryzyka 2,5% kapitału. Kolejne wejście blokuje też korelacja co najmniej 0,85 z 60 wcześniejszych
stóp zwrotu lub brak danych do porównania. Zamrożony test forward zachowuje własne parametry
opisane w [instrukcji próby](../paper-trading/forward-test.md).

## Stan na 7.12.2026

Żadna strategia nie przeszła bramki, więc system nie składa zleceń. Szczegóły są w
[`paper-trading/badanie-strategii.md`](../paper-trading/badanie-strategii.md) i w sekcji „Wyniki” niżej.

## Architektura

| Moduł | Rola |
|---|---|
| `config.py` | **jedyny plik konfiguracji**: koszty, minimalny stop, próg 0,8 R, ryzyko, limity, bramka, tryby (`rules.py` to alias) |
| `datastore.py` | dane: Yahoo (główne źródło) + Stooq (zapas), pamięć SQLite `store/cache.db` (poza repo), kontrola jakości, sektory |
| `universe.py` | historyczny skład S&P 500 (bez skrzywienia przetrwania, na ile pozwalają dane) |
| `strategies.py` | 4 strategie generujące kandydatów bez zaglądania w przyszłość |
| `research.py` | portfel z kosztami, metryki, Monte Carlo, walk-forward, bramka, zapis w bazie, raport markdown |
| `risk.py` | ryzyko 0,5–1% kapitału, limity dzienny i tygodniowy, maks. pozycji, limit sektora, wyłącznik |
| `paper.py` | portfel strategii dopuszczonych: ten sam kod co w badaniu, na żywych danych; dziennik psychologiczny |
| `modes.py` | tryb paper/live, ręczne potwierdzanie zleceń, `.env`, maskowanie sekretów w logach |
| `alerts.py` | alerty Telegram i e-mail (z `.env`), każdy alert zapisany w bazie |
| `daily.py` | cykl dnia (przed sesją, w trakcie, po sesji), raport dnia i tygodnia |
| `market.db` (`store/`) | baza handlu: zlecenia, transakcje, kapitał, badania, alerty, dziennik (w repozytorium) |

Starsze moduły nadal działają, ale nowe zlecenia blokuje im bramka:
- ORB na świecach 5-minutowych: `strategy.py`, `broker.py`, `filters.py`, `backtest.py`;
- swing: `swing.py`, `swing_live.py`;
- prognozy: `predict.py`, `forecast.py`;
- uczenie: `learn.py`.

## Najważniejsze polecenia

Wszystkie polecenia uruchamia się z katalogu repozytorium jako `python -m market_monitor <polecenie>`.

| Polecenie | Co robi |
|---|---|
| `dane [--sp500] [--bez-intraday] [--pokrycie]` | aktualizacja świec dziennych (od 2000 r.), godzinowych (ok. 730 dni) i 5-minutowych (ok. 60 dni), raport jakości danych |
| `badanie [--strategie …] [--rynki US GPW]` | walk-forward wszystkich strategii, bramka, zapis w bazie i w `paper-trading/badanie-strategii.md` |
| `badanie-kontrole` | kontrola obsunięcia trendu USA i siatka prowizji GPW; raport `paper-trading/kontrola-obsuniecia.md`; nie włącza handlu |
| `badanie-nowe-strategie` | tarcza DD (heat/krzywa/pauza) + ETF (GEM/GTAA/MR/GPW); raport `paper-trading/raport-nowe-strategie.md`; nie luzuje bramki |
| `forward-run` / `python -m market_monitor.forward run` | test forward zamrożonej strategii v1 (papier, tylko po `freeze_date`) |
| `forward-weekly` | raport tygodniowy forward vs badanie i vs SPY (PL) |
| `cykl` | cykl dnia: portfele strategii dopuszczonych, limity, wyłącznik, alerty, raporty |
| `portfel` | stan zleceń i transakcji |
| `tryb STRATEGIA RYNEK [paper\|live]` | podgląd warunków trybu live albo zmiana trybu (live tylko po spełnieniu warunków) |
| `potwierdz ID` / `odrzuc ID` | ręczne potwierdzenie albo odrzucenie zlecenia live |
| `dziennik ID --zasady tak\|nie --emocja … --blad …` | wpis w dzienniku psychologicznym transakcji |

## Zasady w kodzie (etap 1)

- **Minimalna odległość stopu:** USA 0,4%, GPW 2% (`MIN_STOP_PCT`).
- **Próg 0,8 R netto przy 1R.** Plan jest odrzucany, gdy zysk netto przy wyjściu całością na 1R jest mniejszy niż 0,8 ryzyka netto. Do zysku i ryzyka wliczane są prowizja i poślizg obu stron.
- **Stop po pierwszym celu** nigdy nie jest wyżej niż cena sprzedaży połowy pozycji. W przeciwnym razie zostaje na cenie wejścia.
- **Filtr wyników spółek:**
  - zawsze blokowany jest dzień sesyjny przed publikacją;
  - raport po sesji (albo o nieznanej porze) blokuje także dzień publikacji;
  - raport przed sesją nie blokuje dnia luki.
- **Brak danych oznacza brak handlu.** Dotyczy złej świecy, dziury, podejrzenia splitu, nieświeżych danych i braku kursu USD/PLN.

## Dane (etap 2)

- **Źródła.** Głównym źródłem jest Yahoo, zapasowym Stooq. Jedna spółka ma jedno źródło w całej serii; nie sklejamy danych z różnych źródeł. Stooq zwraca obecnie stronę weryfikacji JavaScript zamiast danych. System wykrywa ją jako błąd danych i jej nie obchodzi.
- **Aktualizacja** jest przyrostowa, z zakładką 10 dni. Gdy na zakładce zmieni się współczynnik korekty (dywidenda albo split) lub surowa cena, cała seria jest pobierana od nowa.
- **Splity.** Yahoo podaje ceny skorygowane o splity. Koszty liczone od akcji (poślizg 0,02 USD) idą od ceny, po której wtedy naprawdę handlowano. Służy do tego kolumna `scale`.
- **Kontrola jakości:**
  - złe świece;
  - duplikaty;
  - dziury względem kalendarza rynku;
  - skoki ceny wskazujące na niezaksięgowany split;
  - zerowy wolumen;
  - dziury w świecach intraday.
- **Zmienione tickery w Yahoo:** SPL.WA to teraz EBP.WA (Erste Bank Polska), a CCC.WA to MDV.WA (Modivo).

## Badanie strategii (etap 3)

**Strategie:**
1. **Trend + wybicie z bazy (SEPA).** Pełny szablon trendu, zamknięcie nad szczytem z 20 albo 50 sesji przy wolumenie co najmniej 1,3× średniej. Stop na k×ATR, wyjście po zamknięciu pod SMA(20 albo 50), najwyżej 120 sesji.
2. **Powrót do średniej.** RSI(2) poniżej progu przy cenie nad SMA200. Wyjście po zamknięciu nad SMA5 albo po 5–10 sesjach. Stop na k×ATR.
3. **Swing 2–10 dni.** Cofnięcie w trendzie (SMA50 nad SMA200, SMA200 rośnie), potem kupno stop nad szczytem dnia sygnału. Cel w R, najwyżej 10 sesji.
4. **ORB.** Przełamanie zakresu pierwszej godziny na świecach 60-minutowych (ok. 2 lata danych), wyjście najpóźniej na koniec sesji.

**Uczciwość symulacji:**
- Decyzja zapada na zamknięciu, wejście najwcześniej na następnej sesji.
- Stop jest sprawdzany przed celem w tej samej świecy. Przy luce przez stop wyjście następuje po cenie otwarcia.
- Test sprawdza, że dopisanie przyszłych danych nie zmienia transakcji zamkniętych wcześniej.

**Koszty:**
- GPW: 0,39% wartości transakcji, minimum 5 zł, w każdą stronę.
- USA: 0,1% wartości plus 0,02 USD na akcję, w każdą stronę.
- Wynik liczony w PLN po kursie z dnia transakcji.

**Portfel:**
- kapitał 10 000 zł na strategię i rynek;
- ryzyko na transakcję: USA 0,75%, GPW 1% (minimalna prowizja; uzasadnienie w `config.py`);
- najwyżej 5 pozycji;
- każde wejście musi przejść próg 0,8 R netto.

**Walk-forward:**
- Dla strategii dziennych: optymalizacja na 36 miesiącach, sprawdzian na kolejnych 12, okno przesuwane co rok. Sprawdzian obejmuje lata 2011–2026.
- Dla ORB: optymalizacja na 6 miesiącach, sprawdzian na 3.
- Parametry wybierane są tylko z transakcji zamkniętych przed końcem okna optymalizacji.
- Okno, w którym najlepszy parametr nie ma dodatniego wyniku, nie handluje.

**Skrzywienie przetrwania:**
- USA: historyczny skład S&P 500. Yahoo ma notowania 665 z 900 spółek, które należały do indeksu od 2008 roku; brakujące są raportowane.
- GPW: bieżąca lista spółek, więc wyniki są zawyżone. Raport zawiera jawne porównanie z kupieniem i trzymaniem po równo tego samego koszyka.

**Raport** dla każdej strategii i rynku zawiera:
- liczbę transakcji i trafność;
- średnie R i expectancy w R i w zł;
- profit factor;
- maksymalne obsunięcie i Sharpe;
- najdłuższą serię strat i wynik po kosztach;
- Monte Carlo obsunięcia (percentyle 5, 50 i 95);
- porównanie z indeksem i z równą wagą uniwersum.

**Bramka.** Strategia jest dopuszczona tylko wtedy, gdy na sprawdzianie spełnia wszystkie warunki:
- co najmniej 100 transakcji;
- profit factor co najmniej 1,3;
- expectancy powyżej 0 po kosztach;
- maksymalne obsunięcie najwyżej 15% (ten sam próg co wyłącznik).

W przeciwnym razie strategia jest odrzucona z podanym powodem.

Każde okno sprawdzianu zapisuje własne metryki testowe (transakcje, profit factor, expectancy w R, obsunięcie, zwrot) w `research_results.windows` i w tabeli raportu. To osobna symulacja roku od kapitału startowego. Bramka dalej patrzy na jedną zszytą krzywą.

**Kontrola obsunięcia (trend SEPA, USA).** `badanie-kontrole` sprawdza, osobno i w kombinacjach, filtr reżimu (SMA200 lub Weinstein stage 2 na SPY), ryzyko ATR, pauzę po seriach strat, szablon 8/8 z RS vs SPY, limity pozycji. Parametry i wariant wybierane tylko na oknie uczącym. Progi bramki bez zmian. Szczegóły: [`paper-trading/kontrola-obsuniecia.md`](../paper-trading/kontrola-obsuniecia.md) oraz porównanie z otwartymi repo: [`paper-trading/raport-podobne-repo.md`](../paper-trading/raport-podobne-repo.md). Atrybucje: [`THIRD_PARTY.md`](THIRD_PARTY.md).

**Tarcza DD i nowe strategie.** `badanie-nowe-strategie` dokłada heat portfela, filtr krzywej kapitału, limit sektora (diagnostycznie) oraz rodziny ETF: dual momentum GEM (Antonacci), GTAA Faber, mean reversion na SPY/QQQ/IWM, core+satellite, rotację ETF GPW. Raport: [`paper-trading/raport-nowe-strategie.md`](../paper-trading/raport-nowe-strategie.md). Bramka bez zmian; handel nie włącza się automatycznie.

**Test forward (v1).** Zamrożony wariant „pauza + 0,5%” w [`paper-trading/frozen/strategia-v1.yaml`](../paper-trading/frozen/strategia-v1.yaml). Uruchomienie: `python -m market_monitor.forward run` / `weekly`. Opis dla Karola: [`paper-trading/forward-test.md`](../paper-trading/forward-test.md). Tylko papier, tylko sesje po `freeze_date`.

**GPW.** Od 2020-03-20 badanie używa składu WIG20 point-in-time (`data/wig20.csv`). Przy 10 000 zł trend ma zwykle 0 transakcji (minimum 5 zł + próg 0,8 R). Pierwsze transakcje przy braku progu wartości pojawiają się od ok. 12 000 zł. Poza horyzontem WIG20 i spółki spoza indeksu nadal mają ostrzeżenie o skrzywieniu przetrwania.

## Ryzyko i tryby (etapy 4–5)

**Limity** (wszystkie w `config.py`):
- ryzyko na transakcję 0,5–1% kapitału;
- dzienny limit straty 2%;
- tygodniowy limit straty 4%;
- najwyżej 5 pozycji;
- najwyżej 2 pozycje w jednym sektorze.

**Wyłącznik.** Po przekroczeniu obsunięcia 15% system blokuje nowe wejścia i sam przełącza tryb live na papierowy.

**Tryb paper** jest domyślny i symuluje pełny handel na żywych danych.

**Tryb live** jest możliwy dla danej pary strategia–rynek tylko wtedy, gdy:
1. strategia jest dopuszczona przez bramkę;
2. ma co najmniej 30 dni handlu papierowego;
3. średnie R w papierze nie odbiega od wyniku sprawdzianu o więcej niż 0,30 R (przy co najmniej 10 transakcjach);
4. wyłącznik nie jest aktywny.

Nawet wtedy każde zlecenie ma status „do potwierdzenia”. Dopiero `potwierdz ID` tworzy bilet do ręcznego wprowadzenia u brokera. System nie łączy się z żadnym brokerem.

**Klucze** trzymaj tylko w `.env`. Plik jest w `.gitignore`, a filtr logów maskuje sekrety.

## Codzienna praca (etap 6)

Harmonogram w dni robocze (czas polski) uruchamia `dane` oraz `cykl`:
- 8:37: przed sesją GPW, skan i plan;
- 12:37 i 14:37: monitoring oraz przygotowanie przed sesją USA;
- 17:37: po sesji GPW;
- 22:37: po sesji USA, rozliczenie, dziennik i raport dnia (`paper-trading/dzienne/`).

W niedzielę o 18:43 harmonogram uruchamia `dane`, `badanie` i `cykl`. Powstaje raport tygodniowy (`paper-trading/tydzien-*.md`).

**Alerty** wysyłane przez `.env`:
- Telegram: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`;
- e-mail: `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `ALERT_EMAIL_TO`.

Alerty dotyczą sygnału, wejścia, stopu, celu, wyjścia, przekroczenia limitu i błędu danych. Bez skonfigurowanego kanału alert trafia tylko do tabeli `alerts`. W obecnym środowisku chmurowym adres api.telegram.org jest zablokowany w sieci.

**Dziennik psychologiczny.** Każda transakcja ma pola:
- zasady przestrzegane: tak albo nie;
- emocja;
- błąd.

Statystyki są liczone osobno dla zasad przestrzeganych i złamanych.

## Wyniki badania (sprawdzian 2011–2026, po kosztach, 7.12.2026)

| Strategia | Rynek | Transakcje | Expectancy | PF | Maks. DD | Bramka |
|---|---|---:|---:|---:|---:|---|
| Trend + wybicie (SEPA) | USA | 590 | +0,224 R | 1,34 | 25,1% | odrzucona (obsunięcie) |
| Powrót do średniej | USA | 1329 | −0,030 R | 0,81 | 32,4% | odrzucona |
| Swing 2–10 dni | USA | 1091 | −0,052 R | 0,85 | 37,0% | odrzucona |
| ORB 60 min | USA | 0 | — | — | — | odrzucona (brak przewagi w każdym oknie optymalizacji) |
| wszystkie | GPW, 10 000 zł | 0 | — | — | — | odrzucone: próg 0,8 R przy minimalnej prowizji 5 zł |

**Trend w USA.** Wynik +5,0% rocznie przy obsunięciu 25%. Kupienie i trzymanie SPY w PLN dało w tym samym czasie +15,7% rocznie przy obsunięciu 29,7%.

**GPW przy 30 000 zł.** To analiza wrażliwości, a nie decyzja bramki. Trend dał +0,418 R i profit factor 2,16, ale tylko na bieżącej liście 29 spółek. Kupienie i trzymanie tych samych spółek po równo dało ok. 20% rocznie. Wynik jest skażony skrzywieniem przetrwania i nie dowodzi przewagi.

## Instalacja i testy

```bash
pip install -r market_monitor/requirements.txt
python -m pytest -q market_monitor/tests      # bez sieci, na danych testowych
```

Testy są jednostkowe i integracyjne, wszystkie bez sieci: źródła danych, Telegram i SMTP są podstawiane w testach.
GitHub Actions uruchamia je przy każdym pushu (`.github/workflows/market-monitor.yml`).


## Panel kontrolny i audyt operacyjny

```bash
python -m market_monitor.control_center                     # http://127.0.0.1:8765, tylko odczyt
python -m market_monitor.audit_ledger paper-trading/forward/obserwacje.jsonl   # weryfikacja archiwum
python -m pytest market_monitor/tests -q
```

Panel działa tylko lokalnie (127.0.0.1:8765). Pokazuje stan forward i integralność dziennika obserwacji. Nie jest
terminalem brokerskim i nie ma żadnych akcji zapisu.

Dziennik obserwacji ma dwie części:
- roboczą bazę `paper-trading/forward/observations.sqlite`, poza repozytorium (`.gitignore`, razem z `-wal` i `-shm`);
- niezależne archiwum `paper-trading/forward/obserwacje.jsonl`, w repozytorium, z łańcuchem skrótów SHA-256.

Archiwum jest dopisywane przyrostowo przy każdym przebiegu forward. Gdy bazy brak, zostaje z niego odtworzona.
Rozbieżność baza ↔ archiwum zatrzymuje przebieg. GitHub Actions używa osobnego strumienia
(`FORWARD_AUDIT_STREAM=ci` → `observations-ci.sqlite`, `obserwacje-ci.jsonl`). Przed kolejnym przebiegiem
pobiera stan i archiwum z ostatniego udanego uruchomienia na tej samej gałęzi. Jeśli artefakt wygasł, zadanie
zatrzymuje się. Osobny cache przechowuje tylko notowania i można go odbudować. Dziennik zawiera obserwacje
symulacji papierowej.

Obie komendy uruchomienia respektują STOP w stanie i ostatniej obserwacji. Odmowa zwraca kod 2.
Opcja `--bez-aktualizacji` korzysta wyłącznie z lokalnych danych. Po awarii Yahoo ponów zwykły przebieg
po ustąpieniu ograniczenia. Program zachowuje pobrane partie i sprawdza obecność notowań co najmniej 90%
obecnych członków indeksu na tej samej sesji. Starszy koniec okresu nie może zastąpić nowszego.
Raport uwzględnia obsunięcie od kapitału początkowego, również w pierwszym dniu.

Handel na żywo jest zablokowany w kodzie (`market_monitor/blokada_live.py`). `tryb … live`, `potwierdz` i `resume`
odmawiają automatom (CI, GitHub Actions, sesje Claude Code), procesom bez terminala i wpisom bez dokładnej frazy.
Szczegóły i bramki produkcyjne: [gotowość do handlu na żywo](../paper-trading/live-readiness.md).

## Uczenie równoległe: kandydat bez wpływu na SEPA

Po udanej, świeżej sesji workflow **Forward paper** uruchamia niezależny eksperyment USA.
Po zamknięciu, ale przed następnym otwarciem, trenuje model na danych dostępnych wtedy
i zapisuje po pięć wyborów modelu oraz prostego momentum ze wspólnego uniwersum.
Wybór nie jest edytowany ani odtwarzany wstecz. Obie listy podlegają tej samej
symulacji: zakup na następnym otwarciu, sprzedaż na zamknięciu 20. sesji,
równe budżety łącznie 10 000 USD, pełne akcje, koszt 0,1% + 0,02 USD za akcję
na każdą stronę. Porównanie dotyczy rankingu, nie wyniku zamrożonego SEPA.
Brak pełnych cen choćby jednej wybranej spółki nie jest ignorowany ani zastępowany
inną spółką: obie metody czekają na rozliczenie. W dniu rozliczenia można
wybrać kolejny koszyk; okresy nie nakładają się.

W artefakcie są `shadow-state.json` i `shadow-report.json` (tylko po poprawnym przebiegu).
Po 12 rozliczonych okresach model może najwyżej trafić **do ręcznej recenzji**,
jeśli jego wynik netto jest dodatni i wyższy niż momentum, wygrywa większość
okresów, a obsunięcie nie przekracza wyniku momentum ani 15%. To próg recenzji,
nie gwarancja przewagi. Wynik jest raportowany w USD i nie uwzględnia podatków,
płynności ani kosztów przewalutowania. Awaria eksperymentu nie zmienia SEPA ani
nie otwiera zleceń. Żaden wynik nie przełącza metody, trybu czy rachunku.

## Laboratorium sygnałów (papier)

Raport `signal-report.json` w artefakcie Forward paper pozwala sprawdzić hipotezy
po 1, 5 i 20 sesjach. Dziennik `signal-state.json` zapisuje źródło, datę informacji
i pierwszego zaobserwowania. Symulowana cena wejścia to otwarcie **po** pierwszej
obserwacji. Brak cen nie jest zerowym zwrotem. Raz rozliczony wynik nie jest
nadpisywany przy rewizji cen. Oprócz reakcji cen zapisujemy różnicę wobec SPY
dla hipotez kierunkowych, pomniejszoną o założenie kosztowe 0,30% obrotu w obie
strony łącznie. Obniżka rekomendacji sprawdza kierunek różnicy, nie symuluje shorta.
Raport grupuje publikacje tej samej rodziny z jednego wejścia; nie zlicza dwa razy
nakładających się okien w danej grupie. Po 20 oknach może oznaczyć kandydata do
dalszych prób, nigdy sygnał kupna. To obserwacja, nie dowód przyczynowości.

- Trend: pięć największych wybić z maksimum poprzednich 20 sesji spośród członków S&P 500 z danymi.
- Rekomendacje i insiderzy: istniejące dane Yahoo, odświeżanie rotacyjne po najwyżej sześć spółek
  na sesję, nie cały rynek codziennie. Data transakcji insidera nie jest datą publikacji.
- Wieloryby: wyłącznie już dostępne migawki SEC 13F. Zmiana liczby akcji jest kontekstem,
  nie wykrytym zakupem; może to być split. Do prób trafiają ujawnione duże pozycje
  z pewnym mapowaniem CUSIP. Starsze migawki nie są przedstawiane jako dzisiejsze ruchy.
  Ten etap nie odświeża SEC automatycznie.
- Polityka i makro: oficjalne RSS Białego Domu i Fed. Raport mierzy późniejszą reakcję SPY,
  bez automatycznego przypisywania kierunku lub spółki na podstawie nagłówka. Nie pobiera
  prywatnych kont ani wpisów z X/Truth Social. Awaria kanału jest jawna w raporcie.

Niezależna obserwacja; nie zmienia SEPA, rankingu produkcyjnego, trybu live ani zleceń.

### Co obserwować: raport z powodem i próbą

Po świeżej sesji `paper-advice.md` (podsumowanie GitHub Actions) i JSON
w artefakcie pokazują listę **OBSERWUJ SIŁĘ / OBSERWUJ RYZYKO SPADKU / ODPUŚĆ**.
Kandydat musi dotyczyć następnej sesji oraz mieć porównywalne obserwacje
rozliczone wcześniej: co najmniej 20 nienakładających się okien 5-sesyjnych,
mediana dodatniej przewagi po kosztach co najmniej 0,5 pkt proc. i ostrożne
minimum wiarygodności udziału dodatnich okien (dolna granica Wilsona > 50%).
Ostatnie osiem okien też musi mieć dodatnią medianę. Okna nie pokrywają się,
ale ich wyniki nie są gwarantowanie niezależne. Próg jest filtrem roboczym,
nie dowodem trwałej przewagi ani gwarantowanym zwrotem akcji. Dane niepełne,
kandydat po otwarciu oraz sprzeczne sygnały oznaczają „odpuść”.
Raport jest oddzielny od strategii SEPA i portfeli. Nigdy nie generuje zlecenia.


### Kontrakty PAPER — badanie v2

`Monitor.cmd --perps` oraz `Monitor.cmd --perps-stream` porównują sześć
wariantów na niezależnych rachunkach po 10 000 USD. Pierwsze trzy zachowują
dotychczasową kolejność. Dodatkowe Top 3 i Top 5 dzielą nominalny budżet
2 000 USD na instrument przez odpowiednio 3 i 5, Zgodność 3+ wymaga co
najmniej trzech zgodnych adresów i przewagi nad przeciwnym kierunkiem.
Niewypełnione udziały pozostają w gotówce. Każdy wariant ma maksymalny
planowany nominał 6 000 USD. Nowe wejście ma konserwatywny limit 1x
kapitału z rezerwą na koszty wyjścia; odrzucony sygnał nie jest ponawiany
do zmiany kierunku. Limit nie wymusza późniejszego delewarowania ani
nie symuluje giełdowego margin call.

Raport v2 zawiera benchmark 100% gotówki i 60% pasywnych LONG
BTC/ETH/SOL (po 2 000 USD, reszta gotówka), rozliczone w tych samych
okresach z tym samym fundingiem i kosztami. Zawiera też obrót,
szczyt ekspozycji mierzony w punktach wyceny, profit factor, prowizje,
poślizg/spread i funding również dla otwartych pozycji, wynik zamknięty,
wynik otwarty i szacowaną wartość po zamknięciu. W WebSocket używa cen
bid/ask z dodatkowym modelowanym poślizgiem; historyczny replay nadal
używa otwarcia/konca świecy 15 min jako przybliżenia. Prowizja pozostaje
założeniem 0,045% na stronę, nie potwierdzonym kosztem użytkownika.

Replay offline można przeprowadzić bez ponownego pobierania danych:
`python -m market_monitor.crypto_study --study perps-v1 --offline`.
Przy pierwszej aktualizacji ze starej wersji raporty są zachowywane jako
`v1-results.json` i `v1-panel.html`. Nowy JSON zawiera wersję schematu
i jawnie oznacza selekcję historyczną jako retrospektywną, nie point-in-time.
Nowe manifesty zapisują chwilę odczytu leaderboardu i skrót SHA-256
surowej listy w `leaderboard.json.gz`. Przy ponownym replay sprawdzamy
skrót, liczbę adresów i deterministyczny skład próbki. Starsze manifesty bez
archiwum pozostają jawnie niezweryfikowane. Zapis dzisiejszej listy nie
usuwa retrospektywnego doboru w historycznej próbie 20/10 dni.
Nie traktuj dodatkowych wariantów w tym samym 10-dniowym holdoucie jako
niezależnego dowodu strategii.

### Trwała sesja forward PAPER (v3)

WebSocket bada przyszłe sygnały na zamrożonej grupie. `--stream` przy
istniejącym checkpointcie używa zapisanego selection.json bez ponownego
historycznego rankingu. `session-state.sqlite` przechowuje wszystkie sześć
ksiąg, otwarte pozycje, transakcje, blokady ryzyka, watermark fundingu i
dziennik luk w jednej transakcji SQLite. Osobna blokada SQLite zapobiega
dwóm równoczesnym zapisom. Plik sesji JSON jest widokiem, nie źródłem stanu.
Przechowuj oba pliki SQLite oraz selection.json w katalogu badania.
Nie uruchamiaj równocześnie ponownego historycznego replay na tym katalogu.

Restart nie resetuje kapitału. Nie kopiujemy niezaobserwowanych transakcji
ani pierwszego nowego stanu adresów. Otwarte pozycje symulacyjne są utrzymywane
w checkpointcie do pierwszej świeżej wyceny, po rozliczeniu pełnych godzin
fundingu. Następnie zamykamy je przy aktualnym bid/ask i ponownie ustalamy
bazę sygnałów. Funding do 24 godzin odzyskujemy z publicznej historii stawek
oraz otwarć świec 15 min na granicach godzin; to przybliżenie ceny oracle.
Brak kompletu danych nie zmienia żadnej księgi; luka ponad 24h z otwartymi
pozycjami zatrzymuje program bez zerowania checkpointu. Nie usuwaj go,
by obejść blokadę. Stary raport v2 bez checkpointu nie wystarcza do wiarygodnej
migracji i nie jest nadpisywany; oddzielne badanie wymaga jawnie nowej nazwy
(`python -m market_monitor.crypto_study --study perps-v3 --stream`).

Panel pokazuje czas ostatniej pełnej wyceny, wznowienia, luki i wskaźnik
czasu ciągłych wycen. JSON zawiera obserwowaną krzywą co 15 minut i po
odzyskaniu połączenia, bez wypełniania przerw. Dokładność obsunięcia podczas
luki jest ograniczona. Sesja wciąż nie ma pełnej historii składu point-in-time,
modelu głębokości i częściowych wykonań, ceny oracle dla fundingu ani niezależnej
weryfikacji 30–90 dni. Transfer na żywy rachunek pozostaje poza zakresem.
Checkpoint zapisuje całą historię na dysku przy każdej pełnej wycenie;
przed długą pracą należy zweryfikować wydajność na dużych dziennikach.

Testy offline v2: `python -m unittest market_monitor.tests.test_crypto_research_v2 -v`.

Testy trwałości: `python -m unittest market_monitor.tests.test_crypto_session -v`.
