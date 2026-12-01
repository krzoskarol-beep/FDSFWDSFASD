package pl.gpsnazadanie.app

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.location.LocationManager
import android.os.Build
import android.os.PowerManager
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import androidx.core.location.LocationManagerCompat

/** Odczyt stanu uprawnień i ustawień potrzebnych do działania w tle. */
object Permissions {

    private fun granted(context: Context, permission: String) =
        ContextCompat.checkSelfPermission(context, permission) == PackageManager.PERMISSION_GRANTED

    fun hasFine(context: Context) = granted(context, Manifest.permission.ACCESS_FINE_LOCATION)

    fun hasLocation(context: Context) =
        hasFine(context) || granted(context, Manifest.permission.ACCESS_COARSE_LOCATION)

    /** „Zezwalaj zawsze”. Na Androidzie 8–9 nie ma osobnego uprawnienia: wystarcza zwykłe. */
    fun hasBackgroundLocation(context: Context): Boolean =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            granted(context, Manifest.permission.ACCESS_BACKGROUND_LOCATION)
        } else {
            hasLocation(context)
        }

    fun hasNotifications(context: Context): Boolean =
        NotificationManagerCompat.from(context).areNotificationsEnabled()

    fun isIgnoringBatteryOptimizations(context: Context): Boolean =
        context.getSystemService(PowerManager::class.java)
            ?.isIgnoringBatteryOptimizations(context.packageName) == true

    fun snapshot(context: Context) = PermissionSnapshot(
        fineLocation = hasFine(context),
        anyLocation = hasLocation(context),
        backgroundLocation = hasBackgroundLocation(context),
        notifications = hasNotifications(context),
        batteryUnrestricted = isIgnoringBatteryOptimizations(context),
        locationEnabled = isLocationEnabled(context),
    )

    fun isLocationEnabled(context: Context): Boolean {
        val lm = context.getSystemService(LocationManager::class.java) ?: return false
        return LocationManagerCompat.isLocationEnabled(lm)
    }
}
