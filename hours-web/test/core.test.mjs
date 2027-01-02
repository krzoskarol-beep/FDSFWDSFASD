// Testy logiki wersji webowej. Uruchamiać ze strefą Nowego Jorku (jak próbka z Androida):
//   TZ=America/New_York node --test test/
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as C from '../core.js';

const fx = name => readFileSync(new URL(`./fixtures/${name}`, import.meta.url), 'utf8');
const t = (y, mo, d, h, mi) => new Date(y, mo - 1, d, h, mi).getTime();
const { HOUR: H, MINUTE: M } = C;

test('strefa czasowa testów', () => {
  assert.equal(Intl.DateTimeFormat().resolvedOptions().timeZone, 'America/New_York');
});

test('tydzień od poniedziałku, niedzieli i dowolnego dnia', () => {
  const wed = t(2026, 11, 25, 14, 30);
  assert.equal(C.weekStart(wed, 1), t(2026, 11, 23, 0, 0));
  assert.equal(C.weekStart(wed, 0), t(2026, 11, 22, 0, 0));
  assert.equal(C.weekStart(wed, 4), t(2026, 11, 19, 0, 0));          // od czwartku
  assert.equal(C.weekStart(t(2026, 11, 29, 23, 59), 1), t(2026, 11, 23, 0, 0));
});

test('dodawanie tygodni przez zmianę czasu (USA, 1.11.2026)', () => {
  const w = C.weekStart(t(2026, 10, 28, 12, 0), 1);
  assert.equal(C.addWeeks(w, 1), t(2026, 11, 2, 0, 0));
  assert.equal(C.addWeeks(w, 1) - w, 169 * H);
});

test('wypłata $34/h i zaokrąglenia', () => {
  assert.equal(C.payCents(60, 3400), 3400);
  assert.equal(C.payCents(510, 3400), 28900);
  assert.equal(C.payCents(1, 3400), 57);
  assert.equal(C.formatMoney(109650), '$1,096.50');
  assert.equal(C.formatMoney(57), '$0.57');
  assert.equal(C.formatHm(485), '8:05');
  assert.equal(C.formatHms(3_723_000), '01:02:03');
  assert.equal(C.formatDecimalHours(485), '8.08');
});

test('podsumowanie: bez nadgodzin, dwie stawki, przerwa', () => {
  const week = (hours, rate, id0) => {
    const out = []; let left = Math.round(hours * 60);
    for (let d = 0; left > 0; d++) {
      const m = Math.min(left, 600), s = t(2026, 11, 23 + d, 6, 0);
      out.push(C.entry(id0 + d, s, s + m * M, 0, rate)); left -= m;
    }
    return out;
  };
  assert.equal(C.summarize(week(46, 1200, 1), 0).payCents, 55200);
  assert.equal(C.summarize(week(42, 3400, 1), 0).payCents, 142800);
  const two = [...week(30, 1200, 1), ...week(15, 1500, 100).map(e => ({ ...e, start: e.start + 12 * H, end: e.end + 12 * H }))];
  const s = C.summarize(two, 0);
  assert.deepEqual([s.minutes, s.payCents, s.averageRateCents, s.mixedRates], [2700, 58500, 1300, true]);
  const b = C.entry(1, t(2026, 11, 24, 8, 0), t(2026, 11, 24, 17, 0), 30);
  assert.equal(C.minutes(b, 0), 510);
});

test('stawka wpisana przez użytkownika', () => {
  assert.equal(C.parseRate('34'), 3400);
  assert.equal(C.parseRate('34,5'), 3450);
  assert.equal(C.parseRate(' $34.05 '), 3405);
  for (const bad of ['', '0', 'abc', '34.555']) assert.equal(C.parseRate(bad), -1);
  assert.equal(C.rateForInput(3450), '34.50');
});

test('edycja: koniec przez północ, odejmowanie czasu, walidacja', () => {
  const s = t(2026, 11, 23, 22, 0);
  assert.equal(C.endAfter(s, 6, 0, 0), t(2026, 11, 24, 6, 0));
  assert.equal(C.endAfter(s, 23, 30, 0), t(2026, 11, 23, 23, 30));
  const now = s + 12 * H;
  assert.deepEqual(C.adjust(s, s + 8 * H, -15 * M, now), [s, s + 7 * H + 45 * M]);
  assert.equal(C.adjust(s, s + 10 * M, -H, now), null);
  assert.deepEqual(C.adjust(s, 0, -H, s + 3 * H), [s + H, 0]);
  const one = [C.entry(7, s, s + 8 * H)];
  assert.match(C.validate(one, -1, s + H, s + 2 * H, 0, now), /^Nakłada się/);
  assert.equal(C.validate(one, 7, s + H, s + 2 * H, 0, now), null);
  assert.equal(C.validate([], -1, s, s + 20 * M, 30, now), 'Przerwa nie może być dłuższa niż cały wpis.');
  assert.equal(C.validate([], -1, now + H, 0, 0, now), 'Początek nie może być w przyszłości.');
});

// ------------------------------------------------------------ zgodność z Androidem

test('CSV z Androida: wczytanie i sumy tygodni co do minuty i centa', () => {
  const r = C.csvParse(fx('probka.csv'));
  assert.equal(r.error, undefined);
  assert.ok(r.entries.length > 50);
  for (const line of fx('oczekiwane.txt').trim().split('\n')) {
    const [date, min, cents] = line.split(' ');
    const [y, m, d] = date.split('-').map(Number);
    const ws = new Date(y, m - 1, d).getTime();
    const s = C.summarize(C.inRange(r.entries, ws, C.addWeeks(ws, 1)), 0);
    assert.deepEqual([s.minutes, s.payCents], [Number(min), Number(cents)], date);
  }
});

test('CSV: eksport webowy = eksport Androida (bajt w bajt)', () => {
  const android = fx('probka.csv').replace(/^﻿/, '');
  assert.equal(C.csvExport(C.csvParse(android).entries, 0), android);
});

test('raport tygodnia i miesiąca: identyczny tekst jak na Androidzie', () => {
  const all = C.csvParse(fx('probka.csv')).entries;
  const ws = C.weekStart(new Date(2026, 10, 9, 12).getTime(), 1);
  assert.equal(C.weekReport(C.inRange(all, ws, C.addWeeks(ws, 1)), ws, 0), fx('raport-tydzien.txt'));
  assert.equal(C.monthReport(all, C.monthStart(new Date(2026, 9, 15).getTime()), 1, 0), fx('raport-miesiac.txt'));
});

test('CSV: odrzuca obce i uszkodzone pliki', () => {
  assert.ok(C.csvParse('').error);
  assert.ok(C.csvParse('a,b\n1,2\n').error);
  const good = fx('probka.csv');
  const lines = good.split('\n');
  assert.match(C.csvParse(good + lines[1] + '\n').error, /powtórzony/);
  assert.match(C.csvParse(good.replace(',34.00,', ',abc,')).error, /^Wiersz \d+: /);
});

test('raport miesiąca: przycięcie do miesiąca i grupy tygodni', () => {
  const all = [
    C.entry(1, t(2026, 10, 30, 8, 0), t(2026, 10, 30, 16, 0)),
    C.entry(2, t(2026, 11, 1, 9, 0), t(2026, 11, 1, 13, 0)),
    C.entry(3, t(2026, 11, 30, 7, 0), t(2026, 11, 30, 17, 0)),
    C.entry(4, t(2026, 12, 1, 7, 0), t(2026, 12, 1, 15, 0)),
  ];
  const r = C.monthReport(all, t(2026, 11, 1, 0, 0), 1, 0);
  assert.match(r, /Miesiąc: listopad 2026 \(01\.11 – 30\.11\.2026\)/);
  assert.match(r, /Tydzień 01\.11 – 01\.11\nNd 01\.11/);
  assert.match(r, /Tydzień 30\.11 – 30\.11\n/);
  assert.doesNotMatch(r, /30\.10|01\.12/);
  assert.match(r, /DO WYPŁATY: {2}\$476\.00 brutto/);               // 14 h × $34
});

test('layover: kwota bez godzin, raport, walidacja', () => {
  const w = t(2026, 11, 23, 0, 0);
  const week = [C.entry(1, t(2026, 11, 23, 8, 0), t(2026, 11, 23, 16, 0)),
    C.layover(2, t(2026, 11, 25, 0, 0), 3400, 15000), C.layover(3, t(2026, 11, 26, 0, 0), 3400, 17500)];
  const s = C.summarize(week, 0);
  assert.deepEqual([s.minutes, s.hourlyCents, s.layoverDays, s.layoverCents, s.payCents, s.days],
    [480, 27200, 2, 32500, 59700, 1]);
  const r = C.weekReport(week, w, 0);
  assert.match(r, /Śr 25\.11  layover {18}\$150\.00\n/);
  assert.match(r, /Za godziny: {2}\$272\.00\nLayover: {5}2 dni {2}\$325\.00\nDO WYPŁATY: {2}\$597\.00 brutto/);
  assert.match(C.validateLayover(week, -1, t(2026, 11, 25, 9, 0), t(2026, 12, 1, 0, 0)), /już layover/);
  assert.match(C.validateLayover(week, -1, t(2026, 12, 2, 0, 0), t(2026, 12, 1, 0, 0)), /przyszłości/);
  assert.equal(C.validate(week, -1, t(2026, 11, 25, 8, 0), t(2026, 11, 25, 9, 0), 0, t(2026, 12, 1, 0, 0)), null);
  const old = C.csvExport(week, 0).split('\n').filter(l => l && !l.includes(',layover,')).map(l => l.slice(0, l.lastIndexOf(','))).join('\n');
  assert.equal(C.csvParse(old).entries.filter(C.isLayover).length, 0);   // pliki sprzed 1.8
});

test('podział o północy: Nd 23:00 → Pn 07:00 dzieli się między tygodnie', () => {
  const sun = t(2026, 11, 29, 23, 0), mon7 = t(2026, 11, 30, 7, 0), mid = t(2026, 11, 30, 0, 0);
  const e = C.entry(5, sun, mon7, 30, 3400, sun, mon7, false);
  const [a, b] = C.splitAtMidnight(e, 6, mon7 + H);
  assert.deepEqual([a.start, a.end, a.breakMin, b.id, b.start, b.end, b.breakMin], [sun, mid, 0, 6, mid, mon7, 30]);
  assert.ok(C.isEdited(a) && C.isEdited(b));
  const oldW = C.weekStart(sun, 1), newW = C.weekStart(mon7, 1);
  assert.equal(C.summarize(C.inRange([a, b], oldW, newW), 0).minutes, 60);
  assert.equal(C.summarize(C.inRange([a, b], newW, C.addWeeks(newW, 1)), 0).minutes, 390);
  const [r1, r2] = C.splitAtMidnight(C.entry(5, sun, 0, 0, 3400, sun, 0), 6, t(2026, 11, 30, 2, 15));
  assert.ok(!C.isRunning(r1) && C.isRunning(r2));
  assert.equal(C.splitAtMidnight(C.entry(1, sun - 5 * H, sun), 2, mon7), null);
  assert.equal(C.splitAtMidnight(C.entry(1, sun, mid + 30_000), 2, mon7), null);
  // zmiana czasu w USA: sobota 22:00 → niedziela 06:00
  const sat = t(2026, 10, 31, 22, 0), sun6 = t(2026, 11, 1, 6, 0);
  const [d1, d2] = C.splitAtMidnight(C.entry(1, sat, sun6), 2, sun6);
  assert.equal(d2.start, t(2026, 11, 1, 0, 0));
  assert.equal(C.minutes(d1, 0) + C.minutes(d2, 0), C.minutes(C.entry(1, sat, sun6), 0));
});

test('za późny Clock In (00:51), zmiana od Nd 23:00, jest 01:50', () => {
  const run0 = t(2026, 11, 30, 0, 51), now = t(2026, 11, 30, 1, 50), sun23 = t(2026, 11, 29, 23, 0);
  assert.equal(C.runningStartAt(run0, 23, 0, now), sun23);
  assert.equal(C.runningStartAt(run0, 0, 30, now), t(2026, 11, 30, 0, 30));
  const all = [C.entry(3, run0, 0, 0, 3400, run0, 0, false)];
  assert.match(C.validate(all, -1, sun23, now, 0, now), /^Nakłada się/);
  const ext = C.extendRunning(all, sun23, now, now);
  assert.deepEqual([ext.start, ext.end, ext.origStart, C.isEdited(ext), C.minutes(ext, now)], [sun23, 0, run0, true, 170]);
  assert.equal(C.extendRunning(all, sun23 - 5 * H, sun23 - 4 * H, now), null);
  assert.equal(C.extendRunning(all, run0 + M, now, now), null);
});

test('koszty: zwroty i potrącenia, raport, CSV z przecinkiem i cudzysłowem', () => {
  const w = t(2026, 11, 23, 0, 0), tue = t(2026, 11, 24, 0, 0);
  const week = [C.entry(1, t(2026, 11, 23, 8, 0), t(2026, 11, 23, 16, 0)),
    C.expense(2, tue, 3400, 1250, 'Autostrada (toll), I-80'), C.expense(3, tue, 3400, 4500, 'Drug test'),
    C.expense(4, tue, 3400, -5000, 'Potrącenie: "kaucja"')];
  const s = C.summarize(week, 0);
  assert.deepEqual([s.minutes, s.days, s.reimburseCents, s.reimburseCount, s.deductCents, s.deductCount, s.payCents],
    [480, 1, 5750, 2, -5000, 1, 27950]);
  const r = C.weekReport(week, w, 0);
  assert.ok(r.includes('Wt 24.11  zwrot                    +$12.50  [Autostrada (toll), I-80]\n'), r);
  assert.ok(r.includes('Za godziny:  $272.00\nZwroty:      +$57.50 (2 poz.)\nPotrącenia:  -$50.00 (1 poz.)\nDO WYPŁATY:  $279.50 brutto'), r);
  const back = C.csvParse(C.csvExport(week, 0)).entries;
  assert.equal(back.find(e => e.id === 2).label, 'Autostrada (toll), I-80');
  assert.equal(back.find(e => e.id === 4).label, 'Potrącenie: "kaucja"');
  assert.equal(back.find(e => e.id === 4).expenseCents, -5000);
  assert.equal(C.validateExpense(tue, 0, 'x', tue), 'Wpisz kwotę, np. 12.50');
  assert.equal(C.validateExpense(tue, 100, ' ', tue), 'Wpisz opis, np. Autostrada');
  assert.equal(C.splitAtMidnight(week[1], 9, tue + 30 * H), null);
});
