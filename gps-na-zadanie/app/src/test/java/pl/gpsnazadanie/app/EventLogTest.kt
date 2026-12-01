package pl.gpsnazadanie.app

import org.junit.Assert.assertEquals
import org.junit.Test

class EventLogTest {

    @Test
    fun trzymaTylko20NajnowszychNaGorze() {
        var list = emptyList<EventLog.Entry>()
        for (i in 1..25) list = EventLog.prepend(list, EventLog.Entry(i.toLong(), "zdarzenie $i"))
        assertEquals(20, list.size)
        assertEquals("zdarzenie 25", list.first().text)
        assertEquals("zdarzenie 6", list.last().text)
    }

    @Test
    fun zapisIOdczytSaZgodne() {
        val list = listOf(
            EventLog.Entry(2, "druga\nlinia\tz tabem", isError = true),
            EventLog.Entry(1, "pierwsza ✓"),
        )
        val back = EventLog.decode(EventLog.encode(list))
        assertEquals(
            listOf(EventLog.Entry(2, "druga linia z tabem", isError = true), EventLog.Entry(1, "pierwsza ✓")),
            back,
        )
    }

    @Test
    fun uszkodzoneLinieSaPomijane() {
        assertEquals(listOf(EventLog.Entry(5, "ok")), EventLog.decode("śmieci\nabc\tI\tx\n5\tI\tok\n7\tX\tzły poziom\n"))
        assertEquals(emptyList<EventLog.Entry>(), EventLog.decode(""))
    }
}
