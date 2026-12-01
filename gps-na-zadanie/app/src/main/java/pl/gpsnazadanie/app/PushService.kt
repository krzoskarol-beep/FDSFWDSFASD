package pl.gpsnazadanie.app

import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage

/** Odbiór FCM. Polecenie wykonujemy tylko dla cmd == "get_location" z poprawnym kluczem. */
class PushService : FirebaseMessagingService() {

    /**
     * Klasyczny token FCM. Od firebase-messaging 25.1 Google oznacza go jako przestarzały na rzecz
     * register()/onRegistered() z identyfikatorem instalacji (FID), ale nowy sposób wymaga
     * przełącznika w manifeście i obsługi FID po stronie bota. Token działa z każdą biblioteką
     * serwerową (HTTP v1 API, firebase-admin), więc zostajemy przy nim.
     */
    @Suppress("OVERRIDE_DEPRECATION", "DEPRECATION")
    override fun onNewToken(token: String) {
        val settings = Settings.get(this)
        settings.fcmToken = token
        AppState.fcmToken.value = token
        EventLog.add(this, "Nowy token FCM")
        if (settings.registerToken) UploadWorker.enqueueRegister(this, token)
    }

    override fun onMessageReceived(message: RemoteMessage) {
        val decision = PushRules.decide(message.data, Settings.get(this).secret)
        when (decision) {
            is PushDecision.Ignore -> EventLog.add(this, "Push zignorowany: ${decision.reason}")
            is PushDecision.GetLocation -> handleGetLocation(decision.requestId, message)
        }
    }

    private fun handleGetLocation(requestId: String, message: RemoteMessage) {
        val priority = when (message.priority) {
            RemoteMessage.PRIORITY_HIGH -> "high"
            RemoteMessage.PRIORITY_NORMAL -> "normal"
            else -> "?"
        }
        val downgraded = message.priority != message.originalPriority
        EventLog.add(
            this,
            "[$requestId] Push get_location (priorytet $priority${if (downgraded) ", obniżony przez FCM" else ""})",
        )

        // Bez „Zezwalaj zawsze” Android 14+ i tak nie da pozycji w tle — od razu raport o błędzie.
        if (!Permissions.hasBackgroundLocation(this)) {
            LocationTask.queueErrorReport(this, requestId, "brak uprawnienia lokalizacji „Zezwalaj zawsze”")
            return
        }
        if (!LocationService.start(this, requestId, Origin.PUSH)) {
            EventLog.add(this, "[$requestId] Usługa niedostępna — tryb awaryjny (WorkManager expedited)")
            FallbackLocationWorker.enqueue(this, requestId)
        }
    }
}
