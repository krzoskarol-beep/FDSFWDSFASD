package pl.gpsnazadanie.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test

class UrlRulesTest {

    @Test
    fun httpsJestPrzyjmowany() {
        assertNull(UrlRules.validateBotUrl("https://bot.example.com/location"))
        assertNull(UrlRules.validateBotUrl("  HTTPS://bot.example.com:8443/api/loc?x=1  "))
    }

    @Test
    fun httpIInneSchematySaOdrzucane() {
        assertNotNull(UrlRules.validateBotUrl("http://bot.example.com/location"))
        assertNotNull(UrlRules.validateBotUrl("ftp://bot.example.com"))
        assertNotNull(UrlRules.validateBotUrl("bot.example.com/location"))
        assertNotNull(UrlRules.validateBotUrl(""))
        assertNotNull(UrlRules.validateBotUrl("https://"))
    }

    @Test
    fun adresJestUzywanyBezZmian() {
        assertEquals(
            "https://api2.cursor.sh/automations/webhook/9c007b28",
            UrlRules.parse("  https://api2.cursor.sh/automations/webhook/9c007b28 ").toString(),
        )
    }

    @Test
    fun zapisPrzycinaSpacjeIKoncoweUkosniki() {
        assertEquals(WEBHOOK, UrlRules.normalize("  $WEBHOOK  "))
        assertEquals(WEBHOOK, UrlRules.normalize("$WEBHOOK/"))
        assertEquals(WEBHOOK, UrlRules.normalize("$WEBHOOK///"))
        assertEquals("https://bot.example.com", UrlRules.normalize("https://bot.example.com/"))
        assertEquals("https://", UrlRules.normalize("https://"))
    }

    @Test
    fun adresWysylkiToDokladnieZapisanyAdres() {
        // Nic nie jest dopisywane: ani /location, ani /register, ani „/”.
        for (url in listOf(
            WEBHOOK,
            "https://bot.example.com/hook?token=abc&x=1",
            "https://bot.example.com:8443/a/b/c",
        )) {
            assertEquals(url, BotClient.targetUrl(url))
            assertEquals(url, UrlRules.parse(url).toString())
        }
    }

    companion object {
        const val WEBHOOK = "https://api2.cursor.sh/automations/webhook/9c007b28-4f06-53d7-b70c-1694ea1fe99e"
    }
}
