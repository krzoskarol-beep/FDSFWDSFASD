package pl.gpsnazadanie.app

import android.content.Context
import android.location.Location
import android.os.SystemClock
import kotlinx.coroutines.withTimeoutOrNull
import org.json.JSONObject
import java.util.Locale

/**
 * Jedno wykonanie polecenia: sprawdź warunki → pobierz pozycję → wyślij "location".
 * Każdy błąd kończy się raportem "status":"error" (o ile w ustawieniach jest URL i klucz).
 * Wywoływane z [LocationService] albo z [FallbackLocationWorker].
 */
class LocationTask(private val context: Context) {

    /** [deadline] to czas SystemClock.elapsedRealtime(), po którym usługa musi się zakończyć. */
    suspend fun run(requestId: String, origin: Origin, deadline: Long) {
        val settings = Settings.get(context)
        if (!settings.isConfigured) {
            EventLog.error(context, "[$requestId] Pominięto: uzupełnij URL bota i klucz")
            return
        }
        val report = buildReport(settings.deviceId, requestId, origin)
        sendOrQueue(context, report.toJson(), deadline)
    }

    private suspend fun buildReport(deviceId: String, requestId: String, origin: Origin): LocationReport {
        val battery = Device.batteryPercent(context)
        fun error(message: String): LocationReport {
            EventLog.error(context, "[$requestId] Błąd: $message")
            return LocationReport.error(deviceId, requestId, message, battery, System.currentTimeMillis())
        }

        if (!Permissions.hasLocation(context)) return error("brak uprawnienia do lokalizacji")
        if (origin == Origin.PUSH && !Permissions.hasBackgroundLocation(context)) {
            return error("brak uprawnienia lokalizacji „Zezwalaj zawsze”")
        }
        if (!Permissions.isLocationEnabled(context)) return error("lokalizacja (GPS) wyłączona w telefonie")

        return when (val result = LocationFetcher(context).fetch()) {
            is LocationFetcher.Result.Failure -> error(result.message)
            is LocationFetcher.Result.Fix -> fromLocation(deviceId, requestId, result.location, result.stale, battery)
                .also { EventLog.add(context, "[$requestId] Pozycja: ${describe(it)}") }
        }
    }

    companion object {
        /**
         * Wysyła wiadomość od razu; gdy się nie da (brak sieci, błąd sieci, 5xx, koniec czasu),
         * odkłada ją do kolejki [UploadWorker]. Zwraca wynik pierwszej próby (null = kolejka).
         */
        suspend fun sendOrQueue(context: Context, body: JSONObject, deadline: Long): BotClient.SendResult? {
            val label = UploadWorker.describe(body)
            if (!Device.hasInternet(context)) {
                EventLog.error(context, "$label: brak internetu — w kolejce, wyślę po powrocie sieci")
                UploadWorker.enqueue(context, body)
                return null
            }
            val settings = Settings.get(context)
            // Usługa ma twardy limit 30 s; na wysyłkę zostaje to, czego nie zużył pomiar.
            val remaining = (deadline - SystemClock.elapsedRealtime()).coerceAtLeast(1_000L)
            val result = withTimeoutOrNull(remaining) { BotClient.post(settings.botUrl, settings.secret, body) }
            when (result) {
                null -> {
                    EventLog.error(context, "$label: nie zdążono wysłać — w kolejce")
                    UploadWorker.enqueue(context, body)
                }
                is BotClient.SendResult.Ok -> EventLog.add(context, "$label: wysłano ✓ (HTTP ${result.code})")
                is BotClient.SendResult.NetworkError -> {
                    EventLog.error(context, "$label: ${BotClient.describe(result)} — w kolejce")
                    UploadWorker.enqueue(context, body)
                }
                is BotClient.SendResult.HttpError ->
                    if (result.retryable) {
                        EventLog.error(context, "$label: ${BotClient.describe(result)} — w kolejce")
                        UploadWorker.enqueue(context, body)
                    } else {
                        EventLog.error(context, "$label: ${BotClient.describe(result)}")
                    }
                is BotClient.SendResult.ConfigError -> EventLog.error(context, "$label: ${BotClient.describe(result)}")
            }
            return result
        }

        /** Gdy usługi nie da się uruchomić: sam raport o błędzie, wysłany przez kolejkę. */
        fun queueErrorReport(context: Context, requestId: String, message: String) {
            val settings = Settings.get(context)
            EventLog.error(context, "[$requestId] Błąd: $message")
            if (!settings.isConfigured) return
            val report = LocationReport.error(
                settings.deviceId, requestId, message,
                Device.batteryPercent(context), System.currentTimeMillis(),
            )
            UploadWorker.enqueue(context, report.toJson())
        }

        fun fromLocation(deviceId: String, requestId: String, loc: Location, stale: Boolean, battery: Int?) =
            LocationReport(
                deviceId = deviceId,
                requestId = requestId,
                status = LocationReport.STATUS_OK,
                timestampMs = loc.time,
                lat = loc.latitude,
                lon = loc.longitude,
                accuracyM = if (loc.hasAccuracy()) loc.accuracy else null,
                stale = stale,
                battery = battery,
            )

        fun describe(r: LocationReport): String = String.format(
            Locale.US, "%.5f, %.5f ±%.0f m%s", r.lat, r.lon, r.accuracyM ?: -1f,
            if (r.stale) " (stara, do 5 min)" else "",
        )
    }
}
