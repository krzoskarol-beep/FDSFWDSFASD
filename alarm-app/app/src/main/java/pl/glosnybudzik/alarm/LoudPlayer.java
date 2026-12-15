package pl.glosnybudzik.alarm;

import android.content.Context;
import android.media.AudioAttributes;
import android.media.AudioFormat;
import android.media.AudioManager;
import android.media.AudioTrack;
import android.media.Ringtone;
import android.media.RingtoneManager;
import android.net.Uri;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;

/**
 * Odtwarza dźwięk z {@link LoudTone} w pętli na strumieniu alarmu z maksymalną głośnością.
 *
 * <p>Głośność jest „zablokowana”: co pół sekundy wracamy do maksimum, więc przyciszenie
 * przyciskami ani przez inną aplikację nie ścisza budzika. Poprzednią głośność alarmu
 * przywracamy po zatrzymaniu.
 */
public final class LoudPlayer {

    private static final long VOLUME_LOCK_MS = 500;

    private final Context context;
    private final AudioManager am;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final int previousVolume;

    private volatile boolean running;
    private AudioTrack track;
    private Thread writer;
    private Ringtone fallback;

    private final Runnable volumeLock = new Runnable() {
        @Override public void run() {
            maxVolume();
            handler.postDelayed(this, VOLUME_LOCK_MS);
        }
    };

    public LoudPlayer(Context c) {
        context = c.getApplicationContext();
        am = c.getSystemService(AudioManager.class);
        previousVolume = am != null ? am.getStreamVolume(AudioManager.STREAM_ALARM) : -1;
    }

    static AudioAttributes alarmAttributes() {
        return new AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_ALARM)
                .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                .build();
    }

    public void start(int kind) {
        if (running) return;
        running = true;
        maxVolume();
        handler.post(volumeLock);

        try {
            startTrack(kind);
        } catch (RuntimeException e) {
            // Telefon nie dał odtwarzacza PCM: lepiej systemowy dźwięk alarmu niż cisza.
            Log.e("Budzik", "AudioTrack niedostępny, gram dźwięk systemowy", e);
            releaseTrack();
            startFallback();
        }
    }

    private void startTrack(int kind) {
        final short[] loop = LoudTone.generate(kind);
        int minBuf = AudioTrack.getMinBufferSize(LoudTone.SAMPLE_RATE,
                AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_16BIT);
        track = new AudioTrack.Builder()
                .setAudioAttributes(alarmAttributes())
                .setAudioFormat(new AudioFormat.Builder()
                        .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                        .setSampleRate(LoudTone.SAMPLE_RATE)
                        .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
                        .build())
                .setTransferMode(AudioTrack.MODE_STREAM)
                .setBufferSizeInBytes(Math.max(minBuf, 4096) * 2)
                .build();
        track.setVolume(AudioTrack.getMaxVolume());
        track.play();

        final AudioTrack t = track;
        writer = new Thread(() -> {
            // Strumieniowo, a nie MODE_STATIC z pętlą: działa tak samo na wszystkich telefonach.
            while (running) {
                if (t.write(loop, 0, loop.length) < 0) break;
            }
        }, "budzik-audio");
        writer.start();
    }

    private void startFallback() {
        Uri uri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM);
        if (uri == null) uri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_RINGTONE);
        fallback = uri != null ? RingtoneManager.getRingtone(context, uri) : null;
        if (fallback == null) return;
        fallback.setAudioAttributes(alarmAttributes());
        if (Build.VERSION.SDK_INT >= 28) fallback.setLooping(true);
        fallback.play();
    }

    public void stop() {
        if (!running) return;
        running = false;
        handler.removeCallbacks(volumeLock);
        if (fallback != null) {
            fallback.stop();
            fallback = null;
        }
        releaseTrack();
        if (am != null && previousVolume >= 0) {
            try {
                am.setStreamVolume(AudioManager.STREAM_ALARM, previousVolume, 0);
            } catch (SecurityException ignored) {
                // tryb Nie przeszkadzać na niektórych telefonach
            }
        }
    }

    private void releaseTrack() {
        if (track != null) {
            try {
                track.pause();
                track.flush();
            } catch (IllegalStateException ignored) {
                // już zatrzymany
            }
        }
        if (writer != null) {
            try {
                writer.join(500);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
            writer = null;
        }
        if (track != null) {
            track.release();
            track = null;
        }
    }

    private void maxVolume() {
        if (am == null) return;
        int max = am.getStreamMaxVolume(AudioManager.STREAM_ALARM);
        if (am.getStreamVolume(AudioManager.STREAM_ALARM) == max) return;
        try {
            am.setStreamVolume(AudioManager.STREAM_ALARM, max, 0);
        } catch (SecurityException ignored) {
            // tryb Nie przeszkadzać na niektórych telefonach: gramy z tym, co jest
        }
    }
}
