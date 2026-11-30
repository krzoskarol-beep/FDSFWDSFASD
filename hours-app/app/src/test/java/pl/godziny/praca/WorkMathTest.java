package pl.godziny.praca;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

import java.util.Arrays;
import java.util.Calendar;
import java.util.Collections;
import java.util.List;
import java.util.TimeZone;

public class WorkMathTest {

    static final TimeZone WAW = TimeZone.getTimeZone("Europe/Warsaw");
    static final TimeZone NY = TimeZone.getTimeZone("America/New_York");

    static long t(TimeZone tz, int y, int mo, int d, int h, int mi) {
        Calendar c = Calendar.getInstance(tz);
        c.clear();
        c.set(y, mo - 1, d, h, mi, 0);
        return c.getTimeInMillis();
    }

    @Test public void weekStartsOnMondayOrSunday() {
        long wed = t(WAW, 2026, 11, 25, 14, 30);                 // środa
        assertEquals(t(WAW, 2026, 11, 23, 0, 0), WorkMath.weekStart(wed, Calendar.MONDAY, WAW));
        assertEquals(t(WAW, 2026, 11, 22, 0, 0), WorkMath.weekStart(wed, Calendar.SUNDAY, WAW));
        long sun = t(WAW, 2026, 11, 29, 23, 59);
        assertEquals(t(WAW, 2026, 11, 23, 0, 0), WorkMath.weekStart(sun, Calendar.MONDAY, WAW));
        assertEquals(t(WAW, 2026, 11, 29, 0, 0), WorkMath.weekStart(sun, Calendar.SUNDAY, WAW));
    }

    @Test public void addWeeksSurvivesDaylightSavingChange() {
        // 2026-11-01 w USA: koniec czasu letniego, tydzień ma 169 h.
        long w = WorkMath.weekStart(t(NY, 2026, 10, 28, 12, 0), Calendar.MONDAY, NY);
        assertEquals(t(NY, 2026, 11, 2, 0, 0), WorkMath.addWeeks(w, 1, NY));
        assertEquals(t(NY, 2026, 10, 19, 0, 0), WorkMath.addWeeks(w, -1, NY));
    }

    @Test public void payAt34PerHour() {
        assertEquals(3400, WorkMath.payCents(60, 3400));
        assertEquals(28900, WorkMath.payCents(8 * 60 + 30, 3400));   // 8:30 h = $289.00
        assertEquals(57, WorkMath.payCents(1, 3400));               // 56.67 c -> 57
        assertEquals(136000, WorkMath.payCents(40 * 60, 3400));     // 40 h = $1,360.00
        assertEquals(0, WorkMath.payCents(0, 3400));
    }

    @Test public void minutesDropSecondsAndCountRunning() {
        long s = t(WAW, 2026, 11, 23, 8, 0);
        assertEquals(510, WorkMath.minutes(new Entry(1, s, s + 510 * 60_000L + 59_000), 0));
        assertEquals(90, WorkMath.minutes(new Entry(1, s, 0), s + 90 * 60_000L + 5_000));
    }

    @Test public void summaryOfWeek() {
        long mon = t(WAW, 2026, 11, 23, 8, 0);
        List<Entry> week = Arrays.asList(
                new Entry(1, mon, mon + 8 * WorkMath.HOUR),
                new Entry(2, mon + 9 * WorkMath.HOUR, mon + 10 * WorkMath.HOUR + 15 * WorkMath.MINUTE),
                new Entry(3, mon + 24 * WorkMath.HOUR, mon + 32 * WorkMath.HOUR + 30 * WorkMath.MINUTE));
        WorkMath.Summary s = WorkMath.summarize(week, 0, WAW);
        assertEquals(8 * 60 + 75 + 8 * 60 + 30, s.minutes);       // 17:45
        assertEquals(60350, s.payCents);                            // 17.75 h * 34
        assertEquals(2, s.days);
    }

    @Test public void inRangeFiltersAndSorts() {
        long w = t(WAW, 2026, 11, 23, 0, 0);
        long next = WorkMath.addWeeks(w, 1, WAW);
        List<Entry> all = Arrays.asList(
                new Entry(1, w + 3 * WorkMath.HOUR, w + 4 * WorkMath.HOUR),
                new Entry(2, w - WorkMath.HOUR, w + WorkMath.HOUR),             // poprzedni tydzień
                new Entry(3, w + WorkMath.HOUR, w + 2 * WorkMath.HOUR),
                new Entry(4, next, next + WorkMath.HOUR));                      // następny
        List<Entry> r = WorkMath.inRange(all, w, next);
        assertEquals(2, r.size());
        assertEquals(3, r.get(0).id);
        assertEquals(1, r.get(1).id);
    }

    @Test public void formatting() {
        assertEquals("8:05", WorkMath.formatHm(485));
        assertEquals("0:00", WorkMath.formatHm(0));
        assertEquals("41:30", WorkMath.formatHm(41 * 60 + 30));
        assertEquals("01:02:03", WorkMath.formatHms(3_723_000));
        assertEquals("8.08", WorkMath.formatDecimalHours(485));
        assertEquals("32.25", WorkMath.formatDecimalHours(32 * 60 + 15));
        assertEquals("$1,096.50", WorkMath.formatMoney(109650));
        assertEquals("$0.57", WorkMath.formatMoney(57));
        assertEquals("$34.00", WorkMath.formatMoney(3400));
    }

    @Test public void parseRate() {
        assertEquals(3400, WorkMath.parseRate("34"));
        assertEquals(3450, WorkMath.parseRate("34,5"));
        assertEquals(3450, WorkMath.parseRate("34.50"));
        assertEquals(3405, WorkMath.parseRate(" $34.05 "));
        assertEquals(-1, WorkMath.parseRate(""));
        assertEquals(-1, WorkMath.parseRate("0"));
        assertEquals(-1, WorkMath.parseRate("abc"));
        assertEquals(-1, WorkMath.parseRate("34.555"));
        assertEquals("34", WorkMath.rateForInput(3400));
        assertEquals("34.50", WorkMath.rateForInput(3450));
    }

    @Test public void endAfterHandlesOvernight() {
        long s = t(WAW, 2026, 11, 23, 22, 0);
        assertEquals(t(WAW, 2026, 11, 23, 23, 30), WorkMath.endAfter(s, 23, 30, 0, WAW));
        assertEquals(t(WAW, 2026, 11, 24, 6, 0), WorkMath.endAfter(s, 6, 0, 0, WAW));
        assertEquals(t(WAW, 2026, 11, 24, 22, 0), WorkMath.endAfter(s, 22, 0, 0, WAW));
        assertEquals(t(WAW, 2026, 11, 23, 16, 0), WorkMath.atTime(s, 16, 0, WAW));
    }

    @Test public void validate() {
        long now = t(WAW, 2026, 11, 25, 12, 0);
        long s = t(WAW, 2026, 11, 24, 8, 0);
        List<Entry> none = Collections.emptyList();
        assertNull(WorkMath.validate(none, -1, s, s + 8 * WorkMath.HOUR, now, WAW));
        assertNotNull(WorkMath.validate(none, -1, s, s, now, WAW));                         // zero
        assertNotNull(WorkMath.validate(none, -1, now + WorkMath.HOUR, 0, now, WAW));       // przyszłość
        assertNotNull(WorkMath.validate(none, -1, s, now + WorkMath.HOUR, now, WAW));       // koniec w przyszłości
        assertNotNull(WorkMath.validate(none, -1, s, s + 25 * WorkMath.HOUR, now, WAW));    // > 24 h

        List<Entry> one = Collections.singletonList(new Entry(7, s, s + 8 * WorkMath.HOUR));
        String err = WorkMath.validate(one, -1, s + WorkMath.HOUR, s + 2 * WorkMath.HOUR, now, WAW);
        assertTrue(err, err.startsWith("Nakłada się"));
        assertNull(WorkMath.validate(one, 7, s + WorkMath.HOUR, s + 2 * WorkMath.HOUR, now, WAW)); // sam siebie
        assertNull(WorkMath.validate(one, -1, s + 8 * WorkMath.HOUR, s + 9 * WorkMath.HOUR, now, WAW)); // styk
    }

    @Test public void adjustShortensAndExtends() {
        long h = WorkMath.HOUR, m = WorkMath.MINUTE;
        long s = t(WAW, 2026, 11, 24, 8, 0);
        long now = s + 12 * h;
        long[] r = WorkMath.adjust(s, s + 8 * h, -15 * m, now);           // 8:00 -> 7:45
        assertEquals(s, r[0]);
        assertEquals(s + 7 * h + 45 * m, r[1]);
        r = WorkMath.adjust(s, s + 8 * h, h, now);                        // +1 h
        assertEquals(s + 9 * h, r[1]);
        assertNull(WorkMath.adjust(s, s + 10 * m, -h, now));              // zostałoby < 0
        assertNull(WorkMath.adjust(s, now - 10 * m, 15 * m, now));        // koniec w przyszłości

        r = WorkMath.adjust(s, 0, -h, s + 3 * h);                         // trwająca: początek później
        assertEquals(s + h, r[0]);
        assertEquals(0, r[1]);
        assertNull(WorkMath.adjust(s, 0, -h, s + 30 * m));                // odjęłoby więcej niż trwa
    }

    // ------------------------------------------------------------ FLSA: przykłady z przepisów

    /** Wpisy po 8 h dziennie (ostatni dopełnia) o łącznej długości {@code hours}. */
    static List<Entry> week(double hours, long rateCents, long firstId) {
        long w = t(WAW, 2026, 11, 23, 0, 0);
        List<Entry> out = new java.util.ArrayList<>();
        long left = Math.round(hours * 60), id = firstId;
        for (int d = 0; left > 0; d++) {
            long m = Math.min(left, 10 * 60);
            long s = w + d * 24 * WorkMath.HOUR + 6 * WorkMath.HOUR;
            out.add(new Entry(id++, s, s + m * WorkMath.MINUTE, 0, rateCents, s, s + m * WorkMath.MINUTE, false));
            left -= m;
        }
        return out;
    }

    /** Bez nadgodzin: $12/h × 46 h = $552 (każda godzina po tej samej stawce). */
    @Test public void noOvertime46Hours() {
        WorkMath.Summary s = WorkMath.summarize(week(46, 1200, 1), 0, WAW);
        assertEquals(46 * 60, s.minutes);
        assertEquals(55200, s.payCents);
        assertEquals(1200, s.averageRateCents);
        assertTrue(!s.mixedRates);
    }

    /** Dwie stawki: 30 h × $12 + 15 h × $15 = $585; średnia $13/h. */
    @Test public void twoRates() {
        List<Entry> w = new java.util.ArrayList<>(week(30, 1200, 1));
        for (Entry e : week(15, 1500, 100)) {                // te same dni, inne godziny
            long shift = 12 * WorkMath.HOUR;
            w.add(new Entry(e.id, e.start + shift, e.end + shift, 0, 1500, 0, 0, true));
        }
        WorkMath.Summary s = WorkMath.summarize(w, 0, WAW);
        assertEquals(45 * 60, s.minutes);
        assertEquals(58500, s.payCents);
        assertEquals(1300, s.averageRateCents);
        assertTrue(s.mixedRates);
    }

    /** $34/h: 40 h = $1,360.00, 42 h = $1,428.00 (bez dopłat). */
    @Test public void at34() {
        assertEquals(136000, WorkMath.summarize(week(40, 3400, 1), 0, WAW).payCents);
        assertEquals(142800, WorkMath.summarize(week(42, 3400, 1), 0, WAW).payCents);
    }

    /** Niezmiennik: wypłata = minuty × stawka / 60 (±½ centa), dla dowolnej liczby minut. */
    @Test public void payIsMinutesTimesRate() {
        for (int min = 1; min <= 4000; min += 7) {
            WorkMath.Summary s = WorkMath.summarize(week(min / 60.0, 3400, 1), 0, WAW);
            assertTrue(min + " min", Math.abs(s.payCents - min * 3400 / 60.0) <= 0.5);
        }
    }

    @Test public void breakIsSubtracted() {
        long s = t(WAW, 2026, 11, 24, 8, 0);
        Entry e = new Entry(1, s, s + 9 * WorkMath.HOUR).withBreak(30);
        assertEquals(9 * 60, WorkMath.grossMinutes(e, 0));
        assertEquals(8 * 60 + 30, WorkMath.minutes(e, 0));
        long now = s + 10 * WorkMath.HOUR;
        assertNotNull(WorkMath.validate(Collections.emptyList(), -1, s, s + 20 * WorkMath.MINUTE, 30, now, WAW));
        assertNull(WorkMath.validate(Collections.emptyList(), -1, s, s + 9 * WorkMath.HOUR, 30, now, WAW));
    }

    /** Nd 29.11 23:00 → Pn 30.11 07:00: po podziale 1 h zostaje w starym tygodniu, 7 h w nowym. */
    @Test public void splitSundayNightShiftAcrossWeek() {
        long sun = t(WAW, 2026, 11, 29, 23, 0), mon7 = t(WAW, 2026, 11, 30, 7, 0);
        Entry e = new Entry(5, sun, mon7, 30, 3400, sun, mon7, false, 0);
        Entry[] p = WorkMath.splitAtMidnight(e, 6, mon7 + WorkMath.HOUR, WAW);
        long mid = t(WAW, 2026, 11, 30, 0, 0);
        assertEquals(sun, p[0].start);
        assertEquals(mid, p[0].end);
        assertEquals(0, p[0].breakMin);                      // przerwa przy dłuższej części
        assertEquals(6, p[1].id);
        assertEquals(mid, p[1].start);
        assertEquals(mon7, p[1].end);
        assertEquals(30, p[1].breakMin);
        assertTrue(p[0].isEdited() && p[1].isEdited());      // obie pokazują godziny z zegara
        assertEquals(sun, p[1].origStart);
        long oldWeek = WorkMath.weekStart(sun, Calendar.MONDAY, WAW);
        long newWeek = WorkMath.weekStart(mon7, Calendar.MONDAY, WAW);
        List<Entry> both = Arrays.asList(p);
        assertEquals(60, WorkMath.summarize(WorkMath.inRange(both, oldWeek, newWeek), 0, WAW).minutes);
        assertEquals(6 * 60 + 30, WorkMath.summarize(WorkMath.inRange(both, newWeek,
                WorkMath.addWeeks(newWeek, 1, WAW)), 0, WAW).minutes);
        // suma minut i kwoty bez zmian
        assertEquals(WorkMath.minutes(e, 0), WorkMath.minutes(p[0], 0) + WorkMath.minutes(p[1], 0));
    }

    @Test public void splitRunningShiftAndEdgeCases() {
        long sun = t(WAW, 2026, 11, 29, 23, 0), now = t(WAW, 2026, 11, 30, 2, 15);
        Entry run = new Entry(5, sun, 0, 0, 3400, sun, 0, false, 0);
        Entry[] p = WorkMath.splitAtMidnight(run, 6, now, WAW);
        assertTrue(!p[0].isRunning() && p[1].isRunning());
        assertEquals(t(WAW, 2026, 11, 30, 0, 0), p[1].start);
        assertEquals(135, WorkMath.minutes(p[1], now));
        // bez przejścia przez północ, za krótko po północy, layover — brak podziału
        assertNull(WorkMath.splitAtMidnight(new Entry(1, sun - 5 * WorkMath.HOUR, sun), 2, now, WAW));
        assertNull(WorkMath.splitAtMidnight(new Entry(1, sun, t(WAW, 2026, 11, 30, 0, 0) + 30_000), 2, now, WAW));
        assertNull(WorkMath.splitAtMidnight(Entry.layover(1, t(WAW, 2026, 11, 29, 0, 0), 3400, 15000), 2, now, WAW));
        // zmiana czasu w USA (1.11.2026): sobota 22:00 → niedziela 06:00, podział o lokalnej północy
        long sat = t(NY, 2026, 10, 31, 22, 0), sun6 = t(NY, 2026, 11, 1, 6, 0);
        Entry[] d = WorkMath.splitAtMidnight(new Entry(1, sat, sun6), 2, sun6, NY);
        assertEquals(t(NY, 2026, 11, 1, 0, 0), d[1].start);
        assertEquals(WorkMath.minutes(new Entry(1, sat, sun6), 0), WorkMath.minutes(d[0], 0) + WorkMath.minutes(d[1], 0));
    }

    /** Zrzut użytkownika: Clock In o 00:51, zmiana zaczęła się w niedzielę o 23:00, jest 01:50. */
    @Test public void lateClockInFixes() {
        long run0 = t(WAW, 2026, 11, 30, 0, 51), now = t(WAW, 2026, 11, 30, 1, 50);
        long sun23 = t(WAW, 2026, 11, 29, 23, 0);
        // edycja trwającej zmiany: 23:00 „po teraz” ⇒ poprzedni dzień
        assertEquals(sun23, WorkMath.runningStartAt(run0, 23, 0, now, WAW));
        assertEquals(t(WAW, 2026, 11, 30, 0, 30), WorkMath.runningStartAt(run0, 0, 30, now, WAW));
        // nowy wpis Nd 23:00–01:50 nachodzi na trwającą: zamiast tego przesuń jej początek
        List<Entry> all = Collections.singletonList(new Entry(3, run0, 0, 0, 3400, run0, 0, false, 0));
        assertTrue(WorkMath.validate(all, -1, sun23, now, now, WAW).startsWith("Nakłada się"));
        Entry ext = WorkMath.extendRunning(all, sun23, now, now, WAW);
        assertEquals(sun23, ext.start);
        assertTrue(ext.isRunning());
        assertEquals(run0, ext.origStart);                 // zostaje ślad: zegar 00:51
        assertTrue(ext.isEdited());
        assertEquals(170, WorkMath.minutes(ext, now));      // 2:50 h
        // wpis, który nie dotyka trwającej zmiany albo zaczyna się po niej — bez propozycji
        assertNull(WorkMath.extendRunning(all, sun23 - 5 * WorkMath.HOUR, sun23 - 4 * WorkMath.HOUR, now, WAW));
        assertNull(WorkMath.extendRunning(all, run0 + WorkMath.MINUTE, now, now, WAW));
    }
}
