package pl.gpsnazadanie.app

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class LocationReportTest {

    // 2026-12-01T10:15:30.123Z
    private val t = 1_796_120_130_123L

    @Test
    fun raportOkMaWszystkiePolaZeSpecyfikacji() {
        val json = LocationReport(
            deviceId = "dev-1",
            requestId = "req-7",
            status = LocationReport.STATUS_OK,
            timestampMs = t,
            lat = 52.2296756,
            lon = 21.0122287,
            accuracyM = 8.34f,
            altitude = 112.06,
            speed = 0.0f,
            bearing = 271.56f,
            provider = "fused",
            battery = 87,
        ).toJson()

        assertEquals("dev-1", json.getString("device_id"))
        assertEquals("req-7", json.getString("request_id"))
        assertEquals(52.2296756, json.getDouble("lat"), 0.0)
        assertEquals(21.0122287, json.getDouble("lon"), 0.0)
        assertEquals(8.3, json.getDouble("accuracy_m"), 0.0)
        assertEquals(112.1, json.getDouble("altitude"), 0.0)
        assertEquals(271.6, json.getDouble("bearing"), 0.0)
        assertEquals("fused", json.getString("provider"))
        assertEquals("2026-12-01T10:15:30.123Z", json.getString("timestamp"))
        assertFalse(json.getBoolean("stale"))
        assertEquals(87, json.getInt("battery"))
        assertEquals("ok", json.getString("status"))
        assertFalse(json.has("error"))
    }

    @Test
    fun raportBleduMaNullZamiastPozycji() {
        val json = LocationReport.error("dev-1", "req-8", "GPS wyłączony", 50, t).toJson()
        assertEquals("error", json.getString("status"))
        assertEquals("GPS wyłączony", json.getString("error"))
        assertTrue(json.isNull("lat"))
        assertTrue(json.isNull("lon"))
        assertTrue(json.isNull("accuracy_m"))
        assertEquals(50, json.getInt("battery"))
        // Klucze ze specyfikacji są zawsze obecne.
        for (key in listOf("device_id", "request_id", "lat", "lon", "accuracy_m", "timestamp", "stale", "battery", "status")) {
            assertTrue(key, json.has(key))
        }
    }

    @Test
    fun jsonDajeSieOdczytacPonownie() {
        val text = LocationReport("d", "r", "ok", t, lat = 1.5, lon = -2.25, stale = true).toJson().toString()
        val back = JSONObject(text)
        assertTrue(back.getBoolean("stale"))
        assertEquals(-2.25, back.getDouble("lon"), 0.0)
    }

    @Test
    fun ostatniaPozycjaDo5Minut() {
        assertTrue(Freshness.isUsableLastLocation(0))
        assertTrue(Freshness.isUsableLastLocation(5 * 60_000L))
        assertFalse(Freshness.isUsableLastLocation(5 * 60_000L + 1))
        assertFalse(Freshness.isUsableLastLocation(-1))
    }
}
