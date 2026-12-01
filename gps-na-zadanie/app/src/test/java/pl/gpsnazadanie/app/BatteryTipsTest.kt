package pl.gpsnazadanie.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class BatteryTipsTest {

    @Test
    fun samsungZAplikacjamiNigdyNieusypianymi() {
        val tips = BatteryTips.forManufacturer("samsung")
        assertTrue(tips.first().forThisPhone)
        assertTrue(tips.first().text.contains("Aplikacje nigdy nieusypiane"))
    }

    @Test
    fun xiaomiZAutostartemIBezOgraniczen() {
        for (maker in listOf("Xiaomi", "Redmi", "POCO")) {
            val first = BatteryTips.forManufacturer(maker).first()
            assertTrue(maker, first.forThisPhone)
            assertTrue(first.text.contains("Autostart"))
            assertTrue(first.text.contains("Bez ograniczeń"))
        }
    }

    @Test
    fun innyProducentWidziObieWskazowki() {
        val tips = BatteryTips.forManufacturer("Google")
        assertEquals(2, tips.size)
        assertTrue(tips.none { it.forThisPhone })
    }

    @Test
    fun linkDoDontKillMyApp() {
        assertEquals("https://dontkillmyapp.com/samsung", BatteryTips.dontKillMyAppUrl("samsung"))
        assertEquals("https://dontkillmyapp.com/xiaomi", BatteryTips.dontKillMyAppUrl("Redmi"))
        assertEquals("https://dontkillmyapp.com/", BatteryTips.dontKillMyAppUrl("Fairphone"))
    }
}
