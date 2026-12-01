package pl.gpsnazadanie.app

/** Migawka uprawnień i ustawień telefonu (odczyt: [Permissions.snapshot]). */
data class PermissionSnapshot(
    val fineLocation: Boolean,
    val anyLocation: Boolean,
    val backgroundLocation: Boolean,
    val notifications: Boolean,
    val batteryUnrestricted: Boolean,
    val locationEnabled: Boolean,
)

enum class ItemState { OK, PARTIAL, MISSING }

/** Jeden wiersz konfiguracji na ekranie: stan i (gdy nie OK) czego brakuje. */
data class SetupItem(val id: String, val title: String, val state: ItemState, val missing: String?)

/**
 * Ocena gotowości aplikacji. Czysta logika (testy JVM).
 * Kolejność wierszy odpowiada kolejności konfiguracji: etap 1, etap 2, działanie w tle.
 */
object SetupStatus {
    const val FINE = "fine"
    const val NOTIFICATIONS = "notifications"
    const val BACKGROUND = "background"
    const val BATTERY = "battery"
    const val GPS = "gps"

    fun items(s: PermissionSnapshot): List<SetupItem> = listOf(
        SetupItem(
            FINE, "Dokładna lokalizacja",
            when {
                s.fineLocation -> ItemState.OK
                s.anyLocation -> ItemState.PARTIAL
                else -> ItemState.MISSING
            },
            when {
                s.fineLocation -> null
                s.anyLocation -> "włączona tylko lokalizacja przybliżona — włącz „Dokładna lokalizacja”"
                else -> "brak zgody na lokalizację"
            },
        ),
        item(NOTIFICATIONS, "Powiadomienia", s.notifications, "brak zgody na powiadomienia"),
        item(BACKGROUND, "Lokalizacja „Zezwalaj zawsze”", s.backgroundLocation, "brak zgody na lokalizację w tle"),
        item(BATTERY, "Bez optymalizacji baterii", s.batteryUnrestricted, "optymalizacja baterii jest włączona"),
        item(GPS, "Lokalizacja włączona w telefonie", s.locationEnabled, "lokalizacja w telefonie jest wyłączona"),
    )

    private fun item(id: String, title: String, ok: Boolean, missing: String) =
        SetupItem(id, title, if (ok) ItemState.OK else ItemState.MISSING, if (ok) null else missing)

    /** Stan ogólny: OK, gdy wszystko gotowe; brak, gdy nie ma żadnej zgody na lokalizację. */
    fun overall(s: PermissionSnapshot): ItemState {
        val all = items(s)
        return when {
            all.all { it.state == ItemState.OK } -> ItemState.OK
            !s.anyLocation -> ItemState.MISSING
            else -> ItemState.PARTIAL
        }
    }

    /** Podsumowanie wymieniające dokładnie, czego brakuje. */
    fun summary(s: PermissionSnapshot): String {
        val missing = items(s).mapNotNull { it.missing }
        return when (overall(s)) {
            ItemState.OK -> "OK – wszystko gotowe"
            ItemState.PARTIAL -> "częściowo – brakuje: " + missing.joinToString("; ")
            ItemState.MISSING -> "brak – brakuje: " + missing.joinToString("; ")
        }
    }
}
