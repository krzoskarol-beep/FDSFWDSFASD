package pl.gpsnazadanie.app

import org.json.JSONObject
import java.time.Instant
import kotlin.math.roundToLong

/**
 * Raport o pozycji (wiadomość typu "location"). Zestaw kluczy jest zawsze ten sam,
 * brakujące wartości trafiają do JSON-a jako null.
 */
data class LocationReport(
    val deviceId: String,
    val requestId: String,
    val status: String,
    val timestampMs: Long,
    val lat: Double? = null,
    val lon: Double? = null,
    val accuracyM: Float? = null,
    val stale: Boolean = false,
    val battery: Int? = null,
    val error: String? = null,
) {
    fun toJson(): JSONObject = JSONObject().apply {
        put("type", Messages.TYPE_LOCATION)
        put("device_id", deviceId)
        put("request_id", requestId)
        put("lat", lat.orNull())
        put("lon", lon.orNull())
        put("accuracy_m", accuracyM?.let { round1(it.toDouble()) }.orNull())
        put("timestamp", Messages.iso(timestampMs))
        put("stale", stale)
        put("battery", battery.orNull())
        put("status", status)
        put("error", error.orNull())
    }

    companion object {
        const val STATUS_OK = "ok"
        const val STATUS_ERROR = "error"

        fun error(deviceId: String, requestId: String, message: String, battery: Int?, nowMs: Long) =
            LocationReport(
                deviceId = deviceId,
                requestId = requestId,
                status = STATUS_ERROR,
                timestampMs = nowMs,
                battery = battery,
                error = message,
            )

        private fun round1(v: Double): Double = (v * 10).roundToLong() / 10.0
        private fun Any?.orNull(): Any = this ?: JSONObject.NULL
    }
}

/**
 * Pozostałe wiadomości do bota (kontrakt: jeden URL, rozróżnienie polem "type").
 * Czysta logika, testowana na JVM.
 */
object Messages {
    const val TYPE_ACK = "ack"
    const val TYPE_LOCATION = "location"
    const val TYPE_REGISTER = "register"

    /** Potwierdzenie odebrania i zweryfikowania pusha, wysyłane przed pobraniem GPS. */
    fun ack(deviceId: String, requestId: String, receivedAtMs: Long): JSONObject = JSONObject()
        .put("type", TYPE_ACK)
        .put("device_id", deviceId)
        .put("request_id", requestId)
        .put("received_at", iso(receivedAtMs))

    /** Rejestracja tokenu FCM, żeby bot wiedział, dokąd wysyłać pushe. */
    fun register(deviceId: String, fcmToken: String): JSONObject = JSONObject()
        .put("type", TYPE_REGISTER)
        .put("device_id", deviceId)
        .put("fcm_token", fcmToken)

    /** ISO 8601 w UTC, np. 2026-12-01T10:15:30.123Z */
    fun iso(ms: Long): String = Instant.ofEpochMilli(ms).toString()
}

/** Kiedy ostatnia znana pozycja jest jeszcze użyteczna jako zapas. */
object Freshness {
    const val MAX_STALE_AGE_MS = 5 * 60_000L

    fun isUsableLastLocation(ageMs: Long): Boolean = ageMs in 0..MAX_STALE_AGE_MS
}
