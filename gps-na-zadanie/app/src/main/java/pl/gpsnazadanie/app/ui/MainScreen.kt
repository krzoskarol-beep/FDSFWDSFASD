package pl.gpsnazadanie.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.input.TextObfuscationMode
import androidx.compose.foundation.text.input.rememberTextFieldState
import androidx.compose.foundation.text.input.setTextAndPlaceCursorAtEnd
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedSecureTextField
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import kotlinx.coroutines.launch
import pl.gpsnazadanie.app.AppState
import pl.gpsnazadanie.app.ConnectionTest
import pl.gpsnazadanie.app.EventLog
import pl.gpsnazadanie.app.LocationService
import pl.gpsnazadanie.app.Origin
import pl.gpsnazadanie.app.PermissionSnapshot
import pl.gpsnazadanie.app.Permissions
import pl.gpsnazadanie.app.Registration
import pl.gpsnazadanie.app.Settings
import pl.gpsnazadanie.app.UrlRules
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter

@Composable
fun MainScreen(onOpenBackgroundDisclosure: () -> Unit) {
    val context = LocalContext.current
    var snapshot by remember { mutableStateOf(Permissions.snapshot(context)) }
    // Po powrocie z ustawień systemowych (uprawnienia, bateria, GPS) statusy odświeżają się same.
    LifecycleResumeEffect(Unit) {
        snapshot = Permissions.snapshot(context)
        onPauseOrDispose { }
    }

    Surface(modifier = Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
        Column(
            modifier = Modifier
                .safeDrawingPadding()
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text("GPS na żądanie", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
            Text(
                "Pozycja jest pobierana tylko na polecenie bota (push), nigdy w sposób ciągły. " +
                    "Każde pobranie pokazuje powiadomienie.",
                style = MaterialTheme.typography.bodyMedium,
            )
            SetupCard(snapshot, refresh = { snapshot = Permissions.snapshot(context) }, onOpenBackgroundDisclosure)
            TokenCard()
            SettingsCard()
            TestCard(snapshot)
            LogCard()
        }
    }
}

// ------------------------------------------------------------------------------ token FCM

@Composable
private fun TokenCard() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val firebaseReady = remember { Registration.isFirebaseConfigured(context) }
    val token by AppState.fcmToken.collectAsStateWithLifecycle()

    LaunchedEffect(Unit) {
        if (AppState.fcmToken.value.isEmpty()) AppState.fcmToken.value = Settings.get(context).fcmToken
    }

    SectionCard("Token FCM") {
        if (!firebaseReady) {
            Text(
                "Brak konfiguracji Firebase – zobacz README",
                color = MaterialTheme.colorScheme.error,
                modifier = Modifier.testTag("firebase_missing"),
            )
            Hint("Bez pliku app/google-services.json aplikacja nie odbiera pushy („Wyślij test” działa).")
        }
        SelectionContainer {
            Text(
                token.ifEmpty { "— brak tokenu —" },
                fontFamily = FontFamily.Monospace,
                fontSize = 12.sp,
            )
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(enabled = token.isNotEmpty(), onClick = { copyToClipboard(context, "Token FCM", token) }) {
                Text("Kopiuj")
            }
            OutlinedButton(enabled = firebaseReady, onClick = {
                scope.launch { Registration.refreshAndRegister(context) }
            }) { Text("Odśwież") }
            OutlinedButton(enabled = token.isNotEmpty(), onClick = { Registration.enqueue(context, token) }) {
                Text("Rejestruj")
            }
        }
        Hint("Token jest wysyłany do bota (wiadomość register) przy starcie aplikacji i przy każdej zmianie.")
    }
}

// ------------------------------------------------------------------------------ ustawienia bota

@Composable
private fun SettingsCard() {
    val context = LocalContext.current
    val settings = remember { Settings.get(context) }
    var url by remember { mutableStateOf(settings.botUrl) }
    val secret = rememberTextFieldState(settings.secret)
    var showSecret by remember { mutableStateOf(false) }
    var message by remember { mutableStateOf<String?>(null) }
    val urlError = if (url.isEmpty()) null else UrlRules.validateBotUrl(url)

    SectionCard("Bot") {
        OutlinedTextField(
            value = url,
            onValueChange = { url = it; message = null },
            label = { Text("URL bota (https://…)") },
            singleLine = true,
            isError = urlError != null,
            supportingText = urlError?.let { { Text(it) } },
            modifier = Modifier.fillMaxWidth(),
        )
        OutlinedSecureTextField(
            state = secret,
            label = { Text("Sekretny klucz") },
            textObfuscationMode = if (showSecret) TextObfuscationMode.Visible else TextObfuscationMode.RevealLastTyped,
            modifier = Modifier.fillMaxWidth(),
        )
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            TextButton(onClick = { showSecret = !showSecret }) { Text(if (showSecret) "Ukryj" else "Pokaż") }
            TextButton(onClick = {
                secret.setTextAndPlaceCursorAtEnd(randomSecret())
                showSecret = true
                message = null
            }) { Text("Generuj") }
            TextButton(enabled = secret.text.isNotEmpty(), onClick = { copyToClipboard(context, "Klucz", secret.text.toString()) }) {
                Text("Kopiuj")
            }
        }
        Button(onClick = {
            val key = secret.text.toString()
            val error = UrlRules.validateBotUrl(url) ?: if (key.isBlank()) "Podaj klucz" else null
            if (error != null) {
                message = error
            } else {
                settings.botUrl = url
                url = settings.botUrl // pokaż postać zapisaną (bez spacji i końcowego „/”)
                settings.secret = key
                message = "Zapisano (zaszyfrowane)"
                EventLog.add(context, "Zapisano ustawienia bota")
                Registration.enqueue(context, settings.fcmToken)
            }
        }) { Text("Zapisz") }
        message?.let { Hint(it) }
        Hint("Wszystkie wiadomości (ack, location, register) idą dokładnie na ten adres, bez dopisywania ścieżek ani końcowego „/”.")
        Hint("device_id: ${settings.deviceId}")
    }
}

// ------------------------------------------------------------------------------ test

@Composable
private fun TestCard(snapshot: PermissionSnapshot) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var sending by remember { mutableStateOf(false) }
    var result by remember { mutableStateOf<String?>(null) }

    SectionCard("Test") {
        Button(
            enabled = !sending,
            modifier = Modifier.fillMaxWidth(),
            onClick = {
                sending = true
                result = null
                scope.launch {
                    result = ConnectionTest.send(context)
                    sending = false
                }
            },
        ) { Text(if (sending) "Wysyłam…" else "Wyślij test") }
        result?.let {
            Text(
                it,
                fontWeight = FontWeight.Bold,
                color = if (it.startsWith("HTTP 2")) OkGreen else MaterialTheme.colorScheme.error,
                modifier = Modifier.testTag("test_result"),
            )
        }
        Hint("Sprawdza połączenie z botem: wysyła ostatnią znaną pozycję ze \"stale\":true i pokazuje kod HTTP.")

        OutlinedButton(
            enabled = snapshot.anyLocation,
            modifier = Modifier.fillMaxWidth(),
            onClick = {
                val requestId = "test-" + System.currentTimeMillis()
                if (!Settings.get(context).isConfigured) {
                    EventLog.error(context, "Test: najpierw zapisz URL bota i klucz")
                } else if (!LocationService.start(context, requestId, Origin.TEST)) {
                    EventLog.error(context, "Test: nie udało się uruchomić usługi")
                }
            },
        ) { Text("Test – wyślij lokalizację teraz") }
        Hint("Pełna ścieżka jak po pushu: pobiera GPS i wysyła raport. Wynik w dzienniku poniżej.")
    }
}

// ------------------------------------------------------------------------------ dziennik

@Composable
private fun LogCard() {
    val context = LocalContext.current
    val entries by EventLog.entries.collectAsStateWithLifecycle()
    val format = remember { DateTimeFormatter.ofPattern("dd.MM HH:mm:ss").withZone(ZoneId.systemDefault()) }

    SectionCard("Dziennik (ostatnie ${EventLog.MAX_ENTRIES})") {
        if (entries.isEmpty()) Hint("Brak zdarzeń.")
        entries.forEachIndexed { i, e ->
            if (i > 0) HorizontalDivider()
            Row(modifier = Modifier.padding(vertical = 2.dp)) {
                Text(
                    format.format(Instant.ofEpochMilli(e.timeMs)),
                    fontFamily = FontFamily.Monospace,
                    fontSize = 12.sp,
                    modifier = Modifier.width(112.dp),
                )
                Text(
                    e.text,
                    style = MaterialTheme.typography.bodySmall,
                    color = if (e.isError) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurface,
                    fontWeight = if (e.isError) FontWeight.Bold else FontWeight.Normal,
                )
            }
        }
        if (entries.isNotEmpty()) TextButton(onClick = { EventLog.clear(context) }) { Text("Wyczyść") }
    }
}
