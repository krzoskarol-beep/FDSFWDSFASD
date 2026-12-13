package pl.gps.pozycja;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertSame;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

public class ParkingDetectorTest {

    private final ParkingDetector detector = new ParkingDetector();
    private long t = 0;
    private double lat = 52.0;

    /** Dodaje pomiar, przesuwając się na północ o tyle, ile wynika z prędkości. */
    private ParkingDetector.Fix step(float speedMs) {
        return stepWith(speedMs, 10f, speedMs);
    }

    private ParkingDetector.Fix stepWith(float movedSpeedMs, float accuracy, float reportedSpeed) {
        t += 1000;
        lat += movedSpeedMs / 111_195.0; // metry na stopień szerokości
        ParkingDetector.Fix f = new ParkingDetector.Fix(lat, 21.0, accuracy, reportedSpeed, t);
        detector.add(f);
        return f;
    }

    @Test
    public void emptyDetectorHasNoParking() {
        assertNull(detector.parkingFix());
        assertFalse(detector.hasDriven());
    }

    @Test
    public void parkingIsWhereCarStopped_notWhereDriverWalkedTo() {
        for (int i = 0; i < 30; i++) step(14f);   // jazda ok. 50 km/h
        for (int i = 0; i < 5; i++) step(2f);     // manewry na parkingu
        ParkingDetector.Fix parked = step(0.1f);  // auto stoi
        for (int i = 0; i < 10; i++) step(0.2f);
        for (int i = 0; i < 90; i++) step(1.4f);  // kierowca odchodzi pieszo

        assertTrue(detector.hasDriven());
        assertSame(parked, detector.parkingFix());
    }

    @Test
    public void stopAtTrafficLightIsForgottenWhenDrivingResumes() {
        for (int i = 0; i < 20; i++) step(14f);
        for (int i = 0; i < 30; i++) step(0f);    // czerwone światło
        for (int i = 0; i < 20; i++) step(12f);   // jedziemy dalej
        ParkingDetector.Fix parked = step(0.3f);
        for (int i = 0; i < 20; i++) step(1.3f);

        assertSame(parked, detector.parkingFix());
    }

    @Test
    public void inaccurateStopFixIsSkipped() {
        for (int i = 0; i < 20; i++) step(14f);
        stepWith(0f, 120f, 0f);                   // pomiar z błędem 120 m
        ParkingDetector.Fix good = step(0.2f);

        assertSame(good, detector.parkingFix());
    }

    @Test
    public void lostGpsInUndergroundGarageFallsBackToLastDrivingPoint() {
        for (int i = 0; i < 20; i++) step(14f);
        ParkingDetector.Fix entrance = step(5f);  // wjazd do garażu, potem brak sygnału

        assertSame(entrance, detector.parkingFix());
    }

    @Test
    public void walkingOnlyIsNotDriving() {
        for (int i = 0; i < 60; i++) step(1.5f);
        assertFalse(detector.hasDriven());
        assertEquals(-1, detector.lastDrivingTimeMs());
        assertSame(detector.lastFix(), detector.parkingFix());
    }

    @Test
    public void speedIsComputedWhenGpsDoesNotReportIt() {
        for (int i = 0; i < 10; i++) stepWith(14f, 10f, Float.NaN);
        assertTrue(detector.hasDriven());
        ParkingDetector.Fix parked = stepWith(0f, 10f, Float.NaN);
        stepWith(1.2f, 10f, Float.NaN);

        assertSame(parked, detector.parkingFix());
    }

    @Test
    public void resetForgetsEverything() {
        for (int i = 0; i < 10; i++) step(14f);
        detector.reset();
        assertNull(detector.parkingFix());
        assertFalse(detector.hasDriven());
    }

    @Test public void barrierThenSlowDrive() {
        for (float v : new float[]{2f, 3f, 4f}) {
            detector.reset();
            step(12);
            step(0);
            for (int i = 0; i < 40; ++i) step(v);
            assertSame(step(0), detector.parkingFix());
        }
    }

    @Test public void briskWalkWithStepsKeepsParking() {
        step(12);
        ParkingDetector.Fix parked = step(0);
        for (int i = 0; i < 60; i++) {
            detector.step(t);
            step(2.2f);
        }
        assertSame(parked, detector.parkingFix());
    }

    @Test public void noisyJumpDoesNotResetStop() {
        step(12);
        ParkingDetector.Fix parked = step(0);
        stepWith(150, 180, Float.NaN);
        detector.add(new ParkingDetector.Fix(parked.latitude + 150.0/111195,
                parked.longitude, 5, Float.NaN, parked.timeMs + 2000));
        assertSame(parked, detector.parkingFix());
        assertSame(parked, detector.lastFix());
    }

    @Test public void rejectsOutOfOrderAndInvalidSamples() {
        step(12);
        ParkingDetector.Fix parked = step(0);
        detector.add(new ParkingDetector.Fix(52,21,5,14,t-1));
        detector.add(new ParkingDetector.Fix(Double.NaN,21,5,14,t+1));
        assertSame(parked, detector.lastFix());
    }

    @Test public void cacheHasBothBounds() {
        assertFalse(DrivePolicy.nearExit(39999,100000));
        assertTrue(DrivePolicy.nearExit(40000,100000));
        assertTrue(DrivePolicy.nearExit(115000,100000));
        assertFalse(DrivePolicy.nearExit(115001,100000));
        assertFalse(DrivePolicy.nearExit(800000,100000));
    }

    @Test public void optionalBluetoothSupportsVerySlowManeuver() {
        detector.carAudio(true);
        step(12);
        step(0);
        for (int k=0;k<40;k++) step(1.8f);
        assertSame(step(0), detector.parkingFix());
    }

    @Test public void steadyWalkingWithoutSensorDoesNotMoveParking() {
        step(12);
        ParkingDetector.Fix parked = step(0);
        for (int k=0;k<60;k++) step(1.6f);
        assertSame(parked, detector.parkingFix());
    }
}
