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
    fun adresRejestracjiToRegisterNaTymSamymSerwerze() {
        assertEquals(
            "https://bot.example.com:8443/register",
            UrlRules.registerUrl("https://bot.example.com:8443/api/location?x=1").toString(),
        )
        assertNull(UrlRules.registerUrl("http://bot.example.com/location"))
    }
}
