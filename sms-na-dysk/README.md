# SMS na Dysk (Android)

Aplikacja zapisuje każdy przychodzący SMS jako plik `.txt` w folderze **SMS-y** na Dysku Google.
Telefon wysyła SMS-a (HTTPS, JSON) do własnego skryptu Google Apps Script (`apps-script/Code.gs`),
a skrypt tworzy plik na Dysku. Adres skryptu i token są w zaszyfrowanych ustawieniach telefonu,
w repozytorium nie ma żadnych sekretów.

Kod odtworzony z APK 1.0 (oryginalne źródła nie były dostępne) i poprawiony w wersji 1.1.

## Zmiany w 1.1
- Usunięte zbędne uprawnienie `READ_SMS` (wystarcza `RECEIVE_SMS`).
- Odbiór SMS-a w tle (`goAsync`), a nie w głównym wątku. Gdy zaszyfrowanych ustawień nie da się
  odczytać, SMS nie przepada: trafia do kolejki z filtrami domyślnymi, a błąd odbioru daje powiadomienie.
- Wysyłka: chwilowy błąd odczytu ustawień ponawia wysyłkę zamiast ją porzucać.
- Odpowiedź skryptu `PONOW: …` (skrypt w wersji 2) = błąd chwilowy z czytelnym statusem.
- Wersja release (bez `debuggable`), podpisana własnym kluczem; `security-crypto` 1.1.0 (stabilna).
- Motyw `Theme.SmsNaDysk`, usunięte nieużywane ustawienie `messageType`.

## Budowanie
```bash
echo "sdk.dir=/ścieżka/do/android-sdk" > local.properties
./gradlew testDebugUnitTest lintDebug assembleRelease
```
Podpis release: plik `keystore.properties` (storeFile, storePassword, keyAlias, keyPassword)
albo zmienne `SIGNING_STORE_FILE`, `SIGNING_STORE_PASSWORD`, `SIGNING_KEY_ALIAS`, `SIGNING_KEY_PASSWORD`.
Klucz i `keystore.properties` są w `.gitignore` i nigdy nie trafiają do repozytorium.
Kolejne wersje muszą być podpisane tym samym kluczem, inaczej nie zainstalują się jako aktualizacja.
