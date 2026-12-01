package pl.gpsnazadanie.app

import android.content.Context

/**
 * Obsługa danych pusha, wydzielona z [PushService], żeby dało się ją wywołać w testach
 * na emulatorze (prawdziwego pusha FCM test nie wyśle).
 */
object PushHandler {

    /**
     * @param highPriority czy FCM dostarczył wiadomość jako high (po ewentualnym obniżeniu)
     * @param downgraded czy FCM obniżył priorytet względem wysłanego
     */
    fun handle(
        context: Context,
        data: Map<String, String>,
        highPriority: Boolean,
        downgraded: Boolean,
        receivedAtMs: Long = System.currentTimeMillis(),
    ) {
        when (val decision = PushRules.decide(data, Settings.get(context).secret)) {
            is PushDecision.Ignore -> EventLog.error(context, "Push zignorowany: ${decision.reason}")
            is PushDecision.GetLocation -> {
                val id = decision.requestId
                EventLog.add(
                    context,
                    "[$id] Push get_location (priorytet ${if (highPriority) "high" else "normal"}" +
                        "${if (downgraded) ", obniżony przez FCM" else ""})",
                )
                start(context, id, receivedAtMs)
            }
        }
    }

    /**
     * Usługa pierwszoplanowa typu location, a gdy Android jej nie pozwoli uruchomić
     * (ForegroundServiceStartNotAllowedException, brak „Zezwalaj zawsze”) — FallbackLocationWorker.
     * Worker i tak wyśle raport (z pozycją albo z opisem błędu).
     */
    private fun start(context: Context, requestId: String, receivedAtMs: Long) {
        val started = Permissions.hasBackgroundLocation(context) &&
            LocationService.start(context, requestId, Origin.PUSH, receivedAtMs)
        if (!started) {
            EventLog.add(context, "[$requestId] Usługa niedostępna — tryb awaryjny (WorkManager)")
            FallbackLocationWorker.enqueue(context, requestId, receivedAtMs)
        }
    }
}
