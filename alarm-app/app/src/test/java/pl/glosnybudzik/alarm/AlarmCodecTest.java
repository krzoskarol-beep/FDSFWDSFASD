package pl.glosnybudzik.alarm;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

import java.util.Arrays;
import java.util.List;

public class AlarmCodecTest {

    @Test public void roundTripKeepsEverythingIncludingSpecialCharacters() {
        List<Alarm> in = Arrays.asList(
                new Alarm(1, 6, 30, Alarm.WEEKDAYS, true, "Praca | ważne\nźdźbło 100%"),
                new Alarm(7, 23, 5, 0, false, ""));
        List<Alarm> out = Alarm.decodeAll(Alarm.encodeAll(in));
        assertEquals(2, out.size());
        Alarm a = out.get(0);
        assertEquals(1, a.id);
        assertEquals(6, a.hour);
        assertEquals(30, a.minute);
        assertEquals(Alarm.WEEKDAYS, a.days);
        assertTrue(a.enabled);
        assertEquals("Praca | ważne\nźdźbło 100%", a.label);
        Alarm b = out.get(1);
        assertEquals(7, b.id);
        assertFalse(b.enabled);
        assertFalse(b.isRepeating());
        assertEquals("", b.label);
    }

    @Test public void skipsBrokenLines() {
        String text = "1|6|30|31|1|ok\nśmieci\n2|25|0|0|1|zła godzina\n3|x|0|0|1|\n4|7|0|0|0|%zz\n5|8|15|0|1|";
        List<Alarm> out = Alarm.decodeAll(text);
        assertEquals(2, out.size());
        assertEquals(1, out.get(0).id);
        assertEquals(5, out.get(1).id);
    }

    @Test public void emptyInput() {
        assertTrue(Alarm.decodeAll("").isEmpty());
        assertTrue(Alarm.decodeAll(null).isEmpty());
        assertEquals("", Alarm.encodeAll(Arrays.<Alarm>asList()));
    }

    @Test public void daysMaskIsClamped() {
        assertEquals(Alarm.EVERY_DAY, new Alarm(1, 0, 0, 0xFFFF, true, "").days);
    }
}
