package pl.glosnybudzik.alarm;

import android.animation.ValueAnimator;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.hardware.Sensor;
import android.hardware.SensorEvent;
import android.hardware.SensorEventListener;
import android.hardware.SensorManager;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.view.KeyEvent;
import android.view.View;
import android.view.WindowManager;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.widget.Button;
import android.widget.EditText;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.window.OnBackInvokedDispatcher;

import java.security.SecureRandom;
import java.util.Calendar;

/**
 * Ekran dzwonienia, także na zablokowanym telefonie. Przyciski głośności i „Wstecz” nie
 * działają (nie da się przyciszyć budzika). Wyłączenie wymaga potrząsania telefonem albo
 * zadania z matematyki, jeśli użytkownik tak ustawił; drzemka jest zawsze jednym dotknięciem.
 */
public class RingActivity extends Activity implements SensorEventListener {

    private final Handler handler = new Handler(Looper.getMainLooper());
    private final SecureRandom random = new SecureRandom();

    private TextView clock, label, question, wrong;
    private View challengePanel, buttons, shakePanel, dismissBtn;
    private TextView shakeCount;
    private ProgressBar shakeProgress;
    private SensorManager sensors;
    private Sensor accelerometer;
    private ShakeMeter shake;
    private EditText answer;
    private Challenge challenge;
    private ValueAnimator pulse;

    private final Runnable tick = new Runnable() {
        @Override public void run() {
            if (!RingService.isRinging()) {
                finish();               // wyłączone z powiadomienia albo minął limit
                return;
            }
            updateClock();
            if (shake != null) {
                shake.decay(SystemClock.elapsedRealtime());
                showShake();
            }
            handler.postDelayed(this, 500);
        }
    };

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        showOverLockScreen();
        setContentView(R.layout.activity_ring);
        Ui.applySystemBarInsets(findViewById(R.id.ringRoot));

        clock = findViewById(R.id.clock);
        label = findViewById(R.id.label);
        question = findViewById(R.id.question);
        wrong = findViewById(R.id.wrong);
        challengePanel = findViewById(R.id.challengePanel);
        buttons = findViewById(R.id.buttons);
        answer = findViewById(R.id.answer);
        shakePanel = findViewById(R.id.shakePanel);
        shakeCount = findViewById(R.id.shakeCount);
        shakeProgress = findViewById(R.id.shakeProgress);
        dismissBtn = findViewById(R.id.dismiss);

        AlarmStore store = new AlarmStore(this);
        int mode = store.dismissMode();
        sensors = getSystemService(SensorManager.class);
        accelerometer = sensors != null ? sensors.getDefaultSensor(Sensor.TYPE_ACCELEROMETER) : null;
        if (mode == AlarmStore.DISMISS_SHAKE && accelerometer != null) {
            shake = new ShakeMeter(store.shakes());
            shakeProgress.setMax(shake.target());
            shakePanel.setVisibility(View.VISIBLE);
            dismissBtn.setVisibility(View.GONE);
            showShake();
        }
        Button snooze = findViewById(R.id.snooze);
        snooze.setText("Drzemka " + store.snoozeMinutes() + " min");
        snooze.setOnClickListener(v -> {
            RingService.snooze(this);
            finish();
        });
        // Bez akcelerometru tryb „potrząsanie” zamienia się w zadanie z matematyki.
        dismissBtn.setOnClickListener(v -> {
            if (mode == AlarmStore.DISMISS_BUTTON) dismissAlarm();
            else showChallenge();
        });
        findViewById(R.id.check).setOnClickListener(v -> checkAnswer());
        answer.setOnEditorActionListener((v, actionId, e) -> {
            if (actionId == EditorInfo.IME_ACTION_DONE) {
                checkAnswer();
                return true;
            }
            return false;
        });
        findViewById(R.id.backToButtons).setOnClickListener(v -> hideChallenge());

        if (Build.VERSION.SDK_INT >= 33) {
            // Gest „Wstecz” nie zamyka budzika.
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(
                    OnBackInvokedDispatcher.PRIORITY_DEFAULT, () -> { });
        }

        View root = findViewById(R.id.ringRoot);
        // Tło pulsuje czerwienią: widać z daleka, że to budzik.
        pulse = ValueAnimator.ofArgb(getColor(R.color.bg), getColor(R.color.alarm_dark));
        pulse.setDuration(700);
        pulse.setRepeatMode(ValueAnimator.REVERSE);
        pulse.setRepeatCount(ValueAnimator.INFINITE);
        pulse.addUpdateListener(a -> root.setBackgroundColor((int) a.getAnimatedValue()));
        updateClock();
    }

    @Override
    protected void onResume() {
        super.onResume();
        label.setText(RingService.label().isEmpty() ? "Pobudka!" : RingService.label());
        handler.post(tick);
        pulse.start();
        if (shake != null) sensors.registerListener(this, accelerometer, SensorManager.SENSOR_DELAY_GAME);
    }

    @Override
    protected void onPause() {
        super.onPause();
        handler.removeCallbacks(tick);
        pulse.cancel();
        if (shake != null) sensors.unregisterListener(this);
    }

    // ------------------------------------------------------------------ potrząsanie

    @Override
    public void onSensorChanged(SensorEvent e) {
        if (shake == null || shake.done()) return;
        if (shake.onSample(SystemClock.elapsedRealtime(), e.values[0], e.values[1], e.values[2])) {
            showShake();
            if (shake.done()) dismissAlarm();
        }
    }

    @Override
    public void onAccuracyChanged(Sensor sensor, int accuracy) {
        // nieistotne
    }

    private void showShake() {
        int left = shake.target() - shake.count();
        shakeCount.setText(left > 0 ? String.valueOf(left) : "0");
        shakeProgress.setProgress(shake.count());
    }

    private void showOverLockScreen() {
        if (Build.VERSION.SDK_INT >= 27) {
            setShowWhenLocked(true);
            setTurnScreenOn(true);
        } else {
            //noinspection deprecation
            getWindow().addFlags(WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED
                    | WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON);
        }
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
    }

    private void updateClock() {
        Calendar now = Calendar.getInstance();
        clock.setText(AlarmTime.hhmm(now.get(Calendar.HOUR_OF_DAY), now.get(Calendar.MINUTE)));
    }

    // ------------------------------------------------------------------ zadanie

    private void showChallenge() {
        challenge = Challenge.random(random);
        question.setText(challenge.question());
        wrong.setVisibility(View.GONE);
        answer.setText("");
        buttons.setVisibility(View.GONE);
        challengePanel.setVisibility(View.VISIBLE);
        answer.requestFocus();
        InputMethodManager imm = getSystemService(InputMethodManager.class);
        if (imm != null) imm.showSoftInput(answer, InputMethodManager.SHOW_IMPLICIT);
    }

    private void hideChallenge() {
        challengePanel.setVisibility(View.GONE);
        buttons.setVisibility(View.VISIBLE);
        InputMethodManager imm = getSystemService(InputMethodManager.class);
        if (imm != null) imm.hideSoftInputFromWindow(answer.getWindowToken(), 0);
    }

    private void checkAnswer() {
        if (challenge != null && challenge.check(answer.getText().toString())) {
            dismissAlarm();
            return;
        }
        // Zła odpowiedź: nowe zadanie, żeby nie dało się zgadywać tego samego.
        challenge = Challenge.random(random);
        question.setText(challenge.question());
        answer.setText("");
        wrong.setVisibility(View.VISIBLE);
    }

    private void dismissAlarm() {
        RingService.dismiss(this);
        finish();
    }

    // ------------------------------------------------------------------ blokada przycisków

    @Override
    public boolean onKeyDown(int keyCode, KeyEvent event) {
        if (isVolumeKey(keyCode)) return true;     // nie przyciszaj budzika
        return super.onKeyDown(keyCode, event);
    }

    @Override
    public boolean onKeyUp(int keyCode, KeyEvent event) {
        if (isVolumeKey(keyCode)) return true;
        return super.onKeyUp(keyCode, event);
    }

    private static boolean isVolumeKey(int keyCode) {
        return keyCode == KeyEvent.KEYCODE_VOLUME_DOWN || keyCode == KeyEvent.KEYCODE_VOLUME_UP
                || keyCode == KeyEvent.KEYCODE_VOLUME_MUTE;
    }

    /** Android 8–12: „Wstecz” nie zamyka budzika (od 13 robi to callback z onCreate). */
    @SuppressLint("GestureBackNavigation")
    @SuppressWarnings("deprecation")
    @Override
    public void onBackPressed() {
        // celowo pusto
    }
}
