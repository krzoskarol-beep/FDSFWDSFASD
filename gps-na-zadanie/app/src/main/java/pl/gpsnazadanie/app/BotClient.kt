package pl.gpsnazadanie.app

import kotlinx.coroutines.suspendCancellableCoroutine
import okhttp3.Call
import okhttp3.Callback
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.Response
import org.json.JSONObject
import java.io.IOException
import java.time.Instant
import java.util.concurrent.TimeUnit
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException

/** Wysyłka JSON-a do bota: HTTPS POST, nagłówek Authorization: Bearer <klucz>, limit 15 s. */
object BotClient {

    sealed interface SendResult {
        data object Ok : SendResult
        /** Serwer odpowiedział błędem; [retryable] dla 5xx i 429. */
        data class HttpError(val code: Int, val retryable: Boolean) : SendResult
        /** Brak sieci, DNS, TLS, przekroczony czas — warto ponowić. */
        data class NetworkError(val message: String) : SendResult
        /** Zły adres w ustawieniach — ponawianie nic nie da. */
        data class ConfigError(val message: String) : SendResult
    }

    private val JSON = "application/json; charset=utf-8".toMediaType()

    private val http: OkHttpClient by lazy {
        OkHttpClient.Builder()
            .callTimeout(15, TimeUnit.SECONDS)
            .connectTimeout(10, TimeUnit.SECONDS)
            // Bez przekierowań: klucz nie trafi pod inny adres, a HTTPS nie zamieni się w HTTP.
            .followRedirects(false)
            .followSslRedirects(false)
            .build()
    }

    suspend fun post(url: String, secret: String, body: JSONObject): SendResult {
        val httpUrl = UrlRules.parse(url)
            ?: return SendResult.ConfigError(UrlRules.validateBotUrl(url) ?: "zły URL")
        // Kopia z czasem wysyłki: przy ponowieniach bot widzi, że raport przyszedł z opóźnieniem.
        val payload = JSONObject(body.toString()).put("sent_at", Instant.now().toString())
        val request = Request.Builder()
            .url(httpUrl)
            .header("Authorization", "Bearer $secret")
            .post(payload.toString().toRequestBody(JSON))
            .build()
        return try {
            http.newCall(request).await().use { response ->
                if (response.isSuccessful) {
                    SendResult.Ok
                } else {
                    SendResult.HttpError(response.code, response.code >= 500 || response.code == 429)
                }
            }
        } catch (e: IOException) {
            SendResult.NetworkError(e.message ?: e.javaClass.simpleName)
        }
    }

    /** Zapytanie OkHttp jako funkcja suspend; anulowanie korutyny przerywa połączenie. */
    private suspend fun Call.await(): Response = suspendCancellableCoroutine { cont ->
        cont.invokeOnCancellation { cancel() }
        enqueue(object : Callback {
            override fun onFailure(call: Call, e: IOException) {
                if (cont.isActive) cont.resumeWithException(e)
            }

            override fun onResponse(call: Call, response: Response) {
                cont.resume(response) { _, value, _ -> value.close() }
            }
        })
    }
}
