package pl.karol.smsnadysk

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.IOException

class DriveUploaderTest {

    private fun outcome(code: Int, body: String): String = try {
        "OK:" + DriveUploader.interpretResponse(code, body)
    } catch (e: PermanentUploadException) {
        "TRWALY"
    } catch (e: IOException) {
        "PONOW"
    }

    @Test fun successReturnsFileId() {
        assertEquals("OK:abc", outcome(200, """{"ok":true,"fileId":"abc"}"""))
        assertEquals("OK:abc", outcome(200, """{"ok":true,"fileId":"abc","duplikat":true}"""))
    }

    @Test fun okFalseIsPermanent() {
        assertEquals("TRWALY", outcome(200, """{"ok":false,"error":"Zły token."}"""))
    }

    @Test fun retryPrefixAndNonJsonAreTransient() {
        assertEquals("PONOW", outcome(200, "PONOW: Serwer zajęty, spróbuj ponownie."))
        assertEquals("PONOW", outcome(200, "<!DOCTYPE html><html>Błąd skryptu</html>"))
        assertEquals("PONOW", outcome(500, ""))
        assertEquals("PONOW", outcome(429, "Too many"))
    }

    @Test fun authErrorsArePermanent() {
        for (c in listOf(401, 403, 404)) assertEquals("TRWALY", outcome(c, ""))
    }

    @Test fun redirectsOnlyToGoogle() {
        val start = "https://script.google.com/macros/s/X/exec"
        assertEquals(
            "https://script.googleusercontent.com/macros/echo?x=1",
            DriveUploader.nextRedirect(start, "https://script.googleusercontent.com/macros/echo?x=1"),
        )
        for (bad in listOf("https://evil.example.com/", "http://script.googleusercontent.com/", "https://accounts.google.com/login")) {
            try {
                DriveUploader.nextRedirect(start, bad)
                throw AssertionError("powinno odrzucić: $bad")
            } catch (e: PermanentUploadException) { /* ok */ }
        }
    }

    @Test fun validatesScriptUrlAndFormatsTime() {
        assertTrue(Config.isValidScriptUrl(" https://script.google.com/macros/s/X/exec "))
        assertFalse(Config.isValidScriptUrl("http://script.google.com/macros/s/X/exec"))
        assertFalse(Config.isValidScriptUrl("https://script.google.com.evil.pl/"))
        assertEquals("2026-12-14T16:53:07.123Z", DriveUploader.isoUtc(1797267187123L))
    }
}
