package pl.gpsnazadanie.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.launch
import pl.gpsnazadanie.app.ui.AppTheme
import pl.gpsnazadanie.app.ui.MainScreen

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent { AppTheme { MainScreen() } }
        // Przy starcie: aktualny token FCM i rejestracja u bota (wiadomość "register").
        if (savedInstanceState == null) {
            lifecycleScope.launch { Registration.refreshAndRegister(applicationContext) }
        }
    }
}
