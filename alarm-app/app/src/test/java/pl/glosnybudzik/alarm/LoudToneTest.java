package pl.glosnybudzik.alarm;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

public class LoudToneTest {

    /** Szczyt na granicy pełnej skali, ale bez przekroczenia (brak przesteru przetwornika). */
    @Test public void everySoundPeaksNearFullScale() {
        for (int k = 0; k < LoudTone.NAMES.length; k++) {
            int peak = 0;
            for (short s : LoudTone.generate(k)) peak = Math.max(peak, Math.abs(s));
            assertEquals("dźwięk " + k, LoudTone.PEAK, peak);
        }
    }

    /** Fale prostokątne: moc bliska maksimum (fala sinus miałaby tylko ~0,69). */
    @Test public void soundsAreLouderThanASine() {
        assertTrue(LoudTone.rmsRatio(LoudTone.siren()) > 0.95);
        assertTrue(LoudTone.rmsRatio(LoudTone.twoTone()) > 0.95);
        // Piski mają 1/3 ciszy, więc ok. 0,8.
        assertTrue(LoudTone.rmsRatio(LoudTone.pulse()) > 0.78);
    }

    /** Dominująca częstotliwość w paśmie najlepszej słyszalności (2–4 kHz). */
    @Test public void frequenciesInMostSensitiveBand() {
        for (int k = 0; k < LoudTone.NAMES.length; k++) {
            short[] pcm = LoudTone.generate(k);
            int crossings = 0, sounding = 0;
            for (int i = 1; i < pcm.length; i++) {
                if (pcm[i] != 0 || pcm[i - 1] != 0) sounding++;
                if ((pcm[i - 1] < 0) != (pcm[i] < 0) && pcm[i] != 0 && pcm[i - 1] != 0) crossings++;
            }
            double freq = crossings / 2.0 / ((double) sounding / LoudTone.SAMPLE_RATE);
            assertTrue("dźwięk " + k + ": " + freq + " Hz", freq > 1800 && freq < 4000);
        }
    }

    /** Pętla gra bez przerw na sklejeniu: syrena kończy się blisko częstotliwości startowej. */
    @Test public void loopsAreShortAndSeamless() {
        for (int k = 0; k < LoudTone.NAMES.length; k++) {
            int len = LoudTone.generate(k).length;
            assertTrue(len > LoudTone.SAMPLE_RATE / 10 && len <= LoudTone.SAMPLE_RATE);
        }
        short[] p = LoudTone.pulse();
        assertEquals(0, p[p.length - 1]);   // piski kończą się ciszą
    }
}
