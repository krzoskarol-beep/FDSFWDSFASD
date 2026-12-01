package pl.gpsnazadanie.app

import kotlinx.coroutines.flow.MutableStateFlow

/** Wspólny stan obserwowany przez ekran (token może przyjść w tle z PushService). */
object AppState {
    val fcmToken = MutableStateFlow("")
}

/** Skąd przyszło żądanie lokalizacji. */
enum class Origin { PUSH, TEST }
