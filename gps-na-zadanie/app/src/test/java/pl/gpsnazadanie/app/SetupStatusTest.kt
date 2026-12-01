package pl.gpsnazadanie.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class SetupStatusTest {

    private val all = PermissionSnapshot(
        fineLocation = true, anyLocation = true, backgroundLocation = true,
        notifications = true, batteryUnrestricted = true, locationEnabled = true,
    )

    @Test
    fun wszystkoGotowe() {
        assertEquals(ItemState.OK, SetupStatus.overall(all))
        assertEquals("OK – wszystko gotowe", SetupStatus.summary(all))
        assertTrue(SetupStatus.items(all).all { it.state == ItemState.OK && it.missing == null })
    }

    @Test
    fun przyblizonaToCzesciowoZOstrzezeniem() {
        val s = all.copy(fineLocation = false)
        val fine = SetupStatus.items(s).first { it.id == SetupStatus.FINE }
        assertEquals(ItemState.PARTIAL, fine.state)
        assertTrue(fine.missing!!.contains("przybliżona"))
        assertEquals(ItemState.PARTIAL, SetupStatus.overall(s))
    }

    @Test
    fun czesciowoWymieniaDokladnieCzegoBrakuje() {
        val s = all.copy(backgroundLocation = false, batteryUnrestricted = false)
        assertEquals(
            "częściowo – brakuje: brak zgody na lokalizację w tle; optymalizacja baterii jest włączona",
            SetupStatus.summary(s),
        )
    }

    @Test
    fun bezLokalizacjiToBrak() {
        val s = all.copy(fineLocation = false, anyLocation = false, backgroundLocation = false)
        assertEquals(ItemState.MISSING, SetupStatus.overall(s))
        assertTrue(SetupStatus.summary(s).startsWith("brak – brakuje: brak zgody na lokalizację"))
    }

    @Test
    fun kolejnoscWierszy() {
        assertEquals(
            listOf(SetupStatus.FINE, SetupStatus.NOTIFICATIONS, SetupStatus.BACKGROUND, SetupStatus.BATTERY, SetupStatus.GPS),
            SetupStatus.items(all).map { it.id },
        )
    }
}
