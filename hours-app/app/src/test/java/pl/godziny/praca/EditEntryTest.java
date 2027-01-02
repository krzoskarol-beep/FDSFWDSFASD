package pl.godziny.praca;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;
import static org.robolectric.Shadows.shadowOf;

import android.app.AlertDialog;
import android.content.Context;
import android.os.Looper;
import android.view.View;
import android.view.ViewGroup;

import androidx.test.core.app.ApplicationProvider;

import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;
import org.robolectric.shadows.ShadowAlertDialog;

import java.util.Calendar;
import java.util.TimeZone;

/** Edycja wpisu przez prawdziwe okno: odejmowanie czasu od zakończonej i trwającej zmiany. */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 34)
public class EditEntryTest {

    private static final long H = WorkMath.HOUR, M = WorkMath.MINUTE;
    private EntryStore store;

    @Before public void setUp() {
        Context ctx = ApplicationProvider.getApplicationContext();
        ctx.getSharedPreferences(EntryStore.PREFS, Context.MODE_PRIVATE).edit().clear().commit();
        store = new EntryStore(ctx);
    }

    /** Otwiera okno edycji pierwszego wpisu (w razie potrzeby w poprzednim tygodniu). */
    private MainActivity last;

    private AlertDialog openEditor(long entryStart) {
        MainActivity a = Robolectric.buildActivity(MainActivity.class).setup().get();
        last = a;
        long week = WorkMath.weekStart(System.currentTimeMillis(), Calendar.SUNDAY, TimeZone.getDefault());
        if (entryStart < week) a.findViewById(R.id.prevWeek).performClick();
        ViewGroup list = a.findViewById(R.id.entryList);
        list.getChildAt(1).performClick();          // 0 = nagłówek dnia, 1 = wpis
        shadowOf(Looper.getMainLooper()).idle();    // pokazanie okna (podpięcie przycisku Zapisz)
        AlertDialog dlg = (AlertDialog) ShadowAlertDialog.getLatestAlertDialog();
        assertTrue(dlg.isShowing());
        return dlg;
    }

    private static void click(AlertDialog dlg, int id) {
        View v = dlg.findViewById(id);
        assertTrue(v.isEnabled());
        v.performClick();
    }

    @Test public void subtractFromFinishedShift() {
        long now = System.currentTimeMillis();
        long s = now - now % M - 5 * H;
        store.add(s, s + 4 * H);

        AlertDialog dlg = openEditor(s);
        click(dlg, R.id.minus15);
        click(dlg, R.id.minus15);
        dlg.getButton(AlertDialog.BUTTON_POSITIVE).performClick();
        shadowOf(Looper.getMainLooper()).idle();

        Entry e = store.all().get(0);
        assertEquals(s, e.start);
        assertEquals(3 * 60 + 30, WorkMath.minutes(e, 0));    // 4:00 − 0:30
    }

    @Test public void subtractFromRunningShiftMovesStart() {
        long now = System.currentTimeMillis();
        long s = now - 3 * H;
        store.add(s, 0);

        AlertDialog dlg = openEditor(s);
        click(dlg, R.id.endBtn);                    // koniec trwającej zmiany da się ustawić
        dlg = openEditor(s);                        // (zegar to osobne okno; wróć do edycji)
        click(dlg, R.id.minus60);
        dlg.getButton(AlertDialog.BUTTON_POSITIVE).performClick();
        shadowOf(Looper.getMainLooper()).idle();

        Entry e = store.all().get(0);
        assertTrue(e.isRunning());
        assertEquals(s + H, e.start);
    }

    @Test public void cannotSubtractMoreThanTheShift() {
        long now = System.currentTimeMillis();
        long s = now - now % M - 2 * H;
        store.add(s, s + 30 * M);

        AlertDialog dlg = openEditor(s);
        click(dlg, R.id.minus60);
        assertEquals(View.VISIBLE, dlg.findViewById(R.id.error).getVisibility());
        dlg.getButton(AlertDialog.BUTTON_POSITIVE).performClick();
        assertEquals(30, WorkMath.minutes(store.all().get(0), 0));   // bez zmian
    }

    @Test public void unpaidBreakIsSubtracted() {
        long now = System.currentTimeMillis();
        long s = now - now % M - 6 * H;
        store.add(s, s + 5 * H);

        AlertDialog dlg = openEditor(s);
        click(dlg, R.id.break30);
        dlg.getButton(AlertDialog.BUTTON_POSITIVE).performClick();
        shadowOf(Looper.getMainLooper()).idle();

        Entry e = store.all().get(0);
        assertEquals(30, e.breakMin);
        assertEquals(4 * 60 + 30, WorkMath.minutes(e, 0));
        assertTrue(!e.isEdited());   // godziny bez zmian, przerwa to nie poprawka zegara
    }

    @Test public void rateChangeKeepsHistory() {
        long now = System.currentTimeMillis();
        long old = now - 30L * 24 * H;
        store.add(old, old + 8 * H);
        store.setRateCents(4000, WorkMath.weekStart(now, store.firstDay(), java.util.TimeZone.getDefault()));
        assertEquals(3400, store.all().get(0).rateCents);    // stary wpis: stara stawka
        store.add(now - 2 * H, now - H);
        assertEquals(4000, store.all().get(1).rateCents);    // nowy: nowa stawka
    }

    // ------------------------------------------------------------ usuwanie całego dnia

    private static View findDayHeader(ViewGroup list, String ddMM) {
        for (int i = 0; i < list.getChildCount(); i++) {
            CharSequence cd = list.getChildAt(i).getContentDescription();
            if (cd != null && cd.toString().startsWith("Dzień ") && cd.toString().contains(ddMM)) {
                return list.getChildAt(i);
            }
        }
        throw new AssertionError("brak nagłówka dnia " + ddMM);
    }

    @Test public void deleteWholeDayAndUndo() {
        TimeZone tz = TimeZone.getDefault();
        long now = System.currentTimeMillis();
        long day = WorkMath.dayStart(now - 26 * H, tz);          // wczoraj albo przedwczoraj
        long other = WorkMath.addDays(day, -1, tz);
        store.add(day + 6 * H, day + 10 * H);
        store.add(day + 11 * H, day + 15 * H);
        store.add(other + 6 * H, other + 9 * H);                 // inny dzień zostaje

        MainActivity a = Robolectric.buildActivity(MainActivity.class).setup().get();
        long week = WorkMath.weekStart(now, Calendar.SUNDAY, tz);
        if (day < week) a.findViewById(R.id.prevWeek).performClick();
        java.text.SimpleDateFormat dm = new java.text.SimpleDateFormat("dd.MM", java.util.Locale.US);
        dm.setTimeZone(tz);
        findDayHeader(a.findViewById(R.id.entryList), dm.format(day)).performClick();
        shadowOf(Looper.getMainLooper()).idle();
        AlertDialog dlg = (AlertDialog) ShadowAlertDialog.getLatestAlertDialog();
        dlg.getButton(AlertDialog.BUTTON_POSITIVE).performClick();   // „Usuń cały dzień”
        shadowOf(Looper.getMainLooper()).idle();

        assertEquals(1, store.all().size());
        assertEquals(other + 6 * H, store.all().get(0).start);
        assertEquals(View.VISIBLE, a.findViewById(R.id.undoBar).getVisibility());

        a.findViewById(R.id.undoBtn).performClick();               // „Cofnij”
        assertEquals(3, store.all().size());
        assertEquals(View.GONE, a.findViewById(R.id.undoBar).getVisibility());
    }

    @Test public void undoNeverCreatesTwoRunningShifts() {
        long now = System.currentTimeMillis();
        Entry run = store.add(now - 2 * H, 0);
        store.deleteAll(java.util.Collections.singletonList(run.id));
        store.add(now - H, 0);                                    // nowy Clock In
        assertEquals(0, store.restore(java.util.Collections.singletonList(run)));
        assertEquals(1, store.all().size());
    }

    @Test public void monthReportDialogShowsAndNavigates() {
        long now = System.currentTimeMillis();
        store.add(now - 5 * H, now - H);
        MainActivity a = Robolectric.buildActivity(MainActivity.class).setup().get();
        a.findViewById(R.id.monthReportBtn).performClick();
        shadowOf(Looper.getMainLooper()).idle();
        AlertDialog dlg = (AlertDialog) ShadowAlertDialog.getLatestAlertDialog();
        android.widget.TextView t = dlg.findViewById(R.id.monthReportText);
        String thisMonth = Report.monthLabel(Report.monthStart(now, TimeZone.getDefault()), TimeZone.getDefault());
        assertTrue(t.getText().toString(), t.getText().toString().contains("RAPORT MIESIĘCZNY"));
        assertTrue(t.getText().toString().contains("Miesiąc: " + thisMonth));
        assertTrue(t.getText().toString().contains("4:00 h"));
    }

    @Test public void addLayoverThroughDialog() {
        long now = System.currentTimeMillis();
        TimeZone tz = TimeZone.getDefault();
        MainActivity a = Robolectric.buildActivity(MainActivity.class).setup().get();
        a.findViewById(R.id.addLayover).performClick();
        shadowOf(Looper.getMainLooper()).idle();
        AlertDialog dlg = (AlertDialog) ShadowAlertDialog.getLatestAlertDialog();
        assertEquals("150", ((android.widget.EditText) dlg.findViewById(R.id.layoverAmount)).getText().toString());
        dlg.getButton(AlertDialog.BUTTON_POSITIVE).performClick();
        shadowOf(Looper.getMainLooper()).idle();

        Entry e = store.all().get(0);
        assertTrue(e.isLayover());
        assertEquals(15000, e.flatCents);
        assertEquals(WorkMath.dayStart(now, tz), e.start);
        assertEquals("$150.00", ((android.widget.TextView) a.findViewById(R.id.weekPay)).getText().toString());

        // drugi layover tego samego dnia jest odrzucany
        a.findViewById(R.id.addLayover).performClick();
        shadowOf(Looper.getMainLooper()).idle();
        AlertDialog again = (AlertDialog) ShadowAlertDialog.getLatestAlertDialog();
        again.getButton(AlertDialog.BUTTON_POSITIVE).performClick();
        assertEquals(1, store.all().size());
        assertTrue(again.isShowing());
    }

    @Test public void splitOvernightShiftFromEditorAndUndo() {
        TimeZone tz = TimeZone.getDefault();
        long now = System.currentTimeMillis();
        long day = WorkMath.addDays(WorkMath.dayStart(now, tz), -2, tz);
        long s = day + 23 * H, e = WorkMath.addDays(day, 1, tz) + 7 * H;   // 23:00 → 07:00 następnego dnia
        Entry orig = store.add(s, e);

        AlertDialog dlg = openEditor(s);
        View split = dlg.findViewById(R.id.splitBtn);
        assertEquals(View.VISIBLE, split.getVisibility());
        split.performClick();
        shadowOf(Looper.getMainLooper()).idle();

        assertEquals(2, store.all().size());
        long mid = WorkMath.addDays(day, 1, tz);
        Entry a = null, b = null;
        for (Entry x : store.all()) { if (x.id == orig.id) a = x; else b = x; }
        assertEquals(mid, a.end);
        assertEquals(mid, b.start);
        assertEquals(e, b.end);
        assertEquals(8 * 60, WorkMath.minutes(a, 0) + WorkMath.minutes(b, 0));

        assertEquals(View.VISIBLE, last.findViewById(R.id.undoBar).getVisibility());
        last.findViewById(R.id.undoBtn).performClick();                           // Cofnij → scalenie
        assertEquals(1, store.all().size());
        assertEquals(s, store.all().get(0).start);
        assertEquals(e, store.all().get(0).end);
        assertTrue(!store.all().get(0).isEdited());
    }

    /** Dotknięcie licznika: zegar z początkiem; wybór godziny „po teraz” = wczoraj; zmiana trwa dalej. */
    @Test public void tapTimerChangesStartAndShiftContinues() {
        TimeZone tz = TimeZone.getDefault();
        long now = System.currentTimeMillis();
        long today = WorkMath.dayStart(now, tz);
        org.junit.Assume.assumeTrue(now - today > 2 * H && now - today < 22 * H);
        Entry run = store.add(now - 30 * M, 0);
        MainActivity a = Robolectric.buildActivity(MainActivity.class).setup().get();
        a.findViewById(R.id.timer).performClick();
        shadowOf(Looper.getMainLooper()).idle();
        android.app.TimePickerDialog tp = (android.app.TimePickerDialog) org.robolectric.shadows.ShadowDialog.getLatestDialog();
        java.util.Calendar later = java.util.Calendar.getInstance(tz);
        later.setTimeInMillis(now + H);                       // godzina „po teraz” ⇒ wczoraj
        tp.updateTime(later.get(java.util.Calendar.HOUR_OF_DAY), later.get(java.util.Calendar.MINUTE));
        tp.getButton(AlertDialog.BUTTON_POSITIVE).performClick();
        shadowOf(Looper.getMainLooper()).idle();

        Entry moved = WorkMath.running(store.all());
        assertEquals(1, store.all().size());
        assertTrue(moved.isRunning());                        // trwa dalej
        assertEquals(WorkMath.atTime(WorkMath.addDays(today, -1, tz), later.get(java.util.Calendar.HOUR_OF_DAY),
                later.get(java.util.Calendar.MINUTE), tz), moved.start);
        assertEquals(run.origStart, moved.origStart);         // zegar zostaje w śladzie
        assertEquals(View.VISIBLE, a.findViewById(R.id.undoBar).getVisibility());
        a.findViewById(R.id.undoBtn).performClick();          // Cofnij → poprzedni początek
        assertEquals(run.start, WorkMath.running(store.all()).start);
    }

    /** Domyślny tydzień od niedzieli: zmiana zaczęta w niedzielę 23:00 jest w tym samym tygodniu co poniedziałek. */
    @Test public void weekStartsOnSundayByDefault() {
        TimeZone tz = TimeZone.getDefault();
        assertEquals(Calendar.SUNDAY, store.firstDay());
        long sun23 = WorkMath.weekStart(System.currentTimeMillis(), Calendar.SUNDAY, tz) + 23 * H;
        long mon = WorkMath.addDays(sun23, 1, tz);
        assertEquals(WorkMath.weekStart(sun23, store.firstDay(), tz), WorkMath.weekStart(mon, store.firstDay(), tz));
    }

    /** Aktualizacja z 1.9: zapisany poniedziałek jest jednorazowo przestawiany na niedzielę, potem wybór zostaje. */
    @Test public void savedMondayMigratesOnceToSunday() {
        Context ctx = ApplicationProvider.getApplicationContext();
        ctx.getSharedPreferences(EntryStore.PREFS, Context.MODE_PRIVATE).edit()
                .putInt("first_day", Calendar.MONDAY).commit();          // jak po zapisaniu Ustawień w 1.9
        EntryStore s = new EntryStore(ctx);
        assertEquals(Calendar.SUNDAY, s.firstDay());
        s.setFirstDay(Calendar.MONDAY);                                    // świadomy wybór po aktualizacji
        assertEquals(Calendar.MONDAY, new EntryStore(ctx).firstDay());
    }

    /** „Nowy wpis” nachodzący na trwającą zmianę: przycisk przesuwa jej początek. */
    @Test public void newEntryOverlappingRunningOffersToMoveItsStart() {
        TimeZone tz = TimeZone.getDefault();
        long now = System.currentTimeMillis();
        org.junit.Assume.assumeTrue(now - WorkMath.dayStart(now, tz) > 3 * H);  // domyślny nowy wpis zaczyna się przed zmianą
        // trwająca zmiana zawsze wewnątrz domyślnego okna nowego wpisu (08:00–16:00 albo do „teraz”)
        Entry run = store.add(Math.min(WorkMath.atTime(now, 12, 0, tz), now - 30 * M), 0);
        MainActivity a = Robolectric.buildActivity(MainActivity.class).setup().get();
        a.findViewById(R.id.addEntry).performClick();
        shadowOf(Looper.getMainLooper()).idle();
        AlertDialog dlg = (AlertDialog) ShadowAlertDialog.getLatestAlertDialog();
        dlg.getButton(AlertDialog.BUTTON_POSITIVE).performClick();      // nachodzi ⇒ błąd + propozycja
        assertEquals(1, store.all().size());
        View fix = dlg.findViewById(R.id.fixBtn);
        assertEquals(View.VISIBLE, fix.getVisibility());
        fix.performClick();
        assertEquals(1, store.all().size());
        Entry moved = store.all().get(0);
        assertTrue(moved.isRunning());
        assertTrue(moved.start < run.start);
        assertEquals(run.origStart, moved.origStart);
    }

    @Test public void addTollAndDeductionThroughDialog() {
        MainActivity a = Robolectric.buildActivity(MainActivity.class).setup().get();
        a.findViewById(R.id.addExpense).performClick();
        shadowOf(Looper.getMainLooper()).idle();
        AlertDialog dlg = (AlertDialog) ShadowAlertDialog.getLatestAlertDialog();
        dlg.getButton(AlertDialog.BUTTON_POSITIVE).performClick();                // pusto ⇒ błąd
        assertEquals(0, store.all().size());
        ((android.widget.EditText) dlg.findViewById(R.id.expenseLabel)).setText("Autostrada (toll)");
        ((android.widget.EditText) dlg.findViewById(R.id.expenseAmount)).setText("12.50");
        dlg.getButton(AlertDialog.BUTTON_POSITIVE).performClick();
        shadowOf(Looper.getMainLooper()).idle();
        assertEquals(1, store.all().size());
        assertEquals(1250, store.all().get(0).expenseCents);
        assertEquals("$12.50", ((android.widget.TextView) a.findViewById(R.id.weekPay)).getText().toString());

        a.findViewById(R.id.addExpense).performClick();
        shadowOf(Looper.getMainLooper()).idle();
        AlertDialog d2 = (AlertDialog) ShadowAlertDialog.getLatestAlertDialog();
        ((android.widget.EditText) d2.findViewById(R.id.expenseLabel)).setText("Drug test");
        ((android.widget.EditText) d2.findViewById(R.id.expenseAmount)).setText("abc");     // błędna kwota
        ((android.widget.RadioButton) d2.findViewById(R.id.expenseDeduct)).setChecked(true);
        d2.getButton(AlertDialog.BUTTON_POSITIVE).performClick();
        assertEquals(1, store.all().size());                                     // nie zapisano −$0.01
        ((android.widget.EditText) d2.findViewById(R.id.expenseAmount)).setText("45");
        d2.getButton(AlertDialog.BUTTON_POSITIVE).performClick();
        shadowOf(Looper.getMainLooper()).idle();
        assertEquals(2, store.all().size());
        long sum = 0;
        for (Entry e : store.all()) sum += e.expenseCents;
        assertEquals(1250 - 4500, sum);
        assertEquals("-$32.50", ((android.widget.TextView) a.findViewById(R.id.weekPay)).getText().toString());
    }
}
