package pl.gps.pozycja;

import android.content.Context;
import android.content.SharedPreferences;

final class Fleet {
    static final int TRAILER = 3;
    static final String[] NAMES = {"Samochód", "Ciągnik", "Motocykl", "Naczepa"};
    static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences("fleet", Context.MODE_PRIVATE);
    }

    static int current(Context c) { return prefs(c).getInt("current", 0); }
    static int automatic(Context c) { return prefs(c).getInt("automatic", 0); }
    static int ride(Context c) { return prefs(c).getInt("ride", automatic(c)); }

    static void start(Context c) {
        prefs(c).edit().putInt("ride", automatic(c)).apply();
    }

    static void select(Context c, int id) {
        if (id < 0 || id >= NAMES.length) return;
        SharedPreferences.Editor e = prefs(c).edit().putInt("current", id);
        if (id != TRAILER) e.putInt("automatic", id);
        e.apply();
        ParkingWidget.refresh(c);
    }

    private Fleet() {}
}
