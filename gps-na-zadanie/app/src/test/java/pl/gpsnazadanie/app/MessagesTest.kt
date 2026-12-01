package pl.gpsnazadanie.app

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** Format trzech typów wiadomości z kontraktu z serwerem bota. */
class MessagesTest {

    // 2026-12-01T10:15:30.123Z
    private val t = 1_796_120_130_123L

    private fun keys(o: JSONObject): Set<String> = o.keys().asSequence().toSet()

    @Test
    fun ack() {
        val json = Messages.ack("dev-1", "req-7", t)
        assertEquals(setOf("type", "device_id", "request_id", "received_at"), keys(json))
        assertEquals("ack", json.getString("type"))
        assertEquals("dev-1", json.getString("device_id"))
        assertEquals("req-7", json.getString("request_id"))
        assertEquals("2026-12-01T10:15:30.123Z", json.getString("received_at"))
    }

    @Test
    fun register() {
        val json = Messages.register("dev-1", "token-abc")
        assertEquals(setOf("type", "device_id", "fcm_token"), keys(json))
        assertEquals("register", json.getString("type"))
        assertEquals("token-abc", json.getString("fcm_token"))
    }

    private val locationKeys = setOf(
        "type", "device_id", "request_id", "lat", "lon", "accuracy_m",
        "timestamp", "stale", "battery", "status", "error",
    )

    @Test
    fun locationOk() {
        val json = LocationReport(
            deviceId = "dev-1", requestId = "req-7", status = LocationReport.STATUS_OK, timestampMs = t,
            lat = 52.2296756, lon = 21.0122287, accuracyM = 8.34f, battery = 87,
        ).toJson()
        assertEquals(locationKeys, keys(json))
        assertEquals("location", json.getString("type"))
        assertEquals(52.2296756, json.getDouble("lat"), 0.0)
        assertEquals(21.0122287, json.getDouble("lon"), 0.0)
        assertEquals(8.3, json.getDouble("accuracy_m"), 0.0)
        assertEquals("2026-12-01T10:15:30.123Z", json.getString("timestamp"))
        assertFalse(json.getBoolean("stale"))
        assertEquals(87, json.getInt("battery"))
        assertEquals("ok", json.getString("status"))
        assertTrue(json.isNull("error"))
    }

    @Test
    fun locationError() {
        val json = LocationReport.error("dev-1", "req-8", "GPS wyłączony", 50, t).toJson()
        assertEquals(locationKeys, keys(json))
        assertEquals("error", json.getString("status"))
        assertEquals("GPS wyłączony", json.getString("error"))
        assertTrue(json.isNull("lat"))
        assertTrue(json.isNull("lon"))
        assertTrue(json.isNull("accuracy_m"))
    }

    @Test
    fun locationStaleZostajeWJsonie() {
        val json = LocationReport("d", "r", "ok", t, lat = 1.5, lon = -2.25, stale = true).toJson()
        assertTrue(JSONObject(json.toString()).getBoolean("stale"))
    }

    @Test
    fun ostatniaPozycjaDo5Minut() {
        assertTrue(Freshness.isUsableLastLocation(0))
        assertTrue(Freshness.isUsableLastLocation(5 * 60_000L))
        assertFalse(Freshness.isUsableLastLocation(5 * 60_000L + 1))
        assertFalse(Freshness.isUsableLastLocation(-1))
    }

    @Test
    fun zasadyPonowien() {
        assertEquals(RetryPolicy(3, 10 * 60_000L), RetryPolicy.forType("ack"))
        assertEquals(RetryPolicy(3, 10 * 60_000L), RetryPolicy.forType("location"))
        assertEquals(RetryPolicy.REGISTER, RetryPolicy.forType("register"))
    }
}
