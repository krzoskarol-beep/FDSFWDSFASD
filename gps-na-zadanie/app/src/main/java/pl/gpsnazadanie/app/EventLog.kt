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

    data class Entry(val timeMs: Long, val text: String)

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

    fun add(context: Context, text: String) {
        Log.i(TAG, text) // widoczne też w: adb logcat -s GpsNaZadanie
        init(context)
        synchronized(this) {
            val updated = prepend(state.value, Entry(System.currentTimeMillis(), text))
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

    /** Format zapisu: jedna linia na zdarzenie, „czas<TAB>tekst”. */
    internal fun encode(list: List<Entry>): String =
        list.joinToString("\n") { "${it.timeMs}\t" + it.text.replace('\n', ' ').replace('\t', ' ') }

    internal fun decode(raw: String): List<Entry> =
        raw.lineSequence()
            .mapNotNull { line ->
                val tab = line.indexOf('\t')
                if (tab <= 0) return@mapNotNull null
                val time = line.substring(0, tab).toLongOrNull() ?: return@mapNotNull null
                Entry(time, line.substring(tab + 1))
            }
            .take(MAX_ENTRIES)
            .toList()
}
