package pl.gpsnazadanie.app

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
        if (savedSecret.isEmpty()) return PushDecision.Ignore("w aplikacji nie zapisano klucza")
        val given = data["secret"] ?: return PushDecision.Ignore("push bez pola secret")
        if (!secretsEqual(given, savedSecret)) return PushDecision.Ignore("zły klucz")
        return PushDecision.GetLocation(cleanRequestId(data["request_id"]) ?: newRequestId())
    }

    /** Porównanie w stałym czasie (nie zdradza, na którym znaku klucze się różnią). */
    fun secretsEqual(a: String, b: String): Boolean =
        MessageDigest.isEqual(a.toByteArray(Charsets.UTF_8), b.toByteArray(Charsets.UTF_8))

    /** request_id wraca do bota w JSON-ie, więc przepuszczamy tylko bezpieczne znaki ASCII. */
    fun cleanRequestId(raw: String?): String? =
        raw?.filter { (it in 'a'..'z') || (it in 'A'..'Z') || (it in '0'..'9') || it in "-_.:" }
            ?.take(MAX_REQUEST_ID)
            ?.ifEmpty { null }
}
