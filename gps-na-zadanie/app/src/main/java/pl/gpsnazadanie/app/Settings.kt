package pl.gpsnazadanie.app

import android.content.Context
import android.content.SharedPreferences
import androidx.annotation.VisibleForTesting
import androidx.core.content.edit
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey
import java.util.UUID

/**
 * Ustawienia aplikacji w EncryptedSharedPreferences (klucz szyfrujący w Android Keystore).
 * Trzymamy tu: URL bota, sekretny klucz, token FCM i losowy identyfikator urządzenia.
 */
class Settings private constructor(private val prefs: SharedPreferences) {

    /**
     * Jeden adres bota dla wszystkich wiadomości (ack, location, register), tylko HTTPS.
     * Brak wartości domyślnej: użytkownik wpisuje go na ekranie.
     */
    // Przykład: https://api2.cursor.sh/automations/webhook/9c007b28-4f06-53d7-b70c-1694ea1fe99e
    var botUrl: String
        // normalize także przy odczycie: adres zapisany wcześniej z końcowym „/” działa bez ponownego zapisu
        get() = UrlRules.normalize(prefs.getString(K_URL, "") ?: "")
        set(value) = prefs.edit { putString(K_URL, UrlRules.normalize(value)) }

    var secret: String
        // trim także przy odczycie: ten sam klucz idzie w Bearer i do porównania z pushem,
        // także gdy został zapisany ze spacją na końcu przez starszą wersję.
        get() = (prefs.getString(K_SECRET, "") ?: "").trim()
        set(value) = prefs.edit { putString(K_SECRET, value.trim()) }

    var fcmToken: String
        get() = prefs.getString(K_TOKEN, "") ?: ""
        set(value) = prefs.edit { putString(K_TOKEN, value) }

    /**
     * Losowy identyfikator tej instalacji (nie IMEI ani ANDROID_ID). Po reinstalacji będzie nowy.
     */
    val deviceId: String
        get() = prefs.getString(K_DEVICE, null) ?: synchronized(this) {
            prefs.getString(K_DEVICE, null)
                ?: UUID.randomUUID().toString().also { prefs.edit(commit = true) { putString(K_DEVICE, it) } }
        }

    /** Czy można cokolwiek wysłać do bota. */
    val isConfigured: Boolean
        get() = UrlRules.validateBotUrl(botUrl) == null && secret.isNotEmpty()

    companion object {
        private const val FILE = "secure_settings"
        private const val K_URL = "bot_url"
        private const val K_SECRET = "secret"
        private const val K_TOKEN = "fcm_token"
        private const val K_DEVICE = "device_id"

        @Volatile private var instance: Settings? = null

        /** Fabryka magazynu; testy JVM podmieniają ją na zwykłe SharedPreferences (brak Keystore). */
        @VisibleForTesting
        var prefsFactory: (Context) -> SharedPreferences = ::encryptedPrefs

        fun get(context: Context): Settings = instance ?: synchronized(this) {
            instance ?: Settings(prefsFactory(context.applicationContext)).also { instance = it }
        }

        @VisibleForTesting
        fun resetForTests() {
            instance = null
        }

        // EncryptedSharedPreferences jest oznaczone jako przestarzałe (security-crypto 1.1.0),
        // ale nadal działa i nie ma prostszego zamiennika w AndroidX. Patrz README.
        @Suppress("DEPRECATION")
        private fun encryptedPrefs(context: Context): SharedPreferences {
            fun create(): SharedPreferences {
                val masterKey = MasterKey.Builder(context)
                    .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
                    .build()
                return EncryptedSharedPreferences.create(
                    context,
                    FILE,
                    masterKey,
                    EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
                    EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM,
                )
            }
            return try {
                create()
            } catch (e: Exception) {
                // Plik nie pasuje do klucza z Keystore (np. po przywróceniu kopii):
                // zaczynamy od czystych ustawień zamiast zawieszać aplikację.
                context.deleteSharedPreferences(FILE)
                create()
            }
        }
    }
}
