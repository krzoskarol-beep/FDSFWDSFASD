package pl.gpsnazadanie.app

import android.Manifest
import android.app.Application
import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import androidx.test.core.app.ActivityScenario
import androidx.test.core.app.ApplicationProvider
import org.junit.After
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.io.File

/**
 * Zrzuty ekranu do przeglądu wyglądu (nic nie sprawdzają automatycznie).
 * ./gradlew testDebugUnitTest -Pscreenshots --tests '*ScreenshotTest*'  → PNG w screenshots/
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = "pl-rPL-w411dp-h2400dp-xxhdpi")
class ScreenshotTest {

    private val context: Context = ApplicationProvider.getApplicationContext()

    @Before
    fun setUp() {
        // W Robolectric nie ma Android Keystore: zwykłe SharedPreferences zamiast szyfrowanych.
        Settings.prefsFactory = { it.getSharedPreferences("test_settings", Context.MODE_PRIVATE) }
        Settings.resetForTests()
    }

    @After
    fun tearDown() = Settings.resetForTests()

    private fun shoot(name: String) {
        ActivityScenario.launch(MainActivity::class.java).use { s ->
            Shadows.shadowOf(android.os.Looper.getMainLooper()).idle()
            s.onActivity { a ->
                val root = a.window.decorView
                val bitmap = Bitmap.createBitmap(root.width, root.height, Bitmap.Config.ARGB_8888)
                root.draw(Canvas(bitmap))
                val dir = File(System.getProperty("screenshots.dir", "screenshots")).apply { mkdirs() }
                File(dir, "$name.png").outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
            }
        }
    }

    @Test
    fun pierwszeUruchomienie() = shoot("1-pierwsze-uruchomienie")

    @Test
    fun skonfigurowana() {
        Shadows.shadowOf(context as Application).grantPermissions(
            Manifest.permission.ACCESS_FINE_LOCATION,
            Manifest.permission.ACCESS_COARSE_LOCATION,
            Manifest.permission.ACCESS_BACKGROUND_LOCATION,
            Manifest.permission.POST_NOTIFICATIONS,
        )
        Settings.get(context).apply {
            botUrl = "https://bot.example.com/location"
            secret = "przykladowy-klucz"
            fcmToken = "dXk3r9…przykładowy-token-FCM…Q2b1"
        }
        AppState.fcmToken.value = ""
        EventLog.clear(context)
        EventLog.add(context, "Zapisano ustawienia bota")
        EventLog.add(context, "[test-1] Pozycja: 52.22968, 21.01223 ±8 m")
        EventLog.add(context, "[test-1] Wysłano do bota ✓ (ok)")
        shoot("2-skonfigurowana")
    }
}
