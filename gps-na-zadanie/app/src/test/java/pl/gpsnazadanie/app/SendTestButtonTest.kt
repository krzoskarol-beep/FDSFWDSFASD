package pl.gpsnazadanie.app

import android.content.Context
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.createEmptyComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.test.core.app.ActivityScenario
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import okhttp3.OkHttpClient
import okhttp3.tls.HandshakeCertificates
import okhttp3.tls.HeldCertificate
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config

/** Przycisk „Wyślij test” wysyła location ze "stale":true i pokazuje kod HTTP albo czytelny błąd. */
@RunWith(AndroidJUnit4::class)
@Config(sdk = [34], application = TestApp::class)
class SendTestButtonTest {

    @get:Rule val compose = createEmptyComposeRule()
    private lateinit var server: MockWebServer
    private val context: Context = ApplicationProvider.getApplicationContext()

    @Before
    fun setUp() {
        val cert = HeldCertificate.Builder().addSubjectAlternativeName("localhost").build()
        server = MockWebServer()
        server.useHttps(HandshakeCertificates.Builder().heldCertificate(cert).build().sslSocketFactory())
        server.start()
        val trust = HandshakeCertificates.Builder().addTrustedCertificate(cert.certificate).build()
        BotClient.clientOverride = OkHttpClient.Builder()
            .sslSocketFactory(trust.sslSocketFactory(), trust.trustManager)
            .build()
        Settings.get(context).apply {
            // Zapis jak z ekranu: spacje i końcowy „/” są obcinane.
            botUrl = "  " + server.url("/hook/").toString().replace("127.0.0.1", "localhost") + "  "
            secret = "sekret-testowy"
        }
    }

    @After
    fun tearDown() {
        BotClient.clientOverride = null
        server.close()
    }

    private fun clickAndWaitFor(expected: String) {
        ActivityScenario.launch(MainActivity::class.java).use {
            compose.onNodeWithText("Wyślij test").performScrollTo().performClick()
            compose.waitUntil(10_000) {
                compose.onAllNodes(hasTestTag("test_result") and hasText(expected, substring = true)).fetchSemanticsNodes().isNotEmpty()
            }
            compose.onNodeWithTag("test_result").performScrollTo()
        }
    }

    @Test
    fun pokazujeKod200() {
        server.enqueue(MockResponse.Builder().code(200).body("""{"ok":true}""").build())
        clickAndWaitFor("HTTP 200 – OK")

        val recorded = server.takeRequest()
        assertEquals("/hook", recorded.url.encodedPath) // dokładnie zapisany URL, nic nie dopisane
        assertEquals("Bearer sekret-testowy", recorded.headers["Authorization"])
        // Dziennik pokazuje pełny adres POST (bez klucza).
        val saved = Settings.get(context).botUrl
        assertEquals(true, EventLog.entries.value.any { it.text.contains("POST $saved") && !it.text.contains("sekret-testowy") })
        val json = JSONObject(recorded.body!!.utf8())
        assertEquals("location", json.getString("type"))
        assertEquals(true, json.getBoolean("stale"))
    }

    @Test
    fun pokazujeCzytelnyBlad() {
        server.enqueue(MockResponse.Builder().code(401).build())
        clickAndWaitFor("HTTP 401 – serwer odrzucił klucz")
    }
}
