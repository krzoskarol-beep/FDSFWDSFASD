package pl.gpsnazadanie.app

import android.Manifest
import android.location.Location
import android.os.Build
import android.os.ParcelFileDescriptor
import android.os.PowerManager
import android.os.SystemClock
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.google.android.gms.location.LocationServices
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.tasks.await
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import mockwebserver3.RecordedRequest
import okhttp3.OkHttpClient
import okhttp3.tls.HandshakeCertificates
import okhttp3.tls.HeldCertificate
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.concurrent.thread

/**
 * Pełna ścieżka po pushu przy wyłączonym (zablokowanym) ekranie, na emulatorze z Google Play Services:
 * PushHandler → usługa pierwszoplanowa albo tryb awaryjny → ack → pozycja → location na serwer HTTPS.
 * Pozycję podaje tryb mock lokalizacji (Fused Location Provider), push jest podawany bezpośrednio
 * do PushHandler (prawdziwego pusha FCM test nie wyśle).
 */
@RunWith(AndroidJUnit4::class)
class LockedScreenLocationTest {

    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val context = instrumentation.targetContext
    private val fused by lazy { LocationServices.getFusedLocationProviderClient(context) }
    private lateinit var server: MockWebServer

    private fun shell(command: String): String =
        ParcelFileDescriptor.AutoCloseInputStream(instrumentation.uiAutomation.executeShellCommand(command))
            .bufferedReader().use { it.readText() }

    @Before
    fun setUp() {
        val pkg = context.packageName
        buildList {
            add(Manifest.permission.ACCESS_FINE_LOCATION)
            add(Manifest.permission.ACCESS_COARSE_LOCATION)
            add(Manifest.permission.ACCESS_BACKGROUND_LOCATION)
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) add(Manifest.permission.POST_NOTIFICATIONS)
        }.forEach { instrumentation.uiAutomation.grantRuntimePermission(pkg, it) }
        shell("appops set $pkg android:mock_location allow")
        shell("cmd location set-location-enabled true")

        val cert = HeldCertificate.Builder().addSubjectAlternativeName("localhost").build()
        server = MockWebServer()
        server.useHttps(HandshakeCertificates.Builder().heldCertificate(cert).build().sslSocketFactory())
        repeat(5) { server.enqueue(MockResponse.Builder().code(200).body("""{"ok":true}""").build()) }
        server.start()
        val trust = HandshakeCertificates.Builder().addTrustedCertificate(cert.certificate).build()
        BotClient.clientOverride = OkHttpClient.Builder()
            .sslSocketFactory(trust.sslSocketFactory(), trust.trustManager)
            .build()

        Settings.get(context).apply {
            botUrl = server.url("/hook").toString().replace("127.0.0.1", "localhost")
            secret = SECRET
        }
        EventLog.clear(context)
        runBlocking { fused.setMockMode(true).await() }
    }

    @After
    fun tearDown() {
        runCatching { runBlocking { fused.setMockMode(false).await() } }
        BotClient.clientOverride = null
        server.close()
        shell("input keyevent KEYCODE_WAKEUP")
        shell("appops set ${context.packageName} android:mock_location default")
    }

    private fun mockLocation() = Location("fused").apply {
        latitude = LAT
        longitude = LON
        accuracy = 4f
        time = System.currentTimeMillis()
        elapsedRealtimeNanos = SystemClock.elapsedRealtimeNanos()
    }

    /** Dziennik aplikacji w komunikacie błędu: od razu widać, na którym kroku się zatrzymało. */
    private fun diagnostics() = "\nDziennik aplikacji:\n" +
        EventLog.entries.value.reversed().joinToString("\n") { (if (it.isError) "E " else "I ") + it.text }

    @Test
    fun pozycjaPrzychodziPrzyZablokowanymEkranie() {
        val power = context.getSystemService(PowerManager::class.java)
        shell("input keyevent KEYCODE_SLEEP")
        val until = SystemClock.elapsedRealtime() + 5_000
        while (power.isInteractive && SystemClock.elapsedRealtime() < until) SystemClock.sleep(100)
        assertFalse("ekran powinien być wyłączony", power.isInteractive)

        // Świeże pozycje co 0,5 s, jak z prawdziwego GPS.
        val feeding = AtomicBoolean(true)
        val feeder = thread {
            while (feeding.get()) {
                runCatching { fused.setMockLocation(mockLocation()) }
                SystemClock.sleep(500)
            }
        }
        try {
            PushHandler.handle(
                context,
                mapOf("cmd" to "get_location", "secret" to SECRET, "request_id" to REQUEST_ID),
                highPriority = true,
                downgraded = false,
            )

            var location: RecordedRequest? = null
            val messages = mutableListOf<JSONObject>()
            val deadline = SystemClock.elapsedRealtime() + 50_000
            while (location == null && SystemClock.elapsedRealtime() < deadline) {
                val request = server.takeRequest(2, TimeUnit.SECONDS) ?: continue
                val json = JSONObject(request.body!!.utf8())
                messages += json
                if (json.optString("type") == "location") location = request
            }
            assertNotNull("brak wiadomości location w 50 s; odebrane: $messages${diagnostics()}", location)
            assertFalse("ekran włączył się w trakcie", power.isInteractive)

            // Kontrakt: ack (odebrano push) przychodzi przed raportem z pozycją.
            val ack = messages.first()
            assertEquals("pierwsza wiadomość powinna być ack: $messages${diagnostics()}", "ack", ack.getString("type"))
            assertEquals(REQUEST_ID, ack.getString("request_id"))

            val json = JSONObject(location!!.body!!.utf8())
            assertEquals("Bearer $SECRET", location.headers["Authorization"])
            assertEquals("application/json", location.headers["Content-Type"])
            assertEquals(REQUEST_ID, json.getString("request_id"))
            assertEquals("ok: ${json}${diagnostics()}", "ok", json.getString("status"))
            assertEquals(LAT, json.getDouble("lat"), 1e-6)
            assertEquals(LON, json.getDouble("lon"), 1e-6)
        } finally {
            feeding.set(false)
            feeder.join(2_000)
        }
    }

    companion object {
        private const val SECRET = "klucz-testowy-emulator"
        private const val REQUEST_ID = "emu-1"
        private const val LAT = 52.2296756
        private const val LON = 21.0122287
    }
}
