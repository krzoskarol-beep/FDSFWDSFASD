package pl.godziny.praca;

import java.util.ArrayList;
import java.util.Calendar;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.TimeZone;

/**
 * Obliczenia bez zależności od Androida: granice tygodnia, czas, wypłata, walidacja.
 *
 * Czas wpisu liczony jest w pełnych minutach (sekundy się ucina), a wypłata tygodnia
 * z sumy minut — dzięki temu godziny i kwota w raporcie zawsze do siebie pasują.
 * Wpis należy do dnia i tygodnia, w którym się zaczął (zmiana nocna nie jest dzielona).
 */
public final class WorkMath {

    public static final long MINUTE = 60_000L;
    public static final long HOUR = 60 * MINUTE;
    public static final long MAX_ENTRY = 24 * HOUR;

    private WorkMath() {}

    // ------------------------------------------------------------ tydzień

    /** Północ pierwszego dnia tygodnia zawierającego {@code t}. firstDay: Calendar.MONDAY / SUNDAY. */
    public static long weekStart(long t, int firstDay, TimeZone tz) {
        Calendar c = Calendar.getInstance(tz, Locale.US);
        c.setTimeInMillis(t);
        startOfDay(c);
        int diff = (c.get(Calendar.DAY_OF_WEEK) - firstDay + 7) % 7;
        c.add(Calendar.DAY_OF_MONTH, -diff);
        return c.getTimeInMillis();
    }

    /** Przesuwa początek tygodnia o {@code weeks} (zmiana czasu letni/zimowy jest uwzględniona). */
    public static long addWeeks(long weekStart, int weeks, TimeZone tz) {
        return addDays(weekStart, 7 * weeks, tz);
    }

    public static long addDays(long t, int days, TimeZone tz) {
        Calendar c = Calendar.getInstance(tz, Locale.US);
        c.setTimeInMillis(t);
        c.add(Calendar.DAY_OF_MONTH, days);
        return c.getTimeInMillis();
    }

    public static long dayStart(long t, TimeZone tz) {
        Calendar c = Calendar.getInstance(tz, Locale.US);
        c.setTimeInMillis(t);
        startOfDay(c);
        return c.getTimeInMillis();
    }

    /** Dzień zawierający {@code t}, godzina h:m:00. */
    public static long atTime(long t, int hour, int minute, TimeZone tz) {
        Calendar c = Calendar.getInstance(tz, Locale.US);
        c.setTimeInMillis(t);
        startOfDay(c);
        c.set(Calendar.HOUR_OF_DAY, hour);
        c.set(Calendar.MINUTE, minute);
        return c.getTimeInMillis();
    }

    private static void startOfDay(Calendar c) {
        c.set(Calendar.HOUR_OF_DAY, 0);
        c.set(Calendar.MINUTE, 0);
        c.set(Calendar.SECOND, 0);
        c.set(Calendar.MILLISECOND, 0);
    }

    /** Wpisy zaczynające się w [from, to), posortowane od najstarszego. */
    public static List<Entry> inRange(List<Entry> all, long from, long to) {
        List<Entry> out = new ArrayList<>();
        for (Entry e : all) if (e.start >= from && e.start < to) out.add(e);
        Collections.sort(out, (a, b) -> Long.compare(a.start, b.start));
        return out;
    }

    public static Entry running(List<Entry> all) {
        for (Entry e : all) if (e.isRunning()) return e;
        return null;
    }

    // ------------------------------------------------------------ czas i pieniądze

    /** Czas zmiany od początku do końca (bez odejmowania przerwy), w pełnych minutach. */
    public static long grossMinutes(Entry e, long now) {
        if (e.isFlat()) return 0;   // layover i koszty nie mają godzin
        return Math.max(0, e.endOr(now) - e.start) / MINUTE;
    }

    /** Płatny czas wpisu: od początku do końca minus bezpłatna przerwa, w pełnych minutach. */
    public static long minutes(Entry e, long now) {
        return Math.max(0, grossMinutes(e, now) - e.breakMin);
    }

    /** Wypłata za podane minuty, w centach, zaokrąglona do najbliższego centa. */
    public static long payCents(long minutes, long rateCents) {
        return (minutes * rateCents + 30) / 60;
    }

    /** Kwota jednego wpisu: layover — stała kwota, zwykły — minuty × stawka. */
    public static long entryPayCents(Entry e, long now) {
        if (e.isExpense()) return e.expenseCents;
        return e.isLayover() ? e.flatCents : payCents(minutes(e, now), e.rateCents);
    }

    public static final class Summary {
        /** Płatne minuty (po odjęciu przerw); layover nie dodaje godzin. */
        public final long minutes;
        /** Za godziny = Σ minuty × stawka wpisu / 60. */
        public final long hourlyCents;
        /** Layover: liczba dni i suma kwot. */
        public final int layoverDays;
        public final long layoverCents;
        /** Koszty: zwroty (&gt; 0) i potrącenia (&lt; 0, kwota ujemna) oraz ich liczba. */
        public final long reimburseCents, deductCents;
        public final int reimburseCount, deductCount;
        /** Do wypłaty brutto = za godziny + layover + zwroty + potrącenia. */
        public final long payCents;
        /** Średnia stawka godzinowa (ważona godzinami), centy/h; przy jednej stawce = ta stawka. */
        public final long averageRateCents;
        /** Czy w okresie są godziny z różnymi stawkami. */
        public final boolean mixedRates;
        /** Dni z pracą (bez dni samego layover). */
        public final int days;

        Summary(long minutes, long hourlyCents, int layoverDays, long layoverCents,
                long reimburseCents, int reimburseCount, long deductCents, int deductCount,
                long averageRateCents, boolean mixedRates, int days) {
            this.minutes = minutes;
            this.hourlyCents = hourlyCents;
            this.layoverDays = layoverDays;
            this.layoverCents = layoverCents;
            this.reimburseCents = reimburseCents;
            this.reimburseCount = reimburseCount;
            this.deductCents = deductCents;
            this.deductCount = deductCount;
            this.payCents = hourlyCents + layoverCents + reimburseCents + deductCents;
            this.averageRateCents = averageRateCents;
            this.mixedRates = mixedRates;
            this.days = days;
        }
    }

    /**
     * Podsumowanie okresu, na całych minutach i centach (bez float):
     * za godziny = Σ minuty_i × stawka_i / 60 (zaokrąglone raz), plus kwoty layover. Bez nadgodzin.
     */
    public static Summary summarize(List<Entry> week, long now, TimeZone tz) {
        long total = 0;
        long centMinutes = 0;   // Σ minuty × centy/h
        int layoverDays = 0, reimburseCount = 0, deductCount = 0;
        long layoverCents = 0, reimburseCents = 0, deductCents = 0;
        java.util.Set<Long> days = new java.util.HashSet<>();
        java.util.Set<Long> rates = new java.util.HashSet<>();
        for (Entry e : week) {
            if (e.isExpense()) {
                if (e.expenseCents > 0) { reimburseCents += e.expenseCents; reimburseCount++; }
                else { deductCents += e.expenseCents; deductCount++; }
                continue;
            }
            if (e.isLayover()) {
                layoverDays++;
                layoverCents += e.flatCents;
                continue;
            }
            long m = minutes(e, now);
            total += m;
            centMinutes += m * e.rateCents;
            days.add(dayStart(e.start, tz));
            rates.add(e.rateCents);
        }
        long avg = total == 0 ? 0 : divRound(centMinutes, total);
        return new Summary(total, divRound(centMinutes, 60), layoverDays, layoverCents,
                reimburseCents, reimburseCount, deductCents, deductCount, avg, rates.size() > 1, days.size());
    }

    /**
     * Podział zmiany przez północ na dwie części: [start, północ) i [północ, koniec).
     * Zmiana należy do dnia (i tygodnia) rozpoczęcia, więc godziny po północy — np. zmiana
     * Nd 23:00 → Pn 07:00 — trafiłyby do poprzedniego tygodnia; po podziale każda część
     * liczy się do swojego dnia. Obie części zachowują godziny z zegara (ślad zmian), przerwa
     * zostaje przy dłuższej części. Trwająca zmiana: druga część trwa dalej.
     * Zwraca {pierwsza, druga} albo null, gdy zmiana nie przechodzi przez północ (≥ 1 min po obu stronach).
     */
    public static Entry[] splitAtMidnight(Entry e, long newId, long now, TimeZone tz) {
        if (e.isFlat()) return null;
        long mid = addDays(dayStart(e.start, tz), 1, tz);
        long end = e.endOr(now);
        if (mid - e.start < MINUTE || end - mid < MINUTE) return null;
        boolean firstLonger = mid - e.start >= end - mid;
        Entry first = new Entry(e.id, e.start, mid, firstLonger ? e.breakMin : 0, e.rateCents,
                e.origStart, e.origEnd, e.manual, 0);
        Entry second = new Entry(newId, mid, e.end, firstLonger ? 0 : e.breakMin, e.rateCents,
                e.origStart, e.origEnd, e.manual, 0);
        return new Entry[]{first, second};
    }

    /**
     * Nowy początek trwającej zmiany o h:m: tego samego dnia co dotąd, a gdy wypadłby w
     * przyszłości — dzień wcześniej (np. o 01:50 wybór 23:00 oznacza wczoraj 23:00).
     */
    public static long runningStartAt(long oldStart, int h, int m, long now, TimeZone tz) {
        long s = atTime(oldStart, h, m, tz);
        if (s > now) s = atTime(addDays(dayStart(now, tz), -1, tz), h, m, tz);
        if (s > now) s = addDays(s, -1, tz);
        return s;
    }

    /**
     * Nowy wpis [start, end) nachodzi na trwającą zmianę, która zaczęła się później — zwykle to
     * ta sama zmiana z za późno naciśniętym Clock In. Zwraca trwającą zmianę z początkiem
     * przesuniętym na {@code start} (gdy taki zapis jest poprawny), inaczej null.
     */
    public static Entry extendRunning(List<Entry> all, long start, long end, long now, TimeZone tz) {
        Entry run = running(all);
        if (run == null || start >= run.start) return null;
        long realEnd = end == 0 ? now : end;
        if (realEnd < run.start) return null;                    // nie styka się z trwającą zmianą
        if (validate(all, run.id, start, 0, run.breakMin, now, tz) != null) return null;
        return run.withTimes(start, 0);
    }

    /** Koszt: kwota ≠ 0, opis, nie w przyszłości. Zwraca błąd albo null. */
    public static String validateExpense(long day, long cents, String label, long now) {
        if (cents == 0) return "Wpisz kwotę, np. 12.50";
        if (label == null || label.trim().isEmpty()) return "Wpisz opis, np. Autostrada";
        if (day > now) return "Koszt nie może być w przyszłości.";
        return null;
    }

    /** Layover: nie w przyszłości i najwyżej jeden na dzień. Zwraca błąd albo null. */
    public static String validateLayover(List<Entry> all, long selfId, long day, long now, TimeZone tz) {
        if (day > now) return "Layover nie może być w przyszłości.";
        for (Entry o : all) {
            if (o.id != selfId && o.isLayover() && dayStart(o.start, tz) == dayStart(day, tz)) {
                return "Ten dzień ma już layover.";
            }
        }
        return null;
    }

    /** Dzielenie z zaokrągleniem do najbliższej (połówki w górę), dla liczb nieujemnych. */
    static long divRound(long a, long b) {
        return (a + b / 2) / b;
    }

    /** "8:05" */
    public static String formatHm(long minutes) {
        return String.format(Locale.US, "%d:%02d", minutes / 60, minutes % 60);
    }

    /** "08:05:09" — licznik trwającej zmiany. */
    public static String formatHms(long ms) {
        long s = Math.max(0, ms) / 1000;
        return String.format(Locale.US, "%02d:%02d:%02d", s / 3600, (s / 60) % 60, s % 60);
    }

    /** "8.08" — godziny dziesiętnie (do list płac). */
    public static String formatDecimalHours(long minutes) {
        long hundredths = (minutes * 100 + 30) / 60;
        return String.format(Locale.US, "%d.%02d", hundredths / 100, hundredths % 100);
    }

    /** "$1,096.50" */
    /** "+$12.50" / "-$50.00" — kwota ze znakiem (koszty). */
    public static String formatSignedMoney(long cents) {
        return (cents > 0 ? "+" : "") + formatMoney(cents);
    }

    public static String formatMoney(long cents) {
        String sign = cents < 0 ? "-" : "";
        long c = Math.abs(cents);
        return sign + "$" + String.format(Locale.US, "%,d.%02d", c / 100, c % 100);
    }

    /** Stawka wpisana przez użytkownika ("34", "34.5", "34,50") w centach; -1 gdy błędna. */
    public static long parseRate(String text) {
        if (text == null) return -1;
        String t = text.trim().replace(',', '.').replace("$", "");
        if (!t.matches("\\d{1,5}(\\.\\d{0,2})?")) return -1;
        String[] p = t.split("\\.", -1);
        long dollars = Long.parseLong(p[0]);
        long cents = 0;
        if (p.length == 2 && !p[1].isEmpty()) {
            cents = Long.parseLong(p[1].length() == 1 ? p[1] + "0" : p[1]);
        }
        long v = dollars * 100 + cents;
        return v > 0 ? v : -1;
    }

    /** "34" lub "34.50" — do pola edycji stawki. */
    public static String rateForInput(long cents) {
        return cents % 100 == 0 ? String.valueOf(cents / 100)
                : String.format(Locale.US, "%d.%02d", cents / 100, cents % 100);
    }

    // ------------------------------------------------------------ edycja wpisu

    /**
     * Koniec zmiany o godzinie h:m:s liczony względem początku: tego samego dnia, a gdy
     * wypada przed (albo równo z) początkiem — następnego dnia (zmiana przez północ).
     */
    public static long endAfter(long start, int hour, int minute, int second, TimeZone tz) {
        Calendar c = Calendar.getInstance(tz, Locale.US);
        c.setTimeInMillis(start);
        c.set(Calendar.HOUR_OF_DAY, hour);
        c.set(Calendar.MINUTE, minute);
        c.set(Calendar.SECOND, second);
        c.set(Calendar.MILLISECOND, 0);
        if (c.getTimeInMillis() <= start) c.add(Calendar.DAY_OF_MONTH, 1);
        return c.getTimeInMillis();
    }

    /**
     * Skraca (delta &lt; 0) albo wydłuża wpis o {@code deltaMs}. Zakończony wpis zmienia koniec;
     * trwająca zmiana ({@code end == 0}) zmienia początek, bo koniec to „teraz”.
     * Zwraca {start, end} albo null, gdy wpis trwałby krócej niż minutę lub wyszedłby w przyszłość.
     */
    public static long[] adjust(long start, long end, long deltaMs, long now) {
        if (end == 0) {
            long s = start - deltaMs;
            if (s > now - MINUTE) return null;
            return new long[]{s, 0};
        }
        long e = end + deltaMs;
        if (e - start < MINUTE || e > now) return null;
        return new long[]{start, e};
    }

    /**
     * Sprawdza wpis przed zapisem. Zwraca opis błędu albo null, gdy wpis jest poprawny.
     * {@code end == 0} to zmiana w trakcie. {@code selfId} — id edytowanego wpisu (pomijany
     * przy sprawdzaniu nakładania), -1 dla nowego.
     */
    public static String validate(List<Entry> all, long selfId, long start, long end, long now, TimeZone tz) {
        return validate(all, selfId, start, end, 0, now, tz);
    }

    public static String validate(List<Entry> all, long selfId, long start, long end, int breakMin,
                                  long now, TimeZone tz) {
        if (start > now) return "Początek nie może być w przyszłości.";
        long realEnd = end == 0 ? now : end;
        if (end != 0 && end <= start) return "Koniec musi być po początku.";
        if (end != 0 && end > now + MINUTE) return "Koniec nie może być w przyszłości.";
        if (realEnd - start > MAX_ENTRY) return "Wpis nie może być dłuższy niż 24 godziny.";
        if (end != 0 && breakMin > 0 && (end - start) / MINUTE - breakMin < 1) {
            return "Przerwa nie może być dłuższa niż cały wpis.";
        }
        for (Entry o : all) {
            if (o.id == selfId || o.isFlat()) continue;   // layover i koszty nie mają godzin
            long oEnd = o.endOr(now);
            if (start < oEnd && o.start < realEnd) {
                java.text.SimpleDateFormat f = new java.text.SimpleDateFormat("dd.MM HH:mm", Locale.US);
                f.setTimeZone(tz);
                return "Nakłada się na inny wpis: " + f.format(o.start) + " – "
                        + (o.isRunning() ? "teraz" : f.format(oEnd)) + ".";
            }
        }
        return null;
    }
}
