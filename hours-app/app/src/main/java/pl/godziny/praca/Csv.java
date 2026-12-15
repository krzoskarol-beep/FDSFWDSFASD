package pl.godziny.praca;

import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TimeZone;

/**
 * Eksport i import wpisów w CSV. Plik służy jednocześnie jako:
 * <ul>
 *   <li>ewidencja czytelna w arkuszu (data, godziny, przerwa, minuty, stawka, kwota),</li>
 *   <li>kopia zapasowa — kolumny *_ms przechowują dokładne znaczniki czasu, więc import
 *       odtwarza wpisy 1:1, łącznie ze śladem zegara.</li>
 * </ul>
 * Kwota w wierszu = minuty × stawka / 60.
 */
public final class Csv {

    static final String[] HEADER = {"data", "dzien", "poczatek", "koniec", "przerwa_min",
            "minuty_platne", "godziny_dziesietnie", "stawka_usd", "kwota_usd", "zrodlo",
            "zegar_poczatek", "zegar_koniec", "id", "start_ms", "end_ms", "zegar_start_ms",
            "zegar_koniec_ms", "layover_usd", "koszt_usd", "opis"};

    static final String SRC_CLOCK = "zegar";
    static final String SRC_EDITED = "zegar+poprawka";
    static final String SRC_MANUAL = "reczny";
    static final String SRC_LAYOVER = "layover";
    static final String SRC_EXPENSE = "koszt";

    private Csv() {}

    public static String export(List<Entry> all, long now, TimeZone tz) {
        List<Entry> list = new ArrayList<>(all);
        Collections.sort(list, (a, b) -> Long.compare(a.start, b.start));
        SimpleDateFormat date = Report.fmt("yyyy-MM-dd", tz);
        SimpleDateFormat hm = Report.fmt("HH:mm", tz);
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < HEADER.length; i++) sb.append(i == 0 ? "" : ",").append(HEADER[i]);
        sb.append('\n');   // (String.join jest dopiero od Androida 8)
        for (Entry e : list) {
            long min = WorkMath.minutes(e, now);
            String src = e.isExpense() ? SRC_EXPENSE : e.isLayover() ? SRC_LAYOVER
                    : e.manual ? SRC_MANUAL : e.isEdited() ? SRC_EDITED : SRC_CLOCK;
            sb.append(date.format(e.start)).append(',')
                    .append(Report.dayShort(e.start, tz)).append(',')
                    .append(e.isFlat() ? "" : hm.format(e.start)).append(',')
                    .append(e.isRunning() || e.isFlat() ? "" : hm.format(e.end)).append(',')
                    .append(e.breakMin).append(',')
                    .append(min).append(',')
                    .append(WorkMath.formatDecimalHours(min)).append(',')
                    .append(plain(e.rateCents)).append(',')
                    .append(plain(WorkMath.entryPayCents(e, now))).append(',')
                    .append(src).append(',')
                    .append(e.manual ? "" : hm.format(e.origStart)).append(',')
                    .append(e.manual || e.origEnd == 0 ? "" : hm.format(e.origEnd)).append(',')
                    .append(e.id).append(',')
                    .append(e.start).append(',')
                    .append(e.end).append(',')
                    .append(e.origStart).append(',')
                    .append(e.origEnd).append(',')
                    .append(plain(e.flatCents)).append(',')
                    .append(plain(e.expenseCents)).append(',')
                    .append(quote(e.label)).append('\n');
        }
        return sb.toString();
    }

    /** "1096.50" — kwota bez znaku dolara i separatorów tysięcy (dla arkuszy). */
    static String plain(long cents) {
        long c = Math.abs(cents);
        return (cents < 0 ? "-" : "") + String.format(Locale.US, "%d.%02d", c / 100, c % 100);
    }

    /** Pole CSV w cudzysłowie, gdy zawiera przecinek, cudzysłów albo nową linię (RFC 4180). */
    static String quote(String s) {
        String t = s.replace("\r", " ").replace("\n", " ");
        if (t.indexOf(',') < 0 && t.indexOf('"') < 0) return t;
        return '"' + t.replace("\"", "\"\"") + '"';
    }

    /** Podział linii CSV z obsługą pól w cudzysłowie. */
    static String[] split(String line) {
        List<String> out = new ArrayList<>();
        StringBuilder cur = new StringBuilder();
        boolean q = false;
        for (int i = 0; i < line.length(); i++) {
            char ch = line.charAt(i);
            if (q) {
                if (ch == '"' && i + 1 < line.length() && line.charAt(i + 1) == '"') { cur.append('"'); i++; }
                else if (ch == '"') q = false;
                else cur.append(ch);
            } else if (ch == '"') q = true;
            else if (ch == ',') { out.add(cur.toString()); cur.setLength(0); }
            else cur.append(ch);
        }
        out.add(cur.toString());
        return out.toArray(new String[0]);
    }

    /** Wynik importu: wpisy albo opis pierwszego błędu. */
    public static final class Result {
        public final List<Entry> entries;
        public final String error;

        Result(List<Entry> entries, String error) {
            this.entries = entries;
            this.error = error;
        }
    }

    public static Result parse(String text) {
        if (text == null || text.trim().isEmpty()) return fail("Plik jest pusty.");
        String[] lines = text.replace("\r", "").split("\n");
        String head = !lines[0].isEmpty() && lines[0].charAt(0) == 0xFEFF ? lines[0].substring(1) : lines[0];
        Map<String, Integer> col = new HashMap<>();
        String[] names = head.split(",", -1);
        for (int i = 0; i < names.length; i++) col.put(names[i].trim(), i);
        for (String need : new String[]{"id", "start_ms", "end_ms", "przerwa_min", "stawka_usd",
                "zrodlo", "zegar_start_ms", "zegar_koniec_ms"}) {
            if (!col.containsKey(need)) return fail("To nie jest kopia z tej aplikacji (brak kolumny " + need + ").");
        }
        List<Entry> out = new ArrayList<>();
        Set<Long> ids = new HashSet<>();
        int running = 0;
        for (int n = 1; n < lines.length; n++) {
            if (lines[n].trim().isEmpty()) continue;
            String[] p = split(lines[n]);
            String where = "Wiersz " + (n + 1) + ": ";
            try {
                long rate = WorkMath.parseRate(p[col.get("stawka_usd")]);
                if (rate <= 0) return fail(where + "błędna stawka.");
                long start = Long.parseLong(p[col.get("start_ms")].trim());
                long end = Long.parseLong(p[col.get("end_ms")].trim());
                Entry e = new Entry(Long.parseLong(p[col.get("id")].trim()), start, end,
                        Integer.parseInt(p[col.get("przerwa_min")].trim()), rate,
                        Long.parseLong(p[col.get("zegar_start_ms")].trim()),
                        Long.parseLong(p[col.get("zegar_koniec_ms")].trim()),
                        !SRC_CLOCK.equals(p[col.get("zrodlo")].trim()) && !SRC_EDITED.equals(p[col.get("zrodlo")].trim()),
                        layover(p, col), money(p, col, "koszt_usd"), text(p, col, "opis"));
                if (!Entry.isValid(e)) return fail(where + "błędne godziny.");
                if (end != 0 && end - start > WorkMath.MAX_ENTRY) return fail(where + "wpis dłuższy niż 24 h.");
                if (!ids.add(e.id)) return fail(where + "powtórzony identyfikator.");
                if (e.isRunning() && ++running > 1) return fail(where + "więcej niż jedna trwająca zmiana.");
                out.add(e);
            } catch (RuntimeException ex) {   // NumberFormat, brak kolumny w wierszu
                return fail(where + "nie da się odczytać.");
            }
        }
        return new Result(out, null);
    }

    /** Kwota ze znakiem z kolumny (od 1.13; w starszych plikach jej nie ma = 0). */
    private static long money(String[] p, Map<String, Integer> col, String name) {
        Integer i = col.get(name);
        if (i == null || i >= p.length) return 0;
        String t = p[i].trim();
        if (t.isEmpty() || "0.00".equals(t)) return 0;
        boolean neg = t.startsWith("-");
        long c = WorkMath.parseRate(neg ? t.substring(1) : t);
        if (c <= 0) throw new NumberFormatException(name);
        return neg ? -c : c;
    }

    private static String text(String[] p, Map<String, Integer> col, String name) {
        Integer i = col.get(name);
        return i == null || i >= p.length ? "" : p[i];
    }

    /** Kolumna layover_usd (od wersji 1.8; w starszych plikach jej nie ma = 0). */
    private static long layover(String[] p, Map<String, Integer> col) {
        Integer i = col.get("layover_usd");
        if (i == null || i >= p.length || p[i].trim().isEmpty() || "0.00".equals(p[i].trim())) return 0;
        long c = WorkMath.parseRate(p[i]);
        if (c <= 0) throw new NumberFormatException("layover");
        return c;
    }

    private static Result fail(String msg) {
        return new Result(Collections.emptyList(), msg);
    }
}
