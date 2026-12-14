package pl.karol.smsnadysk

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.provider.Telephony
import android.util.Log

/**
 * Odbiera SMS-y. Części SMS-a wieloczęściowego są sklejane według nadawcy.
 *
 * Praca (odczyt zaszyfrowanych ustawień, filtry, kolejka) idzie w tle przez goAsync(),
 * żeby nie blokować głównego wątku. Gdy ustawień nie da się odczytać, SMS nie przepada:
 * trafia do kolejki z filtrami domyślnymi (zapis włączony, pomijanie OTP z domyślną listą słów).
 */
class SmsReceiver : BroadcastReceiver() {

    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action != Telephony.Sms.Intents.SMS_RECEIVED_ACTION) return
        val app = context.applicationContext
        val messages = try {
            val parts = Telephony.Sms.Intents.getMessagesFromIntent(intent) ?: return
            group(parts.map { Part(it.originatingAddress ?: it.displayOriginatingAddress, it.messageBody, it.timestampMillis) })
        } catch (e: Exception) {
            reportError(app, e)
            return
        }
        if (messages.isEmpty()) return

        val pending = goAsync()
        Thread {
            try {
                handle(app, messages)
            } catch (e: Exception) {
                reportError(app, e)
            } finally {
                pending.finish()
            }
        }.start()
    }

    private fun handle(context: Context, messages: List<Incoming>) {
        val config = try {
            Config.open(context)
        } catch (e: Exception) {
            Log.e(TAG, "Nie można odczytać ustawień", e)
            null
        }
        if (config != null && !config.enabled) return

        val senderFilter = config?.senderFilter ?: ""
        val skipOtp = config?.skipOtp ?: true
        val keywords = SmsFilter.parseKeywords(config?.otpKeywords ?: Config.DEFAULT_KEYWORDS)
        if (config == null) {
            Status.set(context, "Nie można odczytać ustawień – SMS dodany do kolejki z filtrami domyślnymi.")
        }

        for (m in messages) {
            if (!SmsFilter.senderAllowed(m.sender, senderFilter)) continue
            if (skipOtp && SmsFilter.looksLikeOtp(m.text, keywords)) {
                Status.set(context, "Pominięto SMS od ${m.sender} (filtr kodów OTP).")
                continue
            }
            UploadWorker.enqueue(context, m.sender, m.text, m.timeMillis)
        }
    }

    private fun reportError(context: Context, e: Exception) {
        Log.e(TAG, "Błąd przetwarzania SMS", e)
        val msg = "Błąd odbioru SMS: ${e.javaClass.simpleName}. SMS mógł nie zostać zapisany."
        Status.set(context, msg)
        UploadWorker.notifyProblem(context, msg)
    }

    data class Part(val sender: String?, val body: String?, val timeMillis: Long)
    data class Incoming(val sender: String, val text: String, val timeMillis: Long)

    companion object {
        private const val TAG = "SmsReceiver"

        /** Skleja części według nadawcy (kolejność zachowana); czas = czas pierwszej części. */
        fun group(parts: List<Part>): List<Incoming> {
            val text = LinkedHashMap<String, StringBuilder>()
            val time = HashMap<String, Long>()
            for (p in parts) {
                val sender = p.sender ?: "nieznany"
                text.getOrPut(sender) { StringBuilder() }.append(p.body ?: "")
                time.putIfAbsent(sender, p.timeMillis)
            }
            return text.map { (sender, sb) -> Incoming(sender, sb.toString(), time.getValue(sender)) }
        }
    }
}
