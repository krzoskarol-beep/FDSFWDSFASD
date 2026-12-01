package pl.gpsnazadanie.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class PushRulesTest {

    private val secret = "tajny-klucz-123"

    private fun decide(vararg pairs: Pair<String, String>) =
        PushRules.decide(mapOf(*pairs), secret) { "nowe-id" }

    @Test
    fun poprawnePolecenieZKluczem() {
        val d = decide("cmd" to "get_location", "secret" to secret, "request_id" to "abc-42")
        assertEquals(PushDecision.GetLocation("abc-42"), d)
    }

    @Test
    fun brakRequestIdDajeNowy() {
        val d = decide("cmd" to "get_location", "secret" to secret)
        assertEquals(PushDecision.GetLocation("nowe-id"), d)
    }

    @Test
    fun zlyKluczJestIgnorowany() {
        val d = decide("cmd" to "get_location", "secret" to "zly")
        assertTrue(d is PushDecision.Ignore)
        assertEquals("zły klucz", (d as PushDecision.Ignore).reason)
    }

    @Test
    fun brakKluczaWPushuJestIgnorowany() {
        assertTrue(decide("cmd" to "get_location") is PushDecision.Ignore)
    }

    @Test
    fun inneOrazBrakujacePolecenieJestIgnorowane() {
        assertTrue(decide("cmd" to "wipe", "secret" to secret) is PushDecision.Ignore)
        assertTrue(decide("secret" to secret) is PushDecision.Ignore)
    }

    @Test
    fun bezZapisanegoKluczaNicNieWykonujemy() {
        // Pusty klucz w aplikacji nie może pasować do pustego klucza w pushu.
        val d = PushRules.decide(mapOf("cmd" to "get_location", "secret" to ""), "")
        assertTrue(d is PushDecision.Ignore)
    }

    @Test
    fun porownanieKluczy() {
        assertTrue(PushRules.secretsEqual("abc", "abc"))
        assertFalse(PushRules.secretsEqual("abc", "abd"))
        assertFalse(PushRules.secretsEqual("abc", "abcd"))
        assertTrue(PushRules.secretsEqual("zażółć", "zażółć"))
    }

    @Test
    fun requestIdJestCzyszczony() {
        assertEquals("abc123", PushRules.cleanRequestId("a\"b<c>1 2\n3"))
        assertEquals("x-y_z.1:2", PushRules.cleanRequestId("x-y_z.1:2"))
        assertNull(PushRules.cleanRequestId("ąę\"{}"))
        assertNull(PushRules.cleanRequestId(null))
        assertEquals(64, PushRules.cleanRequestId("a".repeat(200))!!.length)
    }
}
