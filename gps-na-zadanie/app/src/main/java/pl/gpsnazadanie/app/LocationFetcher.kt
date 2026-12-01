package pl.gpsnazadanie.app

import android.annotation.SuppressLint
import android.content.Context
import android.location.Location
import android.os.SystemClock
import com.google.android.gms.location.CurrentLocationRequest
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.Priority
import com.google.android.gms.tasks.CancellationTokenSource
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.tasks.await
import kotlinx.coroutines.withTimeoutOrNull

/** Jednorazowy pomiar pozycji przez Fused Location Provider (bez ciągłego śledzenia). */
class LocationFetcher(context: Context) {

    sealed interface Result {
        data class Fix(val location: Location, val stale: Boolean) : Result
        data class Failure(val message: String) : Result
    }

    private val client = LocationServices.getFusedLocationProviderClient(context)

    /**
     * 1. getCurrentLocation(PRIORITY_HIGH_ACCURACY) z limitem [timeoutMs] — świeży pomiar.
     * 2. Zapas: lastLocation, jeśli młodsza niż 5 min (oznaczona jako stale).
     * Uprawnienia sprawdza wcześniej [LocationTask].
     */
    @SuppressLint("MissingPermission")
    @OptIn(ExperimentalCoroutinesApi::class) // await(cts): anulowanie korutyny przerywa pomiar
    suspend fun fetch(timeoutMs: Long = CURRENT_TIMEOUT_MS): Result {
        val cts = CancellationTokenSource()
        val request = CurrentLocationRequest.Builder()
            .setPriority(Priority.PRIORITY_HIGH_ACCURACY)
            .setDurationMillis(timeoutMs)
            .setMaxUpdateAgeMillis(0) // tylko nowy pomiar; starsze obsługuje ścieżka zapasowa
            .build()
        val fresh = try {
            withTimeoutOrNull(timeoutMs) { client.getCurrentLocation(request, cts.token).await(cts) }
        } catch (e: CancellationException) {
            cts.cancel()
            throw e
        } catch (e: Exception) {
            null
        }
        if (fresh != null) return Result.Fix(fresh, stale = false)

        val last = lastKnown()
        if (last != null && Freshness.isUsableLastLocation(ageMs(last))) {
            return Result.Fix(last, stale = true)
        }
        return Result.Failure(
            "timeout: brak pomiaru GPS w ${timeoutMs / 1000} s i brak pozycji młodszej niż 5 min",
        )
    }

    /** Ostatnia znana pozycja bez uruchamiania GPS (null, gdy jej nie ma). */
    @SuppressLint("MissingPermission")
    suspend fun lastKnown(): Location? = try {
        withTimeoutOrNull(LAST_TIMEOUT_MS) { client.lastLocation.await() }
    } catch (e: CancellationException) {
        throw e
    } catch (e: Exception) {
        null
    }

    companion object {
        const val CURRENT_TIMEOUT_MS = 20_000L
        private const val LAST_TIMEOUT_MS = 3_000L

        /** Wiek pomiaru liczony zegarem od startu telefonu (odporny na zmianę godziny). */
        fun ageMs(location: Location): Long =
            (SystemClock.elapsedRealtimeNanos() - location.elapsedRealtimeNanos) / 1_000_000
    }
}
