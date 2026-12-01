package pl.gpsnazadanie.app

import java.net.URLDecoder
import java.security.MessageDigest
import java.util.UUID

/** Decyzja po odebraniu pusha: wykonać polecenie albo je zignorować (z powodem do dziennika). */
sealed interface PushDecision {
    data class GetLocation(val requestId: String) : PushDecision
    data class Ignore(val reason: String) : PushDecision
}

/** Zasady przyjmowania poleceń z FCM. Czysta logika, bez Androida (testy JVM). */
object PushRules {
    const val CMD_GET_LOCATION = "get_location"
    private const val MAX_REQUEST_ID = 64

    /**
     * Polecenie jest wykonywane tylko gdy: cmd == "get_location", w aplikacji zapisano klucz
     * i data["secret"] jest z nim identyczny. W każdym innym przypadku push jest ignorowany.
     *
     * Porównanie jest po [normalizeSecret]: trim z obu stron, cofnięcie zamiany '+' na spację
     * (kodowanie formularza po drodze FCM) oraz procent-kodowania `+/=`. Sam Bearer idzie
     * zwykłym HTTPS i tej zamiany nie widzi, więc webhook odpowiada 200, a surowe porównanie
     * bajtów w pushu już nie.
     */
    fun decide(
        data: Map<String, String>,
        savedSecret: String,
        newRequestId: () -> String = { UUID.randomUUID().toString() },
    ): PushDecision {
        val cmd = data["cmd"]
        if (cmd != CMD_GET_LOCATION) {
            return PushDecision.Ignore("nieznane polecenie: ${cmd?.take(32) ?: "brak pola cmd"}")
        }
        val saved = savedSecret.trim()
        if (saved.isEmpty()) return PushDecision.Ignore("w aplikacji nie zapisano klucza")
        val given = secretValue(data) ?: return PushDecision.Ignore(
            "push bez pola secret (pola: ${data.keys.sorted().joinToString(",")})",
        )
        if (!secretsEqual(given, saved)) {
            return PushDecision.Ignore("zły klucz (odebrany ${fingerprint(given)}, zapisany ${fingerprint(saved)})")
        }
        return PushDecision.GetLocation(cleanRequestId(data["request_id"]) ?: newRequestId())
    }

    /** Pole "secret" niezależnie od wielkości liter. Nazwy pól nie są sekretem. */
    fun secretValue(data: Map<String, String>): String? =
        data["secret"] ?: data.entries.firstOrNull { it.key.equals("secret", ignoreCase = true) }?.value

    /**
     * Postać klucza do porównania. Nie logować wyniku: to wciąż jest sekret.
     * Kolejność: trim, zdjęcie cudzysłowu z podwójnego JSON-a, procent-dekodowanie,
     * potem spacja z powrotem na '+' (form-urlencoded).
     */
    fun normalizeSecret(raw: String): String {
        var text = raw.trim()
        if (text.length >= 2 && text.first() == '"' && text.last() == '"') {
            text = text.substring(1, text.length - 1).trim()
        }
        if ('%' in text) {
            val decoded = runCatching { URLDecoder.decode(text, Charsets.UTF_8.name()) }.getOrNull()
            if (!decoded.isNullOrEmpty()) text = decoded.trim()
        }
        if (' ' in text) text = text.replace(' ', '+')
        return text
    }

    /** Długość i 8 pierwszych znaków hex SHA-256. Sam klucz tu nie wchodzi. */
    fun fingerprint(secret: String): String {
        val hex = MessageDigest.getInstance("SHA-256")
            .digest(secret.toByteArray(Charsets.UTF_8))
            .joinToString("") { "%02x".format(it) }
            .take(8)
        return "len=${secret.length} sha256=$hex"
    }

    /** Porównanie w stałym czasie (nie zdradza, na którym znaku klucze się różnią). */
    fun secretsEqual(a: String, b: String): Boolean {
        val left = normalizeSecret(a)
        val right = normalizeSecret(b)
        if (equalBytes(left, right)) return true
        // Końcowe '=' bywa obcinane w drodze. To padding base64, nie inny klucz.
        return equalBytes(left.trimEnd('='), right.trimEnd('='))
    }

    private fun equalBytes(a: String, b: String): Boolean =
        MessageDigest.isEqual(a.toByteArray(Charsets.UTF_8), b.toByteArray(Charsets.UTF_8))

    /** request_id wraca do bota w JSON-ie, więc przepuszczamy tylko bezpieczne znaki ASCII. */
    fun cleanRequestId(raw: String?): String? =
        raw?.filter { (it in 'a'..'z') || (it in 'A'..'Z') || (it in '0'..'9') || it in "-_.:" }
            ?.take(MAX_REQUEST_ID)
            ?.ifEmpty { null }
}
