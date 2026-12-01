package pl.gpsnazadanie.app

import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.SystemClock
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.work.ListenableWorker
import androidx.work.WorkManager
import androidx.work.testing.TestListenableWorkerBuilder
import androidx.work.workDataOf
import androidx.work.testing.WorkManagerTestInitHelper
import kotlinx.coroutines.runBlocking
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import okhttp3.OkHttpClient
import okhttp3.tls.HandshakeCertificates
import okhttp3.tls.HeldCertificate
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.shadows.ShadowNetworkCapabilities
import java.util.concurrent.TimeUnit

/** Po zweryfikowanym pushu: najpierw ack, potem location; bez sieci obie wiadomości czekają w kolejce. */
@RunWith(AndroidJUnit4::class)
@Config(sdk = [34], application = TestApp::class)
class AckFlowTest {

    private val context: Context = ApplicationProvider.getApplicationContext()
    private lateinit var server: MockWebServer

    @Before
    fun setUp() {
        WorkManagerTestInitHelper.initializeTestWorkManager(context)
        val cert = HeldCertificate.Builder().addSubjectAlternativeName("localhost").build()
        server = MockWebServer()
        server.useHttps(HandshakeCertificates.Builder().heldCertificate(cert).build().sslSocketFactory())
        server.start()
        val trust = HandshakeCertificates.Builder().addTrustedCertificate(cert.certificate).build()
        BotClient.clientOverride = OkHttpClient.Builder()
            .sslSocketFactory(trust.sslSocketFactory(), trust.trustManager)
            .build()
        Settings.get(context).apply {
            botUrl = server.url("/hook").toString().replace("127.0.0.1", "localhost")
            secret = "s"
        }
    }

    @After
    fun tearDown() {
        BotClient.clientOverride = null
        server.close()
    }

    private fun setInternet(available: Boolean) {
        val cm = context.getSystemService(ConnectivityManager::class.java)
        val caps = if (available) {
            ShadowNetworkCapabilities.newInstance().also {
                shadowOf(it).addCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
            }
        } else {
            null
        }
        shadowOf(cm).setNetworkCapabilities(cm.activeNetwork, caps)
    }

    @Test
    fun ackPrzedLocationZBledemUprawnien() = runBlocking {
        setInternet(true)
        repeat(2) { server.enqueue(MockResponse.Builder().code(200).body("""{"ok":true}""").build()) }
        val receivedAt = 1_796_120_130_123L

        LocationTask(context).run("req-9", Origin.PUSH, SystemClock.elapsedRealtime() + 30_000, receivedAt)

        val firstRequest = server.takeRequest(5, TimeUnit.SECONDS)!!
        assertEquals("/hook", firstRequest.url.encodedPath)
        val first = JSONObject(firstRequest.body!!.utf8())
        assertEquals("ack", first.getString("type"))
        assertEquals("req-9", first.getString("request_id"))
        assertEquals("2026-12-01T10:15:30.123Z", first.getString("received_at"))

        val secondRequest = server.takeRequest(5, TimeUnit.SECONDS)!!
        assertEquals("/hook", secondRequest.url.encodedPath)
        val second = JSONObject(secondRequest.body!!.utf8())
        assertEquals("location", second.getString("type"))
        assertEquals("error", second.getString("status"))
        assertEquals("brak uprawnienia do lokalizacji", second.getString("error"))
        // Błąd trafia też do dziennika na ekranie.
        assertEquals(true, EventLog.entries.value.any { it.isError && it.text.contains("brak uprawnienia do lokalizacji") })
    }

    @Test
    fun testZPrzyciskuNieWysylaAck() = runBlocking {
        setInternet(true)
        server.enqueue(MockResponse.Builder().code(200).build())
        LocationTask(context).run("test-1", Origin.TEST, SystemClock.elapsedRealtime() + 30_000)
        val only = JSONObject(server.takeRequest(5, TimeUnit.SECONDS)!!.body!!.utf8())
        assertEquals("location", only.getString("type"))
        assertNull(server.takeRequest(300, TimeUnit.MILLISECONDS))
    }

    @Test
    fun registerZKolejkiIdzieNaDokladnyUrl() = runBlocking {
        server.enqueue(MockResponse.Builder().code(200).body("""{"ok":true}""").build())
        val worker = TestListenableWorkerBuilder<UploadWorker>(context)
            .setInputData(
                workDataOf(
                    UploadWorker.KEY_BODY to Messages.register("dev", "tok").toString(),
                    UploadWorker.KEY_CREATED to System.currentTimeMillis(),
                ),
            )
            .build()
        assertEquals(ListenableWorker.Result.success(), worker.doWork())
        val recorded = server.takeRequest(5, TimeUnit.SECONDS)!!
        assertEquals("/hook", recorded.url.encodedPath)
        assertEquals("register", JSONObject(recorded.body!!.utf8()).getString("type"))
    }

    @Test
    fun bezSieciObieWiadomosciCzekajaWKolejce() = runBlocking {
        setInternet(false)
        LocationTask(context).run("req-10", Origin.PUSH, SystemClock.elapsedRealtime() + 30_000)
        assertNull(server.takeRequest(300, TimeUnit.MILLISECONDS))
        val queued = WorkManager.getInstance(context).getWorkInfosByTag("upload").get()
        assertEquals(2, queued.size) // ack i location, czekają na sieć
    }
}
