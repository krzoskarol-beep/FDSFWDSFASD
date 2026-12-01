package pl.gpsnazadanie.app

import androidx.annotation.VisibleForTesting
import kotlinx.coroutines.suspendCancellableCoroutine
import okhttp3.Call
import okhttp3.Callback
import okhttp3.HttpUrl
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.Response
import org.json.JSONObject
import java.io.IOException
import java.util.concurrent.TimeUnit
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException

/**
 * Wysyłka wiadomości do bota: HTTPS POST na zapisany URL (bez doklejania ścieżek),
 * nagłówki Content-Type: application/json i Authorization: Bearer <klucz>, limit 15 s.
 */
object BotClient {

    sealed interface SendResult {
        data class Ok(val code: Int) : SendResult
        /** Serwer odpowiedział błędem; [retryable] dla 5xx i 429. */
        data class HttpError(val code: Int, val retryable: Boolean) : SendResult
        /** Brak sieci, DNS, TLS, przekroczony czas — warto ponowić. */
        data class NetworkError(val message: String) : SendResult
        /** Zły adres w ustawieniach — ponawianie nic nie da. */
        data class ConfigError(val message: String) : SendResult
    }

    const val TIMEOUT_SECONDS = 15L
    private val JSON = "application/json".toMediaType()

    private val defaultClient: OkHttpClient by lazy {
        OkHttpClient.Builder()
            .callTimeout(TIMEOUT_SECONDS, TimeUnit.SECONDS)
            .connectTimeout(10, TimeUnit.SECONDS)
            // Bez przekierowań: klucz nie trafi pod inny adres, a HTTPS nie zamieni się w HTTP.
            .followRedirects(false)
            .followSslRedirects(false)
            .build()
    }

    /** Testy podstawiają klienta ufającego certyfikatowi serwera testowego. */
    @VisibleForTesting
    @Volatile
    var clientOverride: OkHttpClient? = null

    private val client: OkHttpClient get() = clientOverride ?: defaultClient

    /** Zapytanie zgodne z kontraktem (osobno, żeby dało się je sprawdzić w teście). */
    fun buildRequest(url: HttpUrl, secret: String, body: JSONObject): Request =
        Request.Builder()
            .url(url)
            .header("Authorization", "Bearer $secret")
            // ByteArray: OkHttp nie dopisuje wtedy „; charset=utf-8” do Content-Type.
            .post(body.toString().toByteArray(Charsets.UTF_8).toRequestBody(JSON))
            .build()

    /**
     * Pełny adres, na który faktycznie idzie POST (do dziennika; nie zawiera klucza).
     * To ten sam obiekt, którego używa [post], więc dziennik pokazuje dokładnie wysłany adres.
     */
    fun targetUrl(url: String): String = UrlRules.parse(url)?.toString() ?: url.trim()

    suspend fun post(url: String, secret: String, body: JSONObject): SendResult {
        val httpUrl = UrlRules.parse(url)
            ?: return SendResult.ConfigError(UrlRules.validateBotUrl(url) ?: "zły URL")
        return try {
            client.newCall(buildRequest(httpUrl, secret, body)).await().use { response ->
                if (response.isSuccessful) {
                    SendResult.Ok(response.code)
                } else {
                    SendResult.HttpError(response.code, response.code >= 500 || response.code == 429)
                }
            }
        } catch (e: IOException) {
            SendResult.NetworkError(e.message ?: e.javaClass.simpleName)
        }
    }

    /** Opis wyniku dla człowieka (ekran i dziennik). */
    fun describe(result: SendResult): String = when (result) {
        is SendResult.Ok -> "HTTP ${result.code} – OK"
        is SendResult.HttpError -> "HTTP ${result.code} – " + when (result.code) {
            401, 403 -> "serwer odrzucił klucz"
            404 -> "nie ma takiego adresu na serwerze"
            429 -> "serwer prosi o wolniejsze wysyłanie"
            in 500..599 -> "błąd po stronie serwera"
            else -> "serwer odrzucił wiadomość"
        }
        is SendResult.NetworkError -> "Błąd połączenia: ${result.message}"
        is SendResult.ConfigError -> "Zły URL: ${result.message}"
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
