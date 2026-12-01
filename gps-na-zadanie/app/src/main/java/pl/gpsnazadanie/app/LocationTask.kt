package pl.gpsnazadanie.app

import android.content.Context
import android.location.Location
import android.os.SystemClock
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull
import org.json.JSONObject
import java.util.Locale

/**
 * Jedno wykonanie polecenia:
 * 1. (push) od razu "ack" — równolegle z uruchomieniem GPS, żeby bot wiedział, że push dotarł,
 * 2. pomiar pozycji (albo opis błędu),
 * 3. "location" — dopiero po wysłaniu ack, więc u bota ack jest zawsze pierwszy.
 * Każdy błąd kończy się raportem "status":"error" (o ile w ustawieniach jest URL i klucz).
 * Wywoływane z [LocationService] albo z [FallbackLocationWorker].
 */
class LocationTask(private val context: Context) {

    /**
     * [deadline] to czas SystemClock.elapsedRealtime(), po którym usługa musi się zakończyć.
     * [receivedAtMs] to chwila odebrania pusha (pole received_at w ack).
     */
    suspend fun run(
        requestId: String,
        origin: Origin,
        deadline: Long,
        receivedAtMs: Long = System.currentTimeMillis(),
    ): Unit = coroutineScope {
        val settings = Settings.get(context)
        if (!settings.isConfigured) {
            EventLog.error(context, "[$requestId] Pominięto: uzupełnij URL bota i klucz")
            return@coroutineScope
        }
        val ack = if (origin == Origin.PUSH) {
            val ackDeadline = minOf(deadline, SystemClock.elapsedRealtime() + BotClient.TIMEOUT_SECONDS * 1000)
            launch { sendOrQueue(context, Messages.ack(settings.deviceId, requestId, receivedAtMs), ackDeadline) }
        } else {
            null
        }
        val report = buildReport(settings.deviceId, requestId, origin)
        ack?.join()
        sendOrQueue(context, report.toJson(), deadline)
        Unit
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
                is BotClient.SendResult.Ok ->
                    EventLog.add(context, "$label: wysłano ✓ POST ${BotClient.targetUrl(settings.botUrl)} → HTTP ${result.code}")
                is BotClient.SendResult.NetworkError -> {
                    EventLog.error(context, "$label: ${BotClient.describe(result)} — w kolejce")
                    UploadWorker.enqueue(context, body)
                }
                is BotClient.SendResult.HttpError ->
                    if (result.retryable) {
                        EventLog.error(context, "$label: POST ${BotClient.targetUrl(settings.botUrl)} → ${BotClient.describe(result)} — w kolejce")
                        UploadWorker.enqueue(context, body)
                    } else {
                        EventLog.error(context, "$label: POST ${BotClient.targetUrl(settings.botUrl)} → ${BotClient.describe(result)}")
                    }
                is BotClient.SendResult.ConfigError -> EventLog.error(context, "$label: ${BotClient.describe(result)}")
            }
            return result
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
