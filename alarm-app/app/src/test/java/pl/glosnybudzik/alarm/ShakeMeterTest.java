package pl.glosnybudzik.alarm;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

public class ShakeMeterTest {

    private static final float G = 9.80665f;

    /** Leżący telefon: tylko grawitacja. */
    private static boolean rest(ShakeMeter m, long t) {
        return m.onSample(t, 0, 0, G);
    }

    /** Mocne szarpnięcie, ok. 2,5 g. */
    private static boolean jerk(ShakeMeter m, long t) {
        return m.onSample(t, 2.0f * G, 0, 1.5f * G);
    }

    @Test public void restingPhoneDoesNotCount() {
        ShakeMeter m = new ShakeMeter(5);
        for (long t = 0; t < 10_000; t += 20) assertFalse(rest(m, t));
        assertEquals(0, m.count());
    }

    @Test public void gentleMovementDoesNotCount() {
        ShakeMeter m = new ShakeMeter(5);
        for (long t = 0; t < 5_000; t += 20) m.onSample(t, 0.8f * G, 0, 1.0f * G);  // ~1,3 g
        assertEquals(0, m.count());
    }

    @Test public void vigorousShakingReachesTarget() {
        ShakeMeter m = new ShakeMeter(10);
        long t = 0;
        while (!m.done() && t < 10_000) {
            jerk(m, t);
            t += 200;
        }
        assertTrue(m.done());
        assertEquals(10, m.count());
        assertEquals(2000, t);   // 10 szarpnięć co 200 ms (ostatnie w 1800)
    }

    @Test public void oneLongJerkCountsOnceNotPerSample() {
        ShakeMeter m = new ShakeMeter(10);
        for (long t = 0; t < 140; t += 5) jerk(m, t);   // 28 odczytów w jednym szarpnięciu
        assertEquals(1, m.count());
    }

    @Test public void progressDecaysAfterIdle() {
        ShakeMeter m = new ShakeMeter(30);
        for (long t = 0; t < 2000; t += 200) jerk(m, t);
        assertEquals(10, m.count());
        long last = 1800;
        rest(m, last + ShakeMeter.IDLE_MS);                 // jeszcze bez strat
        assertEquals(10, m.count());
        rest(m, last + ShakeMeter.IDLE_MS + 4 * ShakeMeter.DECAY_STEP_MS);
        assertEquals(6, m.count());
        rest(m, last + 60_000);
        assertEquals(0, m.count());
    }

    @Test public void shakingAgainStopsDecay() {
        ShakeMeter m = new ShakeMeter(30);
        for (long t = 0; t < 1000; t += 200) jerk(m, t);    // 5, ostatnie w 800
        rest(m, 800 + ShakeMeter.IDLE_MS + 2 * ShakeMeter.DECAY_STEP_MS);
        assertEquals(3, m.count());
        long t = 800 + ShakeMeter.IDLE_MS + 2 * ShakeMeter.DECAY_STEP_MS + 10;
        jerk(m, t);
        assertEquals(4, m.count());
        rest(m, t + 1000);
        assertEquals(4, m.count());
    }

    @Test public void doneStaysDone() {
        ShakeMeter m = new ShakeMeter(2);
        jerk(m, 0);
        jerk(m, 200);
        assertTrue(m.done());
        rest(m, 100_000);
        assertTrue(m.done());
    }
}
