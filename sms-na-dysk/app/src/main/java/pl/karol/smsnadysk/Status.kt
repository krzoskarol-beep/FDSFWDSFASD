package pl.karol.smsnadysk

import android.content.Context
import androidx.core.content.edit
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** Ostatni status pokazywany na ekranie (bez sekretów, zwykłe SharedPreferences). */
object Status {
    private const val FILE = "status"

    fun set(context: Context, text: String) {
        val ts = SimpleDateFormat("dd.MM.yyyy HH:mm:ss", Locale.getDefault()).format(Date())
        context.getSharedPreferences(FILE, Context.MODE_PRIVATE).edit { putString("last", "$ts\n$text") }
    }

    fun get(context: Context): String? =
        context.getSharedPreferences(FILE, Context.MODE_PRIVATE).getString("last", null)
}
