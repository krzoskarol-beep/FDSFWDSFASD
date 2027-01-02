package pl.glosnybudzik.alarm;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.os.Build;

import java.util.Calendar;

/**
 * Planowanie w systemie. Używamy {@link AlarmManager#setAlarmClock}: to jedyny rodzaj alarmu,
 * który system traktuje jak budzik (ikona w pasku stanu, budzi z trybu Doze dokładnie
 * o czasie, pozwala uruchomić usługę pierwszoplanową z tła).
 */
public final class AlarmScheduler {

    static final String ACTION_FIRE = "pl.glosnybudzik.alarm.FIRE";
    static final String EXTRA_ID = "id";
    static final String EXTRA_SNOOZE = "snooze";

    /** Kod żądania drzemki; zwykłe alarmy mają kody równe swoim id (od 1). */
    private static final int SNOOZE_CODE = 1_000_000;

    private AlarmScheduler() {}

    /** Ustawia w systemie wszystkie włączone alarmy i drzemkę, wyłączone odwołuje. Można wołać zawsze. */
    public static void rescheduleAll(Context c) {
        AlarmStore store = new AlarmStore(c);
        Calendar now = Calendar.getInstance();
        for (Alarm a : store.alarms()) {
            if (a.enabled) set(c, AlarmTime.nextTrigger(a, now), fireIntent(c, a.id, false));
            else cancel(c, fireIntent(c, a.id, false));
        }
        long snoozeAt = store.snoozeAt();
        if (snoozeAt > now.getTimeInMillis()) set(c, snoozeAt, fireIntent(c, 0, true));
        else if (snoozeAt != 0) store.clearSnooze();
    }

    public static void cancelAlarm(Context c, int id) {
        cancel(c, fireIntent(c, id, false));
    }

    public static void snooze(Context c, int minutes, String label) {
        long at = System.currentTimeMillis() + minutes * 60_000L;
        new AlarmStore(c).setSnooze(at, label);
        set(c, at, fireIntent(c, 0, true));
    }

    public static void cancelSnooze(Context c) {
        new AlarmStore(c).clearSnooze();
        cancel(c, fireIntent(c, 0, true));
    }

    /** Czy system pozwala na dokładne alarmy (Android 12+ może to odebrać). */
    public static boolean canScheduleExact(Context c) {
        if (Build.VERSION.SDK_INT < 31) return true;
        AlarmManager am = c.getSystemService(AlarmManager.class);
        return am != null && am.canScheduleExactAlarms();
    }

    // ------------------------------------------------------------------ wewnętrzne

    private static void set(Context c, long at, PendingIntent fire) {
        AlarmManager am = c.getSystemService(AlarmManager.class);
        if (am == null) return;
        if (canScheduleExact(c)) {
            am.setAlarmClock(new AlarmManager.AlarmClockInfo(at, showIntent(c)), fire);
        } else {
            // Bez zgody na dokładne alarmy: najlepsze, co zostaje (może się spóźnić o kilka minut).
            am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, fire);
        }
    }

    private static void cancel(Context c, PendingIntent fire) {
        AlarmManager am = c.getSystemService(AlarmManager.class);
        if (am != null) am.cancel(fire);
    }

    private static PendingIntent fireIntent(Context c, int id, boolean snooze) {
        Intent i = new Intent(c, AlarmReceiver.class)
                .setAction(ACTION_FIRE)
                .putExtra(EXTRA_ID, id)
                .putExtra(EXTRA_SNOOZE, snooze);
        return PendingIntent.getBroadcast(c, snooze ? SNOOZE_CODE : id, i,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    /** Co otworzyć po dotknięciu ikony budzika w pasku stanu. */
    private static PendingIntent showIntent(Context c) {
        Intent i = new Intent(c, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        return PendingIntent.getActivity(c, 0, i,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }
}
