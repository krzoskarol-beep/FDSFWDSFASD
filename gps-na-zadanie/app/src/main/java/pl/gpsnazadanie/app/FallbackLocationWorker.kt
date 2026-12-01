package pl.gpsnazadanie.app

import android.content.Context
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.SystemClock
import androidx.work.CoroutineWorker
import androidx.work.ForegroundInfo
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.OutOfQuotaPolicy
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import kotlinx.coroutines.withTimeoutOrNull

/**
 * Ścieżka awaryjna, gdy usługi pierwszoplanowej nie da się uruchomić z tła
 * (np. FCM obniżył priorytet pusha do „normal”). Expedited work startuje szybko i bez
 * wyjątku o starcie z tła; pozycja może być jednak mniej świeża niż z usługi.
 */
class FallbackLocationWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {

    /** Na Androidzie < 12 expedited work działa jako usługa pierwszoplanowa — stąd typ location. */
    override suspend fun getForegroundInfo(): ForegroundInfo {
        val notification = Notifications.fetching(applicationContext)
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            ForegroundInfo(Notifications.ID_WORKER, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION)
        } else {
            ForegroundInfo(Notifications.ID_WORKER, notification)
        }
    }

    override suspend fun doWork(): Result {
        val requestId = inputData.getString(KEY_REQUEST_ID) ?: "brak-id"
        val receivedAt = inputData.getLong(KEY_RECEIVED_AT, System.currentTimeMillis())
        val deadline = SystemClock.elapsedRealtime() + LocationService.MAX_RUN_MS
        val done = withTimeoutOrNull(LocationService.MAX_RUN_MS) {
            LocationTask(applicationContext).run(requestId, Origin.PUSH, deadline, receivedAt)
        }
        if (done == null) EventLog.add(applicationContext, "[$requestId] Tryb awaryjny przerwany po 30 s")
        return Result.success()
    }

    companion object {
        private const val KEY_REQUEST_ID = "request_id"
        private const val KEY_RECEIVED_AT = "received_at"

        fun enqueue(context: Context, requestId: String, receivedAtMs: Long) {
            val request = OneTimeWorkRequestBuilder<FallbackLocationWorker>()
                .setExpedited(OutOfQuotaPolicy.RUN_AS_NON_EXPEDITED_WORK_REQUEST)
                .setInputData(workDataOf(KEY_REQUEST_ID to requestId, KEY_RECEIVED_AT to receivedAtMs))
                .build()
            WorkManager.getInstance(context).enqueue(request)
        }
    }
}
