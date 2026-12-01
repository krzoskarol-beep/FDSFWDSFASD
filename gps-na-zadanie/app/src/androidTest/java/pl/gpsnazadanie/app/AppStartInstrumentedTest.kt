package pl.gpsnazadanie.app

import androidx.lifecycle.Lifecycle
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith

/** Aplikacja startuje na prawdziwym Androidzie (z konfiguracją Firebase albo bez niej). */
@RunWith(AndroidJUnit4::class)
class AppStartInstrumentedTest {
    @Test
    fun ekranGlownyStartuje() {
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            assertEquals(Lifecycle.State.RESUMED, scenario.state)
        }
    }
}
