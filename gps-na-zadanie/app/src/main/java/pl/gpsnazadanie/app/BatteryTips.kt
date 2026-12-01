package pl.gpsnazadanie.app

/**
 * Wskazówki dla nakładek producentów, które usypiają aplikacje mimo wyłączonej optymalizacji
 * baterii. Czysta logika (testy JVM): wskazówka dla producenta tego telefonu idzie na początek.
 */
object BatteryTips {

    data class Tip(val maker: String, val text: String, val forThisPhone: Boolean)

    private val SAMSUNG = "Samsung" to
        "Ustawienia → Bateria → Limity użycia w tle → „Aplikacje nigdy nieusypiane” → + → GPS na żądanie."
    private val XIAOMI = "Xiaomi / Redmi / POCO" to
        "Ustawienia → Aplikacje → Zarządzaj aplikacjami → GPS na żądanie: włącz „Autostart”, " +
        "a w „Oszczędzanie baterii” wybierz „Bez ograniczeń”."

    fun forManufacturer(manufacturer: String): List<Tip> {
        val m = manufacturer.lowercase()
        val samsung = Tip(SAMSUNG.first, SAMSUNG.second, m == "samsung")
        val xiaomi = Tip(XIAOMI.first, XIAOMI.second, m in setOf("xiaomi", "redmi", "poco"))
        return listOf(samsung, xiaomi).sortedByDescending { it.forThisPhone }
    }

    /** Strona dontkillmyapp.com dla producenta, jeśli ją ma; inaczej strona główna. */
    fun dontKillMyAppUrl(manufacturer: String): String {
        val known = setOf(
            "samsung", "xiaomi", "huawei", "honor", "oneplus", "oppo", "vivo", "realme",
            "sony", "google", "motorola", "nokia", "asus", "lenovo", "meizu",
        )
        val m = manufacturer.lowercase().let { if (it == "redmi" || it == "poco") "xiaomi" else it }
        return if (m in known) "https://dontkillmyapp.com/$m" else "https://dontkillmyapp.com/"
    }
}
