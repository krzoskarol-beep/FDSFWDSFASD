package pl.glosnybudzik.alarm;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

import java.util.Random;

public class ChallengeTest {

    @Test public void answerAndCheck() {
        Challenge c = new Challenge(7, 14, 36);
        assertEquals(134, c.answer());
        assertEquals("7 × 14 + 36 = ?", c.question());
        assertTrue(c.check("134"));
        assertTrue(c.check(" 134 "));
        assertFalse(c.check("133"));
        assertFalse(c.check(""));
        assertFalse(c.check("abc"));
        assertFalse(c.check(null));
    }

    @Test public void randomStaysInRange() {
        Random r = new Random(42);
        for (int i = 0; i < 1000; i++) {
            Challenge c = Challenge.random(r);
            assertTrue(c.a >= 3 && c.a <= 9);
            assertTrue(c.b >= 11 && c.b <= 19);
            assertTrue(c.c >= 10 && c.c <= 99);
        }
    }
}
