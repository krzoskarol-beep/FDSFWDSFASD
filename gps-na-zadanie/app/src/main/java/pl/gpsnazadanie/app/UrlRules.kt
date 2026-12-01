package pl.gpsnazadanie.app

import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull

/**
 * Adres bota. Dozwolony jest wyłącznie HTTPS. Wiadomości idą DOKŁADNIE na zapisany adres:
 * aplikacja niczego do niego nie dopisuje (ani ścieżek, ani końcowego „/”).
 */
object UrlRules {

    /** Postać zapisywana w ustawieniach: bez spacji na brzegach i bez końcowych „/”. */
    fun normalize(raw: String): String {
        var url = raw.trim()
        while (url.endsWith("/") && !url.endsWith("://")) url = url.dropLast(1)
        return url
    }

    /** Zwraca opis błędu albo null, gdy adres jest poprawny. */
    fun validateBotUrl(raw: String): String? {
        val text = raw.trim()
        if (text.isEmpty()) return "Podaj URL bota"
        if (!text.startsWith("https://", ignoreCase = true)) return "Dozwolony jest tylko adres https://"
        val url = text.toHttpUrlOrNull() ?: return "Nieprawidłowy adres URL"
        if (url.host.isEmpty()) return "Brak nazwy serwera w adresie"
        return null
    }

    fun parse(raw: String): HttpUrl? =
        normalize(raw).takeIf { validateBotUrl(it) == null }?.toHttpUrlOrNull()
}
