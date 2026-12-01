package pl.gpsnazadanie.app

import android.content.Context
import com.google.firebase.FirebaseApp
import com.google.firebase.messaging.FirebaseMessaging
import kotlinx.coroutines.tasks.await

/** Rejestracja tokenu FCM u bota: wiadomość "register" przez kolejkę z ponowieniami. */
object Registration {

    fun isFirebaseConfigured(context: Context): Boolean = FirebaseApp.getApps(context).isNotEmpty()

    /** Wysyła "register" z danym tokenem (jeśli w ustawieniach jest URL i klucz). */
    fun enqueue(context: Context, token: String) {
        val settings = Settings.get(context)
        if (token.isEmpty()) return
        if (!settings.isConfigured) {
            EventLog.add(context, "Rejestracja tokenu czeka na zapis URL i klucza")
            return
        }
        UploadWorker.enqueue(context, Messages.register(settings.deviceId, token))
        EventLog.add(context, "Rejestracja tokenu: w kolejce")
    }

    /**
     * Pobiera aktualny token (Firebase), zapisuje go, pokazuje na ekranie i rejestruje u bota.
     * Wywoływane przy starcie aplikacji i z przycisku „Odśwież”.
     */
    suspend fun refreshAndRegister(context: Context) {
        val settings = Settings.get(context)
        if (AppState.fcmToken.value.isEmpty()) AppState.fcmToken.value = settings.fcmToken
        if (!isFirebaseConfigured(context)) return
        val token = try {
            // Klasyczny token FCM (wyjaśnienie w PushService.onNewToken).
            @Suppress("DEPRECATION")
            FirebaseMessaging.getInstance().token.await()
        } catch (e: Exception) {
            EventLog.error(context, "Nie udało się pobrać tokenu FCM: ${e.message}")
            return
        }
        if (token != settings.fcmToken) settings.fcmToken = token
        AppState.fcmToken.value = token
        enqueue(context, token)
    }
}
