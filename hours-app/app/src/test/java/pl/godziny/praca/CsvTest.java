package pl.godziny.praca;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

import java.util.Arrays;
import java.util.List;

public class CsvTest {

    private static final long H = WorkMath.HOUR, M = WorkMath.MINUTE;

    private static List<Entry> sample() {
        long w = WorkMathTest.t(WorkMathTest.WAW, 2026, 11, 23, 0, 0);
        return Arrays.asList(
                new Entry(1, w + 8 * H, w + 16 * H + 30 * M, 30, 3400, w + 8 * H + 4 * M, w + 16 * H + 30 * M, false),
                new Entry(2, w + 32 * H, w + 40 * H, 0, 3600, w + 32 * H, w + 40 * H, true),
                new Entry(3, w + 56 * H, 0, 0, 3400, w + 56 * H, 0, false),
                Entry.layover(4, w + 24 * H, 3400, 15000));
    }

    @Test public void exportIsReadableAndRoundTrips() {
        long now = WorkMathTest.t(WorkMathTest.WAW, 2026, 11, 25, 10, 15);
        String csv = Csv.export(sample(), now, WorkMathTest.WAW);
        String[] lines = csv.split("\n");
        assertEquals(5, lines.length);
        assertTrue(lines[0].startsWith("data,dzien,poczatek,koniec,przerwa_min,minuty_platne"));
        // 08:00–16:30 minus 30 min przerwy = 480 min = 8.00 h × $34 = $272.00, poprawiony (zegar 08:04)
        assertTrue(lines[1], lines[1].startsWith("2026-11-23,Pn,08:00,16:30,30,480,8.00,34.00,272.00,zegar+poprawka,08:04,16:30,1,"));
        // layover (północ 24.11) jest przed wpisem z 08:00 tego samego dnia
        assertTrue(lines[2], lines[2].startsWith("2026-11-24,Wt,,,0,0,0.00,34.00,150.00,layover,,,4,"));
        assertTrue(lines[2], lines[2].endsWith(",150.00,0.00,"));          // layover, koszt, opis
        assertTrue(lines[3], lines[3].startsWith("2026-11-24,Wt,08:00,16:00,0,480,8.00,36.00,288.00,reczny,,,2,"));
        assertTrue(lines[3], lines[3].endsWith(",0.00,0.00,"));
        assertTrue(lines[4], lines[4].startsWith("2026-11-25,Śr,08:00,,0,135,2.25,34.00,76.50,zegar,08:00,,3,"));
        assertTrue(lines[0], lines[0].endsWith(",layover_usd,koszt_usd,opis"));

        Csv.Result r = Csv.parse("\uFEFF" + csv.replace("\n", "\r\n"));
        assertNull(r.error);
        java.util.List<Entry> sorted = new java.util.ArrayList<>(sample());
        sorted.sort((a, b) -> Long.compare(a.start, b.start));    // eksport jest posortowany po czasie
        assertEquals(Entry.encode(sorted), Entry.encode(r.entries));
    }

    @Test public void rejectsForeignOrBrokenFiles() {
        assertNotNull(Csv.parse("").error);
        assertNotNull(Csv.parse("a,b,c\n1,2,3\n").error);
        String good = Csv.export(sample(), 0, WorkMathTest.WAW);
        String dupId = good + good.split("\n")[1] + "\n";
        assertTrue(Csv.parse(dupId).error.contains("powtórzony"));
        String broken = good.replace(",34.00,272.00,", ",abc,272.00,");
        assertTrue(Csv.parse(broken).error.contains("Wiersz 2"));
    }

    @Test public void importsFilesFromBeforeLayoverColumn() {
        String csv = Csv.export(sample(), 0, WorkMathTest.WAW);
        StringBuilder old = new StringBuilder();
        for (String line : csv.split("\n")) {
            if (line.contains(",layover,")) continue;
            old.append(line, 0, line.lastIndexOf(',')).append('\n');   // bez ostatniej kolumny
        }
        Csv.Result r = Csv.parse(old.toString());
        assertNull(r.error);
        assertEquals(3, r.entries.size());
        for (Entry e : r.entries) assertTrue(!e.isLayover());
    }

    @Test public void expensesWithCommasAndQuotesRoundTrip() {
        long w = WorkMathTest.t(WorkMathTest.WAW, 2026, 11, 23, 0, 0);
        java.util.List<Entry> list = Arrays.asList(
                Entry.expense(1, w, 3400, 1250, "Autostrada, I-80 \"Ohio\""),
                Entry.expense(2, w, 3400, -5000, "Kaucja"));
        String csv = Csv.export(list, 0, WorkMathTest.WAW);
        String[] lines = csv.split("\n");
        assertTrue(lines[0], lines[0].endsWith(",layover_usd,koszt_usd,opis"));
        assertTrue(lines[1], lines[1].startsWith("2026-11-23,Pn,,,0,0,0.00,34.00,12.50,koszt,,,1,"));
        assertTrue(lines[1], lines[1].endsWith(",0.00,12.50,\"Autostrada, I-80 \"\"Ohio\"\"\""));
        assertTrue(lines[2], lines[2].contains(",-50.00,koszt,") && lines[2].endsWith(",0.00,-50.00,Kaucja"));
        Csv.Result r = Csv.parse(csv);
        assertNull(r.error);
        assertEquals("Autostrada, I-80 \"Ohio\"", r.entries.get(0).label);
        assertEquals(1250, r.entries.get(0).expenseCents);
        assertEquals(-5000, r.entries.get(1).expenseCents);
        assertTrue(Csv.parse(csv.replace(",-50.00,Kaucja", ",-5x.00,Kaucja")).error.startsWith("Wiersz 3"));
    }
}
