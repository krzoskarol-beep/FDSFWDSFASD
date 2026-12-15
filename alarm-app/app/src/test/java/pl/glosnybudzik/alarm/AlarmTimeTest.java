package pl.glosnybudzik.alarm;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertSame;

import org.junit.Test;

import java.util.Arrays;
import java.util.Calendar;
import java.util.TimeZone;

public class AlarmTimeTest {

    private static final TimeZone WARSAW = TimeZone.getTimeZone("Europe/Warsaw");

    private static Calendar at(int y, int mon, int d, int h, int m) {
        Calendar c = Calendar.getInstance(WARSAW);
        c.clear();
        c.set(y, mon - 1, d, h, m, 0);
        return c;
    }

    private static long next(Alarm a, Calendar now) {
        return AlarmTime.nextTrigger(a, now);
    }

    @Test public void dayIndexStartsOnMonday() {
        assertEquals(0, AlarmTime.dayIndex(Calendar.MONDAY));
        assertEquals(5, AlarmTime.dayIndex(Calendar.SATURDAY));
        assertEquals(6, AlarmTime.dayIndex(Calendar.SUNDAY));
    }

    @Test public void oneShotLaterTodayRingsToday() {
        Calendar now = at(2026, 11, 30, 6, 0);                    // poniedziałek
        Alarm a = new Alarm(1, 7, 30, 0, true, "");
        assertEquals(at(2026, 11, 30, 7, 30).getTimeInMillis(), next(a, now));
    }

    @Test public void oneShotEarlierOrSameMinuteRingsTomorrow() {
        Calendar now = at(2026, 11, 30, 7, 30);
        Alarm a = new Alarm(1, 7, 30, 0, true, "");
        assertEquals(at(2026, 12, 1, 7, 30).getTimeInMillis(), next(a, now));
    }

    @Test public void weekdaysSkipWeekend() {
        Calendar friday = at(2026, 12, 4, 8, 0);                   // piątek po alarmie
        Alarm a = new Alarm(1, 6, 45, Alarm.WEEKDAYS, true, "");
        assertEquals(at(2026, 12, 7, 6, 45).getTimeInMillis(), next(a, friday));
    }

    @Test public void weeklyAlarmTodayAlreadyPassedGoesOneWeekAhead() {
        Calendar monday = at(2026, 11, 30, 9, 0);
        Alarm a = new Alarm(1, 8, 0, Alarm.MON, true, "");
        assertEquals(at(2026, 12, 7, 8, 0).getTimeInMillis(), next(a, monday));
    }

    @Test public void keepsWallClockTimeAcrossDstChange() {
        // Zmiana czasu na letni: niedziela 29.03.2026, 2:00 → 3:00.
        Calendar sat = at(2026, 3, 28, 22, 0);
        Alarm a = new Alarm(1, 7, 0, Alarm.SUN, true, "");
        Calendar ring = Calendar.getInstance(WARSAW);
        ring.setTimeInMillis(next(a, sat));
        assertEquals(29, ring.get(Calendar.DAY_OF_MONTH));
        assertEquals(7, ring.get(Calendar.HOUR_OF_DAY));
        assertEquals(0, ring.get(Calendar.MINUTE));
    }

    @Test public void nextEnabledPicksEarliestAndIgnoresDisabled() {
        Calendar now = at(2026, 11, 30, 6, 0);
        Alarm off = new Alarm(1, 6, 10, 0, false, "");
        Alarm late = new Alarm(2, 9, 0, 0, true, "");
        Alarm early = new Alarm(3, 6, 30, 0, true, "");
        assertSame(early, AlarmTime.nextEnabled(Arrays.asList(off, late, early), now));
        assertNull(AlarmTime.nextEnabled(Arrays.asList(off), now));
    }

    @Test public void untilTextRoundsMinutesUp() {
        assertEquals("za niecałą minutę", AlarmTime.untilText(0));
        assertEquals("za 1 min", AlarmTime.untilText(10_000));
        assertEquals("za 45 min", AlarmTime.untilText(45 * 60_000L));
        assertEquals("za 7 h 12 min", AlarmTime.untilText((7 * 60 + 12) * 60_000L));
        assertEquals("za 2 h", AlarmTime.untilText(120 * 60_000L));
        assertEquals("za 1 dzień 3 h", AlarmTime.untilText(27 * 3_600_000L));
        assertEquals("za 6 dni 1 min", AlarmTime.untilText((6 * 24 * 60 + 1) * 60_000L));
    }

    @Test public void daysText() {
        assertEquals("Jednorazowo", AlarmTime.daysText(0));
        assertEquals("Codziennie", AlarmTime.daysText(Alarm.EVERY_DAY));
        assertEquals("Dni robocze", AlarmTime.daysText(Alarm.WEEKDAYS));
        assertEquals("Weekend", AlarmTime.daysText(Alarm.WEEKEND));
        assertEquals("Pn, Śr, Nd", AlarmTime.daysText(Alarm.MON | Alarm.WED | Alarm.SUN));
    }

    @Test public void hhmm() {
        assertEquals("6:05", AlarmTime.hhmm(6, 5));
        assertEquals("23:59", AlarmTime.hhmm(23, 59));
    }
}
