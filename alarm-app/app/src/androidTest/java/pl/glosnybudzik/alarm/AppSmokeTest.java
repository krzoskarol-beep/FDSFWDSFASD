package pl.glosnybudzik.alarm;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import android.app.AlarmManager;
import android.content.Context;

import androidx.test.core.app.ActivityScenario;
import androidx.test.core.app.ApplicationProvider;
import androidx.test.ext.junit.runners.AndroidJUnit4;

import org.junit.After;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;

import java.util.ArrayList;
import java.util.Calendar;

/** Testy na urządzeniu (emulator w CI): ekrany się otwierają, alarm trafia do systemu. */
@RunWith(AndroidJUnit4.class)
public class AppSmokeTest {

    private final Context ctx = ApplicationProvider.getApplicationContext();
    private AlarmStore store;

    @Before public void clean() {
        store = new AlarmStore(ctx);
        for (Alarm a : store.alarms()) AlarmScheduler.cancelAlarm(ctx, a.id);
        store.saveAlarms(new ArrayList<>());
        AlarmScheduler.cancelSnooze(ctx);
    }

    @After public void tearDown() {
        clean();
    }

    @Test public void mainScreenLaunches() {
        try (ActivityScenario<MainActivity> s = ActivityScenario.launch(MainActivity.class)) {
            s.onActivity(a -> assertNotNull(a.findViewById(R.id.addBtn)));
        }
    }

    @Test public void enabledAlarmIsRegisteredAsSystemAlarmClock() {
        assertTrue("budzik powinien mieć zgodę na dokładne alarmy", AlarmScheduler.canScheduleExact(ctx));
        Calendar in2h = Calendar.getInstance();
        in2h.add(Calendar.HOUR_OF_DAY, 2);
        Alarm a = new Alarm(store.newId(), in2h.get(Calendar.HOUR_OF_DAY), in2h.get(Calendar.MINUTE),
                0, true, "test");
        store.put(a);
        AlarmScheduler.rescheduleAll(ctx);

        AlarmManager am = ctx.getSystemService(AlarmManager.class);
        AlarmManager.AlarmClockInfo info = am.getNextAlarmClock();
        assertNotNull(info);
        assertEquals(AlarmTime.nextTrigger(a, Calendar.getInstance()), info.getTriggerTime());

        a.enabled = false;
        store.put(a);
        AlarmScheduler.cancelAlarm(ctx, a.id);
        AlarmScheduler.rescheduleAll(ctx);
        assertNull(am.getNextAlarmClock());
    }

    @Test public void ringingStartsAndStops() throws Exception {
        store.setFlash(false);                     // emulator nie ma latarki
        ctx.startForegroundService(RingService.ringIntent(ctx, "test"));
        waitFor(true);
        assertEquals("test", RingService.label());
        RingService.dismiss(ctx);
        waitFor(false);
        store.setFlash(true);
    }

    private static void waitFor(boolean ringing) throws InterruptedException {
        for (int i = 0; i < 50 && RingService.isRinging() != ringing; i++) Thread.sleep(100);
        assertEquals(ringing, RingService.isRinging());
    }
}
