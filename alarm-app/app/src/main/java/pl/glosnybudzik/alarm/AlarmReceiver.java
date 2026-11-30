package pl.glosnybudzik.alarm;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.util.Log;

/** Godzina alarmu (albo koniec drzemki): uruchamia dzwonienie i planuje kolejny termin. */
public class AlarmReceiver extends BroadcastReceiver {

    private static final String TAG = "Budzik";

    @Override
    public void onReceive(Context c, Intent intent) {
        if (!AlarmScheduler.ACTION_FIRE.equals(intent.getAction())) return;
        AlarmStore store = new AlarmStore(c);
        String label;

        if (intent.getBooleanExtra(AlarmScheduler.EXTRA_SNOOZE, false)) {
            label = store.snoozeLabel();
            store.clearSnooze();
        } else {
            Alarm a = store.find(intent.getIntExtra(AlarmScheduler.EXTRA_ID, -1));
            if (a == null || !a.enabled) return;   // usunięty albo wyłączony w międzyczasie
            label = a.label;
            if (!a.isRepeating()) {
                a.enabled = false;                  // jednorazowy: po zadzwonieniu się wyłącza
                store.put(a);
            }
            // Ten alarm jest już w przeszłości; kolejne wystąpienie wyliczy rescheduleAll.
        }
        AlarmScheduler.rescheduleAll(c);

        try {
            c.startForegroundService(RingService.ringIntent(c, label));
        } catch (RuntimeException e) {
            // Alarm z setAlarmClock może uruchomić usługę z tła; to tylko ostatnia linia obrony.
            Log.e(TAG, "Nie udało się uruchomić dzwonienia", e);
        }
    }
}
