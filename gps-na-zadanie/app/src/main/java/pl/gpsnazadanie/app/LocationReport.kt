package pl.gpsnazadanie.app

import org.json.JSONObject
import java.time.Instant
import kotlin.math.roundToLong

/**
 * Raport wysyłany do bota. Pola opcjonalne trafiają do JSON-a jako null,
 * dzięki czemu bot zawsze dostaje ten sam zestaw kluczy.
 */
data class LocationReport(
    val deviceId: String,
    val requestId: String,
    val status: String,
    val timestampMs: Long,
    val lat: Double? = null,
    val lon: Double? = null,
    val accuracyM: Float? = null,
    val altitude: Double? = null,
    val speed: Float? = null,
    val bearing: Float? = null,
    val provider: String? = null,
    val stale: Boolean = false,
    val battery: Int? = null,
    val error: String? = null,
) {
    fun toJson(): JSONObject = JSONObject().apply {
        put("device_id", deviceId)
        put("request_id", requestId)
        put("lat", lat.orNull())
        put("lon", lon.orNull())
        put("accuracy_m", accuracyM?.let { round1(it.toDouble()) }.orNull())
        put("altitude", altitude?.let { round1(it) }.orNull())
        put("speed", speed?.let { round1(it.toDouble()) }.orNull())
        put("bearing", bearing?.let { round1(it.toDouble()) }.orNull())
        put("provider", provider.orNull())
        put("timestamp", iso(timestampMs))
        put("stale", stale)
        put("battery", battery.orNull())
        put("status", status)
        if (error != null) put("error", error)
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

        /** ISO 8601 w UTC, np. 2026-12-01T10:15:30.123Z */
        fun iso(ms: Long): String = Instant.ofEpochMilli(ms).toString()

        private fun round1(v: Double): Double = (v * 10).roundToLong() / 10.0
        private fun Any?.orNull(): Any = this ?: JSONObject.NULL
    }
}

/** Kiedy ostatnia znana pozycja jest jeszcze użyteczna jako zapas. */
object Freshness {
    const val MAX_STALE_AGE_MS = 5 * 60_000L

    fun isUsableLastLocation(ageMs: Long): Boolean = ageMs in 0..MAX_STALE_AGE_MS
}
