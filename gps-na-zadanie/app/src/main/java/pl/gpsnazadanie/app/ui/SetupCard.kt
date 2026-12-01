package pl.gpsnazadanie.app.ui

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.content.Context
import android.content.ContextWrapper
import android.content.Intent
import android.os.Build
import android.provider.Settings as AndroidSettings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.core.content.edit
import androidx.core.net.toUri
import pl.gpsnazadanie.app.BatteryTips
import pl.gpsnazadanie.app.ItemState
import pl.gpsnazadanie.app.PermissionSnapshot
import pl.gpsnazadanie.app.SetupItem
import pl.gpsnazadanie.app.SetupStatus

/**
 * Konfiguracja w kolejności wymaganej przez Androida:
 * etap 1 – dokładna lokalizacja i powiadomienia (zwykłe okna systemowe),
 * etap 2 – „Zezwalaj zawsze” (osobny ekran z wyjaśnieniem, potem ustawienia systemowe),
 * na koniec ustawienia telefonu potrzebne do działania w tle.
 */
@Composable
internal fun SetupCard(
    snapshot: PermissionSnapshot,
    refresh: () -> Unit,
    onOpenBackgroundDisclosure: () -> Unit,
) {
    val context = LocalContext.current
    val stage1Launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions(),
    ) { refresh() }
    val notificationLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission(),
    ) { refresh() }

    val items = SetupStatus.items(snapshot).associateBy { it.id }
    val overall = SetupStatus.overall(snapshot)

    SectionCard("Konfiguracja") {
        Text(
            "Gotowość: " + SetupStatus.summary(snapshot),
            color = stateColor(overall),
            fontWeight = FontWeight.Bold,
            modifier = Modifier.testTag("setup_summary"),
        )

        Hint("Etap 1: dokładna lokalizacja i powiadomienia")
        SetupRow(items.getValue(SetupStatus.FINE)) {
            val stage1 = buildList {
                add(Manifest.permission.ACCESS_FINE_LOCATION)
                add(Manifest.permission.ACCESS_COARSE_LOCATION)
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) add(Manifest.permission.POST_NOTIFICATIONS)
            }
            if (permanentlyDenied(context, Manifest.permission.ACCESS_FINE_LOCATION)) {
                openAppSettings(context)
            } else {
                markAsked(context, Manifest.permission.ACCESS_FINE_LOCATION)
                stage1Launcher.launch(stage1.toTypedArray())
            }
        }
        SetupRow(items.getValue(SetupStatus.NOTIFICATIONS)) {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
                !permanentlyDenied(context, Manifest.permission.POST_NOTIFICATIONS)
            ) {
                markAsked(context, Manifest.permission.POST_NOTIFICATIONS)
                notificationLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
            } else {
                // Android < 13 nie ma okna zgody: powiadomienia włącza się w ustawieniach.
                openNotificationSettings(context)
            }
        }

        Hint("Etap 2: lokalizacja w tle (push przychodzi, gdy aplikacja jest zamknięta)")
        SetupRow(
            items.getValue(SetupStatus.BACKGROUND),
            fixEnabled = snapshot.anyLocation,
            disabledHint = "Najpierw etap 1.",
            onFix = onOpenBackgroundDisclosure,
        )

        Hint("Telefon")
        SetupRow(items.getValue(SetupStatus.BATTERY)) { requestIgnoreBatteryOptimizations(context) }
        VendorTips()
        SetupRow(items.getValue(SetupStatus.GPS)) { openLocationSourceSettings(context) }
    }
}

@Composable
internal fun stateColor(state: ItemState) = when (state) {
    ItemState.OK -> OkGreen
    ItemState.PARTIAL -> WarnOrange
    ItemState.MISSING -> ErrorRed
}

internal fun stateLabel(state: ItemState) = when (state) {
    ItemState.OK -> "OK"
    ItemState.PARTIAL -> "częściowo"
    ItemState.MISSING -> "brak"
}

@Composable
private fun SetupRow(
    item: SetupItem,
    fixEnabled: Boolean = true,
    disabledHint: String? = null,
    onFix: () -> Unit,
) {
    Column {
        Row(modifier = Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Text(item.title, modifier = Modifier.weight(1f), style = MaterialTheme.typography.bodyLarge)
            Text(
                stateLabel(item.state),
                color = stateColor(item.state),
                fontWeight = FontWeight.Bold,
                modifier = Modifier.testTag("status_${item.id}"),
            )
        }
        if (item.state != ItemState.OK) {
            item.missing?.let { Hint(it) }
            OutlinedButton(
                enabled = fixEnabled,
                onClick = onFix,
                modifier = Modifier.testTag("fix_${item.id}"),
            ) { Text("Napraw") }
            if (!fixEnabled && disabledHint != null) Hint(disabledHint)
        }
    }
}

// ------------------------------------------------------------------------------ pomocnicze

/**
 * Systemowe okno „Zezwolić na działanie w tle bez ograniczeń?”; gdy telefon go nie ma
 * albo odmawia — ustawienia aplikacji.
 */
@SuppressLint("BatteryLife") // jedynym zadaniem aplikacji jest reakcja na push w tle (instalacja z APK)
internal fun requestIgnoreBatteryOptimizations(context: Context) {
    val direct = Intent(
        AndroidSettings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS,
        "package:${context.packageName}".toUri(),
    )
    if (!tryStart(context, direct)) openAppSettings(context)
}

private const val UI_PREFS = "ui_state"

private fun markAsked(context: Context, permission: String) =
    context.getSharedPreferences(UI_PREFS, Context.MODE_PRIVATE).edit { putBoolean("asked_$permission", true) }

/**
 * Odmowa „na stałe”: już pytaliśmy, a system nie pokaże okna ponownie
 * (shouldShowRequestPermissionRationale == false). Wtedy zostają tylko ustawienia aplikacji.
 */
private fun permanentlyDenied(context: Context, permission: String): Boolean {
    val asked = context.getSharedPreferences(UI_PREFS, Context.MODE_PRIVATE).getBoolean("asked_$permission", false)
    val activity = context.findActivity() ?: return false
    return asked && !activity.shouldShowRequestPermissionRationale(permission)
}

internal tailrec fun Context.findActivity(): Activity? = when (this) {
    is Activity -> this
    is ContextWrapper -> baseContext.findActivity()
    else -> null
}

/** Dodatkowe kroki u producentów, którzy usypiają aplikacje mimo wyłączonej optymalizacji. */
@Composable
private fun VendorTips() {
    val context = LocalContext.current
    Column(modifier = Modifier.testTag("vendor_tips")) {
        BatteryTips.forManufacturer(Build.MANUFACTURER).forEach { tip ->
            Text(
                tip.maker + if (tip.forThisPhone) " (Twój telefon)" else "",
                style = MaterialTheme.typography.labelLarge,
                fontWeight = FontWeight.Bold,
            )
            Hint(tip.text)
        }
        TextButton(onClick = { openUrl(context, BatteryTips.dontKillMyAppUrl(Build.MANUFACTURER)) }) {
            Text("Inne telefony: dontkillmyapp.com")
        }
    }
}
