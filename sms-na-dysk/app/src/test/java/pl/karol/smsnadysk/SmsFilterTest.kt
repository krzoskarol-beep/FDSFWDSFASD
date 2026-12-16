package pl.karol.smsnadysk

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class SmsFilterTest {
    private val defaults = SmsFilter.parseKeywords(Config.DEFAULT_KEYWORDS)

    @Test fun emptyFilterAllowsEveryone() {
        assertTrue(SmsFilter.senderAllowed("+13125551234", ""))
        assertTrue(SmsFilter.senderAllowed("BANK", " , ;\n"))
    }

    @Test fun matchesLastNineDigitsAndNames() {
        assertTrue(SmsFilter.senderAllowed("+1 (312) 555-1234", "3125551234"))
        assertTrue(SmsFilter.senderAllowed("+48600123456", "600 123 456; 111"))
        assertTrue(SmsFilter.senderAllowed("mBank", "MBANK"))
        assertFalse(SmsFilter.senderAllowed("+48600123456", "600123457"))
        assertFalse(SmsFilter.senderAllowed("12345", "12345678"))
    }

    @Test fun parsesKeywords() {
        assertEquals(listOf("kod", "pin", "2fa"), SmsFilter.parseKeywords(" Kod ;PIN,\n,2fa "))
        assertEquals(12, defaults.size)
    }

    @Test fun detectsOtpAtWordStart() {
        assertTrue(SmsFilter.looksLikeOtp("Twój KOD weryfikacyjny: 123456", defaults))
        assertTrue(SmsFilter.looksLikeOtp("Your verification code is 1234", defaults))
        assertTrue(SmsFilter.looksLikeOtp("Hasło jednorazowe: 9911", defaults))
        assertTrue(SmsFilter.looksLikeOtp("(2FA) 555 111", defaults))
        assertFalse(SmsFilter.looksLikeOtp("Kupiłem zakodowany plik", defaults))
        assertFalse(SmsFilter.looksLikeOtp("Do zobaczenia jutro o 10", defaults))
        assertFalse(SmsFilter.looksLikeOtp("Kod 1234", emptyList()))
    }
}
