package pl.glosnybudzik.alarm;

/**
 * Syntezator dźwięków alarmu. Same fale prostokątne w pełnej skali: przy danej amplitudzie
 * mają największą możliwą moc (RMS równe szczytowi), a ostre harmoniczne przebijają się
 * przez sen. Częstotliwości 2–4 kHz są tam, gdzie ucho jest najbardziej czułe i gdzie mały
 * głośnik telefonu gra najgłośniej (tak samo działają czujniki dymu, ok. 3 kHz).
 *
 * <p>Wynik to jedna pętla PCM 16 bit mono, odtwarzana w kółko przez {@link LoudPlayer}.
 */
public final class LoudTone {

    public static final int SAMPLE_RATE = 48_000;

    /** Szczyt nieco poniżej maksimum 16 bit, żeby nie przesterować przetwornika. */
    static final short PEAK = 32_000;

    /** Krótkie wygaszenie na brzegach dźwięku (2 ms): chroni głośnik przed trzaskami. */
    private static final int RAMP = SAMPLE_RATE / 500;

    public static final int SIREN = 0, PULSE = 1, TWO_TONE = 2, EXTREME = 3;
    /** Nazwy według numeru dźwięku (numer jest zapisany w ustawieniach, więc się nie zmienia). */
    public static final String[] NAMES = {"Syrena", "Pulsujący", "Dwutonowy", "Ekstremalny"};
    /** Kolejność na ekranie: najgłośniejszy pierwszy. */
    public static final int[] ORDER = {EXTREME, SIREN, TWO_TONE, PULSE};

    private LoudTone() {}

    public static short[] generate(int kind) {
        switch (kind) {
            case PULSE: return pulse();
            case TWO_TONE: return twoTone();
            case EXTREME: return extreme();
            case SIREN:
            default: return siren();
        }
    }

    /** Syrena: ciągły ton przelatujący 1,8 → 3,6 → 1,8 kHz w 0,8 s. Bez przerw. */
    static short[] siren() {
        int n = SAMPLE_RATE * 8 / 10;
        short[] out = new short[n];
        double phase = 0;
        for (int i = 0; i < n; i++) {
            double t = (double) i / n;                       // 0..1 w jednym cyklu
            double tri = t < 0.5 ? t * 2 : (1 - t) * 2;      // 0 → 1 → 0
            double freq = 1800 + 1800 * tri;
            phase += freq / SAMPLE_RATE;
            phase -= Math.floor(phase);
            out[i] = phase < 0.5 ? PEAK : (short) -PEAK;
        }
        return out;
    }

    /**
     * Ekstremalny: bardzo szybkie „wycie” (jak syreny ewakuacyjne typu yelp), 7 przelotów
     * 2,3 → 4 kHz na sekundę, bez żadnej przerwy. Szybka zmiana tonu jest dla ucha bardziej
     * przenikliwa niż stały ton o tej samej mocy, a cały czas trafia w rezonans głośnika
     * (każdy telefon ma go gdzieś w tym paśmie).
     */
    static short[] extreme() {
        int sweep = SAMPLE_RATE / 7;
        int n = sweep * 7;
        short[] out = new short[n];
        double phase = 0;
        for (int i = 0; i < n; i++) {
            double t = (double) (i % sweep) / sweep;          // 0..1 w jednym przelocie
            double freq = 2300 + 1700 * t;
            phase += freq / SAMPLE_RATE;
            phase -= Math.floor(phase);
            out[i] = phase < 0.5 ? PEAK : (short) -PEAK;
        }
        return out;
    }

    /** Szybkie piski 3,2 kHz: 120 ms dźwięku, 60 ms ciszy (jak alarm przeciwpożarowy, ale gęściej). */
    static short[] pulse() {
        int on = SAMPLE_RATE * 120 / 1000, off = SAMPLE_RATE * 60 / 1000;
        short[] out = new short[on + off];
        square(out, 0, on, 3200);
        return out;
    }

    /** Dwa przenikliwe tony na zmianę po 250 ms: 2,4 kHz i 3,4 kHz. */
    static short[] twoTone() {
        int half = SAMPLE_RATE / 4;
        short[] out = new short[half * 2];
        square(out, 0, half, 2400);
        square(out, half, half, 3400);
        return out;
    }

    /** Wypełnia fragment falą prostokątną z krótkim narastaniem i wygaszeniem. */
    private static void square(short[] out, int start, int len, double freq) {
        double period = SAMPLE_RATE / freq;
        for (int i = 0; i < len; i++) {
            double pos = (i % period) / period;
            double env = 1.0;
            if (i < RAMP) env = (double) i / RAMP;
            else if (i >= len - RAMP) env = (double) (len - 1 - i) / RAMP;
            out[start + i] = (short) Math.round((pos < 0.5 ? PEAK : -PEAK) * env);
        }
    }

    /** Średnia moc względem pełnej skali (1.0 = fala prostokątna w pełnej skali). Do testów. */
    static double rmsRatio(short[] pcm) {
        double sum = 0;
        for (short s : pcm) sum += (double) s * s;
        return Math.sqrt(sum / pcm.length) / Short.MAX_VALUE;
    }
}
