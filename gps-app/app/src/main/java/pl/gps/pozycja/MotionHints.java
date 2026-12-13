package pl.gps.pozycja;

import android.content.Context;
import android.hardware.Sensor;
import android.hardware.SensorEvent;
import android.hardware.SensorEventListener;
import android.hardware.SensorManager;
import android.media.AudioDeviceInfo;
import android.media.AudioManager;

/** Sygnały pomocnicze. Brak czujnika nie blokuje podstawowego trybu GPS. */
final class MotionHints implements SensorEventListener {
    private final ParkingDetector detector;
    private SensorManager sensors;
    private AudioManager audio;
    private long nextCheck;

    MotionHints(ParkingDetector detector) { this.detector = detector; }

    void start(Context c) {
        if (sensors != null) return;
        sensors = c.getSystemService(SensorManager.class);
        audio = c.getSystemService(AudioManager.class);
        try {
            if (sensors != null && AutoParking.hasActivityRecognitionPermission(c)) {
                Sensor s = sensors.getDefaultSensor(Sensor.TYPE_STEP_DETECTOR);
                if (s != null) detector.stepSensor(
                        sensors.registerListener(this, s, SensorManager.SENSOR_DELAY_NORMAL));
            }
        } catch (SecurityException ignored) { }
    }

    void update(Context c, long now) {
        if (now < nextCheck) return;
        nextCheck = now + 5000;
        boolean present = false;
        if (audio != null && Fleet.prefs(c).getBoolean("audio", false)) {
            try {
                for (AudioDeviceInfo d : audio.getDevices(AudioManager.GET_DEVICES_OUTPUTS)) {
                    if (d.getType() == AudioDeviceInfo.TYPE_BLUETOOTH_A2DP) present = true;
                }
            } catch (SecurityException ignored) { }
        }
        detector.carAudio(present);
    }

    void stop() {
        if (sensors != null) sensors.unregisterListener(this);
        sensors = null;
    }

    @Override public void onSensorChanged(SensorEvent e) { detector.step(e.timestamp / 1_000_000L); }
    @Override public void onAccuracyChanged(Sensor sensor, int accuracy) {}
}
