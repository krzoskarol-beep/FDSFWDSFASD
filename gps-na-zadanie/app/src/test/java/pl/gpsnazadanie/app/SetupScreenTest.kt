package pl.gpsnazadanie.app

import android.Manifest
import android.app.Application
import android.location.LocationManager
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.assertTextEquals
import androidx.compose.ui.test.junit4.createEmptyComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.test.core.app.ActivityScenario
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import pl.gpsnazadanie.app.ui.DISCLOSURE_MAIN

/** Statusy konfiguracji („OK / częściowo / brak” + „Napraw”) i ekran wyjaśnienia lokalizacji w tle. */
@RunWith(AndroidJUnit4::class)
@Config(sdk = [34], application = TestApp::class)
class SetupScreenTest {

    @get:Rule val compose = createEmptyComposeRule()
    private val app: Application = ApplicationProvider.getApplicationContext()

    @Test
    fun bezUprawnienBrakINaprawa() {
        ActivityScenario.launch(MainActivity::class.java).use {
            compose.onNodeWithTag("status_fine").assertTextEquals("brak")
            compose.onNodeWithTag("fix_fine").performScrollTo().assertIsDisplayed()
            // Etap 2 dopiero po etapie 1.
            compose.onNodeWithTag("fix_background").performScrollTo().assertIsNotEnabled()
        }
    }

    @Test
    fun przyblizonaLokalizacjaToCzesciowo() {
        shadowOf(app).grantPermissions(Manifest.permission.ACCESS_COARSE_LOCATION)
        ActivityScenario.launch(MainActivity::class.java).use {
            compose.onNodeWithTag("status_fine").assertTextEquals("częściowo")
            compose.onNodeWithText("włączona tylko lokalizacja przybliżona — włącz „Dokładna lokalizacja”").assertIsDisplayed()
        }
    }

    @Test
    fun etap2PokazujeEkranWyjasnieniaPrzedProsba() {
        shadowOf(app).grantPermissions(
            Manifest.permission.ACCESS_FINE_LOCATION,
            Manifest.permission.ACCESS_COARSE_LOCATION,
        )
        ActivityScenario.launch(MainActivity::class.java).use {
            compose.onNodeWithTag("fix_background").performScrollTo().performClick()
            compose.onNodeWithTag("background_disclosure").assertIsDisplayed()
            compose.onNodeWithTag("disclosure_main").assertTextEquals(DISCLOSURE_MAIN)
            // Elementy wymagane przez zasady Google Play (prominent disclosure): dane, kiedy, dokąd, jak cofnąć.
            for (heading in listOf("Jakie dane", "Kiedy", "Dokąd", "Jak cofnąć zgodę")) {
                compose.onNodeWithText(heading).performScrollTo().assertIsDisplayed()
            }
            compose.onNodeWithText("dokładna pozycja", substring = true).assertExists()
            compose.onNodeWithText("wyłącznie na adres bota", substring = true).assertExists()
            compose.onNodeWithText("Przejdź do ustawień").performScrollTo().assertIsDisplayed()
            compose.onNodeWithText("Nie teraz").performScrollTo().performClick()
            compose.onNodeWithTag("setup_summary").assertIsDisplayed()
        }
    }

    @Test
    fun wszystkoGotoweToOk() {
        shadowOf(app).grantPermissions(
            Manifest.permission.ACCESS_FINE_LOCATION,
            Manifest.permission.ACCESS_COARSE_LOCATION,
            Manifest.permission.ACCESS_BACKGROUND_LOCATION,
            Manifest.permission.POST_NOTIFICATIONS,
        )
        shadowOf(app.getSystemService(android.os.PowerManager::class.java))
            .setIgnoringBatteryOptimizations(app.packageName, true)
        shadowOf(app.getSystemService(LocationManager::class.java)).setLocationEnabled(true)
        ActivityScenario.launch(MainActivity::class.java).use {
            compose.onNodeWithTag("setup_summary").assertTextEquals("Gotowość: OK – wszystko gotowe")
        }
    }

    @Test
    fun trescUjawnieniaSpelniaZasadyPlay() {
        // Dane, cel i „nawet gdy aplikacja jest zamknięta lub nieużywana” w jednym zdaniu.
        assertTrue(DISCLOSURE_MAIN.contains("zbiera dane o lokalizacji"))
        assertTrue(DISCLOSURE_MAIN.contains("nawet gdy aplikacja jest zamknięta lub nieużywana"))
    }
}
