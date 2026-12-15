package pl.glosnybudzik.alarm;

import java.io.UnsupportedEncodingException;
import java.net.URLDecoder;
import java.net.URLEncoder;
import java.util.ArrayList;
import java.util.List;

/**
 * Jeden alarm: godzina, dni tygodnia, opis i stan włączenia. Klasa nie zależy od Androida,
 * więc kodowanie do tekstu (zapis w SharedPreferences) testuje zwykły JUnit.
 *
 * <p>Dni to maska bitowa: bit 0 = poniedziałek … bit 6 = niedziela. Maska 0 oznacza alarm
 * jednorazowy (najbliższe wystąpienie godziny), który po zadzwonieniu sam się wyłącza.
 */
public final class Alarm {

    public static final int MON = 1, TUE = 1 << 1, WED = 1 << 2, THU = 1 << 3,
            FRI = 1 << 4, SAT = 1 << 5, SUN = 1 << 6;
    public static final int WEEKDAYS = MON | TUE | WED | THU | FRI;
    public static final int WEEKEND = SAT | SUN;
    public static final int EVERY_DAY = WEEKDAYS | WEEKEND;

    public final int id;
    public int hour;
    public int minute;
    public int days;
    public boolean enabled;
    public String label;

    public Alarm(int id, int hour, int minute, int days, boolean enabled, String label) {
        this.id = id;
        this.hour = hour;
        this.minute = minute;
        this.days = days & EVERY_DAY;
        this.enabled = enabled;
        this.label = label == null ? "" : label;
    }

    public boolean isRepeating() {
        return days != 0;
    }

    // ------------------------------------------------------------------ zapis do tekstu

    /** Jedna linia na alarm: {@code id|godz|min|dni|1/0|opis}, opis zakodowany jak w URL. */
    public static String encodeAll(List<Alarm> alarms) {
        StringBuilder sb = new StringBuilder();
        for (Alarm a : alarms) {
            if (sb.length() > 0) sb.append('\n');
            sb.append(a.id).append('|').append(a.hour).append('|').append(a.minute).append('|')
                    .append(a.days).append('|').append(a.enabled ? 1 : 0).append('|')
                    .append(enc(a.label));
        }
        return sb.toString();
    }

    /** Odczyt odporny na uszkodzone linie: pomija je zamiast rzucać wyjątek. */
    public static List<Alarm> decodeAll(String text) {
        List<Alarm> out = new ArrayList<>();
        if (text == null || text.isEmpty()) return out;
        for (String line : text.split("\n")) {
            String[] p = line.split("\\|", -1);
            if (p.length < 6) continue;
            try {
                int hour = Integer.parseInt(p[1]);
                int minute = Integer.parseInt(p[2]);
                if (hour < 0 || hour > 23 || minute < 0 || minute > 59) continue;
                out.add(new Alarm(Integer.parseInt(p[0]), hour, minute,
                        Integer.parseInt(p[3]), "1".equals(p[4]), dec(p[5])));
            } catch (IllegalArgumentException ignored) {
                // NumberFormatException i błędne kodowanie opisu: linia pominięta
            }
        }
        return out;
    }

    private static String enc(String s) {
        try {
            return URLEncoder.encode(s, "UTF-8");
        } catch (UnsupportedEncodingException e) {
            throw new AssertionError(e);
        }
    }

    private static String dec(String s) {
        try {
            return URLDecoder.decode(s, "UTF-8");
        } catch (UnsupportedEncodingException e) {
            throw new AssertionError(e);
        }
    }
}
