package pl.gpsnazadanie.app

import android.app.Application
import android.os.PowerManager
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertTextEquals
import androidx.compose.ui.test.junit4.createEmptyComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performScrollTo
import androidx.lifecycle.Lifecycle
import androidx.test.core.app.ActivityScenario
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config

/**
 * Po wyłączeniu optymalizacji baterii (użytkownik wraca z okna systemowego) status zmienia się
 * na OK bez restartu aplikacji: ekran odświeża stan przy każdym powrocie (onResume).
 */
@RunWith(AndroidJUnit4::class)
@Config(sdk = [34], application = TestApp::class)
class BatteryStatusTest {

    @get:Rule val compose = createEmptyComposeRule()

    @Test
    fun statusZmieniaSieNaOkPoPowrocieZUstawien() {
        val app: Application = ApplicationProvider.getApplicationContext()
        val power = shadowOf(app.getSystemService(PowerManager::class.java))
        power.setIgnoringBatteryOptimizations(app.packageName, false)

        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            compose.onNodeWithTag("status_battery").performScrollTo().assertTextEquals("brak")
            compose.onNodeWithTag("fix_battery").performScrollTo().assertIsDisplayed()
            compose.onNodeWithTag("vendor_tips").performScrollTo().assertIsDisplayed()

            // Okno systemowe „Zezwolić na działanie w tle bez ograniczeń?” → Zezwól → powrót.
            scenario.moveToState(Lifecycle.State.STARTED)
            power.setIgnoringBatteryOptimizations(app.packageName, true)
            scenario.moveToState(Lifecycle.State.RESUMED)

            compose.onNodeWithTag("status_battery").performScrollTo().assertTextEquals("OK")
        }
    }
}
