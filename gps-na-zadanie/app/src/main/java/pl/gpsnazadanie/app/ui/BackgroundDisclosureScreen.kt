package pl.gpsnazadanie.app.ui

import android.Manifest
import android.os.Build
import android.os.SystemClock
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

/**
 * Ujawnienie przed prośbą o lokalizację w tle (wymóg Google Play „prominent disclosure”):
 * osobny ekran w aplikacji, pokazywany ZANIM system zapyta o „Zezwalaj zawsze”.
 * Mówi, jakie dane są zbierane, że także gdy aplikacja jest zamknięta, po co i dokąd trafiają.
 */
@Composable
fun BackgroundDisclosureScreen(onClose: () -> Unit) {
    val context = LocalContext.current
    var requestedAt by remember { mutableLongStateOf(0L) }
    val launcher = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        // Gdy system odpowiedział od razu, nie pokazał żadnego ekranu (wcześniejsza odmowa):
        // zostają ustawienia aplikacji → Uprawnienia → Lokalizacja → „Zezwalaj zawsze”.
        if (!granted && SystemClock.elapsedRealtime() - requestedAt < 500) openAppSettings(context)
        onClose()
    }
    BackHandler(onBack = onClose)

    Surface(modifier = Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
        Column(
            modifier = Modifier
                .safeDrawingPadding()
                .verticalScroll(rememberScrollState())
                .padding(24.dp)
                .testTag("background_disclosure"),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            Text("Dostęp do lokalizacji w tle", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
            Text(
                DISCLOSURE_MAIN,
                style = MaterialTheme.typography.bodyLarge,
                fontWeight = FontWeight.SemiBold,
                modifier = Modifier.testTag("disclosure_main"),
            )
            DisclosurePoint("Jakie dane", "dokładna pozycja (szerokość i długość geograficzna, dokładność w metrach), czas pomiaru, poziom baterii i losowy identyfikator tej instalacji.")
            DisclosurePoint("Kiedy", "tylko po poleceniu od Twojego bota (push z poprawnym kluczem) albo po naciśnięciu przycisku testu. Aplikacja nie śledzi pozycji w sposób ciągły i nie zapisuje historii tras. Każde pobranie pokazuje powiadomienie „Pobieram lokalizację…”.")
            DisclosurePoint("Dokąd", "wyłącznie na adres bota wpisany w tej aplikacji, szyfrowanym połączeniem HTTPS. Dane nie są przekazywane nikomu innemu; aplikacja nie ma reklam ani analityki.")
            DisclosurePoint("Jak cofnąć zgodę", "Ustawienia → Aplikacje → GPS na żądanie → Uprawnienia → Lokalizacja.")
            Text(
                "Na następnym ekranie wybierz „Zezwalaj zawsze” i zostaw włączoną opcję „Używaj dokładnej lokalizacji”.",
                style = MaterialTheme.typography.bodyMedium,
            )
            Button(
                modifier = Modifier.fillMaxWidth().testTag("disclosure_continue"),
                onClick = {
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                        // Android 11+ zamiast okna otwiera od razu ustawienia lokalizacji tej aplikacji.
                        requestedAt = SystemClock.elapsedRealtime()
                        launcher.launch(Manifest.permission.ACCESS_BACKGROUND_LOCATION)
                    } else {
                        openAppSettings(context)
                        onClose()
                    }
                },
            ) { Text("Przejdź do ustawień") }
            TextButton(modifier = Modifier.fillMaxWidth(), onClick = onClose) { Text("Nie teraz") }
        }
    }
}

/** Zdanie wymagane przez zasady Google Play: dane + funkcja + „także gdy aplikacja jest zamknięta”. */
const val DISCLOSURE_MAIN =
    "GPS na żądanie zbiera dane o lokalizacji, aby na prośbę właściciela wysłać aktualną pozycję " +
        "telefonu na jego serwer, nawet gdy aplikacja jest zamknięta lub nieużywana."

@Composable
private fun DisclosurePoint(title: String, text: String) {
    Column {
        Text(title, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
        Text(text, style = MaterialTheme.typography.bodyMedium)
    }
}
