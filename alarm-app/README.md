# Głośny Budzik

Budzik na Androida zrobiony po to, żeby naprawdę obudzić.

## Dlaczego jest głośny

- **Maksymalna głośność, zawsze.** W chwili dzwonienia głośność alarmu idzie na
  maksimum, a co pół sekundy jest przywracana. Przyciski głośności na ekranie
  budzika nie działają, więc nie da się go przyciszyć przez sen. Po wyłączeniu
  wraca poprzednia głośność.
- **Dźwięki zaprojektowane na głośność.** Zamiast plików audio aplikacja sama
  generuje fale prostokątne w pełnej skali (największa moc przy danym szczycie,
  ok. 1,4 raza więcej niż sinus) w paśmie 2–4 kHz, gdzie ucho jest najczulsze,
  a głośnik telefonu gra najgłośniej (jak czujniki dymu). Domyślny **Ekstremalny**
  to bardzo szybkie „wycie” 2,3 → 4 kHz (7 przelotów na sekundę, bez przerw), które
  cały czas trafia w rezonans głośnika. Do wyboru też Syrena, Dwutonowy, Pulsujący.
- Więcej niż maksimum głośnika nie da żadna aplikacja. Pomaga twardy blat albo pusty
  kubek (działa jak tuba); poduszka tłumi dźwięk.
- **Przebija tryb cichy i „Nie przeszkadzać”.** Gra jako alarm (`USAGE_ALARM`),
  a muzyka i inne dźwięki są na ten czas pauzowane.
- **Wibracje na maksimum i miganie latarką** (oba można wyłączyć).
- **Wyłączanie potrząsaniem** (domyślnie): 15, 30 albo 50 mocnych szarpnięć (powyżej
  1,8 g). Kto przestanie na dłużej niż 2,5 s, traci postęp, więc nie da się tego zrobić
  przez sen. Do wyboru też zadanie z matematyki (np. `7 × 14 + 36`) albo zwykły przycisk.
  Telefon bez akcelerometru dostaje zadanie zamiast potrząsania.
  Drzemka (5/10/15 min) zawsze jednym dotknięciem.
- Bez reakcji przez 20 minut alarm sam przechodzi w drzemkę.

## Niezawodność

- Alarmy ustawiane przez `AlarmManager.setAlarmClock`: dzwonią co do minuty także
  w trybie oszczędzania baterii (Doze), w pasku stanu widać ikonę budzika.
- Po restarcie telefonu, aktualizacji aplikacji i zmianie czasu lub strefy alarmy
  są ustawiane od nowa.
- Ekran budzika pokazuje się na zablokowanym telefonie (powiadomienie pełnoekranowe).
  Gdy telefon nie pozwoli na odtwarzacz PCM, gra systemowy dźwięk alarmu zamiast ciszy.
- Aplikacja sama pokazuje, czego brakuje (dokładne alarmy, powiadomienia,
  powiadomienia pełnoekranowe na Androidzie 14+), i otwiera właściwe ustawienia.

## Uprawnienia

`USE_EXACT_ALARM` / `SCHEDULE_EXACT_ALARM` (dokładne alarmy), `RECEIVE_BOOT_COMPLETED`,
`FOREGROUND_SERVICE` + `FOREGROUND_SERVICE_MEDIA_PLAYBACK` (dzwonienie w tle), `WAKE_LOCK`,
`POST_NOTIFICATIONS`, `USE_FULL_SCREEN_INTENT`, `VIBRATE`. Latarka nie wymaga dostępu
do aparatu. **Brak internetu, lokalizacji, plików i mikrofonu.**

## Budowanie

Java, minSdk 26 (Android 8.0), targetSdk 36, Gradle przez `./gradlew`.

```bash
cd alarm-app
./gradlew testDebugUnitTest lintDebug assembleDebug
./gradlew testDebugUnitTest -Pscreenshots --tests '*ScreenshotTest*'   # PNG w alarm-app/screenshots/
```

Testy na urządzeniu (`app/src/androidTest`) uruchamia CI na emulatorze z Androidem 14.
Podpisana wersja release wymaga klucza: zmienne `SIGNING_STORE_FILE`, `SIGNING_STORE_PASSWORD`,
`SIGNING_KEY_ALIAS`, `SIGNING_KEY_PASSWORD` albo plik `alarm-app/keystore.properties`
(oba poza repozytorium).
