package pl.gpsnazadanie.app.ui

import android.content.ActivityNotFoundException
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.Settings as AndroidSettings
import android.util.Base64
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.core.net.toUri
import pl.gpsnazadanie.app.EventLog
import java.security.SecureRandom

/** Kolory statusów (czytelne w jasnym i ciemnym motywie). */
internal val OkGreen = Color(0xFF1E8E3E)
internal val WarnOrange = Color(0xFFB26A00)
internal val ErrorRed = Color(0xFFC62828)

@Composable
internal fun SectionCard(title: String, content: @Composable () -> Unit) {
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
            Spacer(Modifier.height(2.dp))
            content()
        }
    }
}

@Composable
internal fun Hint(text: String, modifier: Modifier = Modifier) {
    Text(
        text,
        style = MaterialTheme.typography.bodySmall,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
        modifier = modifier,
    )
}

// ------------------------------------------------------------------------------ akcje systemowe

internal fun copyToClipboard(context: Context, label: String, text: String) {
    context.getSystemService(ClipboardManager::class.java)?.setPrimaryClip(ClipData.newPlainText(label, text))
}

/** Uruchamia ekran systemowy; zwraca false, gdy telefon go nie ma. */
internal fun tryStart(context: Context, intent: Intent): Boolean = try {
    context.startActivity(intent)
    true
} catch (e: ActivityNotFoundException) {
    false
} catch (e: SecurityException) {
    false
}

internal fun openAppSettings(context: Context) {
    tryStart(
        context,
        Intent(AndroidSettings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", context.packageName, null)),
    )
}

internal fun openNotificationSettings(context: Context) {
    val intent = Intent(AndroidSettings.ACTION_APP_NOTIFICATION_SETTINGS)
        .putExtra(AndroidSettings.EXTRA_APP_PACKAGE, context.packageName)
    if (!tryStart(context, intent)) openAppSettings(context)
}

internal fun openLocationSourceSettings(context: Context) {
    if (!tryStart(context, Intent(AndroidSettings.ACTION_LOCATION_SOURCE_SETTINGS))) openAppSettings(context)
}

internal fun openUrl(context: Context, url: String) {
    if (!tryStart(context, Intent(Intent.ACTION_VIEW, url.toUri()))) {
        EventLog.error(context, "Brak przeglądarki do otwarcia $url")
    }
}

/** Losowy klucz: 32 bajty z SecureRandom, base64 bez znaków specjalnych w URL. */
internal fun randomSecret(): String {
    val bytes = ByteArray(32).also { SecureRandom().nextBytes(it) }
    return Base64.encodeToString(bytes, Base64.URL_SAFE or Base64.NO_PADDING or Base64.NO_WRAP)
}
