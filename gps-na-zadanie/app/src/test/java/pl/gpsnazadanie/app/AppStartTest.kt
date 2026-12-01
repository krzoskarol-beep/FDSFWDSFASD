package pl.gpsnazadanie.app

import android.content.Context
import androidx.compose.ui.test.junit4.createEmptyComposeRule
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.performScrollTo
import androidx.test.core.app.ActivityScenario
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.google.firebase.FirebaseApp
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config

/**
 * Ekran główny startuje bez crasha z konfiguracją Firebase i bez niej.
 * Bez google-services.json musi pokazać „Brak konfiguracji Firebase – zobacz README”.
 */
@RunWith(AndroidJUnit4::class)
@Config(sdk = [34], application = TestApp::class)
class AppStartTest {

    @get:Rule val compose = createEmptyComposeRule()

    @Test
    fun ekranStartujeIPokazujeStanFirebase() {
        val context: Context = ApplicationProvider.getApplicationContext()
        ActivityScenario.launch(MainActivity::class.java).use {
            compose.waitForIdle()
            val firebaseReady = FirebaseApp.getApps(context).isNotEmpty()
            if (firebaseReady) {
                // Build z google-services.json: komunikatu o braku konfiguracji nie ma.
                assertEquals(0, compose.onAllNodesWithTag("firebase_missing").fetchSemanticsNodes().size)
            } else {
                compose.onNodeWithTag("firebase_missing").performScrollTo().assertIsDisplayed()
            }
        }
    }
}
