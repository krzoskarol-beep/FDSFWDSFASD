package pl.karol.smsnadysk

import android.content.Context
import android.content.SharedPreferences
import androidx.core.content.edit
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey
import java.net.URI

/** Ustawienia aplikacji w zaszyfrowanych SharedPreferences (adres skryptu i token to sekrety). */
class Config(context: Context) {

    private val prefs: SharedPreferences = openPrefs(context.applicationContext)

    var enabled: Boolean
        get() = prefs.getBoolean("enabled", true)
        set(v) = prefs.edit { putBoolean("enabled", v) }

    var senderFilter: String
        get() = prefs.getString("senderFilter", "") ?: ""
        set(v) = prefs.edit { putString("senderFilter", v) }

    var scriptUrl: String
        get() = prefs.getString("scriptUrl", "") ?: ""
        set(v) = prefs.edit { putString("scriptUrl", v) }

    var token: String
        get() = prefs.getString("token", "") ?: ""
        set(v) = prefs.edit { putString("token", v) }

    var skipOtp: Boolean
        get() = prefs.getBoolean("skipOtp", true)
        set(v) = prefs.edit { putBoolean("skipOtp", v) }

    var otpKeywords: String
        get() = prefs.getString("otpKeywords", DEFAULT_KEYWORDS) ?: DEFAULT_KEYWORDS
        set(v) = prefs.edit { putString("otpKeywords", v) }

    companion object {
        const val DEFAULT_KEYWORDS =
            "kod, code, otp, weryfikac, verification, hasło, haslo, password, pin, jednorazow, one-time, 2fa"

        private const val OPEN_ATTEMPTS = 3
        private const val OPEN_RETRY_DELAY_MS = 300L

        fun isValidScriptUrl(url: String): Boolean = try {
            val u = URI(url.trim())
            u.scheme == "https" && u.host == "script.google.com"
        } catch (e: Exception) {
            false
        }

        /**
         * Otwiera ustawienia, próbując kilka razy: magazyn kluczy Androida bywa chwilowo
         * niedostępny (np. tuż po starcie telefonu). Rzuca ostatni błąd, gdy wszystkie próby zawiodą.
         */
        fun open(context: Context): Config {
            var last: Exception? = null
            repeat(OPEN_ATTEMPTS) { attempt ->
                try {
                    return Config(context)
                } catch (e: Exception) {
                    last = e
                    if (attempt < OPEN_ATTEMPTS - 1) Thread.sleep(OPEN_RETRY_DELAY_MS)
                }
            }
            throw last!!
        }

        private fun openPrefs(ctx: Context): SharedPreferences {
            val key = MasterKey.Builder(ctx)
                .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
                .build()
            return EncryptedSharedPreferences.create(
                ctx,
                "config_secure",
                key,
                EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
                EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM,
            )
        }
    }
}
