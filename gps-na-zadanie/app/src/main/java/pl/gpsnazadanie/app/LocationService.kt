package pl.gpsnazadanie.app

import android.app.ForegroundServiceStartNotAllowedException
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import android.os.SystemClock
import androidx.core.app.ServiceCompat
import androidx.core.content.ContextCompat
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull

/**
 * Krótka usługa pierwszoplanowa typu „location”: jedno pobranie pozycji i wysyłka.
 * Zawsze kończy się sama: po wysłaniu albo najpóźniej po 30 s.
 */
class LocationService : Service() {

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
    private var running = 0 // licznik zadań; zmieniany tylko w wątku głównym

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val requestId = intent?.getStringExtra(EXTRA_REQUEST_ID) ?: "brak-id"
        val receivedAt = intent?.getLongExtra(EXTRA_RECEIVED_AT, 0L)?.takeIf { it > 0 } ?: System.currentTimeMillis()
        val origin = intent?.getStringExtra(EXTRA_ORIGIN)?.let { runCatching { Origin.valueOf(it) }.getOrNull() }
            ?: Origin.PUSH

        // startForeground musi nastąpić od razu (Android daje na to kilka sekund).
        try {
            val type = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION
            } else {
                0
            }
            ServiceCompat.startForeground(this, Notifications.ID_SERVICE, Notifications.fetching(this), type)
        } catch (e: Exception) {
            // Android 14+: SecurityException, gdy brak uprawnień do lokalizacji w tym stanie aplikacji.
            EventLog.error(this, "[$requestId] Usługa odrzucona przez system (${e.javaClass.simpleName}) — tryb awaryjny")
            if (origin == Origin.PUSH) FallbackLocationWorker.enqueue(this, requestId, receivedAt)
            if (running == 0) stopSelf()
            return START_NOT_STICKY
        }

        running++
        scope.launch {
            val deadline = SystemClock.elapsedRealtime() + MAX_RUN_MS
            try {
                val done = withTimeoutOrNull(MAX_RUN_MS) {
                    LocationTask(this@LocationService).run(requestId, origin, deadline, receivedAt)
                }
                if (done == null) EventLog.add(this@LocationService, "[$requestId] Przerwano po 30 s")
            } catch (e: Exception) {
                EventLog.add(this@LocationService, "[$requestId] Nieoczekiwany błąd: ${e.javaClass.simpleName}")
            } finally {
                withContext(Dispatchers.Main) {
                    running--
                    if (running == 0) {
                        ServiceCompat.stopForeground(this@LocationService, ServiceCompat.STOP_FOREGROUND_REMOVE)
                        stopSelf()
                    }
                }
            }
        }
        // Nie wznawiaj po zabiciu procesu: polecenie jest jednorazowe.
        return START_NOT_STICKY
    }

    override fun onDestroy() {
        scope.cancel()
        super.onDestroy()
    }

    companion object {
        const val MAX_RUN_MS = 30_000L
        private const val EXTRA_REQUEST_ID = "request_id"
        private const val EXTRA_ORIGIN = "origin"
        private const val EXTRA_RECEIVED_AT = "received_at"

        /**
         * Uruchamia usługę. Zwraca false, gdy Android nie pozwolił jej uruchomić z tła
         * (np. push dotarł z obniżonym priorytetem) — wtedy trzeba użyć ścieżki awaryjnej.
         */
        fun start(
            context: Context,
            requestId: String,
            origin: Origin,
            receivedAtMs: Long = System.currentTimeMillis(),
        ): Boolean {
            val intent = Intent(context, LocationService::class.java)
                .putExtra(EXTRA_REQUEST_ID, requestId)
                .putExtra(EXTRA_ORIGIN, origin.name)
                .putExtra(EXTRA_RECEIVED_AT, receivedAtMs)
            return try {
                ContextCompat.startForegroundService(context, intent)
                true
            } catch (e: IllegalStateException) {
                // Android 12+: ForegroundServiceStartNotAllowedException (podklasa IllegalStateException)
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S && e is ForegroundServiceStartNotAllowedException) {
                    EventLog.add(context, "[$requestId] Android zablokował start usługi z tła")
                }
                false
            } catch (e: SecurityException) {
                false
            }
        }
    }
}
