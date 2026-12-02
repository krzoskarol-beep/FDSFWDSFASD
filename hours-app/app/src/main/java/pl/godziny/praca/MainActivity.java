package pl.godziny.praca;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.DatePickerDialog;
import android.app.TimePickerDialog;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.DialogInterface;
import android.content.Intent;
import android.net.Uri;
import android.graphics.Typeface;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.HorizontalScrollView;
import android.widget.LinearLayout;
import android.widget.RadioGroup;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.TextView;
import android.widget.Toast;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.text.SimpleDateFormat;
import java.util.Calendar;
import java.util.List;
import java.util.Locale;
import java.util.TimeZone;

/**
 * Jedyny ekran: Clock In / Clock Out z licznikiem, podsumowanie wybranego tygodnia
 * (godziny i wypłata), lista wpisów z edycją oraz raport tygodnia do udostępnienia.
 */
public class MainActivity extends Activity {

    private static final String K_WEEK = "week_start";
    private static final long FORGOTTEN_AFTER = 12 * WorkMath.HOUR;
    private static final int REQ_EXPORT = 1, REQ_IMPORT = 2;

    /** Długości przerwy do wyboru w edycji (min). */
    static final int[] BREAKS = {0, 15, 30, 45, 60};

    private EntryStore store;
    private TimeZone tz;
    private long weekStart;

    private TextView status, timer, earned, earnedLabel, weekLabel, thisWeek;
    private TextView weekHours, weekHoursDec, weekPay, weekDays, emptyMsg;
    private Button rateBtn, clockBtn, nextWeek;
    private LinearLayout entryList;

    private final Handler handler = new Handler(Looper.getMainLooper());
    private long lastTickMinute = -1;
    private final Runnable ticker = new Runnable() {
        @Override public void run() {
            tick();
            handler.postDelayed(this, 1000 - System.currentTimeMillis() % 1000);
        }
    };

    @Override
    protected void attachBaseContext(Context base) {
        // Motyw wybrany w aplikacji (jak w telefonie / jasny / ciemny), patrz ThemePrefs.
        super.attachBaseContext(ThemePrefs.wrap(base));
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_main);
        store = new EntryStore(this);
        tz = TimeZone.getDefault();
        weekStart = currentWeekStart();
        if (savedInstanceState != null) {
            weekStart = savedInstanceState.getLong(K_WEEK, weekStart);   // np. po zmianie motywu
        }

        // Android 15+ rysuje pod paskami systemu: odsuń treść o ich wysokość.
        View root = findViewById(R.id.root);
        root.setOnApplyWindowInsetsListener((v, insets) -> {
            v.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(),
                    insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
            return insets.consumeSystemWindowInsets();
        });

        status = findViewById(R.id.status);
        timer = findViewById(R.id.timer);
        earned = findViewById(R.id.earned);
        earnedLabel = findViewById(R.id.earnedLabel);
        weekLabel = findViewById(R.id.weekLabel);
        thisWeek = findViewById(R.id.thisWeek);
        weekHours = findViewById(R.id.weekHours);
        weekHoursDec = findViewById(R.id.weekHoursDec);
        weekPay = findViewById(R.id.weekPay);
        weekDays = findViewById(R.id.weekDays);
        emptyMsg = findViewById(R.id.emptyMsg);
        rateBtn = findViewById(R.id.rateBtn);
        clockBtn = findViewById(R.id.clockBtn);
        nextWeek = findViewById(R.id.nextWeek);
        entryList = findViewById(R.id.entryList);

        clockBtn.setOnClickListener(v -> toggleClock());
        rateBtn.setOnClickListener(v -> showSettings());
        findViewById(R.id.prevWeek).setOnClickListener(v -> moveWeek(-1));
        nextWeek.setOnClickListener(v -> moveWeek(1));
        thisWeek.setOnClickListener(v -> { weekStart = currentWeekStart(); refresh(); });
        findViewById(R.id.addEntry).setOnClickListener(v -> showEntryDialog(null));
        findViewById(R.id.addLayover).setOnClickListener(v -> showLayoverDialog(null, -1));
        findViewById(R.id.addExpense).setOnClickListener(v -> showExpenseDialog(null, -1));
        findViewById(R.id.reportBtn).setOnClickListener(v -> showReport());
        // Dotknięcie licznika: edycja trwającej zmiany, nawet gdy zaczęła się w innym tygodniu.
        // Dotknięcie licznika: od razu zmiana godziny rozpoczęcia trwającej zmiany (trwa dalej).
        View.OnClickListener editRunning = v -> {
            Entry run = WorkMath.running(store.all());
            if (run != null) showRunningStartPicker(run);
        };
        findViewById(R.id.timer).setOnClickListener(editRunning);
        findViewById(R.id.status).setOnClickListener(editRunning);
        findViewById(R.id.monthReportBtn).setOnClickListener(v -> showMonthReport());
        findViewById(R.id.undoBtn).setOnClickListener(v -> undoDelete());
    }

    @Override protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        out.putLong(K_WEEK, weekStart);
    }

    @Override protected void onResume() {
        super.onResume();
        tz = TimeZone.getDefault();
        refresh();
        handler.post(ticker);
    }

    @Override protected void onPause() {
        super.onPause();
        handler.removeCallbacks(ticker);
    }

    private long currentWeekStart() {
        return WorkMath.weekStart(System.currentTimeMillis(), store.firstDay(), tz);
    }

    private void moveWeek(int delta) {
        long target = WorkMath.addWeeks(weekStart, delta, tz);
        if (target > currentWeekStart()) return;
        weekStart = target;
        refresh();
    }

    // ------------------------------------------------------------ odświeżanie

    private void tick() {
        long now = System.currentTimeMillis();
        Entry run = WorkMath.running(store.all());
        if (run == null) return;
        timer.setText(WorkMath.formatHms(now - run.start));
        long min = WorkMath.minutes(run, now);
        earned.setText(WorkMath.formatMoney(WorkMath.payCents(min, run.rateCents)));
        // Co pełną minutę przelicz tydzień i listę (godziny trwającej zmiany rosną).
        if (min != lastTickMinute) {
            lastTickMinute = min;
            refresh();
        }
    }

    void refresh() {
        long now = System.currentTimeMillis();
        long rate = store.rateCents();
        List<Entry> all = store.all();
        Entry run = WorkMath.running(all);

        rateBtn.setText(WorkMath.formatMoney(rate) + "/h  ✎");

        if (run != null) {
            status.setText("W pracy od " + fmt("HH:mm").format(run.start)
                    + (WorkMath.dayStart(run.start, tz) == WorkMath.dayStart(now, tz)
                    ? "" : " (" + Report.dayShort(run.start, tz) + " " + fmt("dd.MM").format(run.start) + ")")
                    + "  ✎");
            status.setContentDescription("Zmień godzinę rozpoczęcia trwającej zmiany");
            status.setTextColor(getColor(R.color.green));
            if (now - run.start > FORGOTTEN_AFTER) {
                // Zapomniany Clock Out zawyża godziny: ostrzeż, zamiast liczyć po cichu.
                status.setText("Ponad 12 h od Clock In (" + fmt("HH:mm").format(run.start)
                        + "). Zapomniany Clock Out? Dotknij wpis, aby ustawić koniec.");
                status.setTextColor(getColor(R.color.red));
            }
            timer.setText(WorkMath.formatHms(now - run.start));
            timer.setTextColor(getColor(R.color.ink));
            long min = WorkMath.minutes(run, now);
            earned.setText(WorkMath.formatMoney(WorkMath.payCents(min, run.rateCents)));
            earned.setVisibility(View.VISIBLE);
            earnedLabel.setVisibility(View.VISIBLE);
            clockBtn.setText(R.string.clock_out);
            clockBtn.setBackgroundResource(R.drawable.btn_out);
        } else {
            status.setText(R.string.status_off);
            status.setTextColor(getColor(R.color.ink_dim));
            timer.setText("00:00:00");
            timer.setTextColor(getColor(R.color.line));
            earned.setVisibility(View.GONE);
            earnedLabel.setVisibility(View.GONE);
            clockBtn.setText(R.string.clock_in);
            clockBtn.setBackgroundResource(R.drawable.btn_in);
        }

        boolean current = weekStart == currentWeekStart();
        weekLabel.setText(Report.weekLabel(weekStart, tz));
        thisWeek.setVisibility(current ? View.GONE : View.VISIBLE);
        nextWeek.setEnabled(!current);
        nextWeek.setAlpha(current ? 0.35f : 1f);

        List<Entry> week = WorkMath.inRange(all, weekStart, WorkMath.addWeeks(weekStart, 1, tz));
        WorkMath.Summary s = WorkMath.summarize(week, now, tz);
        weekHours.setText(WorkMath.formatHm(s.minutes) + " h");
        weekHoursDec.setText("= " + WorkMath.formatDecimalHours(s.minutes) + " h");
        weekPay.setText(WorkMath.formatMoney(s.payCents));
        weekDays.setText("brutto · dni pracy: " + s.days
                + (s.layoverDays > 0 ? " · layover: " + s.layoverDays : ""));

        buildList(week, now);
    }

    private void buildList(List<Entry> week, long now) {
        entryList.removeAllViews();
        emptyMsg.setVisibility(week.isEmpty() ? View.VISIBLE : View.GONE);
        findViewById(R.id.editHint).setVisibility(week.isEmpty() ? View.GONE : View.VISIBLE);
        SimpleDateFormat hm = fmt("HH:mm");
        SimpleDateFormat dm = fmt("dd.MM");

        long day = -1;
        for (int i = 0; i < week.size(); i++) {
            Entry e = week.get(i);
            long d = WorkMath.dayStart(e.start, tz);
            if (d != day) {
                day = d;
                // Suma dnia (wpisy, które zaczęły się tego dnia).
                long dayMin = 0, dayPay = 0;
                boolean onlyLayover = true, noWork = true;
                for (Entry o : week) {
                    if (WorkMath.dayStart(o.start, tz) != d) continue;
                    dayMin += WorkMath.minutes(o, now);
                    dayPay += WorkMath.entryPayCents(o, now);
                    onlyLayover &= o.isLayover();
                    noWork &= o.isFlat();
                }
                entryList.addView(dayHeader(d, Report.dayShort(e.start, tz) + " " + dm.format(e.start),
                        (onlyLayover ? "layover" : noWork ? "koszty" : WorkMath.formatHm(dayMin) + " h")
                                + " · " + WorkMath.formatMoney(dayPay)));
            }
            if (e.isLayover()) {
                entryList.addView(entryRow(e, "Layover", "dzień bez pracy", "—",
                        WorkMath.formatMoney(e.flatCents)));
                continue;
            }
            if (e.isExpense()) {
                entryList.addView(entryRow(e, e.label, e.expenseCents > 0 ? "koszt · zwrot" : "potrącenie", "—",
                        WorkMath.formatSignedMoney(e.expenseCents)));
                continue;
            }
            long min = WorkMath.minutes(e, now);
            String range = hm.format(e.start) + " – " + (e.isRunning() ? "teraz" : hm.format(e.end));
            if (!e.isRunning() && WorkMath.dayStart(e.end, tz) != d) range += " (+1)";
            entryList.addView(entryRow(e, range, Report.notes(e, tz), WorkMath.formatHm(min) + " h",
                    WorkMath.formatMoney(WorkMath.payCents(min, e.rateCents))));
        }
    }

    private View dayHeader(long day, String left, String right) {
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setMinimumHeight(dp(44));
        row.setPadding(dp(8), dp(10), dp(8), dp(2));
        row.setBackgroundResource(R.drawable.row_bg);
        row.setOnClickListener(v -> showDayDialog(day));
        row.setContentDescription("Dzień " + left + ": usuń albo dodaj wpis");
        TextView l = text(left + "  ⋯", 13, R.color.ink);
        l.setTypeface(Typeface.DEFAULT_BOLD);
        row.addView(l, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        TextView r = text(right, 13, R.color.ink_dim);
        r.setFontFeatureSettings("tnum");
        row.addView(r);
        return row;
    }

    private View entryRow(Entry e, String range, String notes, String dur, String pay) {
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setMinimumHeight(dp(48));
        row.setPadding(dp(8), dp(6), dp(8), dp(6));
        row.setBackgroundResource(R.drawable.row_bg);
        row.setOnClickListener(v -> {
            if (e.isLayover()) showLayoverDialog(e, -1);
            else if (e.isExpense()) showExpenseDialog(e, -1);
            else showEntryDialog(e);
        });
        row.setContentDescription("Edytuj wpis " + range);

        LinearLayout left = new LinearLayout(this);
        left.setOrientation(LinearLayout.VERTICAL);
        TextView t = text(range, 16, e.isRunning() ? R.color.green : R.color.ink);
        t.setFontFeatureSettings("tnum");
        left.addView(t);
        if (!notes.isEmpty()) {
            // Przerwa i ślad poprawek widoczne od razu na liście, nie tylko w raporcie.
            TextView nt = text((e.isEdited() ? "✎ " : "") + notes, 12, R.color.ink_dim);
            left.addView(nt);
        }
        row.addView(left, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        TextView dv = text(dur, 15, R.color.ink_dim);
        dv.setFontFeatureSettings("tnum");
        dv.setGravity(Gravity.END);
        row.addView(dv, new LinearLayout.LayoutParams(dp(64), ViewGroup.LayoutParams.WRAP_CONTENT));

        TextView pv = text(pay, 15, e.isExpense() && e.expenseCents < 0 ? R.color.red : R.color.green);
        pv.setFontFeatureSettings("tnum");
        pv.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
        pv.setGravity(Gravity.END);
        row.addView(pv, new LinearLayout.LayoutParams(dp(92), ViewGroup.LayoutParams.WRAP_CONTENT));
        return row;
    }

    // ------------------------------------------------------------ Clock In / Clock Out

    private void toggleClock() {
        long now = System.currentTimeMillis();
        List<Entry> all = store.all();
        Entry run = WorkMath.running(all);
        if (run != null) {
            long min = (now - run.start) / WorkMath.MINUTE;
            if (min < 1) {
                store.delete(run.id);
                toast("Zmiana krótsza niż minuta — nie zapisano.");
            } else {
                Entry done = run.clockedOut(now);
                store.update(done);
                long paid = WorkMath.minutes(done, now);
                toast("Zapisano: " + WorkMath.formatHm(paid) + " h · "
                        + WorkMath.formatMoney(WorkMath.payCents(paid, done.rateCents)));
            }
        } else {
            String err = WorkMath.validate(all, -1, now, 0, now, tz);
            if (err != null) {
                toast(err);
                return;
            }
            store.add(now, 0);
            weekStart = currentWeekStart();
        }
        lastTickMinute = -1;
        refresh();
    }

    // ------------------------------------------------------------ edycja wpisu

    /** Dialog dodawania (entry == null) albo edycji wpisu. */
    private void showEntryDialog(Entry entry) {
        showEntryDialog(entry, -1);
    }

    /** {@code presetDay}: początek dnia dla nowego wpisu (-1 = dziś albo początek tygodnia). */
    private void showEntryDialog(Entry entry, long presetDay) {
        long now = System.currentTimeMillis();
        final long[] start = new long[1];
        final long[] end = new long[1];
        if (entry != null) {
            start[0] = entry.start;
            end[0] = entry.end;
        } else {
            long weekEnd = WorkMath.addWeeks(weekStart, 1, tz);
            long day = presetDay >= 0 ? presetDay
                    : (now >= weekStart && now < weekEnd) ? WorkMath.dayStart(now, tz) : weekStart;
            start[0] = WorkMath.atTime(day, 8, 0, tz);    // domyślnie 08:00–16:00
            end[0] = WorkMath.atTime(day, 16, 0, tz);
            if (end[0] > now) {                            // dziś przed 16:00: kończ „teraz”
                end[0] = now - now % WorkMath.MINUTE;
                start[0] = Math.max(WorkMath.dayStart(now, tz), end[0] - 8 * WorkMath.HOUR);
            }
        }
        // Trwająca zmiana: koniec = „teraz”, dopóki nie ustawisz końca (to ją zakończy).
        final boolean[] running = {entry != null && entry.isRunning()};
        final int[] brk = {entry != null ? entry.breakMin : 0};
        final long rate = entry != null ? entry.rateCents : store.rateCents();

        View v = getLayoutInflater().inflate(R.layout.dialog_entry, null);
        Button dateBtn = v.findViewById(R.id.dateBtn);
        Button startBtn = v.findViewById(R.id.startBtn);
        Button endBtn = v.findViewById(R.id.endBtn);
        TextView summary = v.findViewById(R.id.summary);
        TextView hint = v.findViewById(R.id.hint);
        TextView error = v.findViewById(R.id.error);
        TextView clockInfo = v.findViewById(R.id.clockInfo);
        Button[] breakBtns = new Button[BREAKS.length];
        int[] breakIds = {R.id.break0, R.id.break15, R.id.break30, R.id.break45, R.id.break60};
        for (int i = 0; i < BREAKS.length; i++) breakBtns[i] = v.findViewById(breakIds[i]);
        if (entry != null && !entry.manual) {
            clockInfo.setText("Z zegara: " + fmt("HH:mm").format(entry.origStart) + " – "
                    + (entry.origEnd == 0 ? (entry.isRunning() ? "trwa" : "brak Clock Out")
                    : fmt("HH:mm").format(entry.origEnd)) + "  (zachowane w raporcie)");
            clockInfo.setVisibility(View.VISIBLE);
        }
        // Zmiana przez północ: podział, żeby godziny po północy liczyły się do następnego dnia/tygodnia.
        Button splitBtn = v.findViewById(R.id.splitBtn);
        final AlertDialog[] dlgRef = new AlertDialog[1];
        if (entry != null && WorkMath.splitAtMidnight(entry, -1, now, tz) != null) {
            long mid = WorkMath.addDays(WorkMath.dayStart(entry.start, tz), 1, tz);
            boolean newWeek = WorkMath.weekStart(mid, store.firstDay(), tz)
                    != WorkMath.weekStart(entry.start, store.firstDay(), tz);
            splitBtn.setText("Podziel o północy: " + Report.dayShort(entry.start, tz) + " / "
                    + Report.dayShort(mid, tz) + (newWeek ? " (nowy tydzień)" : ""));
            splitBtn.setVisibility(View.VISIBLE);
            splitBtn.setOnClickListener(b -> {
                if (dlgRef[0] != null) dlgRef[0].dismiss();
                splitWithUndo(entry);
            });
        }

        Runnable update = () -> {
            long n = System.currentTimeMillis();
            Calendar c = cal(start[0]);
            dateBtn.setText(Report.dayShort(start[0], tz) + " " + fmt("dd.MM.yyyy").format(start[0]));
            startBtn.setText(fmt("HH:mm").format(c.getTime()));
            endBtn.setText(running[0] ? "trwa… ✎" : fmt("HH:mm").format(end[0]));
            Entry probe = new Entry(-1, start[0], running[0] ? 0 : end[0], brk[0], rate, 0, 0, true);
            long min = WorkMath.minutes(probe, n);
            summary.setText(WorkMath.formatHm(min) + " h  ·  " + WorkMath.formatMoney(WorkMath.payCents(min, rate))
                    + "   (" + WorkMath.formatMoney(rate) + "/h)");
            for (int i = 0; i < BREAKS.length; i++) breakBtns[i].setSelected(brk[0] == BREAKS[i]);
            if (!running[0] && WorkMath.dayStart(end[0], tz) != WorkMath.dayStart(start[0], tz)) {
                hint.setText("Koniec następnego dnia: " + Report.dayShort(end[0], tz) + " "
                        + fmt("dd.MM").format(end[0]) + " (zmiana przez północ)");
                hint.setVisibility(View.VISIBLE);
            } else if (running[0]) {
                hint.setText("Zmiana trwa. Odejmowanie czasu przesuwa początek. "
                        + "Ustaw koniec, aby zakończyć zmianę.");
                hint.setVisibility(View.VISIBLE);
            } else {
                hint.setVisibility(View.GONE);
            }
            error.setVisibility(View.GONE);
        };
        update.run();

        dateBtn.setOnClickListener(b -> {
            Calendar c = cal(start[0]);
            DatePickerDialog dp = new DatePickerDialog(this, (picker, y, m, d) -> {
                Calendar s = cal(start[0]);
                Calendar oldEnd = cal(end[0]);
                s.set(y, m, d);
                start[0] = s.getTimeInMillis();
                if (!running[0]) end[0] = WorkMath.endAfter(start[0], oldEnd.get(Calendar.HOUR_OF_DAY),
                        oldEnd.get(Calendar.MINUTE), oldEnd.get(Calendar.SECOND), tz);
                update.run();
            }, c.get(Calendar.YEAR), c.get(Calendar.MONTH), c.get(Calendar.DAY_OF_MONTH));
            dp.getDatePicker().setMaxDate(System.currentTimeMillis());
            dp.getDatePicker().setFirstDayOfWeek(store.firstDay());
            dp.show();
        });

        startBtn.setOnClickListener(b -> {
            Calendar c = cal(start[0]);
            new TimePickerDialog(this, (picker, h, m) -> {
                Calendar s = cal(start[0]);
                Calendar oldEnd = cal(end[0]);
                s.set(Calendar.HOUR_OF_DAY, h);
                s.set(Calendar.MINUTE, m);
                s.set(Calendar.SECOND, 0);
                s.set(Calendar.MILLISECOND, 0);
                start[0] = s.getTimeInMillis();
                if (running[0]) {
                    // Trwająca zmiana: godzina „po teraz” to poprzedni dzień (23:00 wybrane o 01:50).
                    start[0] = WorkMath.runningStartAt(start[0], h, m, System.currentTimeMillis(), tz);
                }
                if (!running[0]) end[0] = WorkMath.endAfter(start[0], oldEnd.get(Calendar.HOUR_OF_DAY),
                        oldEnd.get(Calendar.MINUTE), oldEnd.get(Calendar.SECOND), tz);
                update.run();
            }, c.get(Calendar.HOUR_OF_DAY), c.get(Calendar.MINUTE), true).show();
        });

        endBtn.setOnClickListener(b -> {
            Calendar c = cal(running[0] ? System.currentTimeMillis() : end[0]);
            new TimePickerDialog(this, (picker, h, m) -> {
                end[0] = WorkMath.endAfter(start[0], h, m, 0, tz);
                running[0] = false;
                update.run();
            }, c.get(Calendar.HOUR_OF_DAY), c.get(Calendar.MINUTE), true).show();
        });

        for (int i = 0; i < BREAKS.length; i++) {
            int minutes = BREAKS[i];
            breakBtns[i].setOnClickListener(b -> {
                brk[0] = minutes;
                update.run();
            });
        }

        long[] deltas = {-WorkMath.HOUR, -15 * WorkMath.MINUTE, 15 * WorkMath.MINUTE, WorkMath.HOUR};
        int[] ids = {R.id.minus60, R.id.minus15, R.id.plus15, R.id.plus60};
        for (int i = 0; i < ids.length; i++) {
            long delta = deltas[i];
            v.findViewById(ids[i]).setOnClickListener(b -> {
                long[] r = WorkMath.adjust(start[0], running[0] ? 0 : end[0], delta,
                        System.currentTimeMillis());
                if (r == null) {
                    error.setText(delta < 0 ? "Nie można odjąć więcej, niż trwa wpis."
                            : "Koniec nie może być w przyszłości.");
                    error.setVisibility(View.VISIBLE);
                    return;
                }
                start[0] = r[0];
                if (!running[0]) end[0] = r[1];
                update.run();
            });
        }

        AlertDialog.Builder b = new AlertDialog.Builder(this)
                .setTitle(entry == null ? "Nowy wpis" : "Edytuj wpis")
                .setView(v)
                .setPositiveButton("Zapisz", null)
                .setNegativeButton("Anuluj", null);
        if (entry != null) b.setNeutralButton("Usuń", null);
        AlertDialog dlg = b.create();
        dlgRef[0] = dlg;
        dlg.setOnShowListener(d -> {
            dlg.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(x -> {
                long n = System.currentTimeMillis();
                long e = running[0] ? 0 : end[0];
                String err = WorkMath.validate(store.all(), entry == null ? -1 : entry.id,
                        start[0], e, brk[0], n, tz);
                if (err != null) {
                    error.setText(err);
                    error.setVisibility(View.VISIBLE);
                    // Nowy wpis nachodzi na trwającą zmianę zaczętą później: zaproponuj przesunięcie
                    // jej początku (Clock In naciśnięty za późno) zamiast drugiego wpisu.
                    Entry ext = entry == null ? WorkMath.extendRunning(store.all(), start[0], e, n, tz) : null;
                    Button fix = v.findViewById(R.id.fixBtn);
                    fix.setVisibility(ext == null ? View.GONE : View.VISIBLE);
                    if (ext != null) {
                        fix.setText("Zacznij trwającą zmianę od " + Report.dayShort(ext.start, tz) + " "
                                + fmt("HH:mm").format(ext.start));
                        fix.setOnClickListener(y -> {
                            store.update(ext);
                            weekStart = WorkMath.weekStart(ext.start, store.firstDay(), tz);
                            dlg.dismiss();
                            lastTickMinute = -1;
                            refresh();
                            toast("Trwająca zmiana zaczyna się od " + Report.dayShort(ext.start, tz) + " "
                                    + fmt("dd.MM HH:mm").format(ext.start) + ".");
                        });
                    }
                    return;
                }
                if (entry == null) store.addManual(start[0], e, brk[0]);
                else store.update(entry.withTimes(start[0], e).withBreak(brk[0]));
                lastTickMinute = -1;
                weekStart = WorkMath.weekStart(start[0], store.firstDay(), tz);
                dlg.dismiss();
                refresh();
            });
            if (entry != null) {
                dlg.getButton(AlertDialog.BUTTON_NEUTRAL).setTextColor(getColor(R.color.red));
                dlg.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener(x ->
                        new AlertDialog.Builder(this)
                                .setMessage("Usunąć wpis " + Report.dayShort(entry.start, tz) + " "
                                        + fmt("dd.MM HH:mm").format(entry.start) + "?")
                                .setPositiveButton("Usuń", (dd, w) -> {
                                    dlg.dismiss();
                                    deleteWithUndo(java.util.Collections.singletonList(entry),
                                            "Usunięto wpis " + Report.dayShort(entry.start, tz) + " "
                                                    + fmt("dd.MM HH:mm").format(entry.start));
                                })
                                .setNegativeButton("Anuluj", null)
                                .show());
            }
        });
        dlg.show();
    }

    // ------------------------------------------------------------ layover

    /** Dodanie (entry == null) albo edycja layover: dzień i kwota. */
    private void showLayoverDialog(Entry entry, long presetDay) {
        long now = System.currentTimeMillis();
        long weekEnd = WorkMath.addWeeks(weekStart, 1, tz);
        final long[] day = {entry != null ? entry.start
                : presetDay >= 0 ? presetDay
                : (now >= weekStart && now < weekEnd) ? WorkMath.dayStart(now, tz) : weekStart};

        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(24), dp(8), dp(24), 0);
        TextView info = text("Dzień bez pracy płatny stałą kwotą. Nie dodaje godzin.", 13, R.color.ink_dim);
        box.addView(info);
        Button dateBtn = new Button(this, null, 0, R.style.Btn_Ghost);
        dateBtn.setId(R.id.layoverDate);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.topMargin = dp(12);
        box.addView(dateBtn, lp);
        TextView amountLabel = text("KWOTA (USD)", 12, R.color.ink_dim);
        amountLabel.setTypeface(Typeface.DEFAULT_BOLD);
        amountLabel.setPadding(0, dp(14), 0, 0);
        box.addView(amountLabel);
        EditText amount = new EditText(this);
        amount.setId(R.id.layoverAmount);
        amount.setInputType(android.text.InputType.TYPE_CLASS_NUMBER | android.text.InputType.TYPE_NUMBER_FLAG_DECIMAL);
        amount.setTextSize(22);
        amount.setText(WorkMath.rateForInput(entry != null ? entry.flatCents : store.layoverCents()));
        box.addView(amount);
        TextView error = text("", 14, R.color.red);
        error.setVisibility(View.GONE);
        box.addView(error);

        Runnable update = () -> dateBtn.setText(Report.dayShort(day[0], tz) + " "
                + fmt("dd.MM.yyyy").format(day[0]));
        update.run();
        dateBtn.setOnClickListener(b -> {
            Calendar c = cal(day[0]);
            DatePickerDialog dp = new DatePickerDialog(this, (picker, y, m, d) -> {
                Calendar s = cal(day[0]);
                s.set(y, m, d);
                day[0] = WorkMath.dayStart(s.getTimeInMillis(), tz);
                update.run();
            }, c.get(Calendar.YEAR), c.get(Calendar.MONTH), c.get(Calendar.DAY_OF_MONTH));
            dp.getDatePicker().setMaxDate(System.currentTimeMillis());
            dp.getDatePicker().setFirstDayOfWeek(store.firstDay());
            dp.show();
        });

        AlertDialog.Builder b = new AlertDialog.Builder(this)
                .setTitle(entry == null ? "Nowy layover" : "Layover")
                .setView(box)
                .setPositiveButton("Zapisz", null)
                .setNegativeButton("Anuluj", null);
        if (entry != null) b.setNeutralButton("Usuń", null);
        AlertDialog dlg = b.create();
        dlg.setOnShowListener(d -> {
            dlg.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(x -> {
                long cents = WorkMath.parseRate(amount.getText().toString());
                String err = cents <= 0 ? "Wpisz kwotę, np. 150"
                        : WorkMath.validateLayover(store.all(), entry == null ? -1 : entry.id, day[0],
                        System.currentTimeMillis(), tz);
                if (err != null) {
                    error.setText(err);
                    error.setVisibility(View.VISIBLE);
                    return;
                }
                if (entry == null) store.addLayover(day[0], cents);
                else store.update(new Entry(entry.id, day[0], day[0], 0, entry.rateCents, day[0], day[0], true, cents));
                weekStart = WorkMath.weekStart(day[0], store.firstDay(), tz);
                dlg.dismiss();
                refresh();
            });
            if (entry != null) {
                dlg.getButton(AlertDialog.BUTTON_NEUTRAL).setTextColor(getColor(R.color.red));
                dlg.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener(x -> {
                    dlg.dismiss();
                    deleteWithUndo(java.util.Collections.singletonList(entry),
                            "Usunięto layover " + Report.dayShort(entry.start, tz) + " " + fmt("dd.MM").format(entry.start));
                });
            }
        });
        dlg.show();
    }

    // ------------------------------------------------------------ koszty

    /** Szybkie opisy kosztów (dotknięcie wpisuje opis; można go zmienić). */
    static final String[] EXPENSE_PRESETS = {"Autostrada (toll)", "Drug test", "Paliwo", "Parking",
            "Hotel", "Naprawa", "Jedzenie", "Inne"};

    /** Dodanie (entry == null) albo edycja kosztu: dzień, opis, kwota, zwrot / potrącenie. */
    private void showExpenseDialog(Entry entry, long presetDay) {
        long now = System.currentTimeMillis();
        long weekEnd = WorkMath.addWeeks(weekStart, 1, tz);
        final long[] day = {entry != null ? entry.start
                : presetDay >= 0 ? presetDay
                : (now >= weekStart && now < weekEnd) ? WorkMath.dayStart(now, tz) : weekStart};

        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(24), dp(8), dp(24), 0);
        box.addView(text("Np. autostrada, drug test. Zwrot dodaje kwotę do wypłaty, potrącenie ją odejmuje.",
                13, R.color.ink_dim));
        Button dateBtn = new Button(this, null, 0, R.style.Btn_Ghost);
        dateBtn.setId(R.id.expenseDate);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.topMargin = dp(12);
        box.addView(dateBtn, lp);

        TextView l1 = text("OPIS", 12, R.color.ink_dim);
        l1.setTypeface(Typeface.DEFAULT_BOLD);
        l1.setPadding(0, dp(14), 0, 0);
        box.addView(l1);
        EditText label = new EditText(this);
        label.setId(R.id.expenseLabel);
        label.setSingleLine(true);
        label.setText(entry != null ? entry.label : "");
        label.setHint("Autostrada (toll)");
        box.addView(label);
        android.widget.HorizontalScrollView presetsScroll = new android.widget.HorizontalScrollView(this);
        presetsScroll.setHorizontalScrollBarEnabled(false);
        LinearLayout presets = new LinearLayout(this);
        for (String p : EXPENSE_PRESETS) {
            Button chip = new Button(this, null, 0, R.style.Btn_Ghost_Small);
            chip.setText(p);
            chip.setPadding(dp(12), 0, dp(12), 0);
            chip.setOnClickListener(x -> {
                label.setText(p);
                label.setSelection(p.length());
            });
            LinearLayout.LayoutParams cl = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            cl.rightMargin = dp(6);
            presets.addView(chip, cl);
        }
        presetsScroll.addView(presets);
        box.addView(presetsScroll);

        TextView l2 = text("KWOTA (USD)", 12, R.color.ink_dim);
        l2.setTypeface(Typeface.DEFAULT_BOLD);
        l2.setPadding(0, dp(14), 0, 0);
        box.addView(l2);
        EditText amount = new EditText(this);
        amount.setId(R.id.expenseAmount);
        amount.setInputType(android.text.InputType.TYPE_CLASS_NUMBER | android.text.InputType.TYPE_NUMBER_FLAG_DECIMAL);
        amount.setTextSize(22);
        if (entry != null) amount.setText(WorkMath.rateForInput(Math.abs(entry.expenseCents)));
        box.addView(amount);

        RadioGroup kind = new RadioGroup(this);
        android.widget.RadioButton plus = new android.widget.RadioButton(this);
        plus.setText("Zwrot — dodaj do wypłaty (+)");
        plus.setId(View.generateViewId());
        android.widget.RadioButton minus = new android.widget.RadioButton(this);
        minus.setText("Potrącenie — odejmij od wypłaty (−)");
        minus.setId(R.id.expenseDeduct);
        kind.addView(plus);
        kind.addView(minus);
        kind.check(entry != null && entry.expenseCents < 0 ? minus.getId() : plus.getId());
        box.addView(kind);

        TextView error = text("", 14, R.color.red);
        error.setVisibility(View.GONE);
        box.addView(error);

        Runnable update = () -> dateBtn.setText(Report.dayShort(day[0], tz) + " "
                + fmt("dd.MM.yyyy").format(day[0]));
        update.run();
        dateBtn.setOnClickListener(b -> {
            Calendar c = cal(day[0]);
            DatePickerDialog dp = new DatePickerDialog(this, (picker, y, m, d) -> {
                Calendar s = cal(day[0]);
                s.set(y, m, d);
                day[0] = WorkMath.dayStart(s.getTimeInMillis(), tz);
                update.run();
            }, c.get(Calendar.YEAR), c.get(Calendar.MONTH), c.get(Calendar.DAY_OF_MONTH));
            dp.getDatePicker().setMaxDate(System.currentTimeMillis());
            dp.getDatePicker().setFirstDayOfWeek(store.firstDay());
            dp.show();
        });

        ScrollView sv = new ScrollView(this);
        sv.addView(box);
        AlertDialog.Builder b = new AlertDialog.Builder(this)
                .setTitle(entry == null ? "Nowy koszt" : "Koszt")
                .setView(sv)
                .setPositiveButton("Zapisz", null)
                .setNegativeButton("Anuluj", null);
        if (entry != null) b.setNeutralButton("Usuń", null);
        AlertDialog dlg = b.create();
        dlg.setOnShowListener(d -> {
            dlg.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(x -> {
                long abs = WorkMath.parseRate(amount.getText().toString());   // -1 = błędna kwota
                long cents = abs <= 0 ? 0 : kind.getCheckedRadioButtonId() == R.id.expenseDeduct ? -abs : abs;
                String text = label.getText().toString().trim();
                String err = WorkMath.validateExpense(day[0], cents, text, System.currentTimeMillis());
                if (err != null) {
                    error.setText(err);
                    error.setVisibility(View.VISIBLE);
                    return;
                }
                if (entry == null) store.addExpense(day[0], cents, text);
                else store.update(new Entry(entry.id, day[0], day[0], 0, entry.rateCents, day[0], day[0],
                        true, 0, cents, text));
                weekStart = WorkMath.weekStart(day[0], store.firstDay(), tz);
                dlg.dismiss();
                refresh();
            });
            if (entry != null) {
                dlg.getButton(AlertDialog.BUTTON_NEUTRAL).setTextColor(getColor(R.color.red));
                dlg.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener(x -> {
                    dlg.dismiss();
                    deleteWithUndo(java.util.Collections.singletonList(entry),
                            "Usunięto koszt " + entry.label);
                });
            }
        });
        dlg.show();
    }

    // ------------------------------------------------------------ cały dzień i „Cofnij”

    /** Okno dnia: lista wpisów z sumą, usunięcie całego dnia albo dodanie wpisu w tym dniu. */
    private void showDayDialog(long day) {
        long now = System.currentTimeMillis();
        List<Entry> entries = WorkMath.inRange(store.all(), day, WorkMath.addDays(day, 1, tz));
        if (entries.isEmpty()) return;
        long min = 0, pay = 0;
        StringBuilder sb = new StringBuilder();
        SimpleDateFormat hm = fmt("HH:mm");
        for (Entry e : entries) {
            long m = WorkMath.minutes(e, now);
            min += m;
            pay += WorkMath.entryPayCents(e, now);
            if (e.isLayover()) {
                sb.append("• layover   ").append(WorkMath.formatMoney(e.flatCents)).append('\n');
                continue;
            }
            if (e.isExpense()) {
                sb.append("• ").append(e.label).append("   ").append(WorkMath.formatSignedMoney(e.expenseCents)).append('\n');
                continue;
            }
            sb.append("• ").append(hm.format(e.start)).append(" – ")
                    .append(e.isRunning() ? "teraz (trwa)" : hm.format(e.end))
                    .append("   ").append(WorkMath.formatHm(m)).append(" h\n");
        }
        sb.append("\nRazem: ").append(WorkMath.formatHm(min)).append(" h · ")
                .append(WorkMath.formatMoney(pay));
        String label = Report.dayShort(day, tz) + " " + fmt("dd.MM.yyyy").format(day);
        AlertDialog dlg = new AlertDialog.Builder(this)
                .setTitle(label)
                .setMessage(sb.toString())
                .setPositiveButton("Usuń dzień", (d, w) -> deleteWithUndo(entries,
                        "Usunięto " + Report.dayShort(day, tz) + " " + fmt("dd.MM").format(day) + ": "
                                + WorkMath.formatHm(WorkMath.summarize(entries, now, tz).minutes) + " h"))
                .setNeutralButton("Dodaj", (d, w) -> {
                    if (day <= now) showEntryDialog(null, day);
                })
                .setNegativeButton("Anuluj", null)
                .create();
        dlg.setOnShowListener(d -> dlg.getButton(AlertDialog.BUTTON_POSITIVE)
                .setTextColor(getColor(R.color.red)));
        dlg.show();
    }

    private List<Entry> lastDeleted;
    private Runnable pendingUndo;   // „Cofnij” dla operacji innej niż usunięcie (np. podział)
    private final Runnable hideUndo = () -> {
        lastDeleted = null;
        pendingUndo = null;
        findViewById(R.id.undoBar).setVisibility(View.GONE);
    };

    /** Usuwa wpisy i przez 15 s pokazuje „Cofnij”, które je przywraca 1:1. */
    private void deleteWithUndo(List<Entry> entries, String message) {
        java.util.List<Long> ids = new java.util.ArrayList<>();
        for (Entry e : entries) ids.add(e.id);
        store.deleteAll(ids);
        pendingUndo = null;
        lastDeleted = new java.util.ArrayList<>(entries);
        ((TextView) findViewById(R.id.undoText)).setText(message);
        findViewById(R.id.undoBar).setVisibility(View.VISIBLE);
        handler.removeCallbacks(hideUndo);
        handler.postDelayed(hideUndo, 15_000);
        lastTickMinute = -1;
        refresh();
    }

    /**
     * Szybka zmiana początku trwającej zmiany: sam zegar, zmiana trwa dalej. Godzina „po teraz”
     * oznacza poprzedni dzień (23:00 wybrane o 01:50). „Cofnij” przywraca poprzedni początek.
     */
    private void showRunningStartPicker(Entry run) {
        Calendar c = cal(run.start);
        TimePickerDialog tp = new TimePickerDialog(this, (picker, h, m) -> {
            long now = System.currentTimeMillis();
            Entry cur = WorkMath.running(store.all());
            if (cur == null || cur.id != run.id) return;              // w międzyczasie Clock Out
            long s = WorkMath.runningStartAt(cur.start, h, m, now, tz);
            String err = WorkMath.validate(store.all(), cur.id, s, 0, cur.breakMin, now, tz);
            if (err != null) {
                toast(err);
                return;
            }
            store.update(cur.withTimes(s, 0));
            lastDeleted = null;
            pendingUndo = () -> {
                Entry again = WorkMath.running(store.all());
                if (again != null && again.id == cur.id) store.update(again.withTimes(cur.start, 0));
            };
            ((TextView) findViewById(R.id.undoText)).setText("Początek zmiany: "
                    + Report.dayShort(s, tz) + " " + fmt("HH:mm").format(s) + " · trwa dalej");
            findViewById(R.id.undoBar).setVisibility(View.VISIBLE);
            handler.removeCallbacks(hideUndo);
            handler.postDelayed(hideUndo, 15_000);
            lastTickMinute = -1;
            refresh();
        }, c.get(Calendar.HOUR_OF_DAY), c.get(Calendar.MINUTE), true);
        tp.setTitle("Początek trwającej zmiany");
        tp.setButton(DialogInterface.BUTTON_NEUTRAL, "Więcej…", (d, w) -> showEntryDialog(run));
        tp.show();
    }

    /** Dzieli zmianę o północy; „Cofnij” scala ją z powrotem. */
    private void splitWithUndo(Entry original) {
        long now = System.currentTimeMillis();
        Entry[] parts = store.split(original, now, tz);
        if (parts == null) {
            toast("Tej zmiany nie da się podzielić o północy.");
            return;
        }
        lastDeleted = null;
        pendingUndo = () -> {
            // Scal z powrotem; jeśli druga (trwająca) część została już zakończona — z jej końcem.
            Entry second = null;
            for (Entry x : store.all()) if (x.id == parts[1].id) second = x;
            long end = second != null ? second.end : original.end;
            long origEnd = second != null ? second.origEnd : original.origEnd;
            store.deleteAll(java.util.Collections.singletonList(parts[1].id));
            store.update(new Entry(original.id, original.start, end, original.breakMin, original.rateCents,
                    original.origStart, origEnd, original.manual, 0));
        };
        weekStart = WorkMath.weekStart(parts[1].start, store.firstDay(), tz);
        ((TextView) findViewById(R.id.undoText)).setText("Podzielono: "
                + Report.dayShort(parts[0].start, tz) + " " + WorkMath.formatHm(WorkMath.minutes(parts[0], now))
                + " h + " + Report.dayShort(parts[1].start, tz) + " "
                + WorkMath.formatHm(WorkMath.minutes(parts[1], now)) + " h");
        findViewById(R.id.undoBar).setVisibility(View.VISIBLE);
        handler.removeCallbacks(hideUndo);
        handler.postDelayed(hideUndo, 15_000);
        lastTickMinute = -1;
        refresh();
    }

    private void undoDelete() {
        if (pendingUndo != null) {
            pendingUndo.run();
            toast("Cofnięto.");
        } else if (lastDeleted != null) {
            int n = store.restore(lastDeleted);
            toast(n == lastDeleted.size() ? "Przywrócono (" + n + ")."
                    : "Przywrócono " + n + " z " + lastDeleted.size()
                    + " — trwającej zmiany nie, bo trwa już nowa.");
        }
        handler.removeCallbacks(hideUndo);
        hideUndo.run();
        lastTickMinute = -1;
        refresh();
    }

    // ------------------------------------------------------------ ustawienia

    /** Dni w kolejności listy (od poniedziałku) jako stałe Calendar.DAY_OF_WEEK. */
    static final int[] WEEK_DAYS = {Calendar.MONDAY, Calendar.TUESDAY, Calendar.WEDNESDAY,
            Calendar.THURSDAY, Calendar.FRIDAY, Calendar.SATURDAY, Calendar.SUNDAY};

    private void showSettings() {
        View v = getLayoutInflater().inflate(R.layout.dialog_settings, null);
        EditText input = v.findViewById(R.id.rateInput);
        CheckBox rateThisWeek = v.findViewById(R.id.rateThisWeek);
        EditText layoverInput = v.findViewById(R.id.layoverInput);
        layoverInput.setText(WorkMath.rateForInput(store.layoverCents()));
        Spinner weekDay = v.findViewById(R.id.weekStart);
        TextView err = v.findViewById(R.id.rateError);
        input.setText(WorkMath.rateForInput(store.rateCents()));
        input.setSelection(input.getText().length());

        String[] names = new String[WEEK_DAYS.length];
        int selected = 0;
        for (int i = 0; i < WEEK_DAYS.length; i++) {
            names[i] = Report.DAYS_FULL[WEEK_DAYS[i]] + ", 00:00";
            if (WEEK_DAYS[i] == store.firstDay()) selected = i;
        }
        ArrayAdapter<String> days = new ArrayAdapter<>(this, android.R.layout.simple_spinner_item, names);
        days.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        weekDay.setAdapter(days);
        weekDay.setSelection(selected);

        RadioGroup themeGroup = v.findViewById(R.id.themeMode);
        int theme = ThemePrefs.get(this);
        themeGroup.check(theme == ThemePrefs.MODE_DARK ? R.id.themeDark
                : theme == ThemePrefs.MODE_LIGHT ? R.id.themeLight : R.id.themeSystem);

        AlertDialog dlg = new AlertDialog.Builder(this)
                .setTitle("Ustawienia · wersja " + BuildConfig.VERSION_NAME)
                .setView(v)
                .setPositiveButton("Zapisz", null)
                .setNegativeButton("Anuluj", null)
                .create();
        v.findViewById(R.id.exportBtn).setOnClickListener(x -> {
            dlg.dismiss();
            exportCsv();
        });
        v.findViewById(R.id.importBtn).setOnClickListener(x -> {
            dlg.dismiss();
            importCsv();
        });
        dlg.setOnShowListener(d -> dlg.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(x -> {
            long cents = WorkMath.parseRate(input.getText().toString());
            if (cents <= 0) {
                err.setText("Wpisz stawkę, np. 34 albo 34.50");
                err.setVisibility(View.VISIBLE);
                return;
            }
            long layover = WorkMath.parseRate(layoverInput.getText().toString());
            if (layover <= 0) {
                err.setText("Wpisz kwotę layover, np. 150");
                err.setVisibility(View.VISIBLE);
                return;
            }
            store.setLayoverCents(layover);   // dotyczy nowych layoverów; zapisane mają swoją kwotę
            if (cents != store.rateCents()) {
                // Historia zostaje przy starej stawce; bieżący tydzień — według wyboru.
                store.setRateCents(cents, rateThisWeek.isChecked() ? currentWeekStart() : Long.MAX_VALUE);
            }
            int first = WEEK_DAYS[weekDay.getSelectedItemPosition()];
            store.setFirstDay(first);
            weekStart = WorkMath.weekStart(weekStart, first, tz);
            int id = themeGroup.getCheckedRadioButtonId();
            int chosen = id == R.id.themeDark ? ThemePrefs.MODE_DARK
                    : id == R.id.themeLight ? ThemePrefs.MODE_LIGHT : ThemePrefs.MODE_SYSTEM;
            dlg.dismiss();
            if (chosen != ThemePrefs.get(this)) {
                ThemePrefs.set(this, chosen);
                recreate();   // nowy motyw wymaga ponownego utworzenia ekranu
                return;
            }
            refresh();
        }));
        dlg.show();
    }

    // ------------------------------------------------------------ kopia CSV

    private void exportCsv() {
        String name = "godziny-pracy-" + fmt("yyyy-MM-dd").format(System.currentTimeMillis()) + ".csv";
        Intent i = new Intent(Intent.ACTION_CREATE_DOCUMENT)
                .addCategory(Intent.CATEGORY_OPENABLE)
                .setType("text/csv")
                .putExtra(Intent.EXTRA_TITLE, name);
        startActivityForResult(i, REQ_EXPORT);
    }

    private void importCsv() {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT)
                .addCategory(Intent.CATEGORY_OPENABLE)
                .setType("*/*")
                .putExtra(Intent.EXTRA_MIME_TYPES, new String[]{"text/csv",
                        "text/comma-separated-values", "text/plain", "application/octet-stream"});
        startActivityForResult(i, REQ_IMPORT);
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (resultCode != RESULT_OK || data == null || data.getData() == null) return;
        Uri uri = data.getData();
        if (requestCode == REQ_EXPORT) {
            // BOM, żeby Excel rozpoznał UTF-8 (polskie znaki w kolumnie dnia).
            String csv = "\uFEFF" + Csv.export(store.all(), System.currentTimeMillis(), tz);
            try (OutputStream out = getContentResolver().openOutputStream(uri, "wt")) {
                if (out == null) throw new IOException("brak pliku");
                out.write(csv.getBytes(StandardCharsets.UTF_8));
                toast("Zapisano kopię: " + store.all().size() + " wpisów.");
            } catch (IOException | RuntimeException e) {
                toast("Nie udało się zapisać pliku.");
            }
        } else if (requestCode == REQ_IMPORT) {
            String text;
            try (InputStream in = getContentResolver().openInputStream(uri)) {
                if (in == null) throw new IOException("brak pliku");
                ByteArrayOutputStream buf = new ByteArrayOutputStream();
                byte[] b = new byte[8192];
                int n;
                while ((n = in.read(b)) > 0) {
                    buf.write(b, 0, n);
                    if (buf.size() > 5_000_000) throw new IOException("za duży");
                }
                text = new String(buf.toByteArray(), StandardCharsets.UTF_8);
            } catch (IOException | RuntimeException e) {
                toast("Nie udało się odczytać pliku.");
                return;
            }
            Csv.Result r = Csv.parse(text);
            if (r.error != null) {
                new AlertDialog.Builder(this).setTitle("Nie przywrócono")
                        .setMessage(r.error).setPositiveButton("OK", null).show();
                return;
            }
            new AlertDialog.Builder(this)
                    .setTitle("Przywrócić kopię?")
                    .setMessage("Obecne wpisy (" + store.all().size() + ") zostaną zastąpione "
                            + r.entries.size() + " wpisami z pliku.")
                    .setPositiveButton("Przywróć", (d, w) -> {
                        store.replaceAll(r.entries);
                        lastTickMinute = -1;
                        refresh();
                        toast("Przywrócono " + r.entries.size() + " wpisów.");
                    })
                    .setNegativeButton("Anuluj", null)
                    .show();
        }
    }

    // ------------------------------------------------------------ raport

    private void showReport() {
        long now = System.currentTimeMillis();
        List<Entry> week = WorkMath.inRange(store.all(), weekStart, WorkMath.addWeeks(weekStart, 1, tz));
        String report = Report.build(week, weekStart, now, tz)
                + "\nGodziny Pracy " + BuildConfig.VERSION_NAME + "\n";

        TextView t = text(report, 12, R.color.ink);
        t.setTypeface(Typeface.MONOSPACE);
        t.setTextIsSelectable(true);
        t.setPadding(dp(20), dp(12), dp(20), dp(8));
        HorizontalScrollView h = new HorizontalScrollView(this);
        h.addView(t);
        ScrollView sv = new ScrollView(this);
        sv.addView(h);

        new AlertDialog.Builder(this)
                .setTitle("Raport tygodnia")
                .setView(sv)
                .setPositiveButton("Udostępnij", (d, w) -> {
                    Intent send = new Intent(Intent.ACTION_SEND)
                            .setType("text/plain")
                            .putExtra(Intent.EXTRA_SUBJECT, "Godziny pracy " + Report.weekLabel(weekStart, tz))
                            .putExtra(Intent.EXTRA_TEXT, report);
                    startActivity(Intent.createChooser(send, "Wyślij raport"));
                })
                .setNeutralButton("Kopiuj", (d, w) -> {
                    ClipboardManager cm = getSystemService(ClipboardManager.class);
                    cm.setPrimaryClip(ClipData.newPlainText("Raport godzin", report));
                    toast("Skopiowano raport.");
                })
                .setNegativeButton("Zamknij", null)
                .show();
    }

    /** Raport miesiąca: domyślnie miesiąc oglądanego tygodnia (bieżący, gdy to bieżący tydzień). */
    private void showMonthReport() {
        long now = System.currentTimeMillis();
        long thisMonth = Report.monthStart(now, tz);
        long[] month = {weekStart == currentWeekStart() ? thisMonth : Report.monthStart(weekStart, tz)};
        String[] text = new String[1];

        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        LinearLayout nav = new LinearLayout(this);
        nav.setGravity(Gravity.CENTER_VERTICAL);
        nav.setPadding(dp(16), dp(4), dp(16), 0);
        Button prev = navButton("‹", getString(R.string.prev_month));
        Button next = navButton("›", getString(R.string.next_month));
        TextView label = text("", 17, R.color.ink);
        label.setGravity(Gravity.CENTER);
        label.setTypeface(Typeface.DEFAULT_BOLD);
        nav.addView(prev, new LinearLayout.LayoutParams(dp(48), dp(48)));
        nav.addView(label, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        nav.addView(next, new LinearLayout.LayoutParams(dp(48), dp(48)));
        box.addView(nav);

        TextView t = text("", 12, R.color.ink);
        t.setId(R.id.monthReportText);
        t.setTypeface(Typeface.MONOSPACE);
        t.setTextIsSelectable(true);
        t.setPadding(dp(20), dp(8), dp(20), dp(8));
        HorizontalScrollView h = new HorizontalScrollView(this);
        h.addView(t);
        ScrollView sv = new ScrollView(this);
        sv.addView(h);
        box.addView(sv);

        Runnable render = () -> {
            text[0] = Report.buildMonth(store.all(), month[0], store.firstDay(),
                    System.currentTimeMillis(), tz) + "\nGodziny Pracy " + BuildConfig.VERSION_NAME + "\n";
            t.setText(text[0]);
            label.setText(Report.monthLabel(month[0], tz));
            boolean last = month[0] >= thisMonth;
            next.setEnabled(!last);
            next.setAlpha(last ? 0.35f : 1f);
        };
        prev.setOnClickListener(v -> { month[0] = Report.addMonths(month[0], -1, tz); render.run(); });
        next.setOnClickListener(v -> { month[0] = Report.addMonths(month[0], 1, tz); render.run(); });
        render.run();

        new AlertDialog.Builder(this)
                .setTitle("Raport miesiąca")
                .setView(box)
                .setPositiveButton("Udostępnij", (d, w) -> {
                    Intent send = new Intent(Intent.ACTION_SEND)
                            .setType("text/plain")
                            .putExtra(Intent.EXTRA_SUBJECT, "Godziny pracy " + Report.monthLabel(month[0], tz))
                            .putExtra(Intent.EXTRA_TEXT, text[0]);
                    startActivity(Intent.createChooser(send, "Wyślij raport"));
                })
                .setNeutralButton("Kopiuj", (d, w) -> {
                    ClipboardManager cm = getSystemService(ClipboardManager.class);
                    cm.setPrimaryClip(ClipData.newPlainText("Raport godzin", text[0]));
                    toast("Skopiowano raport.");
                })
                .setNegativeButton("Zamknij", null)
                .show();
    }

    private Button navButton(String label, String description) {
        Button b = new Button(this, null, 0, R.style.Btn_Ghost);
        b.setText(label);
        b.setTextSize(20);
        b.setPadding(0, 0, 0, 0);
        b.setContentDescription(description);
        return b;
    }

    // ------------------------------------------------------------ pomocnicze

    private Calendar cal(long t) {
        Calendar c = Calendar.getInstance(tz);
        c.setTimeInMillis(t);
        return c;
    }

    private SimpleDateFormat fmt(String pattern) {
        SimpleDateFormat f = new SimpleDateFormat(pattern, Locale.US);
        f.setTimeZone(tz);
        return f;
    }

    private TextView text(String s, int sp, int color) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextSize(sp);
        t.setTextColor(getColor(color));
        return t;
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    private void toast(String s) {
        Toast.makeText(this, s, Toast.LENGTH_SHORT).show();
    }
}
