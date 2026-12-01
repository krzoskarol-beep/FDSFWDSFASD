package pl.gpsnazadanie.app

import kotlinx.coroutines.runBlocking
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.OkHttpClient
import okhttp3.tls.HandshakeCertificates
import okhttp3.tls.HeldCertificate
import okio.Buffer
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/** Nagłówki i obsługa odpowiedzi zgodnie z kontraktem; serwer testowy działa po HTTPS. */
class BotClientTest {

    private lateinit var server: MockWebServer

    @Before
    fun setUp() {
        val cert = HeldCertificate.Builder().addSubjectAlternativeName("localhost").build()
        server = MockWebServer()
        server.useHttps(HandshakeCertificates.Builder().heldCertificate(cert).build().sslSocketFactory())
        server.start()
        val clientCerts = HandshakeCertificates.Builder().addTrustedCertificate(cert.certificate).build()
        BotClient.clientOverride = OkHttpClient.Builder()
            .sslSocketFactory(clientCerts.sslSocketFactory(), clientCerts.trustManager)
            .followRedirects(false)
            .build()
    }

    @After
    fun tearDown() {
        BotClient.clientOverride = null
        server.close()
    }

    private fun url() = server.url("/automations/webhook/abc").toString().replace("127.0.0.1", "localhost")

    @Test
    fun zapytanieMaNaglowkiZKontraktu() {
        val body = Messages.ack("dev-1", "req-1", 0L)
        val request = BotClient.buildRequest("https://bot.example.com/hook?x=1".toHttpUrl(), "sekret", body)
        assertEquals("POST", request.method)
        assertEquals("https://bot.example.com/hook?x=1", request.url.toString())
        assertEquals("Bearer sekret", request.header("Authorization"))
        assertEquals("application/json", request.body!!.contentType().toString())
        val buffer = Buffer().also { request.body!!.writeTo(it) }
        assertEquals(body.toString(), buffer.readUtf8())
    }

    @Test
    fun wysylkaNaTenSamAdresBezDoklejaniaSciezek() = runBlocking {
        server.enqueue(MockResponse.Builder().code(200).body("""{"ok":true}""").build())
        val target = url()
        val result = BotClient.post(target, "sekret", Messages.register("dev-1", "tok"))
        assertEquals(BotClient.SendResult.Ok(200), result)

        val recorded = server.takeRequest()
        assertEquals("POST", recorded.method)
        assertEquals("/automations/webhook/abc", recorded.url.encodedPath)
        assertEquals("Bearer sekret", recorded.headers["Authorization"])
        assertEquals("application/json", recorded.headers["Content-Type"])
        val json = JSONObject(recorded.body!!.utf8())
        assertEquals("register", json.getString("type"))
        assertEquals("tok", json.getString("fcm_token"))
    }

    @Test
    fun zapytanieIdzieDokladnieNaZapisanyUrl() {
        val saved = UrlRulesTest.WEBHOOK
        val request = BotClient.buildRequest(UrlRules.parse(saved)!!, "s", Messages.ack("d", "r", 0L))
        assertEquals(saved, request.url.toString())
    }

    @Test
    fun ackLocationIRegisterBezDopisanejSciezki() = runBlocking {
        val target = url()
        val bodies = listOf(
            Messages.ack("d", "r", 0L),
            LocationReport("d", "r", "ok", 0L, lat = 1.0, lon = 2.0).toJson(),
            Messages.register("d", "t"),
        )
        for (body in bodies) {
            server.enqueue(MockResponse.Builder().code(200).body("""{"ok":true}""").build())
            assertEquals(BotClient.SendResult.Ok(200), BotClient.post(target, "s", body))
            val recorded = server.takeRequest()
            // Ścieżka i całe żądanie dokładnie jak w zapisanym URL — bez /location, /register ani „/”.
            assertEquals(body.getString("type"), "/automations/webhook/abc", recorded.url.encodedPath)
            assertEquals(target, recorded.url.toString())
        }
    }

    @Test
    fun kodyBleduIOpisy() = runBlocking {
        server.enqueue(MockResponse.Builder().code(401).build())
        val r401 = BotClient.post(url(), "zly", Messages.ack("d", "r", 0L))
        assertEquals(BotClient.SendResult.HttpError(401, retryable = false), r401)
        assertEquals("HTTP 401 – serwer odrzucił klucz", BotClient.describe(r401))

        server.enqueue(MockResponse.Builder().code(503).build())
        val r503 = BotClient.post(url(), "s", Messages.ack("d", "r", 0L))
        assertEquals(BotClient.SendResult.HttpError(503, retryable = true), r503)

        assertEquals("HTTP 200 – OK", BotClient.describe(BotClient.SendResult.Ok(200)))
    }

    @Test
    fun brakSerweraToBladSieci() = runBlocking {
        val target = url()
        server.close()
        val r = BotClient.post(target, "s", Messages.ack("d", "r", 0L))
        assertTrue(r is BotClient.SendResult.NetworkError)
        assertTrue(BotClient.describe(r).startsWith("Błąd połączenia"))
    }

    @Test
    fun httpJestOdrzucanyBezLaczenia() = runBlocking {
        val r = BotClient.post("http://bot.example.com/hook", "s", Messages.ack("d", "r", 0L))
        assertTrue(r is BotClient.SendResult.ConfigError)
    }
}
