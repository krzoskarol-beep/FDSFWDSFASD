package pl.gpsnazadanie.app

import android.content.Context
import android.location.Location
import android.os.SystemClock
import kotlinx.coroutines.withTimeoutOrNull
import java.util.Locale

/**
 * Jedno wykonanie polecenia: sprawdź warunki → pobierz pozycję → wyślij JSON.
 * Każdy błąd kończy się raportem "status":"error" (o ile w ustawieniach jest URL i klucz).
 * Wywoływane z [LocationService] albo z [FallbackLocationWorker].
 */
class LocationTask(private val context: Context) {

    /** [deadline] to czas SystemClock.elapsedRealtime(), po którym usługa musi się zakończyć. */
    suspend fun run(requestId: String, origin: Origin, deadline: Long) {
        val settings = Settings.get(context)
        if (!settings.isConfigured) {
            EventLog.add(context, "[$requestId] Pominięto: uzupełnij URL bota i klucz")
            return
        }
        val report = buildReport(settings.deviceId, requestId, origin)
        send(report, deadline)
    }

    private suspend fun buildReport(deviceId: String, requestId: String, origin: Origin): LocationReport {
        val battery = Device.batteryPercent(context)
        fun error(message: String): LocationReport {
            EventLog.add(context, "[$requestId] Błąd: $message")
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

    private suspend fun send(report: LocationReport, deadline: Long) {
        val label = "raport ${report.requestId}"
        val json = report.toJson()
        if (!Device.hasInternet(context)) {
            EventLog.add(context, "[${report.requestId}] Brak internetu — raport w kolejce (ważny 10 min)")
            UploadWorker.enqueue(context, UploadWorker.KIND_REPORT, json, label)
            return
        }
        val settings = Settings.get(context)
        // Usługa ma twardy limit 30 s; na wysyłkę zostaje to, czego nie zużył pomiar.
        val remaining = (deadline - SystemClock.elapsedRealtime()).coerceAtLeast(1_000L)
        val result = withTimeoutOrNull(remaining) { BotClient.post(settings.botUrl, settings.secret, json) }
        val id = report.requestId
        when (result) {
            null -> {
                EventLog.add(context, "[$id] Nie zdążono wysłać w 30 s — raport w kolejce")
                UploadWorker.enqueue(context, UploadWorker.KIND_REPORT, json, label)
            }
            BotClient.SendResult.Ok -> EventLog.add(context, "[$id] Wysłano do bota ✓ (${report.status})")
            is BotClient.SendResult.NetworkError -> {
                EventLog.add(context, "[$id] Błąd sieci (${result.message}) — raport w kolejce")
                UploadWorker.enqueue(context, UploadWorker.KIND_REPORT, json, label)
            }
            is BotClient.SendResult.HttpError ->
                if (result.retryable) {
                    EventLog.add(context, "[$id] Serwer: HTTP ${result.code} — raport w kolejce")
                    UploadWorker.enqueue(context, UploadWorker.KIND_REPORT, json, label)
                } else {
                    EventLog.add(context, "[$id] Bot odrzucił raport: HTTP ${result.code} (sprawdź klucz/URL)")
                }
            is BotClient.SendResult.ConfigError -> EventLog.add(context, "[$id] ${result.message}")
        }
    }

    companion object {
        /** Gdy usługi nie da się uruchomić: sam raport o błędzie, wysłany przez kolejkę. */
        fun queueErrorReport(context: Context, requestId: String, message: String) {
            val settings = Settings.get(context)
            EventLog.add(context, "[$requestId] Błąd: $message")
            if (!settings.isConfigured) return
            val report = LocationReport.error(
                settings.deviceId, requestId, message,
                Device.batteryPercent(context), System.currentTimeMillis(),
            )
            UploadWorker.enqueue(context, UploadWorker.KIND_REPORT, report.toJson(), "raport $requestId")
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
                altitude = if (loc.hasAltitude()) loc.altitude else null,
                speed = if (loc.hasSpeed()) loc.speed else null,
                bearing = if (loc.hasBearing()) loc.bearing else null,
                provider = loc.provider,
                stale = stale,
                battery = battery,
            )

        private fun describe(r: LocationReport): String = String.format(
            Locale.US, "%.5f, %.5f ±%.0f m%s", r.lat, r.lon, r.accuracyM ?: -1f,
            if (r.stale) " (stara, do 5 min)" else "",
        )
    }
}
