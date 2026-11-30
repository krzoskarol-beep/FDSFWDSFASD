package pl.glosnybudzik.alarm;

/**
 * Liczy potrząśnięcia telefonem z odczytów akcelerometru (m/s², z grawitacją). Bez Androida,
 * więc testuje go zwykły JUnit.
 *
 * <p>Potrząśnięcie to szarpnięcie mocniejsze niż {@link #THRESHOLD_G} (spokojnie leżący
 * telefon to 1 g), liczone najwyżej co {@link #MIN_GAP_MS}. Kto przestanie trząść na dłużej
 * niż {@link #IDLE_MS}, traci postęp krok po kroku: nie da się wyłączyć budzika paroma
 * leniwymi ruchami z przerwami na drzemkę.
 */
public final class ShakeMeter {

    static final float THRESHOLD_G = 1.8f;
    static final long MIN_GAP_MS = 150;
    static final long IDLE_MS = 2500;
    static final long DECAY_STEP_MS = 400;
    private static final float EARTH_G = 9.80665f;

    private final int target;
    private int count;
    private long lastShakeMs = Long.MIN_VALUE / 2;
    private long decayFromMs = Long.MIN_VALUE / 2;

    public ShakeMeter(int target) {
        this.target = Math.max(1, target);
    }

    /** Nowy odczyt. Zwraca {@code true}, gdy właśnie policzono potrząśnięcie. */
    public boolean onSample(long nowMs, float x, float y, float z) {
        decay(nowMs);
        if (done()) return false;
        double g = Math.sqrt((double) x * x + (double) y * y + (double) z * z) / EARTH_G;
        if (g < THRESHOLD_G || nowMs - lastShakeMs < MIN_GAP_MS) return false;
        count++;
        lastShakeMs = nowMs;
        return true;
    }

    /** Zabiera postęp po bezczynności: 1 potrząśnięcie co {@link #DECAY_STEP_MS}. */
    public void decay(long nowMs) {
        if (done()) return;
        long idleStart = lastShakeMs + IDLE_MS;
        if (count == 0 || nowMs <= idleStart) {
            decayFromMs = idleStart;
            return;
        }
        if (decayFromMs < idleStart) decayFromMs = idleStart;
        long steps = (nowMs - decayFromMs) / DECAY_STEP_MS;
        if (steps > 0) {
            count = (int) Math.max(0, count - steps);
            decayFromMs += steps * DECAY_STEP_MS;
        }
    }

    public int count() {
        return count;
    }

    public int target() {
        return target;
    }

    public boolean done() {
        return count >= target;
    }
}
