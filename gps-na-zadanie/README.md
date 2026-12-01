# GPS na żądanie (GpsNaZadanie)

Aplikacja Android (Kotlin, Jetpack Compose). Bot wysyła push FCM, a telefon potwierdza odbiór,
pobiera jedną pozycję GPS i odsyła ją przez HTTPS POST na adres bota.

- Lokalizacja jest pobierana **tylko na żądanie**. Nie ma ciągłego śledzenia ani historii tras.
- Każde pobranie pokazuje powiadomienie „Pobieram lokalizację…”, które znika po wysłaniu.
- Brak reklam, analityki i Crashlytics. Z Firebase jest tylko `firebase-messaging`.
- Ruch sieciowy idzie wyłącznie po HTTPS (`network_security_config` blokuje zwykły HTTP).

| | |
|---|---|
| Pakiet (`applicationId`) | `pl.gpsnazadanie.app` |
| minSdk / targetSdk / compileSdk | 26 / 35 / 37.2 |
| Budowanie | AGP 9.5 (wbudowany Kotlin 2.4), Gradle 9.9, JDK 17+ |
| Biblioteki | Firebase BOM + messaging, play-services-location, OkHttp 5, kotlinx-coroutines-play-services, WorkManager, security-crypto, Compose BOM |

**Co musisz zrobić ręcznie:** projekt Firebase i `google-services.json` („Konfiguracja Firebase”),
klucz konta usługi na serwerze bota („Konto serwisowe”) i opcjonalnie sekrety CI („Sekrety CI”).
Żaden z tych plików nie trafia do repozytorium.

## Jak to działa

```
bot ──push FCM (data, high): cmd=get_location, secret, request_id──▶ telefon
telefon: sprawdza cmd i klucz ──▶ POST ack ──▶ GPS (maks. 20 s) ──▶ POST location
bot (wyslij_push.py): czeka w logu serwera na ack (20 s, do 2 ponowień pusha), potem na location (60 s)
```

1. `PushService.onMessageReceived` → `PushHandler`: polecenie jest wykonywane tylko, gdy
   `cmd == "get_location"` i `secret` jest równy kluczowi zapisanemu w aplikacji (porównanie w
   stałym czasie; pusty klucz w aplikacji oznacza, że nic się nie wykonuje). Każdy inny push jest
   ignorowany, a do dziennika trafia tylko powód.
2. Start `LocationService`, czyli krótkiej usługi pierwszoplanowej typu `location` (patrz „Działanie w tle”).
3. Od razu wiadomość `ack`, równolegle z uruchomieniem GPS.
4. `getCurrentLocation(PRIORITY_HIGH_ACCURACY)` z limitem 20 s. Bez pomiaru: `lastLocation`, ale
   tylko młodsza niż 5 min (wiek liczony zegarem od startu telefonu), z `"stale": true`. Bez niej:
   `"status":"error"` z powodem.
5. Wiadomość `location`, wysyłana dopiero po ack, więc u bota ack jest zawsze pierwszy. Usługa
   kończy się sama po wysłaniu, najpóźniej po 30 s.

## Kontrakt z serwerem bota

Jeden adres URL, metoda `POST` **dokładnie na zapisany adres**: aplikacja nie dopisuje `/location`,
`/register` ani końcowego `/`. Przy zapisie obcina tylko spacje i końcowe `/` (także w adresie
zapisanym wcześniej). Dziennik pokazuje pełny URL każdego POST-a (bez klucza).
Nagłówki: `Content-Type: application/json` i `Authorization: Bearer <sekret>`. Serwer odpowiada
`200 {"ok":true}`. Sekret to klucz wpisany w aplikacji. Ten sam klucz weryfikuje pushe.

| `type` | Kiedy | Pola |
|---|---|---|
| `ack` | od razu po odebraniu i zweryfikowaniu pusha, przed pobraniem GPS | `type, device_id, request_id, received_at` |
| `location` | po pomiarze albo po błędzie | `type, device_id, request_id, lat, lon, accuracy_m, timestamp, stale, battery, status, error` |
| `register` | przy starcie aplikacji, po zapisaniu ustawień i w `onNewToken` | `type, device_id, fcm_token` |

```json
{"type":"ack","device_id":"7edac219-…","request_id":"abc123","received_at":"2026-12-01T10:15:28.402Z"}
{"type":"location","device_id":"7edac219-…","request_id":"abc123","lat":52.2296756,"lon":21.0122287,"accuracy_m":8.3,"timestamp":"2026-12-01T10:15:30.123Z","stale":false,"battery":87,"status":"ok","error":null}
{"type":"location","device_id":"7edac219-…","request_id":"abc123","lat":null,"lon":null,"accuracy_m":null,"timestamp":"2026-12-01T10:15:50.000Z","stale":false,"battery":87,"status":"error","error":"lokalizacja (GPS) wyłączona w telefonie"}
{"type":"register","device_id":"7edac219-…","fcm_token":"…"}
```

- Czasy są w ISO 8601 (UTC). `timestamp` to czas pomiaru (przy błędzie czas zdarzenia).
- `device_id` to losowy UUID tej instalacji (nie IMEI ani ANDROID_ID).
- Odpowiedź 2xx oznacza sukces. 5xx i 429 powodują ponowienie, inne 4xx (np. 401 przy złym kluczu) nie.

Push, który wysyła bot (FCM HTTP v1, gotowy przykład: `tools/wyslij_push.py`):

```json
{"message": {
  "token": "<TOKEN_FCM_Z_APLIKACJI>",
  "data": {"cmd": "get_location", "secret": "<KLUCZ>", "request_id": "abc123"},
  "android": {"priority": "high", "ttl": "60s"}
}}
```

Wysyłaj **tylko `data`**, bez `notification`. Inaczej, gdy aplikacja jest w tle, system sam pokaże
powiadomienie i `onMessageReceived` się nie wywoła. `priority: high` budzi telefon z trybu Doze,
a `ttl: 60s` sprawia, że spóźnione polecenie przepada.

Token FCM jest klasyczny (`onNewToken`). Google oznaczyło go jako przestarzały (firebase-messaging 25.1+)
na rzecz `register()`/`onRegistered()` z identyfikatorem instalacji (FID), ale to wymaga zmian po
stronie serwera. Klasyczny token działa z każdą biblioteką serwerową.

## Konfiguracja Firebase

Pushe docierają przez Firebase Cloud Messaging (FCM). Aplikacja potrzebuje pliku
`app/google-services.json` z Twojego projektu Firebase. Plik jest w `.gitignore` i nie trafia do repo.

1. Wejdź na <https://console.firebase.google.com> i kliknij **Utwórz projekt** (np. `GpsNaZadanie`).
   Google Analytics nie jest potrzebne. Nowy projekt ma darmowy plan **Spark**, a FCM jest w nim bezpłatne.
2. Na stronie projektu kliknij ikonę **Android** (*Dodaj aplikację*). Jako nazwę pakietu wpisz
   dokładnie `applicationId` z `app/build.gradle.kts`: **`pl.gpsnazadanie.app`**. Pseudonim jest
   dowolny, a SHA-1 można pominąć. Kliknij **Zarejestruj aplikację**.
3. Pobierz **`google-services.json`** i zapisz jako `gps-na-zadanie/app/google-services.json`.
   Kolejne kroki kreatora („dodaj SDK”) pomiń, bo projekt już je ma.
4. Przebuduj aplikację. Na ekranie pojawi się token FCM.

Wtyczka `com.google.gms.google-services` jest włączana w `app/build.gradle.kts` tylko wtedy, gdy plik
istnieje. Bez niego aplikacja buduje się i działa („Wyślij test” wysyła raporty), ale nie odbiera
pushy, a ekran pokazuje **„Brak konfiguracji Firebase – zobacz README”**.

## Konto serwisowe

Bot wysyła pushe kluczem konta usługi Firebase (nie plikiem `google-services.json` z telefonu).

1. Firebase Console → **Ustawienia projektu** → **Konta usługi** → **Wygeneruj nowy klucz prywatny**.
2. Plik trzymaj **tylko na serwerze bota**, np. `/workspace/bazy/lokalizacja/firebase-sa.json`, z
   uprawnieniami 600: `chmod 600 /workspace/bazy/lokalizacja/firebase-sa.json`.
3. Nigdy nie wrzucaj go do repozytorium ani na telefon. `.gitignore` blokuje `*-sa.json` i `firebase-sa*.json`.

`tools/wyslij_push.py` bierze ścieżkę z `--sa` albo ze zmiennej `GOOGLE_APPLICATION_CREDENTIALS`,
a `project_id` z samego pliku. Token OAuth pobiera przez google-auth (zakres
`https://www.googleapis.com/auth/firebase.messaging`) i wysyła przez FCM HTTP v1 z priorytetem high.
Brak pliku, zły JSON albo plik, który nie jest kluczem konta usługi, daje czytelny komunikat i kod 1,
bez stack trace. Gdy plik ma uprawnienia szersze niż 600, skrypt ostrzega. Klucza prywatnego ani
tokenu OAuth nigdy nie wypisuje.

## Aplikacja na telefonie

Ekran główny (jedna przewijana strona):

1. **Konfiguracja**: podsumowanie gotowości i wiersze ze statusem **OK / częściowo / brak** oraz
   przyciskiem **„Napraw”** (opis niżej). Statusy odświeżają się przy każdym powrocie do aplikacji,
   bez restartu.
2. **Token FCM**: tekst tokenu (można zaznaczyć), przyciski „Kopiuj”, „Odśwież” i „Rejestruj”
   (wiadomość `register`).
3. **Bot**: URL (tylko `https://`, bez wartości domyślnej), sekretny klucz (ukryty, „Pokaż”,
   „Generuj” losuje 256-bitowy klucz, „Kopiuj”), „Zapisz”. Ustawienia są w
   EncryptedSharedPreferences, a klucz szyfrujący leży w Android Keystore.
4. **Test**:
   - **„Wyślij test”** sprawdza połączenie z botem: wysyła `location` z ostatnią znaną pozycją i
     `"stale":true`, bez uruchamiania GPS, i pokazuje wynik, np. `HTTP 200 – OK`,
     `HTTP 401 – serwer odrzucił klucz` albo `Błąd połączenia: …`,
   - **„Test – wyślij lokalizację teraz”** przechodzi pełną ścieżkę jak po pushu (GPS, usługa,
     powiadomienie), ale bez ack.
5. **Dziennik**: 20 ostatnich zdarzeń, błędy na czerwono. Te same wpisy są w
   `adb logcat -s GpsNaZadanie`.

> `EncryptedSharedPreferences` jest od security-crypto 1.1.0 oznaczone jako przestarzałe, ale
> działa i jest jedynym gotowym rozwiązaniem w AndroidX. Kopia zapasowa jest wyłączona
> (`allowBackup=false`), bo przywrócony plik nie pasowałby do klucza z Keystore.

### Uprawnienia

Manifest: `INTERNET`, `ACCESS_NETWORK_STATE`, `ACCESS_FINE_LOCATION`, `ACCESS_COARSE_LOCATION`,
`ACCESS_BACKGROUND_LOCATION`, `POST_NOTIFICATIONS`, `FOREGROUND_SERVICE`,
`FOREGROUND_SERVICE_LOCATION`, `REQUEST_IGNORE_BATTERY_OPTIMIZATIONS`.

Konfiguracja przebiega w kolejności wymaganej przez Androida:

1. **Etap 1: dokładna lokalizacja i powiadomienia.** „Napraw” pokazuje okna systemowe
   (FINE + COARSE, a na Androidzie 13+ także powiadomienia). Gdy włączona jest tylko lokalizacja
   przybliżona, status to „częściowo” z ostrzeżeniem. Po odmowie „na stałe” przycisk otwiera
   ustawienia aplikacji.
2. **Etap 2: „Zezwalaj zawsze”.** Przycisk jest aktywny dopiero po etapie 1 i otwiera osobny
   **ekran wyjaśnienia**: jakie dane, kiedy, dokąd trafiają, jak cofnąć zgodę, oraz zdanie
   „…nawet gdy aplikacja jest zamknięta lub nieużywana”. Dopiero „Przejdź do ustawień” prosi o
   `ACCESS_BACKGROUND_LOCATION`. Android 11+ otwiera wtedy ustawienia lokalizacji aplikacji, gdzie
   użytkownik wybiera „Zezwalaj zawsze”. Gdy system nic nie pokaże (wcześniejsza odmowa), aplikacja
   otwiera ustawienia aplikacji.
3. **Telefon**: optymalizacja baterii (niżej) i włączona lokalizacja (przycisk otwiera ustawienia lokalizacji).

Podsumowanie wymienia dokładnie, czego brakuje, np.
`częściowo – brakuje: brak zgody na lokalizację w tle; optymalizacja baterii jest włączona`.

### Optymalizacja baterii

Status pochodzi z `PowerManager.isIgnoringBatteryOptimizations`. „Napraw” otwiera
`ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS`, a gdy telefon go nie obsługuje, ustawienia
aplikacji. Pod spodem są wskazówki dla nakładek producentów (wskazówka dla Twojego telefonu jest pierwsza):

- **Samsung**: Ustawienia → Bateria → Limity użycia w tle → „Aplikacje nigdy nieusypiane” → dodaj aplikację,
- **Xiaomi / Redmi / POCO**: Ustawienia → Aplikacje → Zarządzaj aplikacjami → GPS na żądanie:
  „Autostart” włączony, „Oszczędzanie baterii” → „Bez ograniczeń”,
- inne telefony: <https://dontkillmyapp.com> (link prowadzi od razu na stronę producenta, jeśli jest).

### Działanie w tle: dlaczego usługa pierwszoplanowa

- **Android 12+** zabrania startu usług pierwszoplanowych z tła. Wyjątkiem jest **push FCM o
  wysokim priorytecie**: przez krótki czas po nim start jest dozwolony.
- **Android 14** wymaga typu usługi (`foregroundServiceType="location"`) i uprawnienia
  `FOREGROUND_SERVICE_LOCATION`. Usługa uruchomiona z tła ma dostęp do lokalizacji tylko z
  „Zezwalaj zawsze”, dlatego bez niego aplikacja od razu przechodzi na tryb awaryjny.
- **Android 15** wprowadził limity czasu dla typów `dataSync` i `mediaProcessing`. Typu `location`
  uruchamianego z FCM to nie dotyczy, a usługa i tak działa najwyżej 30 s.
- **Expedited WorkManager** na Androidzie 12+ jest zwykłym zadaniem JobScheduler, nie usługą
  pierwszoplanową. Aplikacja zostaje wtedy „w tle”, a lokalizacja w tle jest dławiona, więc
  `getCurrentLocation` często zwraca starą pozycję albo nic. Dlatego `FallbackLocationWorker`
  (expedited WorkManager) jest tylko planem B: gdy start usługi kończy się
  `ForegroundServiceStartNotAllowedException` (np. FCM obniżył priorytet pusha), `SecurityException`
  albo brakuje „Zezwalaj zawsze”. Plan B też wysyła ack i raport (z pozycją albo z opisem błędu).

Usługa obsługuje kilka pushy naraz i zatrzymuje się po ostatnim. Zwraca `START_NOT_STICKY`, więc
system nie wznawia jej po zabiciu procesu.

## Błędy i ponowienia

| Sytuacja | Co dostaje bot |
|---|---|
| brak uprawnień | `location` z `"error":"brak uprawnienia do lokalizacji"` albo `… „Zezwalaj zawsze”` |
| GPS wyłączony | `"error":"lokalizacja (GPS) wyłączona w telefonie"` |
| brak pomiaru w 20 s | `lastLocation` z `"stale":true`, a gdy jej nie ma: `"error":"timeout: …"` |
| brak internetu, błąd sieci, 5xx/429, koniec 30 s | wiadomość czeka w kolejce i wychodzi, gdy sieć wróci |

Kolejka (`UploadWorker`, WorkManager) czeka na sieć i ponawia z wykładniczym odstępem (30 s,
60 s, 120 s). Dla `ack` i `location` robi **do 3 ponowień w ciągu 10 minut**, potem porzuca
wiadomość, bo pozycja byłaby nieaktualna. `register` ma 5 prób w ciągu doby i jest i tak
ponawiany przy każdym starcie aplikacji. Każde zapytanie ma limit 15 s. Klucz nie jest
zapisywany w kolejce, tylko czytany z zaszyfrowanych ustawień przy wysyłce. Każdy błąd trafia do
dziennika na ekranie (na czerwono).

## Skrypt bota: `tools/wyslij_push.py`

```bash
pip install google-auth requests
export GOOGLE_APPLICATION_CREDENTIALS=/workspace/bazy/lokalizacja/firebase-sa.json
python3 tools/wyslij_push.py --secret '<KLUCZ>'        # albo zmienna GPSNZ_SECRET
```

1. Wysyła push z nowym `request_id`. Token FCM bierze z `--token` albo z
   `/workspace/bazy/lokalizacja/fcm_token.json` (pole `fcm_token`, zapisywane przez serwer przy `register`).
2. Czyta log serwera (`--log`, domyślnie `/workspace/bazy/lokalizacja/pozycje.jsonl`, jedna wiadomość
   JSON na linię). Liczą się tylko wpisy dopisane po wysłaniu pusha, z tym samym `request_id`.
3. Do 20 s czeka na `ack`. Bez niego ponawia push (maks. 2 razy), a potem kończy komunikatem
   **„push nie dotarł do telefonu”**.
4. Po ack czeka do 60 s na `location`. Bez niej: **„telefon odebrał push, ale nie wysłał pozycji”**.
5. Odpowiedź FCM `UNREGISTERED` albo `INVALID_ARGUMENT` daje **„token nieważny – otwórz aplikację”**.

| Kod wyjścia | Znaczenie |
|---|---|
| 0 | pozycja odebrana (wypisuje ją z linkiem do mapy) |
| 1 | błąd konfiguracji (brak klucza, pliku konta usługi, tokenu) |
| 2 | push nie dotarł do telefonu |
| 3 | telefon odebrał push, ale nie wysłał pozycji |
| 4 | token nieważny – otwórz aplikację |
| 5 | telefon zgłosił błąd (`"status":"error"`, wypisuje powód) |
| 6 | inny błąd FCM |

Skrypt nigdy nie wypisuje klucza, tokenu OAuth ani zawartości pliku konta usługi. Token FCM
pokazuje skrócony.

`tools/odbiornik.py` to przykładowy serwer bota zgodny z kontraktem (sama biblioteka standardowa):
sprawdza klucz, dopisuje każdą wiadomość do logu JSONL, przy `register` zapisuje
`fcm_token.json` (uprawnienia 600) i odpowiada `200 {"ok":true}`. Nasłuchuje na `127.0.0.1:8080`.
Aplikacja wymaga HTTPS, więc wystaw go tunelem:

```bash
python3 tools/odbiornik.py --secret '<KLUCZ>'
cloudflared tunnel --url http://localhost:8080          # albo: ngrok http 8080
```

W aplikacji wpisz adres tunelu jako URL bota i ten sam klucz, potem „Zapisz”.

## Testy

```bash
cd gps-na-zadanie
./gradlew testDebugUnitTest lintDebug assembleDebug     # testy JVM i Robolectric
python3 -m unittest discover -s tools -v                # skrypt bota i serwer (makieta FCM)
./gradlew connectedDebugAndroidTest                     # na emulatorze/telefonie
./gradlew testDebugUnitTest -Pscreenshots --tests '*ScreenshotTest*'   # zrzuty → screenshots/
```

- **JVM/Robolectric**: zasady pusha, format trzech wiadomości i nagłówki (także na serwerze HTTPS),
  przycisk „Wyślij test”, kolejność ack → location, kolejka bez sieci, statusy konfiguracji
  (OK / częściowo / brak), ekran wyjaśnienia (treść wymagana przez Google Play), zmiana statusu baterii bez restartu, start
  aplikacji z konfiguracją Firebase i bez niej.
- **Skrypt bota**: ack + location, brak ack (3 pushe), ack bez location, nieważny token
  (`UNREGISTERED`, `INVALID_ARGUMENT`), błąd zgłoszony przez telefon, niedokończone linie logu,
  błędy pliku konta usługi bez stack trace i bez wypisywania klucza, przykładowy serwer.
- **Emulator** (CI: Android 14 i 15, obraz Google APIs): ekran wyłączony, pozycja z trybu mock
  Fused Location Provider, push podany do `PushHandler`. Test sprawdza, że na serwer HTTPS
  przychodzi najpierw ack, potem location z tą pozycją.

### Ręcznie na telefonie

1. Uruchom `odbiornik.py` z tunelem, wpisz URL i klucz, „Wyślij test” → `HTTP 200 – OK`.
2. **Zablokowany ekran**: zablokuj telefon, odczekaj minutę i uruchom `wyslij_push.py`. Powinno
   mignąć powiadomienie, a skrypt wypisze pozycję.
3. **Doze** (telefon na USB, włączone debugowanie):
   ```bash
   adb shell dumpsys battery unplug                # udawaj odłączoną ładowarkę
   adb shell dumpsys deviceidle force-idle         # wymuś głęboki Doze
   adb shell dumpsys deviceidle get deep           # powinno być: IDLE
   python3 tools/wyslij_push.py --secret '<KLUCZ>'
   adb logcat -s GpsNaZadanie                      # „Push get_location (priorytet high)”
   adb shell dumpsys deviceidle unforce
   adb shell dumpsys battery reset
   ```
   Push `high` przechodzi przez Doze i daje aplikacji chwilowy dostęp do sieci. Wpis
   „priorytet normal, obniżony przez FCM” oznacza, że Google obniżył priorytet. Wtedy działa tryb awaryjny.
4. **Tryb samolotowy** + push wysłany wcześniej / przycisk testowy → w dzienniku „brak internetu —
   w kolejce”, a po włączeniu sieci „Kolejka: wysłano”.
5. **GPS wyłączony** → `location` ze `"status":"error"`. **Zły klucz w pushu** → „Push zignorowany:
   zły klucz”, bez żadnej wysyłki.

Kolejkę WorkManager widać w `adb shell dumpsys jobscheduler | grep -A3 pl.gpsnazadanie`.

## Build i instalacja

### Podpisany release APK

Utwórz klucz raz i **przechowuj go bezpiecznie**. Bez tego samego klucza aktualizacje się nie
zainstalują.

```bash
keytool -genkeypair -v -keystore ~/gps-na-zadanie-release.jks -alias gpsnazadanie \
  -keyalg RSA -keysize 4096 -validity 10000
```

Plik `gps-na-zadanie/keystore.properties` (jest w `.gitignore`):

```properties
storeFile=/home/ja/gps-na-zadanie-release.jks
storePassword=…
keyAlias=gpsnazadanie
keyPassword=…
```

```bash
./gradlew assembleRelease
$ANDROID_HOME/build-tools/37.0.0/apksigner verify --print-certs app/build/outputs/apk/release/app-release.apk
```

Wynik: `app/build/outputs/apk/release/app-release.apk`. W Android Studio to samo robi
*Build → Generate Signed App Bundle or APK… → APK*. Podpisany APK z CI: sekcja „Sekrety CI”.

### Instalacja z pliku

1. Przenieś APK na telefon (kabel USB, Dysk Google, e-mail do siebie).
2. Otwórz go w aplikacji *Pliki*. Android zapyta o zgodę „Instaluj nieznane aplikacje” dla tej
   aplikacji (np. Pliki albo Chrome). Zezwól i wróć.
3. **Zainstaluj**. Play Protect może ostrzec o nieznanej aplikacji. Wybierz *Więcej szczegółów
   → Zainstaluj mimo to*.
4. Albo przez USB: `adb install -r app-release.apk`.

Wersja debug i release mają różne podpisy. Przy zmianie jednej na drugą najpierw odinstaluj
poprzednią. Po instalacji przejdź „Konfigurację” (wszystkie wiersze OK), wpisz URL i klucz,
„Zapisz”, potem „Wyślij test”.

## Sekrety CI

Workflow `.github/workflows/gps-na-zadanie.yml`. Sekrety ustawia się w GitHubie:
*Settings → Secrets and variables → Actions → New repository secret*. Wszystkie są opcjonalne.

| Sekret | Znaczenie |
|---|---|
| `GPSNZ_GOOGLE_SERVICES_JSON_BASE64` | `google-services.json` zakodowany base64 (`base64 -w0 google-services.json`). CI odtwarza go do `app/`. |
| `GPSNZ_KEYSTORE_BASE64` | plik `.jks` zakodowany base64 (`base64 -w0 gps-na-zadanie-release.jks`), do podpisu release. |
| `GPSNZ_KEYSTORE_PASSWORD` | hasło do pliku keystore. |
| `GPSNZ_KEY_PASSWORD` | hasło do klucza w keystore. |
| `GPSNZ_KEY_ALIAS` | alias klucza (`gpsnazadanie`). |

Bez sekretów powstaje APK debug bez Firebase i bez podpisu, a log ma ostrzeżenie zamiast błędu.
Podpis wymaga kompletu czterech sekretów `GPSNZ_KEY*`; przy niepełnym zestawie ostrzeżenie wymienia brakujące.
Z sekretami artefaktem `GpsNaZadanie-release` jest podpisany APK release sprawdzony przez
`apksigner verify`. Pliki odtworzone z sekretów są usuwane po buildzie, a ich zawartość nie trafia do logu.

## Publikacja w Sklepie Play

- `ACCESS_BACKGROUND_LOCATION` wymaga deklaracji w Play Console (**Treść aplikacji → Uprawnienia
  do lokalizacji**). Główna funkcja: „lokalizacja na żądanie właściciela, bez ciągłego śledzenia”.
  Do deklaracji dołącza się film pokazujący ekran ujawnienia i prośbę o zgodę.
- Przed prośbą o lokalizację w tle aplikacja musi pokazać ekran wyjaśnienia (*prominent disclosure*).
  Spełnia to ekran „Dostęp do lokalizacji w tle” (etap 2 konfiguracji): jakie dane, po co, że także
  gdy aplikacja jest zamknięta lub nieużywana, dokąd trafiają i jak cofnąć zgodę. Prośba systemowa
  pada dopiero po „Przejdź do ustawień”.
- Formularz bezpieczeństwa danych musi uwzględniać **dokładną lokalizację** wysyłaną na serwer
  właściciela (cel: funkcja aplikacji; bez udostępniania stronom trzecim).
- `REQUEST_IGNORE_BATTERY_OPTIMIZATIONS` może zostać odrzucone w recenzji Google Play.
- Przy instalacji z pliku APK żadne z tych wymogów nie obowiązują.

## Struktura projektu

```
app/src/main/java/pl/gpsnazadanie/app/
  PushService.kt / PushHandler.kt   FCM: token, odbiór pusha, start usługi albo trybu awaryjnego
  PushRules.kt                      czysta logika: czy wykonać polecenie, czyszczenie request_id
  LocationService.kt                krótka usługa pierwszoplanowa typu location (maks. 30 s)
  FallbackLocationWorker.kt         plan B: expedited WorkManager
  LocationTask.kt                   ack → pomiar → location; wysyłka albo kolejka
  LocationFetcher.kt                getCurrentLocation(HIGH_ACCURACY, 20 s) + lastLocation do 5 min
  LocationReport.kt                 format wiadomości ack / location / register
  BotClient.kt                      OkHttp: POST, Bearer, limit 15 s, bez przekierowań
  UploadWorker.kt                   kolejka z ponowieniami (RetryPolicy)
  Registration.kt                   token FCM i wiadomość register
  ConnectionTest.kt                 przycisk „Wyślij test”
  SetupStatus.kt / BatteryTips.kt   statusy konfiguracji, wskazówki producentów
  Settings.kt / EventLog.kt         zaszyfrowane ustawienia, dziennik 20 zdarzeń
  ui/                               ekrany Compose (główny, konfiguracja, wyjaśnienie lokalizacji w tle)
app/src/test/                       testy JVM i Robolectric
app/src/androidTest/                testy na emulatorze (zablokowany ekran)
tools/                              wyslij_push.py, odbiornik.py i ich testy
```
