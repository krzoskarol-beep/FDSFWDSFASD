package pl.gps.pozycja;

/**
 * Na podstawie kolejnych pomiarów GPS z jazdy ustala, gdzie auto zostało zaparkowane.
 *
 * <p>System zgłasza koniec jazdy z opóźnieniem (zwykle po 1–3 minutach), kiedy kierowca
 * może już odejść od auta. Dlatego nie bierzemy pozycji z chwili tego zgłoszenia, tylko
 * pierwszy pomiar, w którym auto stanęło po ostatnim odcinku jazdy. Wolne
 * manewry rozpoznajemy z prędkości, dystansu, czasu i opcjonalnych sygnałów.
 *
 * <p>Klasa nie zależy od Androida, więc można ją testować zwykłym JUnitem.
 */
final class ParkingDetector {

    /** Pomiar pozycji. Prędkość NaN oznacza, że GPS jej nie podał. */
    static final class Fix {
        final double latitude, longitude;
        final float accuracy;
        final float speed;
        final long timeMs;

        Fix(double latitude, double longitude, float accuracy, float speed, long timeMs) {
            this.latitude = latitude;
            this.longitude = longitude;
            this.accuracy = accuracy;
            this.speed = speed;
            this.timeMs = timeMs;
        }
    }

    /** Powyżej tej prędkości (ok. 15 km/h) to na pewno jazda, a nie spacer. */
    static final float DRIVING_SPEED_MS = 4.2f;
    /** Poniżej tej prędkości (ok. 3,6 km/h) auto uznajemy za stojące. */
    static final float STOPPED_SPEED_MS = 1.0f;
    /** Pomiary mniej dokładne niż to pomijamy przy wyborze miejsca postoju. */
    static final float MAX_ACCURACY_M = 50f;

    private Fix last;
    private Fix lastDriving;
    private Fix stopCandidate;
    private Fix slowStart;
    private long stepAt = -1;
    private boolean carAudio;
    private boolean stepSensor;
    private double slowMeters;

    void stepSensor(boolean active) { stepSensor = active; }

    void step(long elapsedMs) { stepAt = elapsedMs; }
    void carAudio(boolean active) { carAudio = active; }

    static boolean usable(Fix f) {
        return f != null && f.timeMs >= 0 && Double.isFinite(f.latitude)
                && Double.isFinite(f.longitude) && Math.abs(f.latitude) <= 90
                && Math.abs(f.longitude) <= 180 && f.accuracy > 0 && f.accuracy <= MAX_ACCURACY_M;
    }

    void reset() {
        last = lastDriving = stopCandidate = slowStart = null;
        stepAt = -1;
        carAudio = false;
        stepSensor = false;
    }

    void add(Fix fix) {
        if (!usable(fix) || (last != null && fix.timeMs <= last.timeMs)) return;
        boolean inferred = Float.isNaN(fix.speed);
        float speed = inferred ? speedFromPrevious(fix) : fix.speed;
        if (!Float.isNaN(speed) && (!Float.isFinite(speed) || speed < 0 || speed > 90)) return;
        if (last != null) {
            double distance = Geo.distanceMeters(last.latitude, last.longitude, fix.latitude, fix.longitude);
            double seconds = (fix.timeMs - last.timeMs) / 1000.0;
            // Po zatrzymaniu duży nagły skok bez prędkości z GPS nie potwierdza ruchu.
            if (inferred && stopCandidate != null && seconds <= 5
                    && distance > 12 * seconds + last.accuracy + fix.accuracy) return;
            if (distance > (inferred ? 70 : speed + 15) * seconds + last.accuracy + fix.accuracy) return;
            if (seconds > 10) slowStart = null;
        }
        Fix previous = last;
        last = fix;
        if (Float.isNaN(speed)) {
            slowStart = null;
            return;
        }
        boolean walking = stepAt >= 0 && Math.abs(fix.timeMs - stepAt) <= 6000;
        // Przy dostępnym krokomierzu sygnał chodu ma pierwszeństwo przed wolną jazdą.
        // Bez niego nie da się pewnie odróżnić tempa spacerowego od manewrowania.
        float threshold = stepSensor ? 1.30f : (carAudio ? 1.65f : 1.90f);
        if (speed >= DRIVING_SPEED_MS && !(walking && speed < 7)) {
            lastDriving = fix;
            stopCandidate = slowStart = null;
        } else if (lastDriving != null && !walking && !inferred
                && speed >= Math.max(1.0f, threshold - 0.4f) && fix.accuracy <= 25) {
            // Nawrót ruchu po szlabanie musi potrwać i wyjść poza szum GPS.
            if (slowStart == null) {
                slowStart = fix;
                slowMeters = 0;
            } else {
                slowMeters += speed * (fix.timeMs - previous.timeMs) / 1000.0;
            }
            double moved = Geo.distanceMeters(slowStart.latitude, slowStart.longitude,
                    fix.latitude, fix.longitude);
            double elapsed = (fix.timeMs - slowStart.timeMs) / 1000.0;
            if (elapsed >= 6 && slowMeters >= threshold * elapsed
                    && moved >= Math.max(12f, slowStart.accuracy + fix.accuracy)) {
                lastDriving = fix;
                stopCandidate = null;
            }
        } else {
            slowStart = null;
            if (lastDriving != null && stopCandidate == null && speed < STOPPED_SPEED_MS) {
                stopCandidate = fix;
            }
        }
    }

    private float speedFromPrevious(Fix fix) {
        if (last == null || fix.timeMs <= last.timeMs) return Float.NaN;
        double d = Geo.distanceMeters(last.latitude, last.longitude, fix.latitude, fix.longitude);
        if (d <= Math.max(last.accuracy, fix.accuracy)) return d < 1 ? 0f : Float.NaN;
        return (float) (d / ((fix.timeMs - last.timeMs) / 1000.0));
    }

    /** Czy w tej sesji była już prawdziwa jazda (a nie tylko fałszywy alarm). */
    boolean hasDriven() {
        return lastDriving != null;
    }

    /** Czas ostatniego pomiaru z prędkością jazdy albo -1, jeśli jazdy jeszcze nie było. */
    long lastDrivingTimeMs() {
        return lastDriving == null ? -1 : lastDriving.timeMs;
    }

    Fix lastFix() {
        return last;
    }

    /**
     * Najlepsze przybliżenie miejsca parkowania: pierwszy postój po ostatniej jeździe,
     * a gdy go brak, ostatni punkt jazdy, a gdy i tego brak, ostatni pomiar.
     */
    /** Skąd pochodzi {@link #parkingFix()}: do dziennika diagnostycznego. */
    String parkingFixSource() {
        if (stopCandidate != null) return "postój po jeździe";
        if (lastDriving != null) return "ostatni punkt jazdy";
        return last != null ? "ostatni pomiar" : "brak";
    }

    boolean hasStop() { return stopCandidate != null; }

    Fix parkingFix() {
        if (stopCandidate != null) return stopCandidate;
        if (lastDriving != null) return lastDriving;
        return last;
    }
}
