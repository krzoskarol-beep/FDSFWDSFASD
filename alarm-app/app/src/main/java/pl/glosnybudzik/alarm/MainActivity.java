package pl.glosnybudzik.alarm;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.app.NotificationManager;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.view.Gravity;
import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.Switch;
import android.widget.TextView;
import android.widget.TimePicker;

import java.util.ArrayList;
import java.util.Calendar;
import java.util.List;

/** Lista alarmów, najbliższe dzwonienie, ustawienia dźwięku i brakujące uprawnienia. */
public class MainActivity extends Activity {

    private static final long TEST_MS = 3000;

    private AlarmStore store;
    private final Handler handler = new Handler(Looper.getMainLooper());

    private TextView nextText, emptyText, permText;
    private View permPanel;
    private Button permBtn, cancelSnooze, testBtn;
    private LinearLayout alarmList, soundRow, snoozeRow, dismissRow, shakeRow;
    private View shakeSettings;
    private TextView dismissHint;
    private final List<Button> soundChips = new ArrayList<>();
    private final List<Button> snoozeChips = new ArrayList<>();
    private final List<Button> dismissChips = new ArrayList<>();
    private final List<Button> shakeChips = new ArrayList<>();

    private LoudPlayer testPlayer;
    private final Runnable stopTest = this::stopTest;
    private final Runnable refreshNext = new Runnable() {
        @Override public void run() {
            showNext();
            handler.postDelayed(this, 30_000);
        }
    };

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_main);
        Ui.applySystemBarInsets(findViewById(R.id.root));
        store = new AlarmStore(this);
        RingService.ensureChannel(this);

        nextText = findViewById(R.id.nextText);
        emptyText = findViewById(R.id.emptyText);
        permPanel = findViewById(R.id.permPanel);
        permText = findViewById(R.id.permText);
        permBtn = findViewById(R.id.permBtn);
        cancelSnooze = findViewById(R.id.cancelSnooze);
        alarmList = findViewById(R.id.alarmList);
        soundRow = findViewById(R.id.soundRow);
        snoozeRow = findViewById(R.id.snoozeRow);
        testBtn = findViewById(R.id.testBtn);
        dismissRow = findViewById(R.id.dismissRow);
        shakeRow = findViewById(R.id.shakeRow);
        shakeSettings = findViewById(R.id.shakeSettings);
        dismissHint = findViewById(R.id.dismissHint);

        findViewById(R.id.addBtn).setOnClickListener(v -> editAlarm(null));
        cancelSnooze.setOnClickListener(v -> {
            AlarmScheduler.cancelSnooze(this);
            showNext();
        });
        testBtn.setOnClickListener(v -> {
            if (testPlayer != null) stopTest();
            else startTest();
        });

        buildChips();
        bindSwitch(R.id.vibrateSwitch, store.vibrate(), store::setVibrate);
        bindSwitch(R.id.flashSwitch, store.flash(), store::setFlash);

        if (Build.VERSION.SDK_INT >= 33 && !store.askedNotifications()
                && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            store.setAskedNotifications();
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 1);
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        AlarmScheduler.rescheduleAll(this);
        renderAlarms();
        showPermissions();
        handler.post(refreshNext);
    }

    @Override
    protected void onPause() {
        super.onPause();
        handler.removeCallbacks(refreshNext);
        stopTest();
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] results) {
        super.onRequestPermissionsResult(requestCode, permissions, results);
        showPermissions();
    }

    // ------------------------------------------------------------------ lista alarmów

    private void renderAlarms() {
        alarmList.removeAllViews();
        List<Alarm> alarms = store.alarms();
        // Kolejność jak na tarczy zegara: od najwcześniejszej godziny.
        alarms.sort((x, y) -> Integer.compare(x.hour * 60 + x.minute, y.hour * 60 + y.minute));
        LayoutInflater inf = LayoutInflater.from(this);
        for (Alarm a : alarms) {
            View row = inf.inflate(R.layout.item_alarm, alarmList, false);
            TextView time = row.findViewById(R.id.time);
            TextView days = row.findViewById(R.id.days);
            Switch sw = row.findViewById(R.id.enabled);
            time.setText(AlarmTime.hhmm(a.hour, a.minute));
            days.setText(a.label.isEmpty() ? AlarmTime.daysText(a.days)
                    : AlarmTime.daysText(a.days) + " · " + a.label);
            sw.setChecked(a.enabled);
            row.setAlpha(a.enabled ? 1f : 0.55f);
            sw.setOnCheckedChangeListener((b, on) -> {
                a.enabled = on;
                store.put(a);
                if (!on) AlarmScheduler.cancelAlarm(this, a.id);
                AlarmScheduler.rescheduleAll(this);
                row.setAlpha(on ? 1f : 0.55f);
                showNext();
            });
            row.setOnClickListener(v -> editAlarm(a));
            alarmList.addView(row);
        }
        emptyText.setVisibility(alarms.isEmpty() ? View.VISIBLE : View.GONE);
        showNext();
    }

    private void showNext() {
        Calendar now = Calendar.getInstance();
        Alarm next = AlarmTime.nextEnabled(store.alarms(), now);
        long at = next != null ? AlarmTime.nextTrigger(next, now) : Long.MAX_VALUE;
        long snooze = store.snoozeAt();
        boolean snoozeFirst = snooze > now.getTimeInMillis() && snooze < at;
        cancelSnooze.setVisibility(snooze > now.getTimeInMillis() ? View.VISIBLE : View.GONE);

        if (snoozeFirst) {
            nextText.setText("Drzemka " + AlarmTime.untilText(snooze - now.getTimeInMillis()));
        } else if (next != null) {
            Calendar c = Calendar.getInstance();
            c.setTimeInMillis(at);
            nextText.setText(dayWord(now, c) + " " + AlarmTime.hhmm(next.hour, next.minute)
                    + " · " + AlarmTime.untilText(at - now.getTimeInMillis()));
        } else {
            nextText.setText("Brak włączonych alarmów");
        }
    }

    private static String dayWord(Calendar now, Calendar at) {
        Calendar d = (Calendar) now.clone();
        for (int i = 0; i < 8; i++) {
            if (d.get(Calendar.YEAR) == at.get(Calendar.YEAR)
                    && d.get(Calendar.DAY_OF_YEAR) == at.get(Calendar.DAY_OF_YEAR)) {
                if (i == 0) return "Dziś";
                if (i == 1) return "Jutro";
                return FULL_DAYS[AlarmTime.dayIndex(at.get(Calendar.DAY_OF_WEEK))];
            }
            d.add(Calendar.DAY_OF_MONTH, 1);
        }
        return "";
    }

    private static final String[] DISMISS_HINTS = {
            "Potrząsaj mocno, aż licznik dojdzie do zera. Gdy przestaniesz, licznik wraca, więc nie da się tego zrobić przez sen.",
            "Trzeba policzyć proste działanie, np. 7 × 14 + 36.",
            "Wyłącza zwykły przycisk. Najłatwiej, ale też najłatwiej zasnąć dalej."};

    private static final String[] FULL_DAYS = {"Poniedziałek", "Wtorek", "Środa", "Czwartek",
            "Piątek", "Sobota", "Niedziela"};

    // ------------------------------------------------------------------ edycja

    private void editAlarm(Alarm existing) {
        View v = LayoutInflater.from(this).inflate(R.layout.dialog_alarm, null, false);
        TimePicker picker = v.findViewById(R.id.picker);
        EditText labelEdit = v.findViewById(R.id.labelEdit);
        LinearLayout dayRow = v.findViewById(R.id.dayRow);
        picker.setIs24HourView(true);

        Calendar now = Calendar.getInstance();
        int hour = existing != null ? existing.hour : 7;
        int minute = existing != null ? existing.minute : 0;
        final int[] days = {existing != null ? existing.days : Alarm.WEEKDAYS};
        if (existing == null && now.get(Calendar.HOUR_OF_DAY) >= 12) days[0] = 0;
        picker.setHour(hour);
        picker.setMinute(minute);
        if (existing != null) labelEdit.setText(existing.label);

        for (int i = 0; i < 7; i++) {
            final int bit = 1 << i;
            Button chip = makeChip(AlarmTime.shortDay(i));
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, Ui.dp(this, 40), 1f);
            lp.setMargins(Ui.dp(this, 2), 0, Ui.dp(this, 2), 0);
            chip.setLayoutParams(lp);
            chip.setPadding(0, 0, 0, 0);
            chip.setSelected((days[0] & bit) != 0);
            chip.setOnClickListener(b -> {
                days[0] ^= bit;
                b.setSelected((days[0] & bit) != 0);
            });
            dayRow.addView(chip);
        }

        AlertDialog.Builder b = new AlertDialog.Builder(this)
                .setTitle(existing == null ? "Nowy alarm" : "Edytuj alarm")
                .setView(v)
                .setNegativeButton("Anuluj", null)
                .setPositiveButton("Zapisz", (d, w) -> {
                    Alarm a = existing != null ? existing : new Alarm(store.newId(), 0, 0, 0, true, "");
                    a.hour = picker.getHour();
                    a.minute = picker.getMinute();
                    a.days = days[0];
                    a.label = labelEdit.getText().toString().trim();
                    a.enabled = true;
                    store.put(a);
                    AlarmScheduler.rescheduleAll(this);
                    renderAlarms();
                    long in = AlarmTime.nextTrigger(a, Calendar.getInstance()) - System.currentTimeMillis();
                    android.widget.Toast.makeText(this, "Zadzwoni " + AlarmTime.untilText(in),
                            android.widget.Toast.LENGTH_SHORT).show();
                });
        if (existing != null) {
            b.setNeutralButton("Usuń", (d, w) -> {
                AlarmScheduler.cancelAlarm(this, existing.id);
                store.remove(existing.id);
                renderAlarms();
            });
        }
        b.show();
    }

    // ------------------------------------------------------------------ ustawienia

    private interface BoolSetter { void set(boolean v); }

    private void bindSwitch(int id, boolean value, BoolSetter setter) {
        Switch s = findViewById(id);
        s.setChecked(value);
        s.setOnCheckedChangeListener((b, on) -> setter.set(on));
    }

    private void buildChips() {
        for (int kind : LoudTone.ORDER) {
            Button chip = makeChip(LoudTone.NAMES[kind]);
            chip.setTag(kind);
            chip.setOnClickListener(v -> {
                store.setSound(kind);
                selectChips();
                if (testPlayer != null) {
                    stopTest();
                    startTest();
                }
            });
            soundRow.addView(chip);
            soundChips.add(chip);
        }
        for (int m : AlarmStore.SNOOZE_CHOICES) {
            Button chip = makeChip(m + " min");
            chip.setOnClickListener(v -> {
                store.setSnoozeMinutes(m);
                selectChips();
            });
            snoozeRow.addView(chip);
            snoozeChips.add(chip);
        }
        for (int i = 0; i < AlarmStore.DISMISS_NAMES.length; i++) {
            final int mode = i;
            Button chip = makeChip(AlarmStore.DISMISS_NAMES[i]);
            chip.setOnClickListener(v -> {
                store.setDismissMode(mode);
                selectChips();
            });
            dismissRow.addView(chip);
            dismissChips.add(chip);
        }
        for (int n : AlarmStore.SHAKE_CHOICES) {
            Button chip = makeChip(String.valueOf(n));
            chip.setOnClickListener(v -> {
                store.setShakes(n);
                selectChips();
            });
            shakeRow.addView(chip);
            shakeChips.add(chip);
        }
        selectChips();
    }

    private void selectChips() {
        for (Button chip : soundChips) chip.setSelected((int) chip.getTag() == store.sound());
        int mode = store.dismissMode();
        for (int i = 0; i < dismissChips.size(); i++) dismissChips.get(i).setSelected(i == mode);
        for (int i = 0; i < shakeChips.size(); i++) {
            shakeChips.get(i).setSelected(AlarmStore.SHAKE_CHOICES[i] == store.shakes());
        }
        shakeSettings.setVisibility(mode == AlarmStore.DISMISS_SHAKE ? View.VISIBLE : View.GONE);
        dismissHint.setText(DISMISS_HINTS[mode]);
        for (int i = 0; i < snoozeChips.size(); i++) {
            snoozeChips.get(i).setSelected(AlarmStore.SNOOZE_CHOICES[i] == store.snoozeMinutes());
        }
    }

    private Button makeChip(String text) {
        Button chip = new Button(this);
        chip.setText(text);
        chip.setAllCaps(false);
        chip.setTextSize(14f);
        chip.setGravity(Gravity.CENTER);
        chip.setBackgroundResource(R.drawable.chip_bg);
        chip.setTextColor(getColorStateList(R.color.chip_text));
        chip.setStateListAnimator(null);
        chip.setMinWidth(0);
        chip.setMinimumWidth(0);
        chip.setPadding(Ui.dp(this, 16), 0, Ui.dp(this, 16), 0);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, Ui.dp(this, 40));
        lp.rightMargin = Ui.dp(this, 8);
        chip.setLayoutParams(lp);
        return chip;
    }

    private void startTest() {
        testPlayer = new LoudPlayer(this);
        testPlayer.start(store.sound());
        testBtn.setText("Zatrzymaj test");
        handler.postDelayed(stopTest, TEST_MS);
    }

    private void stopTest() {
        handler.removeCallbacks(stopTest);
        if (testPlayer == null) return;
        testPlayer.stop();
        testPlayer = null;
        testBtn.setText(R.string.test_sound);
    }

    // ------------------------------------------------------------------ uprawnienia

    /** Pokazuje jedno brakujące uprawnienie naraz, najważniejsze najpierw. */
    private void showPermissions() {
        Intent fix = null;
        String msg = null;
        Uri pkg = Uri.parse("package:" + getPackageName());

        if (!AlarmScheduler.canScheduleExact(this) && Build.VERSION.SDK_INT >= 31) {
            msg = "Bez zgody na dokładne alarmy budzik może się spóźnić.";
            fix = new Intent(Settings.ACTION_REQUEST_SCHEDULE_EXACT_ALARM, pkg);
        } else if (Build.VERSION.SDK_INT >= 33
                && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            msg = "Włącz powiadomienia, żeby ekran budzika pojawiał się przy dzwonieniu.";
            fix = new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS)
                    .putExtra(Settings.EXTRA_APP_PACKAGE, getPackageName());
        } else if (Build.VERSION.SDK_INT >= 34 && !canFullScreen()) {
            msg = "Zezwól na powiadomienia pełnoekranowe, żeby budzik pokazywał się na zablokowanym ekranie.";
            fix = new Intent(Settings.ACTION_MANAGE_APP_USE_FULL_SCREEN_INTENT, pkg);
        }

        if (msg == null) {
            permPanel.setVisibility(View.GONE);
            return;
        }
        final Intent target = fix;
        permText.setText(msg);
        permBtn.setOnClickListener(v -> {
            try {
                startActivity(target);
            } catch (RuntimeException e) {
                startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, pkg));
            }
        });
        permPanel.setVisibility(View.VISIBLE);
    }

    private boolean canFullScreen() {
        if (Build.VERSION.SDK_INT < 34) return true;
        NotificationManager nm = getSystemService(NotificationManager.class);
        return nm == null || nm.canUseFullScreenIntent();
    }
}
