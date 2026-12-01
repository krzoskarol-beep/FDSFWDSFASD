package pl.gpsnazadanie.app

import android.content.Context

/**
 * Aplikacja do testów Robolectric: w Robolectric nie ma Android Keystore, więc zamiast
 * EncryptedSharedPreferences używamy zwykłych SharedPreferences.
 */
class TestApp : App() {
    override fun onCreate() {
        Settings.prefsFactory = { it.getSharedPreferences("test_settings", Context.MODE_PRIVATE) }
        Settings.resetForTests()
        super.onCreate()
    }
}
