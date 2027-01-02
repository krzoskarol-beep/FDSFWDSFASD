package pl.glosnybudzik.alarm;

import java.util.Calendar;
import java.util.List;
import java.util.Locale;

/** Obliczanie najbliższego dzwonienia i teksty o czasie. Bez zależności od Androida. */
public final class AlarmTime {

    private static final String[] SHORT_DAYS = {"Pn", "Wt", "Śr", "Cz", "Pt", "So", "Nd"};

    private AlarmTime() {}

    /** Indeks dnia w masce {@link Alarm} (0 = poniedziałek) dla pola {@link Calendar#DAY_OF_WEEK}. */
    static int dayIndex(int calendarDayOfWeek) {
        return (calendarDayOfWeek + 5) % 7;
    }

    /**
     * Najbliższa chwila dzwonienia ściśle po {@code now} (w milisekundach), liczona w strefie
     * czasowej {@code now}. Pola godziny ustawiamy osobno dla każdego dnia, więc zmiana czasu
     * (letni/zimowy) nie przesuwa alarmu o godzinę.
     */
    public static long nextTrigger(Alarm a, Calendar now) {
        Calendar c = (Calendar) now.clone();
        for (int d = 0; d <= 7; d++) {
            c.setTimeInMillis(now.getTimeInMillis());
            c.add(Calendar.DAY_OF_MONTH, d);
            c.set(Calendar.HOUR_OF_DAY, a.hour);
            c.set(Calendar.MINUTE, a.minute);
            c.set(Calendar.SECOND, 0);
            c.set(Calendar.MILLISECOND, 0);
            if (c.getTimeInMillis() <= now.getTimeInMillis()) continue;
            if (!a.isRepeating() || (a.days & (1 << dayIndex(c.get(Calendar.DAY_OF_WEEK)))) != 0) {
                return c.getTimeInMillis();
            }
        }
        throw new IllegalStateException("Brak terminu dla alarmu " + a.id);
    }

    /** Najbliższy włączony alarm albo {@code null}. */
    public static Alarm nextEnabled(List<Alarm> alarms, Calendar now) {
        Alarm best = null;
        long bestAt = Long.MAX_VALUE;
        for (Alarm a : alarms) {
            if (!a.enabled) continue;
            long at = nextTrigger(a, now);
            if (at < bestAt) {
                bestAt = at;
                best = a;
            }
        }
        return best;
    }

    /** „za 7 h 12 min”, „za 45 min”, „za niecałą minutę”. Minuty zaokrąglane w górę. */
    public static String untilText(long millis) {
        long minutes = (millis + 59_999) / 60_000;
        if (minutes <= 0) return "za niecałą minutę";
        long days = minutes / (24 * 60);
        long hours = (minutes / 60) % 24;
        long mins = minutes % 60;
        StringBuilder sb = new StringBuilder("za");
        if (days > 0) sb.append(' ').append(days).append(days == 1 ? " dzień" : " dni");
        if (hours > 0) sb.append(' ').append(hours).append(" h");
        if (mins > 0 || (days == 0 && hours == 0)) sb.append(' ').append(mins).append(" min");
        return sb.toString();
    }

    public static String hhmm(int hour, int minute) {
        return String.format(Locale.ROOT, "%d:%02d", hour, minute);
    }

    /** „Codziennie”, „Dni robocze”, „Weekend”, „Jednorazowo” albo lista „Pn, Śr, Pt”. */
    public static String daysText(int days) {
        days &= Alarm.EVERY_DAY;
        if (days == 0) return "Jednorazowo";
        if (days == Alarm.EVERY_DAY) return "Codziennie";
        if (days == Alarm.WEEKDAYS) return "Dni robocze";
        if (days == Alarm.WEEKEND) return "Weekend";
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < 7; i++) {
            if ((days & (1 << i)) == 0) continue;
            if (sb.length() > 0) sb.append(", ");
            sb.append(SHORT_DAYS[i]);
        }
        return sb.toString();
    }

    static String shortDay(int index) {
        return SHORT_DAYS[index];
    }
}
