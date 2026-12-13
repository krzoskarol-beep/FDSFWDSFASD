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

    @Test public void speedJitterDoesNotLoseBarrierDeparture() {
        step(12);
        step(0);
        for (int k=0; k<40; k++) step(k%2==0 ? 1.8f : 2.2f);
        assertSame(step(0), detector.parkingFix());
    }

    @Test public void crawlWithStepSensorThenWalk() {
        detector.stepSensor(true);
        step(12);
        step(0);
        for (int k=0; k<40; k++) step(1.5f);
        ParkingDetector.Fix parked = step(0);
        for (int k=0; k<60; k++) {
            detector.step(t);
            step(1.5f);
        }
        assertSame(parked, detector.parkingFix());
    }

    /** Powtarzalne dane syntetyczne, nie pomiary dokładności rzeczywistego telefonu. */
    @Test public void noisyBarrierThenWalk() {
        for (boolean sensor : new boolean[]{false,true}) {
            java.util.Random rng = new java.util.Random(4060);
            for (double v : new double[]{1.5,2,3,4,5}) {
                int hits = 0;
                for (int k=0; k<500; k++) {
                    detector.reset();
                    detector.stepSensor(sensor);
                    t = 0;
                    for (int i=-20;i<0;i++) noisy(rng,i*20,10,false);
                    for (int i=0;i<5;i++) noisy(rng,0,0,false);
                    for (int i=1;i<=20;i++) noisy(rng,i*2*v,v,false);
                    for (int i=0;i<5;i++) noisy(rng,40*v,0,false);
                    for (int i=1;i<=45;i++) noisy(rng,40*v+2.8*i,1.4,sensor);
                    ParkingDetector.Fix f = detector.parkingFix();
                    if (Geo.distanceMeters(42+40*v/111195.,-88,f.latitude,f.longitude)<15) hits++;
                }
                // Bez czujnika prędkość 1,5 m/s jest nierozróżnialna od marszu.
                if (sensor || v>=2) assertTrue(hits>=490);
            }
        }
    }

    private void noisy(java.util.Random rng, double x, double v, boolean walking) {
        t += 2000;
        if (walking) detector.step(t-250);
        double y = rng.nextGaussian()*3;
        double z = rng.nextGaussian()*3;
        detector.add(new ParkingDetector.Fix(42+(x+y)/111195., -88+z/82633., 6f,
                (float)Math.max(0,v+rng.nextGaussian()*0.12),t));
    }
}
