package pl.gpsnazadanie.app

import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.BatteryManager

/** Drobne odczyty stanu telefonu. */
object Device {

    /** Poziom baterii w procentach albo null, gdy system go nie podaje. */
    fun batteryPercent(context: Context): Int? {
        val bm = context.getSystemService(BatteryManager::class.java) ?: return null
        val v = bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
        return v.takeIf { it in 0..100 }
    }

    /** Czy aplikacja ma teraz sieć z dostępem do internetu. */
    fun hasInternet(context: Context): Boolean {
        val cm = context.getSystemService(ConnectivityManager::class.java) ?: return false
        val caps = cm.getNetworkCapabilities(cm.activeNetwork) ?: return false
        return caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
    }
}
