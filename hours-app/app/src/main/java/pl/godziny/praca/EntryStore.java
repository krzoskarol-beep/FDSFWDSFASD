package pl.godziny.praca;

import android.content.Context;
import android.content.SharedPreferences;

import java.util.ArrayList;
import java.util.Calendar;
import java.util.List;

/** Trwały zapis wpisów i ustawień (SharedPreferences, tylko na telefonie). */
public final class EntryStore {

    public static final long DEFAULT_RATE_CENTS = 3400; // $34.00/h

    static final String PREFS = "godziny";

    private static final String K_ENTRIES = "entries";
    private static final String K_NEXT_ID = "next_id";
    private static final String K_RATE = "rate_cents";
    private static final String K_FIRST_DAY = "first_day";
    private static final String K_LAYOVER = "layover_cents";
    private static final String K_WEEK_MIGRATED = "week_sunday_v1_10";

    public static final long DEFAULT_LAYOVER_CENTS = 15000; // $150 za dzień

    private final SharedPreferences sp;

    public EntryStore(Context ctx) {
        sp = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    /** Wszystkie wpisy. Stare wpisy (bez zapisanej stawki) dostają bieżącą stawkę. */
    public List<Entry> all() {
        return Entry.decode(sp.getString(K_ENTRIES, ""), rateCents());
    }

    private void save(List<Entry> list) {
        sp.edit().putString(K_ENTRIES, Entry.encode(list)).apply();
    }

    private long nextId() {
        long id = sp.getLong(K_NEXT_ID, 1);
        sp.edit().putLong(K_NEXT_ID, id + 1).apply();
        return id;
    }

    /** Clock In (end == 0) albo wpis z zegara: zapis zegara = podane godziny. */
    public Entry add(long start, long end) {
        Entry e = new Entry(nextId(), start, end, 0, rateCents(), start, end, false);
        List<Entry> list = all();
        list.add(e);
        save(list);
        return e;
    }

    /** Wpis dodany ręcznie (nie z zegara). */
    public Entry addManual(long start, long end, int breakMin) {
        Entry e = new Entry(nextId(), start, end, breakMin, rateCents(), start, end, true);
        List<Entry> list = all();
        list.add(e);
        save(list);
        return e;
    }

    /** Layover: dzień bez pracy płatny stałą kwotą (dodawany ręcznie). */
    public Entry addLayover(long day, long cents) {
        Entry e = Entry.layover(nextId(), day, rateCents(), cents);
        List<Entry> list = all();
        list.add(e);
        save(list);
        return e;
    }

    /** Koszt (np. autostrada, drug test): &gt; 0 zwrot do wypłaty, &lt; 0 potrącenie. */
    public Entry addExpense(long day, long cents, String label) {
        Entry e = Entry.expense(nextId(), day, rateCents(), cents, label);
        List<Entry> list = all();
        list.add(e);
        save(list);
        return e;
    }

    public long layoverCents() {
        return sp.getLong(K_LAYOVER, DEFAULT_LAYOVER_CENTS);
    }

    public void setLayoverCents(long cents) {
        sp.edit().putLong(K_LAYOVER, cents).apply();
    }

    /** Dzieli zmianę o północy (patrz WorkMath.splitAtMidnight); zwraca obie części albo null. */
    public Entry[] split(Entry e, long now, java.util.TimeZone tz) {
        Entry[] parts = WorkMath.splitAtMidnight(e, sp.getLong(K_NEXT_ID, 1), now, tz);
        if (parts == null) return null;
        nextId();
        List<Entry> list = all();
        for (int i = 0; i < list.size(); i++) if (list.get(i).id == e.id) list.set(i, parts[0]);
        list.add(parts[1]);
        save(list);
        return parts;
    }

    public void update(Entry changed) {
        List<Entry> list = all();
        for (int i = 0; i < list.size(); i++) {
            if (list.get(i).id == changed.id) list.set(i, changed);
        }
        save(list);
    }

    public void delete(long id) {
        List<Entry> out = new ArrayList<>();
        for (Entry e : all()) if (e.id != id) out.add(e);
        save(out);
    }

    /** Usuwa podane wpisy (np. cały dzień). */
    public void deleteAll(java.util.Collection<Long> ids) {
        List<Entry> out = new ArrayList<>();
        for (Entry e : all()) if (!ids.contains(e.id)) out.add(e);
        save(out);
    }

    /** Przywraca usunięte wpisy (Cofnij). Identyfikatory nie są używane ponownie, więc nie kolidują. */
    public int restore(List<Entry> deleted) {
        List<Entry> list = all();
        java.util.Set<Long> have = new java.util.HashSet<>();
        boolean running = false;
        for (Entry e : list) {
            have.add(e.id);
            running |= e.isRunning();
        }
        int n = 0;
        for (Entry e : deleted) {
            if (have.contains(e.id)) continue;
            if (e.isRunning() && running) continue;   // tylko jedna trwająca zmiana naraz
            list.add(e);
            n++;
        }
        save(list);
        return n;
    }

    /** Podmienia wszystkie wpisy (przywracanie kopii z pliku CSV). */
    public void replaceAll(List<Entry> entries) {
        long max = 0;
        for (Entry e : entries) max = Math.max(max, e.id);
        save(entries);
        sp.edit().putLong(K_NEXT_ID, Math.max(max + 1, sp.getLong(K_NEXT_ID, 1))).apply();
    }

    public long rateCents() {
        return sp.getLong(K_RATE, DEFAULT_RATE_CENTS);
    }

    /**
     * Nowa stawka dla kolejnych wpisów. Wpisy zaczęte od {@code applyFrom} (np. początek
     * bieżącego tygodnia; {@code Long.MAX_VALUE} = żadne) też ją dostają; starsze zostają.
     */
    public void setRateCents(long cents, long applyFrom) {
        // Najpierw utrwal stare wpisy z dotychczasową stawką (stary format jej nie zapisywał).
        List<Entry> list = all();
        for (int i = 0; i < list.size(); i++) {
            if (list.get(i).start >= applyFrom) list.set(i, list.get(i).withRate(cents));
        }
        save(list);
        sp.edit().putLong(K_RATE, cents).apply();
    }

    /**
     * Pierwszy dzień tygodnia roboczego (Calendar.SUNDAY … SATURDAY). Domyślnie niedziela —
     * w USA tydzień pracy to zwykle niedziela–sobota, więc zmiana zaczęta w niedzielę należy
     * do nowego tygodnia. Do wersji 1.9 domyślny był poniedziałek: zapisany poniedziałek jest
     * jednorazowo przestawiany na niedzielę (na prośbę użytkownika), potem wybór jest szanowany.
     */
    public int firstDay() {
        if (!sp.getBoolean(K_WEEK_MIGRATED, false)) {
            SharedPreferences.Editor ed = sp.edit().putBoolean(K_WEEK_MIGRATED, true);
            if (sp.getInt(K_FIRST_DAY, Calendar.SUNDAY) == Calendar.MONDAY) ed.putInt(K_FIRST_DAY, Calendar.SUNDAY);
            ed.apply();
        }
        return sp.getInt(K_FIRST_DAY, Calendar.SUNDAY);
    }

    public void setFirstDay(int day) {
        sp.edit().putInt(K_FIRST_DAY, day).apply();
    }
}
