# Moja pozycja GPS (Android)

### Wersja 3.0

Przycisk u góry wybiera samochód, ciągnik, motocykl lub naczepę. Każdy profil ma osobny punkt i 30 ostatnich postojów.
Wydanie standardowe korzysta z dotychczasowych danych 2.2 w profilu Samochód. Wersja TEST
(`pl.mojapozycja.gps.testdrive`) działa oddzielnie. Nie trzeba usuwać starej aplikacji.

Wybierz ciągnik przed jazdą. Po odpięciu naczepy przełącz się na Naczepę i zapisz miejsce ręcznie.
Automat dalej dotyczy ciągnika. Zmiana pojazdu po wykryciu jazdy nie przenosi trwającego przejazdu.
Wybranie naczepy nigdy nie kieruje na nią zapisu automatycznego.

- Wpisz piętro, sektor, numer i notatkę w oknie zapisu. Punkt jest ustalany w momencie otwarcia okna.
- Po zapisie wybierz „Zdjęcie miejsca”. Zdjęcie można obejrzeć, wymienić lub usunąć również po przytrzymaniu wpisu historii.
  Zdjęcie znika z pamięci aplikacji, kiedy punkt znika zarówno z historii, jak i z karty pojazdu.
- Dodaj widżet „Gdzie jest pojazd?” na ekranie głównym. Pokazuje adres lub współrzędne oraz godzinę zapisu.
- Radar na otwartym ekranie wibruje raz po podejściu z co najmniej 40 m, przy dokładności obu pomiarów do 15 m.
- „Mapa i trasa piesza” wymaga potwierdzenia. Telefon pobiera kafelki OpenStreetMap i wysyła oba punkty do
  routing.openstreetmap.de w celu wyznaczenia trasy do 50 km w linii prostej. To podgląd trasy z chwili otwarcia.
  Przycisk „Prowadź” otwiera niezależną aplikację do nawigacji. Bez internetu pozostaje kierunek i odległość GPS.
- „Trasy i ustawienia” pozwalają włączyć zapis dziesięciu ostatnich śladów dla każdego pojazdu.
  Wymaga automatycznego parkowania. Ślad powstaje z próbek GPS do chwili postoju. Odległości są przybliżone.
  Domyślnie zbieranie śladów jest wyłączone. Aby usunąć je z wybranego profilu, użyj „Zobacz trasy” → „Usuń trasy”.
  Ślady pozostają lokalne. Wyświetlenie mapy śladu pobiera kafelki dla widocznego obszaru.
- Zdjęcia, lokalizacje i ślady mogą zawierać poufne informacje. Aplikacja wyłącza standardowy backup Androida.
  Adres pobiera systemowy Geocoder. Widżet pokazuje miejsce każdemu, kto widzi odblokowany ekran.

### Pozycja telefonu

- szerokość i długość geograficzna (stopnie dziesiętne oraz stopnie, minuty i sekundy)
- dokładność, wysokość, prędkość, kierunek ruchu
- liczba satelitów (używane / widoczne)
- źródło pozycji (GPS albo sieć) i czas pomiaru, odświeżane co sekundę
- przyciski: **Otwórz w mapach**, **Kopiuj**, **Udostępnij** (link do Map Google)

### Gdzie zaparkowałem?

- **Zapisz miejsce parkowania** jednym przyciskiem, z opcjonalną notatką (np. „poziom -2, sektor B”).
  Miejsce zostaje zapamiętane także po zamknięciu aplikacji.
- **Strzałka z kompasem** pokazuje, w którą stronę iść do auta (z poprawką na deklinację
  magnetyczną). Gdy telefon nie ma kompasu, strzałka pokazuje kierunek względem północy.
- **Odległość do auta** i kierunek (np. „350 m, na Pn-Wsch”), a obok auta: „Jesteś przy aucie”.
- **Prowadź**: nawigacja piesza w Mapach Google (albo innej aplikacji map, albo w przeglądarce).
- **Skrót na ikonie:** przytrzymaj ikonę aplikacji i wybierz „Zapisz parking”.
  Aplikacja poczeka na aktualną pozycję i od razu zaproponuje zapis (Android 7.1+).
- Ostrzega, gdy zapisywana pozycja jest niedokładna albo nieaktualna.

### Automatyczne zapisywanie parkowania (rozpoznawanie jazdy Google)

Włącz przełącznik **„Zapisuj parking automatycznie”**. Aplikacja sama rozpozna, że prowadzisz
auto, bez wybierania auta czy Bluetooth:

1. **Rozpoznawanie aktywności z usług Google Play** zgłasza „w pojeździe” (działa w tle bez GPS,
   prawie bez zużycia baterii). Startuje usługa z powiadomieniem „Jedziesz”, która śledzi GPS.
2. Gdy Google zgłosi **koniec jazdy**, aplikacja czeka 3 minuty (`DrivePolicy.EXIT_CONFIRM_MS`):
   jeśli auto znów pojedzie (np. koniec zgłoszony w korku), jazda trwa dalej.
3. Potem zapisuje **miejsce pierwszego postoju po ostatnim odcinku jazdy** (a nie miejsce, do
   którego zdążyłeś dojść) i pokazuje powiadomienie z przyciskiem **Prowadź**.
4. Bez zgłoszenia końca o jeździe decyduje `DrivePolicy`: Google widzi pojazd = jazda trwa
   (korek), chyba że bez ruchu przez godzinę; bez jazdy przez 20 minut = fałszywy alarm.

Jazda autobusem, pociągiem czy jako pasażer też wygląda na jazdę, dlatego w powiadomieniu
„Jedziesz” jest przycisk **„Nie zapisuj”**. Wymaga usług Google Play.

Zasada (za projektem ParKing, patrz niżej): **pozycja ustalona po fakcie to miejsce, gdzie stoi
kierowca, a nie auto.** Dlatego pozycje zapamiętane przez system są brane pod uwagę tylko z okolic
zdarzenia (do 60 s przed). Po zdarzeniu dopuszcza jeszcze 15 sekund na pomiar.
Późniejsze pozycje są odrzucane. Bez odpowiedniego pomiaru pojawia się prośba o ręczny zapis.

Jak wybierany jest punkt postoju (`ParkingDetector`): pierwszy pomiar z prędkością poniżej
ok. 3,6 km/h po ostatnim odcinku jazdy powyżej ok. 15 km/h. Postój na światłach kasuje się,
gdy auto znów rusza. Przy wolnej jeździe detektor wymaga co najmniej 6 sekund i przemieszczenia
ponad próg błędu. Liczy średnią prędkość w odcinku, żeby pojedyncze wahanie nie resetowało manewru.
Próg wynosi 1,90 m/s bez dodatkowych sygnałów, 1,30 m/s przy działającym czujniku kroków
lub 1,65 m/s przy opcjonalnym sygnale Bluetooth audio bez czujnika. Wykryte kroki blokują wolny manewr.
Przy braku czujnika bardzo wolna jazda może zostać uznana za spacer. Sygnał Bluetooth
Dotyczy również słuchawek. Nie identyfikuje konkretnego pojazdu. Gdy GPS zniknie, ostatni punkt jazdy musi mieścić
się w oknie czasowym zdarzenia. W przeciwnym razie potrzebny jest zapis ręczny.

Wymagane uprawnienia: lokalizacja „Zezwalaj zawsze”, „Aktywność fizyczna” i (opcjonalnie)
powiadomienia. Zalecane: wyłączenie optymalizacji baterii, bo inaczej Android może zablokować
start śledzenia w tle.

### Wygląd

Karta **Wygląd** na dole ekranu głównego: motyw **Systemowy** (zgodny z telefonem), **Jasny**
albo **Ciemny**. Wybór obowiązuje na wszystkich ekranach aplikacji (`ThemePrefs`).

### Wygląd i zrzuty ekranu

Język wizualny: oznakowanie drogowe (niebieski znak „P”, asfalt, beton, żółty pas). Tokeny kolorów
i style są w `res/values/themes.xml` (tryb ciemny: `res/values-night/themes.xml`). Krój pisma:
Atkinson Hyperlegible z `assets/fonts` (licencja: `licenses/AtkinsonHyperlegible-OFL.txt`),
nakładany przez `Fonts.apply()`.

Zrzuty ekranu bez emulatora (Robolectric z natywną grafiką, pliki w `gps-app/screenshots/`):

```bash
./gradlew testDebugUnitTest -Pscreenshots --tests '*ScreenshotTest*'
```

Biblioteki Robolectric są pobierane z mirrora Maven Central od Google (`settings.gradle`).

### Adres i historia

- Po zapisie aplikacja ustala **adres** miejsca (systemowy Geocoder, wymaga internetu)
  i pokazuje go na karcie i w powiadomieniu.
- **Historia parkowań** (przycisk pod kartami): 30 ostatnich miejsc. Dotknięcie otwiera mapę,
  przytrzymanie pozwala **przywrócić miejsce jako aktualne** albo je usunąć.

Biblioteki aplikacji obejmują Google Play Services, AndroidX Core oraz osmdroid.
Działa na Androidzie 7.0 lub nowszym (minSdk 24, targetSdk 36).
Identyfikator aplikacji od wersji 2.0: `pl.mojapozycja.gps` (pakiet kodu Java pozostaje `pl.gps.pozycja`).

## Budowanie

Wymagane: JDK 17+ i Android SDK (platforma 36).

```bash
cd gps-app
echo "sdk.dir=/ścieżka/do/android-sdk" > local.properties   # Android Studio robi to samo
./gradlew assembleDebug               # APK do testów: app/build/outputs/apk/debug/app-debug.apk
./gradlew assembleRelease             # APK do instalacji (wymaga klucza, patrz niżej)
./gradlew testDebugUnitTest           # testy jednostkowe (bez telefonu)
./gradlew connectedDebugAndroidTest   # testy na podłączonym telefonie / emulatorze
```

Można też po prostu otworzyć katalog `gps-app` w Android Studio.

## Klucz podpisu (ważne)

Android pozwala zainstalować aktualizację tylko wtedy, gdy jest podpisana **tym samym kluczem**
co zainstalowana wersja. Dlatego wersje do instalacji (release) podpisujemy stałym kluczem
`moja-pozycja-gps-release.jks`. **Klucza nie ma w repozytorium i nie może tam trafić**
(`.gitignore` blokuje `*.jks` i `keystore.properties`). Zgubienie klucza oznacza, że kolejną
wersję trzeba będzie instalować po odinstalowaniu poprzedniej (z utratą danych).

Lokalnie: utwórz `gps-app/keystore.properties`:

```properties
storeFile=/pełna/ścieżka/moja-pozycja-gps-release.jks
storePassword=...
keyAlias=mojapozycja
keyPassword=...
```

Albo ustaw zmienne środowiskowe `SIGNING_STORE_FILE`, `SIGNING_STORE_PASSWORD`,
`SIGNING_KEY_ALIAS`, `SIGNING_KEY_PASSWORD`. Bez klucza `assembleRelease` tworzy APK niepodpisany.

Wersja release jest zoptymalizowana przez R8.

## CI (GitHub Actions)

`.github/workflows/gps-app.yml` przy każdej zmianie w `gps-app/`:

1. uruchamia testy jednostkowe i lint, buduje APK debug,
2. jeśli są ustawione sekrety klucza, buduje **podpisany APK release** (artefakt `MojaPozycjaGPS-release`),
3. uruchamia testy na emulatorze z Androidem 14.

Sekrety (Settings → Secrets and variables → Actions → New repository secret):

| Sekret | Wartość |
|---|---|
| `ANDROID_KEYSTORE_BASE64` | plik `.jks` zakodowany w base64 (`base64 -w0 moja-pozycja-gps-release.jks`) |
| `ANDROID_KEYSTORE_PASSWORD` | hasło do pliku |
| `ANDROID_KEY_ALIAS` | `mojapozycja` |
| `ANDROID_KEY_PASSWORD` | hasło klucza (to samo co do pliku) |

Gotowy APK pobierzesz z zakładki **Actions** → wybrany przebieg → **Artifacts**.

## Wydanie nowej wersji

1. Podbij `versionCode` i `versionName` w `app/build.gradle` i opisz zmiany w `CHANGELOG.md`.
2. Actions → **„Android – wydanie wersji”** → **Run workflow**.
3. Workflow zbuduje podpisany APK i opublikuje go w GitHub Releases (tag `gps-vX.Y`).
   Najnowsza wersja jest zawsze pod stałym linkiem:
   `https://github.com/krzoskarol-beep/FDSFWDSFASD/releases/latest/download/MojaPozycjaGPS.apk`

## Inspiracje (open source)

Rozwiązania sprawdzone w innych projektach, zaimplementowane tu od nowa (te projekty nie mają
licencji open source, więc kod nie był kopiowany, tylko pomysły):

- [cssnr/parking-android](https://github.com/cssnr/parking-android) (ParKing): wyzwalacz
  Bluetooth auta, zasada „nie ustalaj pozycji po fakcie”, historia, adres, alert przy braku
  pozycji, wydania APK w GitHub Releases.
- [marinolabtech/CarDash](https://github.com/marinolabtech/CarDash): automatyczny zapis po
  zatrzymaniu po jeździe powyżej 15 km/h (ten sam próg co w `ParkingDetector`), ostrzeżenie
  o słabym sygnale GPS przed zapisem, kompas do auta.

## Diagnostyka

Na dole ekranu głównego jest przycisk **Diagnostyka**: stan uprawnień, optymalizacji baterii
i usług Google oraz dziennik zdarzeń z tła (wykrycie jazdy, start usługi, zapis parkingu, błędy).
Dziennik jest przechowywany tylko w telefonie (ostatnie ok. 500 wpisów); przycisk
**Udostępnij** pozwala go wysłać, np. przy zgłaszaniu problemu.

## Instalacja na telefonie

1. Skopiuj APK (najlepiej release) na telefon.
2. Otwórz plik i zezwól na instalację z nieznanych źródeł.
3. Przy pierwszym uruchomieniu zezwól na dostęp do lokalizacji (najlepiej „dokładnej”).

Pierwszy pomiar GPS pod gołym niebem trwa zwykle od kilku do kilkudziesięciu sekund.
W budynku GPS może nie złapać sygnału, wtedy aplikacja pokazuje mniej dokładną pozycję z sieci.

Wersje do 1.2 były podpisane tymczasowym kluczem debug. Przejście na 1.3 (klucz release)
wymaga jednorazowego odinstalowania starej wersji.
