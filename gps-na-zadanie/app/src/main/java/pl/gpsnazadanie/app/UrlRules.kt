package pl.gpsnazadanie.app

import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull

/** Sprawdzanie adresu bota. Dozwolony jest wyłącznie HTTPS; adres jest używany bez zmian. */
object UrlRules {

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
        raw.trim().takeIf { validateBotUrl(it) == null }?.toHttpUrlOrNull()
}
