package pl.gpsnazadanie.app

import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage

/** Odbiór FCM. Logika jest w [PushHandler] i [PushRules]. */
class PushService : FirebaseMessagingService() {

    /**
     * Klasyczny token FCM. Od firebase-messaging 25.1 Google oznacza go jako przestarzały na rzecz
     * register()/onRegistered() z identyfikatorem instalacji (FID), ale nowy sposób wymaga
     * przełącznika w manifeście i obsługi FID po stronie bota. Token działa z każdą biblioteką
     * serwerową (HTTP v1 API, firebase-admin), więc zostajemy przy nim.
     */
    @Suppress("OVERRIDE_DEPRECATION", "DEPRECATION")
    override fun onNewToken(token: String) {
        Settings.get(this).fcmToken = token
        AppState.fcmToken.value = token
        EventLog.add(this, "Nowy token FCM")
        Registration.enqueue(this, token)
    }

    override fun onMessageReceived(message: RemoteMessage) {
        PushHandler.handle(
            context = this,
            data = message.data,
            highPriority = message.priority == RemoteMessage.PRIORITY_HIGH,
            downgraded = message.priority != message.originalPriority,
        )
    }
}
