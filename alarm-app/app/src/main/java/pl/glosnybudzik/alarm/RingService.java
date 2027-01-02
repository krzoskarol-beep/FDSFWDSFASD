package pl.glosnybudzik.alarm;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraManager;
import android.media.AudioFocusRequest;
import android.media.AudioManager;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.PowerManager;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.os.VibratorManager;

/**
 * Dzwonienie: usługa pierwszoplanowa, która trzyma telefon obudzony, gra na pełnej głośności
 * alarmu, wibruje na maksimum i miga latarką, dopóki użytkownik nie wyłączy albo nie odłoży
 * alarmu. Ekran {@link RingActivity} pojawia się przez powiadomienie pełnoekranowe, także na
 * zablokowanym telefonie.
 */
public class RingService extends Service {

    static final String ACTION_RING = "pl.glosnybudzik.alarm.RING";
    static final String ACTION_SNOOZE = "pl.glosnybudzik.alarm.SNOOZE";
    static final String ACTION_DISMISS = "pl.glosnybudzik.alarm.DISMISS";
    static final String EXTRA_LABEL = "label";

    private static final String CHANNEL = "ring";
    private static final int NOTIFICATION_ID = 1;
    /** Po tylu minutach bez reakcji dzwonienie samo przechodzi w drzemkę. */
    static final int MAX_RING_MINUTES = 20;
    private static final long FLASH_MS = 250;

    private static volatile boolean ringing;
    private static volatile String currentLabel = "";

    private final Handler handler = new Handler(Looper.getMainLooper());
    private LoudPlayer player;
    private PowerManager.WakeLock wakeLock;
    private Vibrator vibrator;
    private AudioFocusRequest focusRequest;
    private String torchId;
    private boolean torchOn;

    private final Runnable timeout = () -> snoozeAndStop();
    private final Runnable flashTick = new Runnable() {
        @Override public void run() {
            setTorch(!torchOn);
            handler.postDelayed(this, FLASH_MS);
        }
    };

    static Intent ringIntent(Context c, String label) {
        return new Intent(c, RingService.class).setAction(ACTION_RING).putExtra(EXTRA_LABEL, label);
    }

    static boolean isRinging() {
        return ringing;
    }

    static String label() {
        return currentLabel;
    }

    /** Odłożenie (drzemka) z ekranu dzwonienia albo powiadomienia. */
    static void snooze(Context c) {
        c.startService(new Intent(c, RingService.class).setAction(ACTION_SNOOZE));
    }

    static void dismiss(Context c) {
        c.startService(new Intent(c, RingService.class).setAction(ACTION_DISMISS));
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        String action = intent != null ? intent.getAction() : null;
        if (ACTION_SNOOZE.equals(action)) {
            if (ringing) snoozeAndStop();
            else stopSelf();
            return START_NOT_STICKY;
        }
        if (ACTION_DISMISS.equals(action)) {
            stopRinging();
            return START_NOT_STICKY;
        }
        // ACTION_RING (albo restart przez system): pokaż powiadomienie od razu, potem graj.
        String label = intent != null ? intent.getStringExtra(EXTRA_LABEL) : null;
        currentLabel = label == null ? "" : label;
        startInForeground();
        startRinging();
        return START_NOT_STICKY;
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    @Override
    public void onDestroy() {
        releaseAll();
        super.onDestroy();
    }

    // ------------------------------------------------------------------ dzwonienie

    private void startRinging() {
        if (ringing) {
            // Drugi alarm w trakcie dzwonienia: po prostu odliczaj limit od nowa.
            handler.removeCallbacks(timeout);
            handler.postDelayed(timeout, MAX_RING_MINUTES * 60_000L);
            return;
        }
        ringing = true;
        AlarmStore store = new AlarmStore(this);

        PowerManager pm = getSystemService(PowerManager.class);
        if (pm != null) {
            wakeLock = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "budzik:dzwonienie");
            wakeLock.acquire((MAX_RING_MINUTES + 1) * 60_000L);
        }

        requestFocus();
        player = new LoudPlayer(this);
        player.start(store.sound());

        if (store.vibrate()) startVibration();
        if (store.flash()) startFlash();

        handler.postDelayed(timeout, MAX_RING_MINUTES * 60_000L);
    }

    private void snoozeAndStop() {
        AlarmScheduler.snooze(this, new AlarmStore(this).snoozeMinutes(), currentLabel);
        stopRinging();
    }

    private void stopRinging() {
        releaseAll();
        stopForeground(STOP_FOREGROUND_REMOVE);
        stopSelf();
    }

    private void releaseAll() {
        handler.removeCallbacksAndMessages(null);
        if (player != null) {
            player.stop();
            player = null;
        }
        if (vibrator != null) {
            vibrator.cancel();
            vibrator = null;
        }
        if (torchId != null) {
            setTorch(false);
            torchId = null;
        }
        abandonFocus();
        if (wakeLock != null && wakeLock.isHeld()) wakeLock.release();
        wakeLock = null;
        ringing = false;
    }

    // ------------------------------------------------------------------ fokus audio

    /** Zatrzymuje muzykę i inne dźwięki na czas dzwonienia. */
    private void requestFocus() {
        AudioManager am = getSystemService(AudioManager.class);
        if (am == null) return;
        focusRequest = new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT)
                .setAudioAttributes(LoudPlayer.alarmAttributes())
                .setOnAudioFocusChangeListener(change -> { /* budzik gra niezależnie od fokusu */ })
                .build();
        am.requestAudioFocus(focusRequest);
    }

    private void abandonFocus() {
        AudioManager am = getSystemService(AudioManager.class);
        if (am != null && focusRequest != null) am.abandonAudioFocusRequest(focusRequest);
        focusRequest = null;
    }

    // ------------------------------------------------------------------ wibracje i latarka

    private void startVibration() {
        if (Build.VERSION.SDK_INT >= 31) {
            VibratorManager vm = getSystemService(VibratorManager.class);
            vibrator = vm != null ? vm.getDefaultVibrator() : null;
        } else {
            vibrator = getSystemService(Vibrator.class);
        }
        if (vibrator == null || !vibrator.hasVibrator()) {
            vibrator = null;
            return;
        }
        long[] timings = {0, 900, 300};
        int[] amplitudes = {0, 255, 0};             // 255 = najmocniejsze wibracje
        VibrationEffect effect = vibrator.hasAmplitudeControl()
                ? VibrationEffect.createWaveform(timings, amplitudes, 0)
                : VibrationEffect.createWaveform(timings, 0);
        vibrator.vibrate(effect, LoudPlayer.alarmAttributes());
    }

    private void startFlash() {
        CameraManager cm = getSystemService(CameraManager.class);
        if (cm == null) return;
        try {
            for (String id : cm.getCameraIdList()) {
                Boolean flash = cm.getCameraCharacteristics(id)
                        .get(CameraCharacteristics.FLASH_INFO_AVAILABLE);
                if (Boolean.TRUE.equals(flash)) {
                    torchId = id;
                    handler.post(flashTick);
                    return;
                }
            }
        } catch (Exception ignored) {
            // brak aparatu albo zajęty: dzwonimy bez latarki
        }
    }

    private void setTorch(boolean on) {
        CameraManager cm = getSystemService(CameraManager.class);
        if (cm == null || torchId == null) return;
        try {
            cm.setTorchMode(torchId, on);
            torchOn = on;
        } catch (Exception e) {
            // Aparat zajęty przez inną aplikację: przestań migać.
            handler.removeCallbacks(flashTick);
        }
    }

    // ------------------------------------------------------------------ powiadomienie

    private void startInForeground() {
        Notification n = buildNotification();
        if (Build.VERSION.SDK_INT >= 29) {
            startForeground(NOTIFICATION_ID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK);
        } else {
            startForeground(NOTIFICATION_ID, n);
        }
    }

    static void ensureChannel(Context c) {
        NotificationManager nm = c.getSystemService(NotificationManager.class);
        if (nm == null || nm.getNotificationChannel(CHANNEL) != null) return;
        NotificationChannel ch = new NotificationChannel(CHANNEL, "Dzwoniący alarm",
                NotificationManager.IMPORTANCE_HIGH);
        ch.setDescription("Ekran budzika w trakcie dzwonienia. Dźwięk gra aplikacja, nie powiadomienie.");
        ch.setSound(null, null);
        ch.enableVibration(false);
        ch.setLockscreenVisibility(Notification.VISIBILITY_PUBLIC);
        nm.createNotificationChannel(ch);
    }

    private Notification buildNotification() {
        ensureChannel(this);
        int flags = PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE;
        Intent screen = new Intent(this, RingActivity.class)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_NO_USER_ACTION);
        PendingIntent screenPi = PendingIntent.getActivity(this, 0, screen, flags);
        PendingIntent snoozePi = PendingIntent.getService(this, 1,
                new Intent(this, RingService.class).setAction(ACTION_SNOOZE), flags);

        String title = currentLabel.isEmpty() ? "Pobudka!" : currentLabel;
        Notification.Builder b = new Notification.Builder(this, CHANNEL)
                .setSmallIcon(R.drawable.ic_stat)
                .setContentTitle(title)
                .setContentText("Budzik dzwoni. Dotknij, żeby wyłączyć.")
                .setCategory(Notification.CATEGORY_ALARM)
                .setVisibility(Notification.VISIBILITY_PUBLIC)
                .setOngoing(true)
                .setContentIntent(screenPi)
                .setFullScreenIntent(screenPi, true)
                .addAction(new Notification.Action.Builder(null,
                        "Drzemka " + new AlarmStore(this).snoozeMinutes() + " min", snoozePi).build());
        if (new AlarmStore(this).dismissMode() == AlarmStore.DISMISS_BUTTON) {
            PendingIntent dismissPi = PendingIntent.getService(this, 2,
                    new Intent(this, RingService.class).setAction(ACTION_DISMISS), flags);
            b.addAction(new Notification.Action.Builder(null, "Wyłącz", dismissPi).build());
        }
        if (Build.VERSION.SDK_INT >= 31) {
            b.setForegroundServiceBehavior(Notification.FOREGROUND_SERVICE_IMMEDIATE);
        }
        return b.build();
    }
}
