package pl.godziny.praca;

import static org.junit.Assert.assertTrue;

import org.junit.Test;

import java.io.File;
import java.io.FileOutputStream;
import java.io.OutputStreamWriter;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Calendar;
import java.util.List;
import java.util.Locale;
import java.util.Random;
import java.util.TimeZone;

/**
 * Próbka do niezależnej weryfikacji: ~12 tygodni losowych (ale powtarzalnych) zmian z różnymi
 * stawkami, przerwami, zmianami przez północ, tygodniami ponad 40 h i dniami layover. Zapisuje eksport CSV oraz sumy
 * tygodni policzone przez aplikację; skrypt tools/sprawdz_csv.py przelicza CSV po swojemu
 * i porównuje (w CI krok „Niezależne przeliczenie”).
 */
public class VerificationSampleTest {

    @Test public void writeSample() throws Exception {
        TimeZone tz = TimeZone.getTimeZone("America/New_York");   // z przejściem na czas zimowy
        Random rnd = new Random(20261124);
        long w0 = WorkMath.weekStart(WorkMathTest.t(tz, 2026, 9, 7, 12, 0), Calendar.MONDAY, tz);
        long[] rates = {3400, 3400, 3400, 3650, 2875};
        List<Entry> all = new ArrayList<>();
        long id = 1;
        for (int week = 0; week < 12; week++) {
            long ws = WorkMath.addWeeks(w0, week, tz);
            int days = 4 + rnd.nextInt(3);                 // 4–6 dni ⇒ zwykle 32–60 h
            for (int d = 0; d < days; d++) {
                long day = WorkMath.addDays(ws, d, tz);
                int startMin = (rnd.nextBoolean() ? 6 * 60 : 21 * 60) + rnd.nextInt(60); // też nocne
                long s = WorkMath.atTime(day, startMin / 60, startMin % 60, tz) + rnd.nextInt(60) * 1000L;
                long len = (6 * 60 + rnd.nextInt(6 * 60)) * WorkMath.MINUTE + rnd.nextInt(60) * 1000L;
                int brk = new int[]{0, 0, 15, 30, 30, 45}[rnd.nextInt(6)];
                long rate = rates[rnd.nextInt(rates.length)];
                boolean manual = rnd.nextInt(5) == 0;
                all.add(new Entry(id++, s, s + len, brk, rate, s, s + len, manual));
            }
            // koszty: autostrada (z przecinkiem w opisie), drug test, potrącenie
            all.add(Entry.expense(id++, WorkMath.addDays(ws, 1, tz), 3400, 375 + 125 * (week % 5), "Autostrada (toll), I-" + (80 + week)));
            if (week % 4 == 0) all.add(Entry.expense(id++, WorkMath.addDays(ws, 2, tz), 3400, 4500, "Drug test"));
            if (week % 5 == 2) all.add(Entry.expense(id++, WorkMath.addDays(ws, 3, tz), 3400, -2500, "Potrącenie \"sprzęt\""));
            if (week % 3 != 1) {   // layover w 2 z 3 tygodni, różne kwoty
                long[] amounts = {15000, 15000, 17500};
                all.add(Entry.layover(id++, WorkMath.addDays(ws, days, tz), 3400, amounts[week % 3]));
            }
        }

        File dir = new File(System.getProperty("verify.dir", "build/weryfikacja"));
        //noinspection ResultOfMethodCallIgnored
        dir.mkdirs();
        try (Writer out = new OutputStreamWriter(new FileOutputStream(new File(dir, "probka.csv")), StandardCharsets.UTF_8)) {
            out.write("﻿" + Csv.export(all, 0, tz));
        }
        SimpleDateFormat iso = new SimpleDateFormat("yyyy-MM-dd", Locale.US);
        iso.setTimeZone(tz);
        int longWeeks = 0;
        try (Writer out = new OutputStreamWriter(new FileOutputStream(new File(dir, "oczekiwane.txt")), StandardCharsets.UTF_8)) {
            for (int week = 0; week < 12; week++) {
                long ws = WorkMath.addWeeks(w0, week, tz);
                List<Entry> wk = WorkMath.inRange(all, ws, WorkMath.addWeeks(ws, 1, tz));
                WorkMath.Summary s = WorkMath.summarize(wk, 0, tz);
                if (s.minutes > 40 * 60) longWeeks++;
                out.write(iso.format(ws) + " " + s.minutes + " " + s.payCents + "\n");
            }
        }
        assertTrue("próbka musi zawierać tygodnie ponad 40 h", longWeeks >= 3);

        // Raporty z tej samej próbki — wersja webowa (iPhone) musi dać identyczny tekst.
        long ws = WorkMath.addWeeks(w0, 9, tz);
        try (Writer out = new OutputStreamWriter(new FileOutputStream(new File(dir, "raport-tydzien.txt")), StandardCharsets.UTF_8)) {
            out.write(Report.build(WorkMath.inRange(all, ws, WorkMath.addWeeks(ws, 1, tz)), ws, 0, tz));
        }
        long october = Report.monthStart(WorkMathTest.t(tz, 2026, 10, 15, 12, 0), tz);
        try (Writer out = new OutputStreamWriter(new FileOutputStream(new File(dir, "raport-miesiac.txt")), StandardCharsets.UTF_8)) {
            out.write(Report.buildMonth(all, october, Calendar.MONDAY, 0, tz));
        }
    }
}
