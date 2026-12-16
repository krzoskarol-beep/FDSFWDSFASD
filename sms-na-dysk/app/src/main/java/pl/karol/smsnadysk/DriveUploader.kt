package pl.karol.smsnadysk

import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URI
import java.net.URL
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.TimeZone

/**
 * Wysyła SMS-a do skryptu Google Apps Script (POST JSON, potem przekierowanie GET
 * na script.googleusercontent.com z odpowiedzią).
 *
 * IOException = błąd chwilowy (WorkManager ponowi), PermanentUploadException = trwały.
 */
object DriveUploader {
    private const val MAX_REDIRECTS = 5
    private const val TIMEOUT_MS = 30_000

    /** Prefiks odpowiedzi skryptu (wersja 2+) oznaczający błąd chwilowy po stronie Google. */
    const val RETRY_PREFIX = "PONOW:"

    fun isoUtc(millis: Long): String {
        val f = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss.SSS'Z'", Locale.US)
        f.timeZone = TimeZone.getTimeZone("UTC")
        return f.format(Date(millis))
    }

    fun upload(scriptUrl: String, token: String, id: String, sender: String, timestampMillis: Long, text: String): String {
        if (!Config.isValidScriptUrl(scriptUrl)) {
            throw PermanentUploadException("Adres skryptu musi zaczynać się od https://script.google.com/")
        }
        val payload = JSONObject()
            .put("token", token)
            .put("id", id)
            .put("sender", sender)
            .put("timestamp", isoUtc(timestampMillis))
            .put("text", text)
            .toString()

        var location = scriptUrl.trim()
        var redirects = 0
        var firstRequest = true
        while (true) {
            val conn = URL(location).openConnection() as HttpURLConnection
            try {
                conn.instanceFollowRedirects = false
                conn.connectTimeout = TIMEOUT_MS
                conn.readTimeout = TIMEOUT_MS
                if (firstRequest) {
                    conn.requestMethod = "POST"
                    conn.doOutput = true
                    conn.setRequestProperty("Content-Type", "application/json; charset=utf-8")
                    conn.outputStream.use { it.write(payload.toByteArray(Charsets.UTF_8)) }
                } else {
                    conn.requestMethod = "GET"
                }
                val code = conn.responseCode
                if (code in 301..303 || code == 307 || code == 308) {
                    val next = conn.getHeaderField("Location") ?: throw IOException("Przekierowanie bez adresu")
                    location = nextRedirect(location, next)
                    redirects++
                    if (redirects > MAX_REDIRECTS) throw IOException("Za dużo przekierowań")
                    firstRequest = false
                    continue
                }
                val stream = if (code in 200..299) conn.inputStream else conn.errorStream
                val body = stream?.bufferedReader(Charsets.UTF_8)?.use { it.readText() } ?: ""
                return interpretResponse(code, body)
            } finally {
                conn.disconnect()
            }
        }
    }

    /** Sprawdza adres przekierowania: tylko https i domeny Google; logowanie = błąd trwały. */
    fun nextRedirect(current: String, header: String): String {
        val nextUrl = URI(current).resolve(header).toString()
        val host = URI(nextUrl).host ?: ""
        val googleHost = host == "google.com" || host.endsWith(".google.com") || host.endsWith(".googleusercontent.com")
        if (!nextUrl.startsWith("https://") || !googleHost) {
            throw PermanentUploadException("Nieoczekiwane przekierowanie ($host)")
        }
        if (host == "accounts.google.com") {
            throw PermanentUploadException("Skrypt wymaga logowania. Wdróż go z dostępem „Każdy” (Wykonaj jako: Ja).")
        }
        return nextUrl
    }

    /**
     * Ocena odpowiedzi skryptu. Zwraca fileId przy sukcesie.
     *  - 401/403/404 i JSON z ok:false → błąd trwały,
     *  - odpowiedź „PONOW: …” (skrypt w wersji 2+), inny kod HTTP albo nie-JSON → błąd chwilowy.
     */
    fun interpretResponse(code: Int, body: String): String {
        when (code) {
            401, 403, 404 -> throw PermanentUploadException("HTTP $code – sprawdź adres wdrożenia i dostęp „Każdy”.")
        }
        if (code !in 200..299) throw IOException("HTTP $code")
        val trimmed = body.trim()
        if (trimmed.startsWith(RETRY_PREFIX)) {
            throw IOException("Chwilowy błąd skryptu:" + trimmed.removePrefix(RETRY_PREFIX).take(200))
        }
        val json = try {
            JSONObject(trimmed)
        } catch (e: Exception) {
            throw IOException("Odpowiedź nie jest JSON-em (HTTP $code)")
        }
        if (!json.optBoolean("ok", false)) {
            throw PermanentUploadException("Skrypt odrzucił SMS-a: " + json.optString("error", "nieznany błąd"))
        }
        return json.optString("fileId", "")
    }
}
