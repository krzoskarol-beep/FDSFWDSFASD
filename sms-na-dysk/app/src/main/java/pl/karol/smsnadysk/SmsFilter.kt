package pl.karol.smsnadysk

import java.util.Locale

/** Filtry: dozwoleni nadawcy i pomijanie kodów OTP. Czysta logika, testowana w JUnit. */
object SmsFilter {

    private val SEPARATORS = charArrayOf(',', ';', '\n')
    private val SENDER_NOISE = Regex("[\\s\\-().]")

    private fun normalizeSender(s: String): String =
        s.trim().lowercase(Locale.ROOT).replace(SENDER_NOISE, "")

    /**
     * Pusty filtr = wszyscy. Nadawca pasuje, gdy jest identyczny (po normalizacji)
     * albo gdy ostatnie 9 cyfr numeru się zgadza (oba numery mają co najmniej 7 cyfr).
     */
    fun senderAllowed(sender: String, filter: String): Boolean {
        val wanted = filter.split(*SEPARATORS).map(::normalizeSender).filter { it.isNotEmpty() }
        if (wanted.isEmpty()) return true
        val s = normalizeSender(sender)
        val sd = s.filter(Char::isDigit)
        return wanted.any { w ->
            if (w == s) return@any true
            val wd = w.filter(Char::isDigit)
            wd.length >= 7 && sd.length >= 7 && wd.takeLast(9) == sd.takeLast(9)
        }
    }

    fun parseKeywords(raw: String): List<String> =
        raw.split(*SEPARATORS).map { it.trim().lowercase(Locale.ROOT) }.filter { it.isNotEmpty() }

    /** true, gdy któreś słowo kluczowe stoi na początku wyrazu (bez względu na wielkość liter). */
    fun looksLikeOtp(text: String, keywords: List<String>): Boolean {
        val t = text.lowercase(Locale.ROOT)
        return keywords.any { kw -> Regex("(?<![\\p{L}\\p{N}])" + Regex.escape(kw)).containsMatchIn(t) }
    }
}
