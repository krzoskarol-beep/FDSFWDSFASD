package pl.gpsnazadanie.app.ui

import android.Manifest
import android.annotation.SuppressLint
import android.content.ActivityNotFoundException
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.Settings as AndroidSettings
import android.util.Base64
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.Checkbox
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
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.foundation.text.input.TextObfuscationMode
import androidx.compose.foundation.text.input.rememberTextFieldState
import androidx.compose.foundation.text.input.setTextAndPlaceCursorAtEnd
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.net.toUri
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.google.firebase.FirebaseApp
import com.google.firebase.messaging.FirebaseMessaging
import kotlinx.coroutines.tasks.await
import pl.gpsnazadanie.app.AppState
import pl.gpsnazadanie.app.EventLog
import pl.gpsnazadanie.app.LocationService
import pl.gpsnazadanie.app.Origin
import pl.gpsnazadanie.app.Permissions
import pl.gpsnazadanie.app.Settings
import pl.gpsnazadanie.app.UploadWorker
import pl.gpsnazadanie.app.UrlRules
import java.security.SecureRandom
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter

/** Migawka uprawnień, odświeżana po każdym powrocie do aplikacji. */
private data class PermState(
    val fine: Boolean,
    val location: Boolean,
    val background: Boolean,
    val notifications: Boolean,
    val battery: Boolean,
    val gpsOn: Boolean,
) {
    companion object {
        fun read(c: Context) = PermState(
            fine = Permissions.hasFine(c),
            location = Permissions.hasLocation(c),
            background = Permissions.hasBackgroundLocation(c),
            notifications = Permissions.hasNotifications(c),
            battery = Permissions.isIgnoringBatteryOptimizations(c),
            gpsOn = Permissions.isLocationEnabled(c),
        )
    }
}

@Composable
fun MainScreen() {
    val context = LocalContext.current
    var perms by remember { mutableStateOf(PermState.read(context)) }
    LifecycleResumeEffect(Unit) {
        perms = PermState.read(context)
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
            PermissionsCard(perms) { perms = PermState.read(context) }
            TokenCard()
            SettingsCard()
            TestCard(perms)
            LogCard()
        }
    }
}

// ------------------------------------------------------------------------------ uprawnienia

@Composable
private fun PermissionsCard(perms: PermState, refresh: () -> Unit) {
    val context = LocalContext.current
    var showBackgroundInfo by remember { mutableStateOf(false) }

    val foregroundLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions(),
    ) { refresh() }
    val backgroundLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission(),
    ) { ok ->
        refresh()
        // Gdy system nie pokazał niczego (np. wcześniej odmówiono), prowadzimy do ustawień aplikacji.
        if (!ok) openAppSettings(context)
    }
    val notificationLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission(),
    ) { refresh() }

    SectionCard("Uprawnienia (po kolei)") {
        StatusRow(
            "1. Lokalizacja „podczas używania”",
            when {
                perms.fine -> Status.OK
                perms.location -> Status.WARN
                else -> Status.MISSING
            },
            if (perms.location && !perms.fine) "tylko przybliżona — włącz „Dokładna”" else null,
        )
        if (!perms.fine) {
            Button(onClick = {
                foregroundLauncher.launch(
                    arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION),
                )
            }) { Text("Zezwól na dokładną lokalizację") }
        }

        StatusRow("2. Lokalizacja „Zezwalaj zawsze”", if (perms.background) Status.OK else Status.MISSING)
        if (!perms.background) {
            Button(enabled = perms.location, onClick = { showBackgroundInfo = true }) {
                Text("Ustaw „Zezwalaj zawsze”")
            }
            if (!perms.location) Hint("Najpierw krok 1.")
        }

        StatusRow("3. Powiadomienia", if (perms.notifications) Status.OK else Status.MISSING)
        if (!perms.notifications) {
            Button(enabled = perms.location, onClick = {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                    notificationLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
                } else {
                    openAppSettings(context)
                }
            }) { Text("Zezwól na powiadomienia") }
        }

        StatusRow(
            "4. Bez optymalizacji baterii",
            if (perms.battery) Status.OK else Status.WARN,
            if (perms.battery) null else "zalecane: bez tego część telefonów usypia aplikację",
        )
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            if (!perms.battery) {
                OutlinedButton(onClick = { requestIgnoreBatteryOptimizations(context) }) { Text("Wyłącz optymalizację") }
            }
            TextButton(onClick = { openUrl(context, dontKillMyAppUrl()) }) { Text("dontkillmyapp.com") }
        }

        StatusRow("Lokalizacja w telefonie", if (perms.gpsOn) Status.OK else Status.MISSING, if (perms.gpsOn) null else "włącz GPS w szybkich ustawieniach")
        TextButton(onClick = { openAppSettings(context) }) { Text("Otwórz ustawienia aplikacji") }
    }

    if (showBackgroundInfo) {
        AlertDialog(
            onDismissRequest = { showBackgroundInfo = false },
            title = { Text("Lokalizacja zawsze") },
            text = {
                Text(
                    "Push od bota przychodzi, gdy aplikacja jest zamknięta. Android pozwala wtedy pobrać " +
                        "pozycję tylko z uprawnieniem „Zezwalaj zawsze”.\n\nNa następnym ekranie wybierz " +
                        "„Zezwalaj zawsze” i zostaw włączoną „Dokładną lokalizację”. Aplikacja i tak pobiera " +
                        "pozycję wyłącznie na żądanie.",
                )
            },
            confirmButton = {
                TextButton(onClick = {
                    showBackgroundInfo = false
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                        // Android 11+ zamiast okna otwiera od razu stronę ustawień lokalizacji aplikacji.
                        backgroundLauncher.launch(Manifest.permission.ACCESS_BACKGROUND_LOCATION)
                    } else {
                        refresh()
                    }
                }) { Text("Dalej") }
            },
            dismissButton = { TextButton(onClick = { showBackgroundInfo = false }) { Text("Anuluj") } },
        )
    }
}

private enum class Status(val label: String, val color: Color) {
    OK("✓ tak", Color(0xFF1E8E3E)),
    WARN("! uwaga", Color(0xFFB26A00)),
    MISSING("✗ nie", Color(0xFFC62828)),
}

@Composable
private fun StatusRow(title: String, status: Status, note: String? = null) {
    Column {
        Row(modifier = Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Text(title, modifier = Modifier.weight(1f), style = MaterialTheme.typography.bodyLarge)
            Text(status.label, color = status.color, fontWeight = FontWeight.Bold)
        }
        if (note != null) Hint(note)
    }
}

// ------------------------------------------------------------------------------ token FCM

@Composable
private fun TokenCard() {
    val context = LocalContext.current
    val firebaseReady = remember { FirebaseApp.getApps(context).isNotEmpty() }
    val token by AppState.fcmToken.collectAsStateWithLifecycle()
    var refreshKey by remember { mutableIntStateOf(0) }

    LaunchedEffect(refreshKey) {
        if (AppState.fcmToken.value.isEmpty()) AppState.fcmToken.value = Settings.get(context).fcmToken
        if (!firebaseReady) return@LaunchedEffect
        try {
            // Klasyczny token FCM (wyjaśnienie w PushService.onNewToken).
            @Suppress("DEPRECATION")
            val fresh = FirebaseMessaging.getInstance().token.await()
            if (fresh != Settings.get(context).fcmToken) Settings.get(context).fcmToken = fresh
            AppState.fcmToken.value = fresh
        } catch (e: Exception) {
            EventLog.add(context, "Nie udało się pobrać tokenu FCM: ${e.message}")
        }
    }

    SectionCard("Token FCM") {
        if (!firebaseReady) {
            Text(
                "Brak konfiguracji Firebase – zobacz README",
                color = MaterialTheme.colorScheme.error,
                modifier = Modifier.testTag("firebase_missing"),
            )
            Hint("Bez pliku app/google-services.json aplikacja nie odbiera pushy (przycisk testowy działa).")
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
            OutlinedButton(enabled = firebaseReady, onClick = { refreshKey++ }) { Text("Odśwież") }
            OutlinedButton(enabled = token.isNotEmpty(), onClick = { UploadWorker.enqueueRegister(context, token) }) {
                Text("Rejestruj")
            }
        }
    }
}

// ------------------------------------------------------------------------------ ustawienia bota

@Composable
private fun SettingsCard() {
    val context = LocalContext.current
    val settings = remember { Settings.get(context) }
    var url by remember { mutableStateOf(settings.botUrl) }
    val secret = rememberTextFieldState(settings.secret)
    var register by remember { mutableStateOf(settings.registerToken) }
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
        Row(verticalAlignment = Alignment.CenterVertically) {
            Checkbox(checked = register, onCheckedChange = { register = it })
            Text("Wysyłaj token FCM na /register przy zmianie")
        }
        Button(onClick = {
            val key = secret.text.toString()
            val error = UrlRules.validateBotUrl(url) ?: if (key.isBlank()) "Podaj klucz" else null
            if (error != null) {
                message = error
            } else {
                val changed = settings.botUrl != url.trim() || settings.secret != key.trim()
                settings.botUrl = url
                settings.secret = key
                settings.registerToken = register
                message = "Zapisano (zaszyfrowane)"
                EventLog.add(context, "Zapisano ustawienia bota")
                if (register && changed && settings.fcmToken.isNotEmpty()) {
                    UploadWorker.enqueueRegister(context, settings.fcmToken)
                }
            }
        }) { Text("Zapisz") }
        message?.let { Hint(it) }
        Hint("device_id: ${settings.deviceId}")
    }
}

// ------------------------------------------------------------------------------ test

@Composable
private fun TestCard(perms: PermState) {
    val context = LocalContext.current
    SectionCard("Test") {
        Button(
            enabled = perms.location,
            modifier = Modifier.fillMaxWidth(),
            onClick = {
                val requestId = "test-" + System.currentTimeMillis()
                if (!Settings.get(context).isConfigured) {
                    EventLog.add(context, "Test: najpierw zapisz URL bota i klucz")
                } else if (!LocationService.start(context, requestId, Origin.TEST)) {
                    EventLog.add(context, "Test: nie udało się uruchomić usługi")
                }
            },
        ) { Text("Test – wyślij lokalizację teraz") }
        Hint("Wynik pojawi się w dzienniku poniżej (zwykle w kilka sekund).")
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
                Text(e.text, style = MaterialTheme.typography.bodySmall)
            }
        }
        if (entries.isNotEmpty()) TextButton(onClick = { EventLog.clear(context) }) { Text("Wyczyść") }
    }
}

// ------------------------------------------------------------------------------ elementy wspólne

@Composable
private fun SectionCard(title: String, content: @Composable () -> Unit) {
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
            Spacer(Modifier.height(2.dp))
            content()
        }
    }
}

@Composable
private fun Hint(text: String) {
    Text(text, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
}

// ------------------------------------------------------------------------------ akcje systemowe

private fun copyToClipboard(context: Context, label: String, text: String) {
    context.getSystemService(ClipboardManager::class.java)?.setPrimaryClip(ClipData.newPlainText(label, text))
}

private fun openAppSettings(context: Context) {
    context.startActivity(
        Intent(AndroidSettings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", context.packageName, null)),
    )
}

/**
 * Systemowe okno „Zezwolić na działanie w tle bez ograniczeń?”. Aplikacja tego potrzebuje,
 * bo jej jedynym zadaniem jest reagowanie na push w tle (instalacja spoza Google Play).
 */
@SuppressLint("BatteryLife")
private fun requestIgnoreBatteryOptimizations(context: Context) {
    val direct = Intent(
        AndroidSettings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS,
        "package:${context.packageName}".toUri(),
    )
    try {
        context.startActivity(direct)
    } catch (e: ActivityNotFoundException) {
        context.startActivity(Intent(AndroidSettings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS))
    }
}

private fun openUrl(context: Context, url: String) {
    try {
        context.startActivity(Intent(Intent.ACTION_VIEW, url.toUri()))
    } catch (e: ActivityNotFoundException) {
        EventLog.add(context, "Brak przeglądarki do otwarcia $url")
    }
}

/** Strona z instrukcją dla producenta telefonu, jeśli dontkillmyapp.com ją ma. */
private fun dontKillMyAppUrl(): String {
    val known = setOf(
        "samsung", "xiaomi", "huawei", "honor", "oneplus", "oppo", "vivo", "realme",
        "sony", "google", "motorola", "nokia", "asus", "lenovo", "meizu",
    )
    val maker = Build.MANUFACTURER.lowercase()
    return if (maker in known) "https://dontkillmyapp.com/$maker" else "https://dontkillmyapp.com/"
}

/** Losowy klucz: 32 bajty z SecureRandom, base64 bez znaków specjalnych w URL. */
private fun randomSecret(): String {
    val bytes = ByteArray(32).also { SecureRandom().nextBytes(it) }
    return Base64.encodeToString(bytes, Base64.URL_SAFE or Base64.NO_PADDING or Base64.NO_WRAP)
}
