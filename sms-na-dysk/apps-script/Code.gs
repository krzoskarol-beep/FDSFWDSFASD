/**
 * SMS na Dysk – odbiornik SMS-ów jako aplikacja internetowa Google Apps Script.
 *
 * Wdrożenie: Wykonaj jako: Ja, Kto ma dostęp: Każdy.
 * Zabezpieczenie: tajny token zapisany we właściwościach skryptu (SMS_TOKEN).
 * Uruchom raz funkcję ustawToken(), skopiuj token z dziennika i wklej w aplikacji.
 *
 * Wersja 2 – zmiany względem wersji 1:
 *  - ochrona przed duplikatami trzyma identyfikatory SMS-ów przez 14 dni
 *    (we właściwościach skryptu, a nie w pamięci podręcznej na 6 godzin),
 *  - blokada (LockService): równoczesne ponowienia tego samego SMS-a nie zapiszą go dwa razy,
 *  - limity długości po stronie serwera (tekst, nadawca), żeby nikt nie zapchał Dysku,
 *  - folder zapamiętany po identyfikatorze: przeniesienie lub zmiana nazwy folderu
 *    nie tworzy nowego,
 *  - nazwy plików się nie powtarzają (dopisek _2, _3 …),
 *  - czas przyjmowany jako liczba ms, liczba sekund, tekst z cyframi albo data ISO,
 *  - znaki nowej linii w nadawcy nie mogą dopisać fałszywych linii nagłówka pliku,
 *  - błędy chwilowe (zajęta blokada, błąd Dysku) nie gubią SMS-a: aplikacja traktuje
 *    każdą odpowiedź {ok:false} jako błąd trwały i porzuca SMS-a, więc przy takich błędach
 *    skrypt odpowiada zwykłym tekstem (nie JSON-em) – aplikacja uznaje to za błąd sieci
 *    i ponawia wysyłkę później.
 *
 * Format zapytania i odpowiedzi jest taki sam jak w wersji 1, więc aplikacji nie trzeba zmieniać.
 * Po wklejeniu: Wdróż → Zarządzaj wdrożeniami → ołówek → Wersja: Nowa wersja → Wdróż
 * (adres URL zostaje ten sam, token też).
 */

var NAZWA_FOLDERU = 'SMS-y';
var STREFA = 'America/Chicago';   // np. 'Europe/Warsaw' dla czasu polskiego

var MAX_TEKST = 5000;             // znaków tekstu SMS-a (aplikacja i tak obcina do 2500)
var MAX_NADAWCA = 100;            // znaków nadawcy
var MAX_ID = 64;                  // znaków identyfikatora SMS-a
var DNI_PAMIECI_ID = 14;          // jak długo pamiętamy identyfikatory (ponowienia mogą trwać ponad dobę)
var MAX_WPISOW_ID = 3000;         // górny limit wpisów (magazyn właściwości ma limit 500 KB)
var CZEKAJ_NA_BLOKADE_MS = 20000;

var KLUCZ_TOKEN = 'SMS_TOKEN';
var KLUCZ_FOLDER = 'FOLDER_ID';
var KLUCZ_CZYSZCZENIE = 'OSTATNIE_CZYSZCZENIE';
var PREFIKS_ID = 'id_';
var DOBA_MS = 24 * 60 * 60 * 1000;

/** Jednorazowa konfiguracja: generuje losowy token, zapisuje go i wypisuje w dzienniku. */
function ustawToken() {
  var token = (Utilities.getUuid() + Utilities.getUuid()).replace(/-/g, '');
  PropertiesService.getScriptProperties().setProperty(KLUCZ_TOKEN, token);
  // Upewnij się, że folder istnieje (i że Drive jest autoryzowany).
  var folder = znajdzLubUtworzFolder_();
  Logger.log('TOKEN (skopiuj do aplikacji): ' + token);
  Logger.log('Folder "' + folder.getName() + '" gotowy (id: ' + folder.getId() + ').');
  return token;
}

/** Prosty test w przeglądarce: otwarcie adresu /exec pokazuje, że wdrożenie działa. */
function doGet(e) {
  return json_({ ok: true, info: 'SMS na Dysk działa. Wysyłaj SMS-y metodą POST.' });
}

function doPost(e) {
  var wynik = obsluzSms_(e);
  if (wynik.ponow) {
    // Celowo NIE JSON: aplikacja ponawia tylko wtedy, gdy odpowiedź nie jest JSON-em.
    return ContentService.createTextOutput('PONOW: ' + wynik.error)
      .setMimeType(ContentService.MimeType.TEXT);
  }
  return json_(wynik);
}

/**
 * Cała logika zapisu; zwraca zwykły obiekt (doPost zamienia go na odpowiedź).
 * {ok:false, error} = błąd trwały (aplikacja nie ponawia),
 * {ok:false, ponow:true, error} = błąd chwilowy (aplikacja ponowi wysyłkę).
 */
function obsluzSms_(e) {
  var dane;
  try {
    dane = JSON.parse((e && e.postData && e.postData.contents) || '{}');
  } catch (err) {
    return { ok: false, error: 'Błędne dane (to nie jest JSON).' };
  }
  if (!dane || typeof dane !== 'object') {
    return { ok: false, error: 'Błędne dane (to nie jest JSON).' };
  }

  var wlasciwosci = PropertiesService.getScriptProperties();
  var zapisany = wlasciwosci.getProperty(KLUCZ_TOKEN);
  if (!zapisany) {
    return { ok: false, error: 'Token nie jest ustawiony (uruchom ustawToken).' };
  }
  if (!rowne_(String(dane.token || ''), zapisany)) {
    return { ok: false, error: 'Zły token.' };
  }

  // Od tego miejsca nadawca jest uwierzytelniony.
  var blokada = LockService.getScriptLock();
  if (!blokada.tryLock(CZEKAJ_NA_BLOKADE_MS)) {
    return { ok: false, ponow: true, error: 'Serwer zajęty, spróbuj ponownie.' };
  }
  try {
    var id = dane.id != null && String(dane.id) !== '' ? String(dane.id).substring(0, MAX_ID) : null;
    var kluczId = id ? PREFIKS_ID + id : null;

    // Zabezpieczenie przed duplikatami przy ponowieniu wysyłki (ten sam id).
    if (kluczId) {
      var wpis = wlasciwosci.getProperty(kluczId);
      if (wpis) {
        return { ok: true, fileId: wpis.split('|')[0], duplikat: true };
      }
    }

    var nadawca = jednaLinia_(String(dane.sender == null ? '' : dane.sender));
    nadawca = obetnij_(nadawca, MAX_NADAWCA) || 'nieznany';
    var tekst = String(dane.text == null ? '' : dane.text);
    if (tekst.length > MAX_TEKST) {
      tekst = obetnij_(tekst, MAX_TEKST) + '\n[… obcięto]';
    }
    var czas = parsujCzas_(dane.timestamp);

    var folder = znajdzLubUtworzFolder_();
    var podstawa = Utilities.formatDate(czas, STREFA, 'yyyy-MM-dd_HH-mm-ss') +
      '_' + oczyscNadawce_(nadawca);
    var nazwaPliku = wolnaNazwa_(folder, podstawa, '.txt');
    var zawartosc =
      'Data: ' + Utilities.formatDate(czas, STREFA, 'yyyy-MM-dd') + '\n' +
      'Godzina: ' + Utilities.formatDate(czas, STREFA, 'HH:mm:ss') + ' (' + STREFA + ')\n' +
      'Nadawca: ' + nadawca + '\n' +
      '\n' +
      tekst + '\n';

    var plik = folder.createFile(nazwaPliku, zawartosc, MimeType.PLAIN_TEXT);
    if (kluczId) {
      wlasciwosci.setProperty(kluczId, plik.getId() + '|' + new Date().getTime());
    }
    wyczyscStareId_(wlasciwosci, false);
    return { ok: true, fileId: plik.getId() };
  } catch (err) {
    // Np. chwilowy błąd Dysku – niech aplikacja spróbuje ponownie.
    return { ok: false, ponow: true, error: String(err && err.message ? err.message : err) };
  } finally {
    blokada.releaseLock();
  }
}

/**
 * Folder zapamiętany po identyfikatorze. Przeniesiony albo przemianowany folder dalej działa.
 * Gdy go nie ma (usunięty / w koszu), szuka folderu o nazwie NAZWA_FOLDERU w Moim Dysku,
 * a w ostateczności tworzy nowy.
 */
function znajdzLubUtworzFolder_() {
  var wlasciwosci = PropertiesService.getScriptProperties();
  var folderId = wlasciwosci.getProperty(KLUCZ_FOLDER);
  if (folderId) {
    try {
      var zapamietany = DriveApp.getFolderById(folderId);
      if (!zapamietany.isTrashed()) {
        return zapamietany;
      }
    } catch (err) {
      // Folder usunięty na stałe albo brak dostępu – szukamy dalej.
    }
  }
  var folder = null;
  var it = DriveApp.getRootFolder().getFoldersByName(NAZWA_FOLDERU);
  while (it.hasNext()) {
    var f = it.next();
    if (!f.isTrashed()) {
      folder = f;
      break;
    }
  }
  if (!folder) {
    folder = DriveApp.getRootFolder().createFolder(NAZWA_FOLDERU);
  }
  wlasciwosci.setProperty(KLUCZ_FOLDER, folder.getId());
  return folder;
}

/** Zwraca nazwę, której jeszcze nie ma w folderze: podstawa.txt, podstawa_2.txt, … */
function wolnaNazwa_(folder, podstawa, rozszerzenie) {
  var nazwa = podstawa + rozszerzenie;
  for (var n = 2; n < 1000 && folder.getFilesByName(nazwa).hasNext(); n++) {
    nazwa = podstawa + '_' + n + rozszerzenie;
  }
  return nazwa;
}

/**
 * Czas SMS-a: liczba ms, liczba sekund, tekst z samych cyfr albo data ISO.
 * Brak, błąd albo wartość nierealna (sprzed 2000 r. lub ponad dobę w przyszłości) → teraz.
 */
function parsujCzas_(v) {
  var teraz = new Date();
  if (v === null || v === undefined || v === '') return teraz;
  var d;
  var s = String(v).trim();
  if (typeof v === 'number' || /^\d+(\.\d+)?$/.test(s)) {
    var n = Number(s);
    if (n < 1e11) n *= 1000;  // sekundy → milisekundy
    d = new Date(n);
  } else {
    d = new Date(s);
  }
  var t = d.getTime();
  if (isNaN(t) || t < Date.UTC(2000, 0, 1) || t > teraz.getTime() + DOBA_MS) {
    return teraz;
  }
  return d;
}

/**
 * Usuwa identyfikatory starsze niż DNI_PAMIECI_ID dni i przycina ich liczbę do MAX_WPISOW_ID.
 * Bez `wymus` robi to najwyżej raz na dobę.
 */
function wyczyscStareId_(wlasciwosci, wymus) {
  var teraz = new Date().getTime();
  var ostatnie = Number(wlasciwosci.getProperty(KLUCZ_CZYSZCZENIE) || 0);
  if (!wymus && teraz - ostatnie < DOBA_MS) return 0;

  var wszystkie = wlasciwosci.getProperties();
  var granica = teraz - DNI_PAMIECI_ID * DOBA_MS;
  var wpisy = [];
  var doUsuniecia = [];
  for (var klucz in wszystkie) {
    if (klucz.indexOf(PREFIKS_ID) !== 0) continue;
    var kiedy = Number(String(wszystkie[klucz]).split('|')[1] || 0);
    if (kiedy < granica) {
      doUsuniecia.push(klucz);
    } else {
      wpisy.push({ klucz: klucz, kiedy: kiedy });
    }
  }
  if (wpisy.length > MAX_WPISOW_ID) {
    wpisy.sort(function (a, b) { return a.kiedy - b.kiedy; });
    for (var i = 0; i < wpisy.length - MAX_WPISOW_ID; i++) {
      doUsuniecia.push(wpisy[i].klucz);
    }
  }
  for (var j = 0; j < doUsuniecia.length; j++) {
    wlasciwosci.deleteProperty(doUsuniecia[j]);
  }
  wlasciwosci.setProperty(KLUCZ_CZYSZCZENIE, String(teraz));
  return doUsuniecia.length;
}

/** Ręczne czyszczenie pamięci identyfikatorów (można uruchomić z edytora). */
function wyczyscPamiecId() {
  var usuniete = wyczyscStareId_(PropertiesService.getScriptProperties(), true);
  Logger.log('Usunięto starych identyfikatorów: ' + usuniete);
}

/**
 * Test z edytora (bez wdrażania): zapisuje próbny SMS, potem wysyła go drugi raz
 * i sprawdza, że drugi raz rozpoznano duplikat. Tworzy jeden plik z „TEST-SKRYPTU” w nazwie.
 */
function testZapisu() {
  var token = PropertiesService.getScriptProperties().getProperty(KLUCZ_TOKEN);
  var tresc = JSON.stringify({
    token: token,
    id: 'test-' + Utilities.getUuid(),
    sender: 'TEST-SKRYPTU',
    text: 'Próbny SMS z funkcji testZapisu.',
    timestamp: new Date().getTime()
  });
  var e = { postData: { contents: tresc } };
  var pierwszy = obsluzSms_(e);
  var drugi = obsluzSms_(e);
  Logger.log('Pierwszy zapis: ' + JSON.stringify(pierwszy));
  Logger.log('Ponowienie:     ' + JSON.stringify(drugi));
  Logger.log(pierwszy.ok && drugi.duplikat && drugi.fileId === pierwszy.fileId
    ? 'OK – zapis i ochrona przed duplikatem działają.'
    : 'BŁĄD – sprawdź komunikaty powyżej.');
}

/** Zostawia litery, cyfry, + _ . - ; resztę zamienia na _ (nazwa pliku). */
function oczyscNadawce_(s) {
  var c = s.replace(/[^A-Za-z0-9+_.\-]/g, '_').substring(0, 40);
  return c.length ? c : 'nieznany';
}

/** Zamienia znaki sterujące (w tym nowe linie) na spacje, żeby nadawca był jedną linią. */
function jednaLinia_(s) {
  return s.replace(/[\u0000-\u001F\u007F\u2028\u2029]+/g, ' ').trim();
}

/** Obcina do max znaków, nie rozcinając pary zastępczej (np. emoji). */
function obetnij_(s, max) {
  if (s.length <= max) return s;
  var c = s.substring(0, max);
  var ostatni = c.charCodeAt(c.length - 1);
  if (ostatni >= 0xD800 && ostatni <= 0xDBFF) c = c.substring(0, c.length - 1);
  return c;
}

/** Porównanie bez przerywania po pierwszej różnicy. */
function rowne_(a, b) {
  if (a.length !== b.length) return false;
  var w = 0;
  for (var i = 0; i < a.length; i++) {
    w |= a.charCodeAt(i) ^ b.charCodeAt(i);
  }
  return w === 0;
}

function json_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj))
    .setMimeType(ContentService.MimeType.JSON);
}
