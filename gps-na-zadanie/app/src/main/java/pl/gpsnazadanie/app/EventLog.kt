package pl.gpsnazadanie.app

import android.content.Context
import android.util.Log
import androidx.core.content.edit
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

/**
 * Prosty lokalny dziennik ostatnich 20 zdarzeń, widoczny na ekranie.
 * Zapisywany w zwykłych SharedPreferences (nie ma w nim klucza ani tokenu).
 */
object EventLog {
    const val MAX_ENTRIES = 20
    private const val TAG = "GpsNaZadanie"
    private const val FILE = "event_log"
    private const val KEY = "entries"

    data class Entry(val timeMs: Long, val text: String, val isError: Boolean = false)

    private val state = MutableStateFlow<List<Entry>>(emptyList())
    val entries: StateFlow<List<Entry>> = state.asStateFlow()
    @Volatile private var loaded = false

    fun init(context: Context) {
        if (loaded) return
        synchronized(this) {
            if (loaded) return
            val raw = prefs(context).getString(KEY, "") ?: ""
            state.value = decode(raw)
            loaded = true
        }
    }

    fun add(context: Context, text: String) = append(context, text, isError = false)

    /** Błąd: na ekranie wyróżniony kolorem. */
    fun error(context: Context, text: String) = append(context, text, isError = true)

    private fun append(context: Context, text: String, isError: Boolean) {
        if (isError) Log.w(TAG, text) else Log.i(TAG, text) // też w: adb logcat -s GpsNaZadanie
        init(context)
        synchronized(this) {
            val updated = prepend(state.value, Entry(System.currentTimeMillis(), text, isError))
            prefs(context).edit { putString(KEY, encode(updated)) }
            state.value = updated
        }
    }

    fun clear(context: Context) {
        synchronized(this) {
            prefs(context).edit { remove(KEY) }
            state.value = emptyList()
        }
    }

    private fun prefs(context: Context) =
        context.applicationContext.getSharedPreferences(FILE, Context.MODE_PRIVATE)

    // ---------------------------------------------------------------- czysta logika (testy JVM)

    /** Nowe zdarzenie na górę, najstarsze wypadają po przekroczeniu limitu. */
    internal fun prepend(list: List<Entry>, entry: Entry): List<Entry> =
        (listOf(entry) + list).take(MAX_ENTRIES)

    /** Format zapisu: jedna linia na zdarzenie, „czas<TAB>E|I<TAB>tekst”. */
    internal fun encode(list: List<Entry>): String =
        list.joinToString("\n") {
            "${it.timeMs}\t${if (it.isError) "E" else "I"}\t" + it.text.replace('\n', ' ').replace('\t', ' ')
        }

    internal fun decode(raw: String): List<Entry> =
        raw.lineSequence()
            .mapNotNull { line ->
                val parts = line.split('\t', limit = 3)
                if (parts.size != 3 || parts[1] !in setOf("E", "I")) return@mapNotNull null
                val time = parts[0].toLongOrNull() ?: return@mapNotNull null
                Entry(time, parts[2], parts[1] == "E")
            }
            .take(MAX_ENTRIES)
            .toList()
}
