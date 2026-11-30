package pl.glosnybudzik.alarm;

import android.content.Context;
import android.content.SharedPreferences;

import java.util.List;

/** Alarmy i ustawienia w SharedPreferences. Każdy odczyt jest świeży (bez pamięci podręcznej). */
public final class AlarmStore {

    private static final String FILE = "budzik";
    private static final String K_ALARMS = "alarms";
    private static final String K_NEXT_ID = "next_id";
    private static final String K_SOUND = "sound";
    private static final String K_VIBRATE = "vibrate";
    private static final String K_FLASH = "flash";
    private static final String K_CHALLENGE = "challenge";
    private static final String K_SNOOZE_MIN = "snooze_min";
    private static final String K_SNOOZE_AT = "snooze_at";
    private static final String K_SNOOZE_LABEL = "snooze_label";
    private static final String K_ASKED_NOTIF = "asked_notifications";

    public static final int[] SNOOZE_CHOICES = {5, 10, 15};

    private final SharedPreferences sp;

    public AlarmStore(Context c) {
        sp = c.getApplicationContext().getSharedPreferences(FILE, Context.MODE_PRIVATE);
    }

    // ------------------------------------------------------------------ alarmy

    public List<Alarm> alarms() {
        return Alarm.decodeAll(sp.getString(K_ALARMS, ""));
    }

    public void saveAlarms(List<Alarm> alarms) {
        sp.edit().putString(K_ALARMS, Alarm.encodeAll(alarms)).apply();
    }

    public Alarm find(int id) {
        for (Alarm a : alarms()) if (a.id == id) return a;
        return null;
    }

    /** Dodaje albo podmienia alarm o tym samym id. */
    public void put(Alarm alarm) {
        List<Alarm> list = alarms();
        boolean replaced = false;
        for (int i = 0; i < list.size(); i++) {
            if (list.get(i).id == alarm.id) {
                list.set(i, alarm);
                replaced = true;
            }
        }
        if (!replaced) list.add(alarm);
        saveAlarms(list);
    }

    public void remove(int id) {
        List<Alarm> list = alarms();
        for (int i = list.size() - 1; i >= 0; i--) if (list.get(i).id == id) list.remove(i);
        saveAlarms(list);
    }

    public int newId() {
        int id = sp.getInt(K_NEXT_ID, 1);
        sp.edit().putInt(K_NEXT_ID, id + 1).apply();
        return id;
    }

    // ------------------------------------------------------------------ drzemka

    public long snoozeAt() {
        return sp.getLong(K_SNOOZE_AT, 0);
    }

    public String snoozeLabel() {
        return sp.getString(K_SNOOZE_LABEL, "");
    }

    public void setSnooze(long at, String label) {
        sp.edit().putLong(K_SNOOZE_AT, at).putString(K_SNOOZE_LABEL, label).apply();
    }

    public void clearSnooze() {
        sp.edit().remove(K_SNOOZE_AT).remove(K_SNOOZE_LABEL).apply();
    }

    // ------------------------------------------------------------------ ustawienia

    public int sound() {
        int s = sp.getInt(K_SOUND, LoudTone.SIREN);
        return s >= 0 && s < LoudTone.NAMES.length ? s : LoudTone.SIREN;
    }

    public void setSound(int s) {
        sp.edit().putInt(K_SOUND, s).apply();
    }

    public boolean vibrate() {
        return sp.getBoolean(K_VIBRATE, true);
    }

    public void setVibrate(boolean v) {
        sp.edit().putBoolean(K_VIBRATE, v).apply();
    }

    public boolean flash() {
        return sp.getBoolean(K_FLASH, true);
    }

    public void setFlash(boolean v) {
        sp.edit().putBoolean(K_FLASH, v).apply();
    }

    public boolean challenge() {
        return sp.getBoolean(K_CHALLENGE, true);
    }

    public void setChallenge(boolean v) {
        sp.edit().putBoolean(K_CHALLENGE, v).apply();
    }

    public int snoozeMinutes() {
        return sp.getInt(K_SNOOZE_MIN, 10);
    }

    public void setSnoozeMinutes(int m) {
        sp.edit().putInt(K_SNOOZE_MIN, m).apply();
    }

    public boolean askedNotifications() {
        return sp.getBoolean(K_ASKED_NOTIF, false);
    }

    public void setAskedNotifications() {
        sp.edit().putBoolean(K_ASKED_NOTIF, true).apply();
    }
}
