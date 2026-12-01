package pl.gpsnazadanie.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.launch
import pl.gpsnazadanie.app.ui.AppTheme
import pl.gpsnazadanie.app.ui.BackgroundDisclosureScreen
import pl.gpsnazadanie.app.ui.MainScreen

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            AppTheme {
                // Dwa ekrany: główny i wyjaśnienie przed prośbą o lokalizację w tle.
                var showDisclosure by rememberSaveable { mutableStateOf(false) }
                if (showDisclosure) {
                    BackgroundDisclosureScreen(onClose = { showDisclosure = false })
                } else {
                    MainScreen(onOpenBackgroundDisclosure = { showDisclosure = true })
                }
            }
        }
        // Przy starcie: aktualny token FCM i rejestracja u bota (wiadomość "register").
        if (savedInstanceState == null) {
            lifecycleScope.launch { Registration.refreshAndRegister(applicationContext) }
        }
    }
}
