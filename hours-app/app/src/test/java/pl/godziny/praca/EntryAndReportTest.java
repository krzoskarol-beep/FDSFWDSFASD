package pl.godziny.praca;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public class EntryAndReportTest {

    @Test public void codecRoundTripAndSkipsGarbage() {
        List<Entry> in = Arrays.asList(new Entry(1, 1000, 5000), new Entry(2, 6000, 0));
        List<Entry> out = Entry.decode(Entry.encode(in) + "zepsute\n3,9,1\n4,x,5\n", 3400);
        assertEquals(2, out.size());
        assertEquals(2, out.get(1).id);
        assertTrue(out.get(1).isRunning());
        assertEquals(5000, out.get(0).end);
        assertEquals(0, Entry.decode(null, 3400).size());
    }

    @Test public void weeklyReport() {
        long w = WorkMathTest.t(WorkMathTest.WAW, 2026, 11, 23, 0, 0);
        long h = WorkMath.HOUR;
        List<Entry> week = Arrays.asList(
                new Entry(1, w + 8 * h, w + 16 * h + 30 * WorkMath.MINUTE),     // Pn 8:30
                new Entry(2, w + 17 * h, w + 18 * h),                           // Pn 1:00
                new Entry(3, w + 24 * h + 22 * h, w + 48 * h + 6 * h));         // Wt 22–06 (przez północ)
        String r = Report.build(week, w, 0, WorkMathTest.WAW);
        assertTrue(r, r.contains("Tydzień: 23.11 – 29.11.2026"));
        assertTrue(r, r.contains("Początek tygodnia: poniedziałek, 00:00"));
        assertTrue(r, r.contains("Stawka:      $34.00/h"));
        assertTrue(r, r.contains("Pn 23.11  08:00–16:30    8:30 h    $289.00"));
        assertTrue(r, r.contains("          17:00–18:00    1:00 h     $34.00"));
        assertTrue(r, r.contains("Wt 24.11  22:00–06:00    8:00 h    $272.00"));
        assertTrue(r, r.contains("Dni pracy:   2"));
        assertTrue(r, r.contains("Razem:       17:30 h (17.50 h)"));
        assertTrue(r, r.contains("DO WYPŁATY:  $595.00 brutto"));
        assertTrue(r, !r.contains("nadgodziny:"));
    }

    @Test public void reportMarksRunningShiftAndEmptyWeek() {
        long w = WorkMathTest.t(WorkMathTest.WAW, 2026, 11, 23, 0, 0);
        String r = Report.build(Collections.singletonList(new Entry(1, w + 8 * WorkMath.HOUR, 0)),
                w, w + 10 * WorkMath.HOUR, WorkMathTest.WAW);
        assertTrue(r, r.contains("08:00–teraz    2:00 h     $68.00  (w trakcie)"));
        assertTrue(Report.build(Collections.emptyList(), w, 0, WorkMathTest.WAW)
                .contains("Brak wpisów"));
    }

    @Test public void legacyLinesKeepWorkingAndNewFieldsRoundTrip() {
        // Format z wersji 1.0–1.2: id,start,end — wczytuje się z bieżącą stawką i bez przerwy.
        Entry old = Entry.decode("5,1000,61000\n", 3600).get(0);
        assertEquals(3600, old.rateCents);
        assertEquals(0, old.breakMin);
        assertEquals(1000, old.origStart);
        assertTrue(!old.isEdited());

        Entry e = new Entry(9, 2000, 9000, 30, 3450, 1500, 9000, false);
        Entry back = Entry.decode(Entry.encode(Arrays.asList(e)), 1).get(0);
        assertEquals(30, back.breakMin);
        assertEquals(3450, back.rateCents);
        assertEquals(1500, back.origStart);
        assertTrue(back.isEdited());                    // początek różni się od zegara
        assertTrue(new Entry(1, 5, 9, 0, 1, 5, 9, true).isEdited());   // ręczny
        assertTrue(!new Entry(1, 5, 0, 0, 1, 5, 0, false).isEdited()); // trwa, bez zmian
        assertTrue(new Entry(1, 5, 9, 0, 1, 5, 0, false).isEdited());  // koniec ustawiony ręcznie
    }

    @Test public void reportShowsBreakEditsAndNoOvertime() {
        long w = WorkMathTest.t(WorkMathTest.WAW, 2026, 11, 23, 0, 0);
        long h = WorkMath.HOUR, m = WorkMath.MINUTE;
        java.util.List<Entry> week = new java.util.ArrayList<>(WorkMathTest.week(42, 3400, 1));
        Entry first = week.get(0);   // Pn 06:00–16:00, poprawiony z zegara 06:07, przerwa 0:30
        week.set(0, new Entry(first.id, first.start, first.end + 30 * m, 30, 3400,
                first.start + 7 * m, first.end + 30 * m, false));
        String r = Report.build(week, w, 0, WorkMathTest.WAW);
        assertTrue(r, r.contains("[przerwa 0:30; poprawiono, zegar: 06:07–16:30]"));
        assertTrue(r, r.contains("Razem:       42:00 h (42.00 h)"));
        assertTrue(r, r.contains("DO WYPŁATY:  $1,428.00 brutto"));      // 42 h × $34, bez dopłat
        assertTrue(r, !r.toLowerCase().contains("nadgodzin") && !r.contains("FLSA") && !r.contains("Dopłata"));
        assertTrue(r, !r.contains("Czas liczony") && !r.contains("Przerwy odjęte"));
        assertTrue(r, r.trim().endsWith("DO WYPŁATY:  $1,428.00 brutto"));   // nic pod kwotą
    }

    @Test public void monthlyReportClipsToMonthAndGroupsWeeks() {
        java.util.TimeZone tz = WorkMathTest.WAW;
        long h = WorkMath.HOUR;
        long oct30 = WorkMathTest.t(tz, 2026, 10, 30, 8, 0);   // pt — poza listopadem
        long nov2 = WorkMathTest.t(tz, 2026, 11, 2, 8, 0);     // pn — tydzień 02.11
        long nov1 = WorkMathTest.t(tz, 2026, 11, 1, 9, 0);     // nd — tydzień 26.10–01.11 (przycięty)
        long nov30 = WorkMathTest.t(tz, 2026, 11, 30, 7, 0);   // pn — tydzień 30.11 (przycięty)
        long dec1 = WorkMathTest.t(tz, 2026, 12, 1, 7, 0);     // wt — poza listopadem
        java.util.List<Entry> all = Arrays.asList(
                new Entry(1, oct30, oct30 + 8 * h),
                new Entry(2, nov1, nov1 + 4 * h),
                new Entry(3, nov2, nov2 + 8 * h),
                new Entry(4, nov2 + 24 * h, nov2 + 24 * h + 8 * h + 30 * WorkMath.MINUTE),
                new Entry(5, nov30, nov30 + 10 * h),
                new Entry(6, dec1, dec1 + 8 * h));
        long m = Report.monthStart(WorkMathTest.t(tz, 2026, 11, 17, 12, 0), tz);
        assertEquals(WorkMathTest.t(tz, 2026, 11, 1, 0, 0), m);
        String r = Report.buildMonth(all, m, java.util.Calendar.MONDAY, 0, tz);
        assertTrue(r, r.contains("Miesiąc: listopad 2026 (01.11 – 30.11.2026)"));
        assertTrue(r, r.contains("Tydzień 01.11 – 01.11\nNd 01.11  09:00–13:00    4:00 h    $136.00"));
        assertTrue(r, r.contains("Tydzień 02.11 – 08.11\n"));
        assertTrue(r, r.contains("razem tygodnia: 16:30 h  $561.00"));
        assertTrue(r, r.contains("Tydzień 30.11 – 30.11\n"));
        assertTrue(r, !r.contains("30.10") && !r.contains("01.12"));        // spoza miesiąca
        assertTrue(r, r.contains("Dni pracy:   4"));
        assertTrue(r, r.contains("Razem:       30:30 h (30.50 h)"));
        assertTrue(r, r.contains("DO WYPŁATY:  $1,037.00 brutto"));          // 30.5 h × $34
        assertEquals("październik 2026", Report.monthLabel(Report.addMonths(m, -1, tz), tz));
        assertTrue(Report.buildMonth(all, Report.addMonths(m, -5, tz), java.util.Calendar.MONDAY, 0, tz)
                .contains("Brak wpisów w tym miesiącu."));
    }

    @Test public void layoverInSummaryReportAndCodec() {
        java.util.TimeZone tz = WorkMathTest.WAW;
        long w = WorkMathTest.t(tz, 2026, 11, 23, 0, 0);
        long h = WorkMath.HOUR;
        java.util.List<Entry> week = Arrays.asList(
                new Entry(1, w + 8 * h, w + 16 * h),                                   // Pn 8 h
                Entry.layover(2, WorkMath.addDays(w, 2, tz), 3400, 15000),           // Śr layover
                Entry.layover(3, WorkMath.addDays(w, 3, tz), 3400, 17500));          // Cz layover $175
        WorkMath.Summary s = WorkMath.summarize(week, 0, tz);
        assertEquals(8 * 60, s.minutes);               // layover nie dodaje godzin
        assertEquals(27200, s.hourlyCents);
        assertEquals(2, s.layoverDays);
        assertEquals(32500, s.layoverCents);
        assertEquals(59700, s.payCents);
        assertEquals(1, s.days);                       // dni pracy bez layover
        assertEquals(0, WorkMath.minutes(week.get(1), 0));
        assertTrue(!week.get(1).isEdited() && !week.get(1).isRunning());

        String r = Report.build(week, w, 0, tz);
        assertTrue(r, r.contains("Śr 25.11  layover                  $150.00\n"));
        assertTrue(r, r.contains("Za godziny:  $272.00\nLayover:     2 dni  $325.00\nDO WYPŁATY:  $597.00 brutto"));
        assertTrue(r, Report.build(week.subList(0, 2), w, 0, tz).contains("Layover:     1 dzień  $150.00"));
        assertTrue(Report.build(week.subList(0, 1), w, 0, tz).indexOf("Layover") < 0);   // bez layover: jak dawniej

        Entry back = Entry.decode(Entry.encode(week), 1).get(1);
        assertEquals(15000, back.flatCents);
        assertTrue(back.isLayover());
        assertEquals(0, Entry.decode("1,5,9,0,3400,5,9,0\n", 1).get(0).flatCents);   // format 1.3–1.7

        assertTrue(WorkMath.validateLayover(week, -1, WorkMath.addDays(w, 2, tz) + h, w + 9 * 24 * h, tz)
                .contains("już layover"));
        assertTrue(WorkMath.validateLayover(week, -1, w + 8 * 24 * h, w, tz).contains("przyszłości"));
        assertEquals(null, WorkMath.validateLayover(week, 2, WorkMath.addDays(w, 2, tz), w + 9 * 24 * h, tz));
        // layover nie blokuje zwykłego wpisu tego samego dnia
        assertEquals(null, WorkMath.validate(week, -1, WorkMath.addDays(w, 2, tz) + 8 * h,
                WorkMath.addDays(w, 2, tz) + 9 * h, w + 9 * 24 * h, tz));
    }

    @Test public void expensesInSummaryReportAndCodec() {
        java.util.TimeZone tz = WorkMathTest.WAW;
        long w = WorkMathTest.t(tz, 2026, 11, 23, 0, 0);
        long h = WorkMath.HOUR;
        long tue = WorkMath.addDays(w, 1, tz);
        java.util.List<Entry> week = Arrays.asList(
                new Entry(1, w + 8 * h, w + 16 * h),                                    // 8 h = $272
                Entry.expense(2, tue, 3400, 1250, "Autostrada (toll), I-80"),           // +$12.50
                Entry.expense(3, tue, 3400, 4500, "Drug test"),                         // +$45.00
                Entry.expense(4, tue, 3400, -5000, "Potrącenie: \"kaucja\""));          // −$50.00
        WorkMath.Summary s = WorkMath.summarize(week, 0, tz);
        assertEquals(8 * 60, s.minutes);
        assertEquals(1, s.days);                       // koszty nie są dniami pracy
        assertEquals(5750, s.reimburseCents);
        assertEquals(2, s.reimburseCount);
        assertEquals(-5000, s.deductCents);
        assertEquals(1, s.deductCount);
        assertEquals(27200 + 5750 - 5000, s.payCents); // $279.50
        assertTrue(week.get(1).isFlat() && !week.get(1).isEdited());

        String r = Report.build(week, w, 0, tz);
        assertTrue(r, r.contains("Wt 24.11  zwrot                    +$12.50  [Autostrada (toll), I-80]\n"));
        assertTrue(r, r.contains("          potrącenie               -$50.00  [Potrącenie: \"kaucja\"]\n"));
        assertTrue(r, r.contains("Za godziny:  $272.00\nZwroty:      +$57.50 (2 poz.)\nPotrącenia:  -$50.00 (1 poz.)\nDO WYPŁATY:  $279.50 brutto"));

        java.util.List<Entry> back = Entry.decode(Entry.encode(week), 1);
        assertEquals("Autostrada (toll), I-80", back.get(1).label);       // przecinek w opisie
        assertEquals("Potrącenie: \"kaucja\"", back.get(3).label);
        assertEquals(-5000, back.get(3).expenseCents);
        assertEquals(15000, Entry.decode("1,5,5,0,3400,5,5,1,15000\n", 1).get(0).flatCents);   // format 1.8–1.12
        assertEquals("", Entry.decode(Entry.encode(Arrays.asList(new Entry(9, 5, 9))), 1).get(0).label);

        assertTrue(WorkMath.validateExpense(tue, 0, "x", tue).startsWith("Wpisz kwotę"));
        assertTrue(WorkMath.validateExpense(tue, 100, " ", tue).startsWith("Wpisz opis"));
        assertTrue(WorkMath.validateExpense(tue + 24 * h, 100, "x", tue).contains("przyszłości"));
        assertEquals(null, WorkMath.validateExpense(tue, -100, "x", tue));
        assertEquals(null, WorkMath.splitAtMidnight(week.get(1), 9, tue + 30 * h, tz));
    }
}
