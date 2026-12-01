# GPS na żądanie (GpsNaZadanie)

Aplikacja Android (Kotlin, Jetpack Compose). Bot wysyła push FCM, a telefon pobiera jedną
pozycję GPS i odsyła JSON przez HTTPS POST na endpoint bota.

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

## Struktura

```
app/src/main/java/pl/gpsnazadanie/app/
  PushService.kt          FCM: onNewToken, onMessageReceived (sprawdza cmd i klucz)
  PushRules.kt            czysta logika: czy wykonać polecenie, czyszczenie request_id
  LocationService.kt      krótka usługa pierwszoplanowa typu location (maks. 30 s)
  FallbackLocationWorker  awaryjnie: expedited WorkManager, gdy usługi nie da się uruchomić
  LocationTask.kt         warunki → pomiar → wysyłka; każdy błąd daje raport "status":"error"
  LocationFetcher.kt      getCurrentLocation(HIGH_ACCURACY, 20 s) + lastLocation do 5 min
  BotClient.kt            OkHttp: POST JSON, Authorization: Bearer, limit 15 s, bez przekierowań
  UploadWorker.kt         kolejka: czeka na sieć, backoff, maks. 3 próby, ważność 10 min
  LocationReport.kt       format JSON
  Settings.kt             EncryptedSharedPreferences: URL, klucz, token, device_id
  EventLog.kt             lokalny dziennik ostatnich 20 zdarzeń
  ui/MainScreen.kt        ekran główny (Compose)
app/src/test/             testy JVM + zrzuty ekranu (Robolectric)
tools/wyslij_push.py      wysyłka polecenia przez FCM HTTP v1 (do testów i jako wzór dla bota)
tools/odbiornik.py        minimalny odbiornik raportów do testów
```

## Krok 1: projekt i ekran

Ekran główny (jedna przewijana strona):

1. **Uprawnienia**: status i przyciski w kolejności opisanej w kroku 3.
2. **Token FCM**: tekst tokenu (można zaznaczyć), przyciski „Kopiuj”, „Odśwież” i „Rejestruj”
   (wysyła token na `/register`).
3. **Bot**: URL (tylko `https://`), sekretny klucz (ukryty, „Pokaż”, „Generuj” losuje 256-bitowy
   klucz, „Kopiuj”), opcja wysyłania tokenu na `/register`, „Zapisz”. Ustawienia są w
   EncryptedSharedPreferences. Klucz szyfrujący leży w Android Keystore.
4. **Test**: przycisk „Test – wyślij lokalizację teraz”.
5. **Dziennik**: 20 ostatnich zdarzeń, przycisk „Wyczyść”.

Otwieranie w Android Studio: *File → Open* → katalog `gps-na-zadanie`.

> `EncryptedSharedPreferences` jest od security-crypto 1.1.0 oznaczone jako przestarzałe, ale
> działa i jest jedynym gotowym rozwiązaniem w AndroidX. Kopia zapasowa jest wyłączona
> (`allowBackup=false`), bo przywrócony plik nie pasowałby do klucza z Keystore.

## Krok 2: Firebase (plan Spark, za darmo)

1. Wejdź na <https://console.firebase.google.com> i zaloguj się kontem Google.
2. **Utwórz projekt** (*Create a project*), np. o nazwie `GpsNaZadanie`. Google Analytics nie
   jest potrzebne, możesz je wyłączyć. Nowy projekt ma plan **Spark**, a FCM jest w nim darmowe.
   Nie podawaj karty płatniczej.
3. Na stronie projektu kliknij ikonę **Android** (*Dodaj aplikację*):
   - nazwa pakietu: **`pl.gpsnazadanie.app`** (musi być identyczna z `applicationId` w
     `app/build.gradle.kts`, wielkość liter ma znaczenie),
   - pseudonim: dowolny, a SHA-1 możesz pominąć, bo FCM go nie wymaga,
   - kliknij **Zarejestruj aplikację**.
4. Pobierz **`google-services.json`** i zapisz go jako `gps-na-zadanie/app/google-services.json`.
   Plik jest w `.gitignore`. Kolejne kroki kreatora („dodaj SDK”) pomiń, bo projekt już je ma:
   - wtyczka `com.google.gms.google-services` jest w `gradle/libs.versions.toml` i w głównym
     `build.gradle.kts`,
   - `app/build.gradle.kts` włącza ją tylko wtedy, gdy plik istnieje. Bez niego aplikacja się
     buduje, ale nie odbiera pushy, a ekran pokazuje czerwone ostrzeżenie.
5. Dla bota: **Ustawienia projektu → Konta usługi → Wygeneruj nowy klucz prywatny**. Plik JSON
   trzymaj tylko na serwerze bota. Daje pełny dostęp do wysyłki pushy w Twoim projekcie.
   W **Ustawieniach projektu → Cloud Messaging** sprawdź, czy *Firebase Cloud Messaging API (V1)*
   jest włączone (w nowych projektach jest domyślnie).
6. Przebuduj i zainstaluj aplikację. Token FCM pojawi się na ekranie.

### PushService

- `onNewToken`: zapisuje token, pokazuje go na ekranie i dopisuje zdarzenie do dziennika.
  Jeśli zaznaczono „Wysyłaj token FCM na /register”, wysyła go przez kolejkę na
  `https://<serwer bota>/register` z tym samym nagłówkiem `Authorization: Bearer <klucz>`:
  ```json
  {"device_id":"…","fcm_token":"…","app_version":"1.0","sent_at":"2026-12-01T10:00:00Z"}
  ```
- `onMessageReceived`: opisany w kroku 4.

Google oznaczyło `getToken()`/`onNewToken()` jako przestarzałe (firebase-messaging 25.1+) na rzecz
`register()`/`onRegistered()` z identyfikatorem instalacji (FID). Nowe API trzeba włączyć w
manifeście i obsłużyć po stronie serwera. Klasyczny token działa z każdą biblioteką serwerową,
więc aplikacja przy nim zostaje.

### Push, który ma wysłać bot (FCM HTTP v1)

```http
POST https://fcm.googleapis.com/v1/projects/<PROJECT_ID>/messages:send
Authorization: Bearer <token OAuth z konta usługi>

{"message": {
  "token": "<TOKEN_FCM_Z_APLIKACJI>",
  "data": {"cmd": "get_location", "secret": "<KLUCZ>", "request_id": "abc123"},
  "android": {"priority": "high", "ttl": "60s"}
}}
```

- Wysyłaj **tylko `data`**, bez `notification`. Inaczej, gdy aplikacja jest w tle, system sam
  pokaże powiadomienie i `onMessageReceived` się nie wywoła.
- `priority: high` budzi telefon z trybu Doze. `ttl: 60s` sprawia, że polecenie dostarczone
  później przepada, bo i tak byłoby nieaktualne.
- Gotowy przykład w Pythonie: `tools/wyslij_push.py`.

## Krok 3: uprawnienia

Manifest: `INTERNET`, `ACCESS_FINE_LOCATION`, `ACCESS_COARSE_LOCATION`,
`ACCESS_BACKGROUND_LOCATION`, `POST_NOTIFICATIONS`, `FOREGROUND_SERVICE`,
`FOREGROUND_SERVICE_LOCATION`. Do tego `ACCESS_NETWORK_STATE` (sprawdzenie sieci przed wysyłką)
i `REQUEST_IGNORE_BATTERY_OPTIMIZATIONS` (systemowe okno wyłączenia optymalizacji baterii).

Kolejność na ekranie (każdy krok odblokowuje następny):

1. **Dokładna lokalizacja „podczas używania”**: okno systemowe z FINE i COARSE. Jeśli użytkownik
   wybierze „Przybliżona”, status pokaże ostrzeżenie.
2. **„Zezwalaj zawsze”**: najpierw wyjaśnienie, potem prośba o `ACCESS_BACKGROUND_LOCATION`.
   Android 11+ nie pokazuje tu okna, tylko od razu otwiera stronę ustawień lokalizacji aplikacji.
   Jeśli system nic nie pokaże (wcześniejsza odmowa), aplikacja otwiera jej ustawienia.
3. **Powiadomienia** (Android 13+).
4. **Optymalizacja baterii**: przycisk otwiera `ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS`.
   Link prowadzi do <https://dontkillmyapp.com> (od razu na stronę producenta telefonu, jeśli
   jest znany). Na Xiaomi, Huawei czy Samsungu to często warunek działania w tle.

> Google Play ogranicza `REQUEST_IGNORE_BATTERY_OPTIMIZATIONS`. Przy instalacji z pliku APK
> nie ma to znaczenia.

## Krok 4: odbiór pusha w tle, czyli dlaczego usługa pierwszoplanowa

`onMessageReceived` po kolei:

1. Sprawdza `data["cmd"] == "get_location"`.
2. Sprawdza, czy `data["secret"]` jest równy zapisanemu kluczowi (porównanie w stałym czasie).
   Pusty klucz w aplikacji oznacza, że nic się nie wykonuje. W każdym innym przypadku push jest
   ignorowany, a do dziennika trafia tylko powód.
3. Bez „Zezwalaj zawsze” od razu wysyła raport `"status":"error"`.
4. Uruchamia `LocationService`, czyli usługę pierwszoplanową typu `location` z powiadomieniem
   „Pobieram lokalizację…”.
5. Jeśli Android odmówi startu usługi, uruchamia awaryjnie `FallbackLocationWorker`
   (expedited WorkManager).

**Dlaczego usługa pierwszoplanowa, a nie expedited WorkManager:**

- **Android 12+** zabrania startu usług pierwszoplanowych z tła. Wyjątkiem jest właśnie
  **push FCM o wysokim priorytecie**: przez krótki czas po nim start jest dozwolony.
- **Android 14** wymaga typu usługi (`foregroundServiceType="location"`) i uprawnienia
  `FOREGROUND_SERVICE_LOCATION`. Usługa uruchomiona z tła ma dostęp do lokalizacji tylko z
  „Zezwalaj zawsze”, dlatego aplikacja sprawdza to przed startem.
- **Android 15** wprowadził limity czasu dla typów `dataSync` i `mediaProcessing` oraz zakaz
  startu niektórych typów po `BOOT_COMPLETED`. Typu `location` uruchamianego z FCM to nie
  dotyczy, a usługa i tak działa najwyżej 30 s.
- **Expedited WorkManager** na Androidzie 12+ jest zwykłym zadaniem JobScheduler, nie usługą
  pierwszoplanową. Aplikacja zostaje wtedy „w tle”, a lokalizacja w tle jest dławiona (aktualizacje
  kilka razy na godzinę), więc `getCurrentLocation` często zwraca starą pozycję albo nic. Do tego
  dochodzi limit (quota) expedited jobów i brak widocznego powiadomienia na Androidzie 12+.
  Dlatego WorkManager jest tylko planem B: gdy FCM obniży priorytet pusha, start usługi kończy się
  `ForegroundServiceStartNotAllowedException`.

Usługa kończy się sama po wysłaniu albo najpóźniej po 30 s (`withTimeoutOrNull`). Kilka pushy
naraz obsługuje równolegle i zatrzymuje się po ostatnim. Zwraca `START_NOT_STICKY`, więc system
nie wznawia jej po zabiciu procesu.

## Krok 5: pobranie GPS

1. `getCurrentLocation(PRIORITY_HIGH_ACCURACY)` z limitem 20 s i `maxUpdateAge = 0` (tylko nowy
   pomiar).
2. Jeśli w tym czasie nie ma pomiaru: `lastLocation`, ale tylko młodsza niż 5 min. Wiek liczony
   jest zegarem od startu telefonu. Taki raport ma `"stale": true`.
3. W przeciwnym razie raport `"status":"error"` z opisem timeoutu.

Zbierane pola: `lat`, `lon`, `accuracy_m`, `altitude`, `speed`, `bearing`, `provider`,
`timestamp` (czas pomiaru), `battery`, `request_id` z pusha i `device_id` (losowy UUID tej
instalacji, nie IMEI ani ANDROID_ID).

## Krok 6: wysyłka HTTP

`POST` na zapisany URL, `Content-Type: application/json`, `Authorization: Bearer <klucz>`,
limit 15 s. Przekierowania są wyłączone, więc klucz nie trafi pod inny adres, a HTTPS nie
zamieni się w HTTP.

```json
{"device_id":"7edac219-…","request_id":"abc123","lat":52.2296756,"lon":21.0122287,
 "accuracy_m":8.3,"altitude":112.1,"speed":0.0,"bearing":271.6,"provider":"fused",
 "timestamp":"2026-12-01T10:15:30.123Z","stale":false,"battery":87,"status":"ok",
 "sent_at":"2026-12-01T10:15:31.002Z"}
```

Błąd:

```json
{"device_id":"…","request_id":"abc123","lat":null,"lon":null,"accuracy_m":null,"altitude":null,
 "speed":null,"bearing":null,"provider":null,"timestamp":"2026-12-01T10:15:50.000Z",
 "stale":false,"battery":87,"status":"error","error":"lokalizacja (GPS) wyłączona w telefonie",
 "sent_at":"…"}
```

- Czasy są w ISO 8601 (UTC). `timestamp` to czas pomiaru (przy błędzie czas zdarzenia),
  a `sent_at` to czas tej konkretnej wysyłki.
- Raport wysłany z kolejki ma dodatkowo `"queued": true` i `"attempt": n`.
- Bot powinien odpowiedzieć kodem 2xx. 5xx i 429 powodują ponowienie, inne 4xx (np. 401 przy
  złym kluczu) nie.

## Krok 7: obsługa błędów

| Sytuacja | Co się dzieje |
|---|---|
| brak uprawnień | raport `"error":"brak uprawnienia do lokalizacji"` albo `… „Zezwalaj zawsze”` |
| GPS wyłączony | `"error":"lokalizacja (GPS) wyłączona w telefonie"` |
| brak pomiaru w 20 s i brak pozycji < 5 min | `"error":"timeout: …"` |
| usługa zablokowana przez system | tryb awaryjny WorkManager, a gdy i to zawiedzie: raport błędu |
| brak internetu / błąd sieci / 5xx / 30 s minęło | raport trafia do kolejki WorkManager |

Kolejka (`UploadWorker`) czeka na sieć, ponawia z wykładniczym odstępem (30 s, 60 s, …), robi
najwyżej **3 próby** i porzuca raport starszy niż **10 min**. Klucz nie jest zapisywany w kolejce,
tylko czytany z zaszyfrowanych ustawień przy wysyłce. Przy braku internetu nie da się nic wysłać
od razu: raport (także `"status":"error"`) wychodzi, gdy sieć wróci, z `queued` i
późniejszym `sent_at`.

Dziennik na ekranie pokazuje 20 ostatnich zdarzeń. Te same wpisy są w
`adb logcat -s GpsNaZadanie`.

## Krok 8: testy i build

### Testy automatyczne

```bash
cd gps-na-zadanie
./gradlew testDebugUnitTest lintDebug assembleDebug
# zrzuty ekranu bez emulatora → screenshots/*.png
./gradlew testDebugUnitTest -Pscreenshots --tests '*ScreenshotTest*'
```

Testy JVM obejmują zasady pusha (klucz, polecenie, `request_id`), walidację HTTPS i adres
`/register`, format JSON (ok i error), próg 5 min dla `lastLocation` i dziennik 20 zdarzeń.
CI: `.github/workflows/gps-na-zadanie.yml`.

### Odbiornik testowy

```bash
python3 tools/odbiornik.py --secret '<KLUCZ>'           # nasłuch na 127.0.0.1:8080
cloudflared tunnel --url http://localhost:8080          # albo: ngrok http 8080
```

W aplikacji wpisz URL `https://<adres-tunelu>/location` i ten sam klucz, potem „Zapisz”.

### Przycisk testowy

„Test – wyślij lokalizację teraz” → na chwilę pojawia się powiadomienie → w dzienniku pojawiają
się wpisy „Pozycja: …” i „Wysłano do bota ✓”, a odbiornik wypisuje JSON z linkiem do mapy.
Test działa bez Firebase. Wymaga tylko kroku 1 uprawnień.

### Push z wyłączonym ekranem

```bash
pip install google-auth requests
python3 tools/wyslij_push.py --sa konto-uslugi.json --token '<TOKEN>' --secret '<KLUCZ>'
```

Zablokuj telefon, odczekaj minutę i wyślij push. Powinno mignąć powiadomienie, a odbiornik
dostanie raport z tym samym `request_id`.

### Tryb Doze (telefon na USB, włączone debugowanie)

```bash
adb shell dumpsys battery unplug                # udawaj odłączoną ładowarkę
adb shell dumpsys deviceidle force-idle         # wymuś głęboki Doze
adb shell dumpsys deviceidle get deep           # powinno być: IDLE
python3 tools/wyslij_push.py --sa … --token … --secret …
adb logcat -s GpsNaZadanie                      # „Push get_location (priorytet high)”, „Wysłano…”
adb shell dumpsys deviceidle unforce
adb shell dumpsys battery reset
```

Push `high` przechodzi przez Doze i daje aplikacji chwilowy dostęp do sieci. Wpis
„priorytet normal, obniżony przez FCM” oznacza, że Google obniżył priorytet (na przykład gdy
pushe high nie kończą się widocznym powiadomieniem). Wtedy działa tryb awaryjny.

Inne przypadki do sprawdzenia:
- **tryb samolotowy** + przycisk testowy → „Brak internetu — raport w kolejce”, a po włączeniu
  Wi-Fi „Kolejka: wysłano”,
- **GPS wyłączony** → raport `status: error`,
- **zły klucz w pushu** → „Push zignorowany: zły klucz”, bez żadnej wysyłki,
- kolejka WorkManager: `adb shell dumpsys jobscheduler | grep -A3 pl.gpsnazadanie`.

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
*Build → Generate Signed App Bundle or APK… → APK*. W CI ustaw sekrety `GPSNZ_*` (opis na
górze workflow), a podpisany APK pojawi się jako artefakt.

### Instalacja z pliku

1. Przenieś APK na telefon (kabel USB, Dysk Google, e-mail do siebie).
2. Otwórz go w aplikacji *Pliki*. Android zapyta o zgodę „Instaluj nieznane aplikacje” dla tej
   aplikacji (np. Pliki albo Chrome). Zezwól i wróć.
3. **Zainstaluj**. Play Protect może ostrzec o nieznanej aplikacji. Wybierz *Więcej szczegółów
   → Zainstaluj mimo to*.
4. Albo przez USB: `adb install -r app-release.apk`.

Wersja debug i release mają różne podpisy. Przy zmianie jednej na drugą najpierw odinstaluj
poprzednią.

Po instalacji: przejdź kroki uprawnień 1–4, wpisz URL i klucz, „Zapisz”, potem „Test”.
