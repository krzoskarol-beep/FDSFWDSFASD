package pl.gpsnazadanie.app

import android.content.Context

/**
 * Przycisk „Wyślij test”: jedna wiadomość "location" ze "stale":true (ostatnia znana pozycja,
 * bez uruchamiania GPS), wysłana od razu, bez kolejki. Zwraca opis wyniku z kodem HTTP.
 */
object ConnectionTest {

    suspend fun send(context: Context): String {
        val settings = Settings.get(context)
        if (!settings.isConfigured) return "Najpierw zapisz URL bota (https://) i klucz"
        val requestId = "test-" + System.currentTimeMillis()
        val battery = Device.batteryPercent(context)
        val last = if (Permissions.hasLocation(context)) LocationFetcher(context).lastKnown() else null
        val report = if (last != null) {
            LocationTask.fromLocation(settings.deviceId, requestId, last, stale = true, battery = battery)
        } else {
            LocationReport.error(
                settings.deviceId, requestId,
                if (Permissions.hasLocation(context)) "test: brak zapamiętanej pozycji" else "test: brak uprawnienia do lokalizacji",
                battery, System.currentTimeMillis(),
            ).copy(stale = true)
        }
        val result = BotClient.post(settings.botUrl, settings.secret, report.toJson())
        val text = BotClient.describe(result) + "\nPOST " + BotClient.targetUrl(settings.botUrl)
        if (result is BotClient.SendResult.Ok) {
            EventLog.add(context, "Wyślij test [$requestId]: ${text.replace('\n', ' ')}")
        } else {
            EventLog.error(context, "Wyślij test [$requestId]: ${text.replace('\n', ' ')}")
        }
        return text
    }
}
