package pl.gpsnazadanie.app

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import org.json.JSONObject
import java.util.concurrent.TimeUnit

/**
 * Kolejka wysyłek, gdy nie było sieci albo serwer nie odpowiedział.
 * - czeka na sieć (NetworkType.CONNECTED),
 * - ponawia z wykładniczym odstępem (30 s, 60 s, …),
 * - maks. 3 próby,
 * - raport starszy niż 10 min jest porzucany (pozycja byłaby już nieaktualna).
 * Klucza nie zapisujemy w kolejce: jest czytany z zaszyfrowanych ustawień przy wysyłce.
 */
class UploadWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val ctx = applicationContext
        val kind = inputData.getString(KEY_KIND) ?: return Result.failure()
        val body = inputData.getString(KEY_BODY)?.let { JSONObject(it) } ?: return Result.failure()
        val createdAt = inputData.getLong(KEY_CREATED, 0L)
        val label = inputData.getString(KEY_LABEL) ?: kind
        val attempt = runAttemptCount + 1

        if (System.currentTimeMillis() - createdAt > VALIDITY_MS) {
            EventLog.add(ctx, "Kolejka: porzucono $label — minęło ponad 10 min")
            return Result.failure()
        }
        val settings = Settings.get(ctx)
        val url = when (kind) {
            KIND_REGISTER -> UrlRules.registerUrl(settings.botUrl)?.toString()
            else -> settings.botUrl
        }
        if (url == null || !settings.isConfigured) {
            EventLog.add(ctx, "Kolejka: porzucono $label — brak URL lub klucza w ustawieniach")
            return Result.failure()
        }
        body.put("queued", true).put("attempt", attempt)

        return when (val r = BotClient.post(url, settings.secret, body)) {
            BotClient.SendResult.Ok -> {
                EventLog.add(ctx, "Kolejka: wysłano $label (próba $attempt)")
                Result.success()
            }
            is BotClient.SendResult.NetworkError -> retryOrGiveUp(label, attempt, r.message)
            is BotClient.SendResult.HttpError ->
                if (r.retryable) {
                    retryOrGiveUp(label, attempt, "HTTP ${r.code}")
                } else {
                    EventLog.add(ctx, "Kolejka: bot odrzucił $label: HTTP ${r.code}")
                    Result.failure()
                }
            is BotClient.SendResult.ConfigError -> {
                EventLog.add(ctx, "Kolejka: $label — ${r.message}")
                Result.failure()
            }
        }
    }

    private fun retryOrGiveUp(label: String, attempt: Int, why: String): Result =
        if (attempt >= MAX_ATTEMPTS) {
            EventLog.add(applicationContext, "Kolejka: $label nie wysłany po $MAX_ATTEMPTS próbach ($why)")
            Result.failure()
        } else {
            EventLog.add(applicationContext, "Kolejka: $label — próba $attempt nieudana ($why), ponowię")
            Result.retry()
        }

    companion object {
        const val MAX_ATTEMPTS = 3
        const val VALIDITY_MS = 10 * 60_000L
        const val KIND_REPORT = "report"
        const val KIND_REGISTER = "register"
        private const val KEY_KIND = "kind"
        private const val KEY_BODY = "body"
        private const val KEY_CREATED = "created_at"
        private const val KEY_LABEL = "label"

        fun enqueue(context: Context, kind: String, body: JSONObject, label: String) {
            val request = OneTimeWorkRequestBuilder<UploadWorker>()
                .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
                .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS)
                .setInputData(
                    workDataOf(
                        KEY_KIND to kind,
                        KEY_BODY to body.toString(),
                        KEY_CREATED to System.currentTimeMillis(),
                        KEY_LABEL to label,
                    ),
                )
                .addTag("upload")
                .build()
            WorkManager.getInstance(context).enqueue(request)
        }

        /** Wysłanie tokenu FCM na <serwer bota>/register (przez kolejkę, więc działa też bez sieci). */
        fun enqueueRegister(context: Context, token: String) {
            val settings = Settings.get(context)
            if (!settings.isConfigured || token.isEmpty()) {
                EventLog.add(context, "Rejestracja tokenu pominięta: brak URL/klucza albo tokenu")
                return
            }
            val body = JSONObject()
                .put("device_id", settings.deviceId)
                .put("fcm_token", token)
                .put("app_version", BuildConfig.VERSION_NAME)
            enqueue(context, KIND_REGISTER, body, "rejestracja tokenu")
            EventLog.add(context, "Rejestracja tokenu: w kolejce do ${UrlRules.registerUrl(settings.botUrl)}")
        }
    }
}
