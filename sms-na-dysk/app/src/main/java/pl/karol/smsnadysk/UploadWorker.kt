package pl.karol.smsnadysk

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.Data
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.util.UUID
import java.util.concurrent.TimeUnit

/**
 * Wysyła jeden SMS do skryptu. Wymaga sieci; przy błędzie chwilowym ponawia
 * z rosnącym opóźnieniem (30 s, 60 s, … do 5 h), najwyżej MAX_ATTEMPTS razy.
 * Identyfikator SMS-a jest stały między próbami, więc skrypt rozpoznaje duplikaty.
 */
class UploadWorker(ctx: Context, params: WorkerParameters) : CoroutineWorker(ctx, params) {

    override suspend fun doWork(): Result = withContext(Dispatchers.IO) {
        val sender = inputData.getString(KEY_SENDER) ?: "nieznany"
        val text = inputData.getString(KEY_TEXT) ?: ""
        val time = inputData.getLong(KEY_TIME, System.currentTimeMillis())
        val id = inputData.getString(KEY_ID) ?: UUID.randomUUID().toString()

        val config = try {
            Config.open(applicationContext)
        } catch (e: Exception) {
            // Magazyn kluczy bywa chwilowo niedostępny – ponów zamiast porzucać SMS-a.
            return@withContext retryOrFail("Nie można odczytać ustawień (${e.javaClass.simpleName})")
        }
        val url = config.scriptUrl.trim()
        val token = config.token.trim()
        if (url.isEmpty() || token.isEmpty()) {
            return@withContext fail("Brak adresu skryptu lub tokenu – uzupełnij ustawienia.")
        }

        try {
            DriveUploader.upload(url, token, id, sender, time, text)
            Status.set(applicationContext, "Zapisano na Dysku: SMS od $sender")
            Result.success()
        } catch (e: PermanentUploadException) {
            fail(e.message ?: "Błąd trwały")
        } catch (e: Exception) {
            retryOrFail("Błąd wysyłki (${e.message ?: e.javaClass.simpleName})")
        }
    }

    private fun retryOrFail(reason: String): Result {
        val attempt = runAttemptCount + 1
        if (runAttemptCount >= MAX_ATTEMPTS) {
            return fail("Nie udało się zapisać po $attempt próbach: $reason")
        }
        Status.set(applicationContext, "$reason, ponowię. Próba $attempt.")
        return Result.retry()
    }

    private fun fail(message: String): Result {
        Status.set(applicationContext, "BŁĄD: $message")
        notifyProblem(applicationContext, message)
        return Result.failure()
    }

    companion object {
        private const val KEY_SENDER = "sender"
        private const val KEY_TEXT = "text"
        private const val KEY_TIME = "time"
        private const val KEY_ID = "id"
        private const val MAX_ATTEMPTS = 15
        /** Limit danych WorkManagera to 10 KB; 2500 znaków mieści się z zapasem. */
        private const val MAX_TEXT = 2500
        private const val CHANNEL_ID = "problemy"
        private const val NOTIFICATION_ID = 1001

        fun enqueue(context: Context, sender: String, text: String, time: Long) {
            val data = Data.Builder()
                .putString(KEY_SENDER, sender.take(100))
                .putString(KEY_TEXT, text.take(MAX_TEXT))
                .putLong(KEY_TIME, time)
                .putString(KEY_ID, UUID.randomUUID().toString())
                .build()
            val request = OneTimeWorkRequestBuilder<UploadWorker>()
                .setInputData(data)
                .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
                .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS)
                .build()
            WorkManager.getInstance(context.applicationContext).enqueue(request)
            Status.set(context, "W kolejce: SMS od $sender")
        }

        fun notifyProblem(context: Context, message: String) {
            if (Build.VERSION.SDK_INT >= 33 &&
                ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
            ) return
            val nm = context.getSystemService(NotificationManager::class.java)
            nm.createNotificationChannel(
                NotificationChannel(CHANNEL_ID, context.getString(R.string.notif_channel), NotificationManager.IMPORTANCE_DEFAULT)
            )
            val n = NotificationCompat.Builder(context, CHANNEL_ID)
                .setSmallIcon(android.R.drawable.stat_notify_error)
                .setContentTitle(context.getString(R.string.notif_title))
                .setContentText(message)
                .setStyle(NotificationCompat.BigTextStyle().bigText(message))
                .setAutoCancel(true)
                .build()
            NotificationManagerCompat.from(context).notify(NOTIFICATION_ID, n)
        }
    }
}
