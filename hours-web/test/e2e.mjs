// Test całej aplikacji w przeglądarce (ekran iPhone'a 13, strefa Nowego Jorku).
// Uruchomienie: TZ=America/New_York node test/e2e.mjs  [katalog-na-zrzuty]
import { createRequire } from 'node:module';
import { createServer } from 'node:http';
import { readFile, mkdir } from 'node:fs/promises';
import { extname, join, normalize } from 'node:path';
import assert from 'node:assert/strict';
import * as C from '../core.js';

const { chromium, devices } = createRequire(import.meta.url)('playwright');

const ROOT = new URL('..', import.meta.url).pathname;
const SHOTS = process.argv[2] || join(ROOT, 'test', 'screenshots');
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml',
  '.png': 'image/png', '.webmanifest': 'application/manifest+json' };

const server = createServer(async (req, res) => {
  const path = normalize(decodeURIComponent(new URL(req.url, 'http://x').pathname)).replace(/^(\.\.[/\\])+/, '');
  const file = path.endsWith('/') ? path + 'index.html' : path;
  try {
    const body = await readFile(join(ROOT, file));
    res.writeHead(200, { 'content-type': TYPES[extname(file)] || 'application/octet-stream' });
    res.end(body);
  } catch { res.writeHead(404); res.end(); }
}).listen(0);
const URL0 = `http://localhost:${server.address().port}/`;

const browser = await chromium.launch();
const ctx = await browser.newContext({ ...devices['iPhone 13'], timezoneId: 'America/New_York', locale: 'pl-PL', acceptDownloads: true });
const page = await ctx.newPage();
const errors = [];
page.on('pageerror', e => errors.push(String(e)));
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
await mkdir(SHOTS, { recursive: true });
const db = () => page.evaluate(() => window.__godziny.db());
const set = (sel, v) => page.locator(sel).evaluate((el, val) => { el.value = val; el.dispatchEvent(new Event('change')); }, v);
let step = 0;
const ok = msg => console.log(`ok ${++step} - ${msg}`);

try {
  await page.goto(URL0);
  assert.equal(await page.title(), 'Godziny Pracy');
  assert.equal(await page.textContent('#rateBtn'), '$34.00/h  ✎');
  assert.equal((await db()).firstDay, 0);                     // tydzień od niedzieli (USA)
  ok('start: tytuł, stawka $34, tydzień od niedzieli');

  await page.click('#clockBtn');
  assert.equal(await page.textContent('#clockBtn'), 'Clock Out');
  assert.equal((await db()).entries.length, 1);
  await page.click('#clockBtn');
  assert.equal((await db()).entries.length, 0);
  assert.match(await page.textContent('#toast'), /krótsza niż minuta/);
  ok('Clock In → Clock Out po chwili: zmiana < 1 min nie jest zapisywana');

  // Wpis ręczny: wczoraj 08:00–16:30, przerwa 30 min ⇒ 8:00 h = $272.00
  const now = Date.now();
  const y = C.addDays(C.dayStart(now), -1);
  await page.click('#addEntry');
  await set('#fDate', C.fmtISO(y));
  await set('#fStart', '08:00');
  await set('#fEnd', '16:30');
  await page.click('#breakRow [data-break="30"]');
  assert.match(await page.textContent('#fSummary'), /^8:00 h {2}· {2}\$272\.00/);
  await page.screenshot({ path: join(SHOTS, 'edycja.png') });
  await page.click('#fSave');
  let e = (await db()).entries[0];
  assert.deepEqual([e.start, e.end, e.breakMin, e.manual], [C.atTime(y, 8, 0), C.atTime(y, 16, 30), 30, true]);
  assert.match(await page.textContent('#entryList'), /08:00 – 16:30.*przerwa 0:30; dodano ręcznie/s);
  ok('dodanie wpisu ręcznie z przerwą: 8:00 h, $272.00');

  await page.click(`#entryList .row[data-id="${e.id}"]`);
  await page.click('#adjustRow [data-delta="-15"]');
  await page.click('#fSave');
  e = (await db()).entries[0];
  assert.equal(C.minutes(e, 0), 7 * 60 + 45);
  assert.equal(await page.textContent('#weekPay'), '$263.50');
  ok('edycja −15 min: 7:45 h, tydzień $263.50');

  // Raport miesiąca (miesiąc wpisu)
  await page.click('#monthReportBtn');
  if ((await page.textContent('#repLabel')) !== C.monthLabel(C.monthStart(y))) await page.click('#repPrev');
  const month = await page.textContent('#reportText');
  assert.match(month, /^RAPORT MIESIĘCZNY — GODZINY PRACY/);
  assert.match(month, new RegExp(`${C.fmtDM(y)}  08:00–16:15    7:45 h    \\$263\\.50`));
  assert.match(month, /DO WYPŁATY: {2}\$263\.50 brutto/);
  await page.screenshot({ path: join(SHOTS, 'raport-miesiac.png') });
  await page.click('#repClose');
  ok('raport miesiąca: wiersz wpisu i suma $263.50');

  // Layover: $150 za dzień bez pracy (przedwczoraj, jeśli w tym tygodniu; inaczej wczoraj w tygodniu wpisu)
  const ld = C.weekStart(C.addDays(y, -1), 0) === C.weekStart(y, 0) ? C.addDays(y, -1) : y;
  await page.click('#addLayover');
  assert.equal(await page.inputValue('#lAmount'), '150');
  await set('#lDate', C.fmtISO(ld));
  await page.click('#lSave');
  let lays = (await db()).entries.filter(C.isLayover);
  assert.equal(lays.length, 1);
  assert.equal(lays[0].flatCents, 15000);
  if (ld === y) {   // ten sam dzień co wpis: drugi layover tego dnia odrzucony
    await page.click('#addLayover'); await set('#lDate', C.fmtISO(ld)); await page.click('#lSave');
    assert.match(await page.textContent('#lError'), /już layover/);
    await page.click('#lCancel');
  }
  assert.equal(await page.textContent('#weekPay'), '$413.50');                 // 263.50 + 150
  await page.click('#monthReportBtn');
  if ((await page.textContent('#repLabel')) !== C.monthLabel(C.monthStart(y))) await page.click('#repPrev');
  if (C.monthStart(ld) === C.monthStart(y)) {
    assert.match(await page.textContent('#reportText'), /Layover: {5}1 dzień {2}\$150\.00\nDO WYPŁATY: {2}\$413\.50 brutto/);
  }
  await page.click('#repClose');
  await page.click(`#entryList .row[data-id="${lays[0].id}"]`);
  await page.click('#lDelete');
  assert.equal((await db()).entries.filter(C.isLayover).length, 0);
  await page.click('#undoBtn');
  assert.equal((await db()).entries.filter(C.isLayover).length, 1);
  ok('layover $150: suma tygodnia, raport miesiąca, usunięcie i Cofnij');

  // Zmiana przez północ (dwa dni temu 23:00 → wczoraj 05:00): podział i Cofnij
  {
    const label0 = await page.textContent('#weekLabel');            // tydzień oglądany przed krokiem
    const d2 = C.addDays(y, -1), from = d2 + 23 * 3600e3, to = C.atTime(y, 5, 0);
    await page.evaluate(([f, t]) => {
      const d = window.__godziny.db();
      d.entries.push({ id: 900, start: f, end: t, breakMin: 0, rateCents: 3400, origStart: f, origEnd: t, manual: false, flatCents: 0 });
    }, [from, to]);
    await page.click('#prevWeek'); await page.click('#nextWeek').catch(() => {});
    await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
    if (!(await page.isVisible('#entryList .row[data-id="900"]'))) await page.click('#prevWeek');
    await page.click('#entryList .row[data-id="900"]');
    assert.match(await page.textContent('#fSplit'), /^Podziel o północy: /);
    await page.click('#fSplit');
    const parts = (await db()).entries.filter(x => x.origStart === from);
    assert.equal(parts.length, 2);
    assert.deepEqual(parts.map(x => [x.start, x.end]).sort((a, b) => a[0] - b[0]), [[from, y], [y, to]]);
    await page.click('#undoBtn');
    const merged = (await db()).entries.filter(x => x.origStart === from);
    assert.deepEqual(merged.map(x => [x.start, x.end]), [[from, to]]);
    await page.evaluate(() => { const d = window.__godziny.db(); d.entries = d.entries.filter(x => x.id !== 900); });
    await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
    for (let i = 0; i < 3 && (await page.textContent('#weekLabel')) !== label0; i++) {
      await page.click(i === 0 && !(await page.isDisabled('#nextWeek')) ? '#nextWeek' : '#prevWeek');
    }
    assert.equal(await page.textContent('#weekLabel'), label0);
  }
  ok('zmiana przez północ: „Podziel o północy” i Cofnij');

  // Usunięcie dnia i „Cofnij”
  const before = (await db()).entries.length;
  await page.click(`#entryList .dayhead[data-day="${C.dayStart(y)}"]`);
  await page.click('#dayDelete');
  assert.ok((await db()).entries.length < before);
  assert.equal(await page.isVisible('#undoBar'), true);
  await page.click('#undoBtn');
  assert.equal((await db()).entries.length, before);
  ok('usuń dzień → Cofnij przywraca wpis');

  // Kopia CSV: eksport (pobranie w Chromium) i przywrócenie z tego samego pliku
  await page.click('#rateBtn');
  const [dl] = await Promise.all([page.waitForEvent('download'), page.click('#sExport')]);
  const csvPath = join(SHOTS, 'kopia.csv');
  await dl.saveAs(csvPath);
  const parsed = C.csvParse(await readFile(csvPath, 'utf8'));
  assert.equal(parsed.entries.length, 2);
  assert.equal(parsed.entries.find(x => !C.isLayover(x)).breakMin, 30);
  assert.equal(parsed.entries.find(C.isLayover).flatCents, 15000);
  await page.setInputFiles('#sFile', csvPath);          // „Przywróć” w tym samym oknie
  await page.click('#askYes');
  assert.equal((await db()).entries.length, 2);
  ok('eksport CSV i przywrócenie z pliku');

  // Ustawienia: stawka $40 tylko od bieżącego tygodnia, motyw ciemny
  await page.click('#rateBtn');
  await page.fill('#sRate', '40');
  await page.click('#sTheme input[value="dark"]');
  await page.click('#settingsForm button[type="submit"]');
  assert.equal(await page.textContent('#rateBtn'), '$40.00/h  ✎');
  assert.equal(await page.getAttribute('html', 'data-theme'), 'dark');
  const expectRate = C.weekStart(y, 0) === C.weekStart(now, 0) ? 4000 : 3400;
  assert.equal((await db()).entries.find(x => !C.isLayover(x)).rateCents, expectRate);
  ok('zmiana stawki nie rusza poprzednich tygodni; motyw ciemny');

  // Trwająca zmiana do zrzutu ekranu
  await page.click('#clockBtn');
  await page.evaluate(() => { const d = window.__godziny.db(); d.entries.find(x => x.end === 0).start -= 2 * 3600e3 + 14 * 60e3; });
  await page.click('#thisWeek').catch(() => {});
  await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
  await page.waitForTimeout(1100);
  await page.screenshot({ path: join(SHOTS, 'ekran-ciemny.png'), fullPage: true });
  await page.click('#rateBtn');
  await page.click('#sTheme input[value="light"]');
  await page.click('#settingsForm button[type="submit"]');
  await page.screenshot({ path: join(SHOTS, 'ekran.png'), fullPage: true });
  ok('zrzuty ekranu');

  // Tryb offline po zainstalowaniu service workera
  await page.evaluate(() => navigator.serviceWorker.ready);
  await page.reload();
  await ctx.setOffline(true);
  await page.reload();
  assert.equal(await page.title(), 'Godziny Pracy');
  assert.equal((await db()).entries.length, 3);
  await ctx.setOffline(false);
  ok('działa offline i dane zostają po ponownym uruchomieniu');

  // Za późny Clock In: nowy wpis nachodzący na trwającą zmianę → „Zacznij trwającą zmianę od …”
  {
    const run = (await db()).entries.find(x => x.end === 0);
    await page.click('#addEntry');
    const s0 = run.start - 2 * 3600e3 - 9 * 60e3;               // 2:09 h przed Clock In
    await set('#fDate', C.fmtISO(s0));
    await set('#fStart', C.fmtHM(s0));
    await set('#fEnd', C.fmtHM(Date.now()));
    await page.click('#fSave');
    assert.match(await page.textContent('#fError'), /^Nakłada się/);
    assert.match(await page.textContent('#fFix'), /^Zacznij trwającą zmianę od /);
    await page.click('#fFix');
    const moved = (await db()).entries.find(x => x.end === 0);
    assert.equal(moved.start, s0 - (s0 % 60e3));
    assert.equal(moved.origStart, run.origStart);
  }
  ok('za późny Clock In: przesunięcie początku trwającej zmiany z „Nowego wpisu”');

  // Dotknięcie licznika: sama godzina rozpoczęcia, zmiana trwa dalej; „po teraz” = wczoraj
  {
    const before = (await db()).entries.find(x => x.end === 0);
    const target = before.start - 30 * 60e3 - (before.start % 60e3);   // 30 min wcześniej, wolny czas
    await page.click('#timer');
    await page.fill('#rsTime', C.fmtHM(target));
    await page.click('#rsSave');
    assert.equal(await page.isVisible('#rsError'), false);
    const after = (await db()).entries.find(x => x.end === 0);
    assert.ok(after, 'zmiana trwa dalej');
    assert.equal(after.id, before.id);
    assert.equal(after.start, target);
    // ta sama godzina, gdy jest „po teraz”, oznacza wczoraj
    const tt = new Date(target);
    assert.equal(C.runningStartAt(Date.now(), tt.getHours(), tt.getMinutes(), Date.now()) <= Date.now(), true);
    assert.match(await page.textContent('#undoText'), /trwa dalej/);
    await page.click('#undoBtn');
    assert.equal((await db()).entries.find(x => x.end === 0).start, before.start);
  }
  ok('dotknięcie licznika: zmiana godziny rozpoczęcia, zmiana trwa dalej, Cofnij');

  // Koszty: autostrada (zwrot) z szybkiego opisu i potrącenie
  {
    const pay0 = await page.textContent('#weekPay');
    const toCents = t => Math.round(Number(t.replace(/[$,]/g, '')) * 100);
    await page.click('#addExpense');
    await page.click('#xSave');
    assert.match(await page.textContent('#xError'), /Wpisz kwotę/);
    await page.click('#xPresets button:first-child');
    assert.equal(await page.inputValue('#xLabel'), 'Autostrada (toll)');
    await page.fill('#xAmount', '12.50');
    await page.click('#xSave');
    await page.click('#addExpense');
    await page.fill('#xLabel', 'Kaucja, sprzęt');
    await page.fill('#xAmount', 'abc');
    await page.check('#xDeduct');
    await page.click('#xSave');
    assert.match(await page.textContent('#xError'), /Wpisz kwotę/);       // nie zapisano −$0.01
    await page.fill('#xAmount', '50');
    await page.click('#xSave');
    const costs = (await db()).entries.filter(C.isExpense);
    assert.deepEqual(costs.map(e => [e.label, e.expenseCents]), [['Autostrada (toll)', 1250], ['Kaucja, sprzęt', -5000]]);
    assert.equal(toCents(await page.textContent('#weekPay')), toCents(pay0) + 1250 - 5000);
    await page.click('#weekReportBtn');
    assert.match(await page.textContent('#reportText'), /Zwroty: {6}\+\$12\.50 \(1 poz\.\)\nPotrącenia: {2}-\$50\.00 \(1 poz\.\)/);
    await page.click('#repClose');
  }
  ok('koszty: autostrada (zwrot) i potrącenie, suma tygodnia i raport');

  // Aktualizacja z 1.9: zapisany poniedziałek → jednorazowo niedziela
  await page.evaluate(() => {
    const raw = JSON.parse(localStorage.getItem('godziny-pracy-v1'));
    raw.firstDay = 1; delete raw.weekMigrated;
    localStorage.setItem('godziny-pracy-v1', JSON.stringify(raw));
  });
  await page.reload();
  assert.equal((await db()).firstDay, 0);
  ok('aktualizacja: zapisany poniedziałek przestawiony na niedzielę');

  assert.deepEqual(errors, []);
  ok('brak błędów JavaScript');
  console.log(`\n# ${step} kroków, wszystkie zaliczone`);
} catch (err) {
  await page.screenshot({ path: join(SHOTS, 'blad.png'), fullPage: true }).catch(() => {});
  console.error(err);
  if (errors.length) console.error('Błędy strony:', errors);
  process.exitCode = 1;
} finally {
  await browser.close();
  server.close();
}
