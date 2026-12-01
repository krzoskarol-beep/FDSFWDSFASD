package pl.gpsnazadanie.app

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import org.json.JSONObject
import java.util.concurrent.TimeUnit

/**
 * Kolejka wiadomości do bota, gdy nie było sieci albo serwer nie odpowiedział.
 * - czeka na sieć (NetworkType.CONNECTED), ponawia z wykładniczym odstępem (30 s, 60 s, …),
 * - limit prób i ważność zależą od typu wiadomości ([RetryPolicy]),
 * - klucza nie zapisujemy w kolejce: jest czytany z zaszyfrowanych ustawień przy wysyłce.
 */
class UploadWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val ctx = applicationContext
        val body = inputData.getString(KEY_BODY)?.let { JSONObject(it) } ?: return Result.failure()
        val createdAt = inputData.getLong(KEY_CREATED, 0L)
        val policy = RetryPolicy.forType(body.optString("type"))
        val label = describe(body)
        val attempt = runAttemptCount + 1

        if (System.currentTimeMillis() - createdAt > policy.validityMs) {
            EventLog.error(ctx, "Kolejka: porzucono $label — minęło ${policy.validityMs / 60_000} min")
            return Result.failure()
        }
        val settings = Settings.get(ctx)
        if (!settings.isConfigured) {
            EventLog.error(ctx, "Kolejka: porzucono $label — brak URL lub klucza w ustawieniach")
            return Result.failure()
        }

        return when (val r = BotClient.post(settings.botUrl, settings.secret, body)) {
            is BotClient.SendResult.Ok -> {
                EventLog.add(ctx, "Kolejka: wysłano $label (próba $attempt) POST ${BotClient.targetUrl(settings.botUrl)} → HTTP ${r.code}")
                Result.success()
            }
            is BotClient.SendResult.HttpError ->
                if (r.retryable) {
                    retryOrGiveUp(label, attempt, policy, BotClient.describe(r))
                } else {
                    EventLog.error(ctx, "Kolejka: bot odrzucił $label: POST ${BotClient.targetUrl(settings.botUrl)} → ${BotClient.describe(r)}")
                    Result.failure()
                }
            is BotClient.SendResult.NetworkError -> retryOrGiveUp(label, attempt, policy, r.message)
            is BotClient.SendResult.ConfigError -> {
                EventLog.error(ctx, "Kolejka: $label — ${r.message}")
                Result.failure()
            }
        }
    }

    private fun retryOrGiveUp(label: String, attempt: Int, policy: RetryPolicy, why: String): Result =
        if (attempt >= policy.maxAttempts) {
            EventLog.error(applicationContext, "Kolejka: $label nie wysłany po ${policy.maxAttempts} próbach ($why)")
            Result.failure()
        } else {
            EventLog.add(applicationContext, "Kolejka: $label — próba $attempt nieudana ($why), ponowię")
            Result.retry()
        }

    companion object {
        internal const val KEY_BODY = "body"
        internal const val KEY_CREATED = "created_at"

        /**
         * Dodaje wiadomość do kolejki. Rejestracja jest unikalna (nowsza zastępuje starszą),
         * pozostałe wiadomości są niezależne.
         */
        fun enqueue(context: Context, body: JSONObject) {
            val request = OneTimeWorkRequestBuilder<UploadWorker>()
                .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
                .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS)
                .setInputData(workDataOf(KEY_BODY to body.toString(), KEY_CREATED to System.currentTimeMillis()))
                .addTag("upload")
                .build()
            val wm = WorkManager.getInstance(context)
            if (body.optString("type") == Messages.TYPE_REGISTER) {
                wm.enqueueUniqueWork("register", ExistingWorkPolicy.REPLACE, request)
            } else {
                wm.enqueue(request)
            }
        }

        fun describe(body: JSONObject): String {
            val type = body.optString("type", "?")
            val id = body.optString("request_id", "")
            return if (id.isEmpty()) type else "$type [$id]"
        }
    }
}

/** Ile razy i jak długo ponawiać wysyłkę danego typu wiadomości. Czysta logika (testy JVM). */
data class RetryPolicy(val maxAttempts: Int, val validityMs: Long) {
    companion object {
        /** ack i location: do 3 ponowień w ciągu 10 min (później pozycja jest nieaktualna). */
        val REPORT = RetryPolicy(maxAttempts = 3, validityMs = 10 * 60_000L)

        /** register: token przydaje się także później, więc dłużej (i tak ponawiany przy starcie). */
        val REGISTER = RetryPolicy(maxAttempts = 5, validityMs = 24 * 60 * 60_000L)

        fun forType(type: String): RetryPolicy = if (type == Messages.TYPE_REGISTER) REGISTER else REPORT
    }
}
