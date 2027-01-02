package pl.gps.pozycja;

import android.content.Context;
import android.os.SystemClock;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;
import java.util.ArrayList;

/** Ślad jest próbkowany w RAM i utrwalany tylko przy zatwierdzonym postoju. */
final class TripLog {
    private final ArrayList<ParkingDetector.Fix> points = new ArrayList<>();
    private long interval = 10_000;
    private long generation = -1;

    static String key(int id) { return "tracks-" + id; }
    static JSONArray read(Context c, int id) {
        try { return new JSONArray(Fleet.prefs(c).getString(key(id), "[]")); }
        catch (JSONException e) { return new JSONArray(); }
    }

    void add(Context c, ParkingDetector.Fix fix) {
        long current = Fleet.prefs(c).getLong("generation", 0);
        if (generation != current) {
            points.clear();
            interval = 10_000;
            generation = current;
        }
        if (!Fleet.prefs(c).getBoolean("record", false)) return;
        if (!points.isEmpty() && fix.timeMs - points.get(points.size()-1).timeMs < interval) return;
        if (points.size() >= 400) {
            for (int i = points.size()-1; i > 0; i -= 2) points.remove(i);
            interval *= 2;
        }
        points.add(fix);
    }

    void finish(Context c, ParkingDetector.Fix stop) {
        if (!Fleet.prefs(c).getBoolean("record", false)
                || generation != Fleet.prefs(c).getLong("generation", 0)) return;
        try {
            JSONArray coords = new JSONArray();
            double meters = 0;
            ParkingDetector.Fix prev = null;
            for (ParkingDetector.Fix f : points) {
                if (f.timeMs >= stop.timeMs) break;
                if (prev != null) meters += distance(prev, f);
                coords.put(pair(f));
                prev = f;
            }
            if (prev == null) return;
            meters += distance(prev, stop);
            coords.put(pair(stop));
            int id = Fleet.ride(c);
            JSONArray old = read(c, id);
            JSONArray updated = new JSONArray().put(new JSONObject()
                    .put("at", System.currentTimeMillis() - (SystemClock.elapsedRealtime() - stop.timeMs))
                    .put("meters", Math.round(meters)).put("points", coords));
            for (int i = 0; i < Math.min(9, old.length()); i++) updated.put(old.get(i));
            Fleet.prefs(c).edit().putString(key(id), updated.toString()).apply();
        } catch (JSONException e) { EventLog.log(c, "Nie udało się zapisać trasy"); }
    }

    private static double distance(ParkingDetector.Fix a, ParkingDetector.Fix b) {
        return Geo.distanceMeters(a.latitude, a.longitude, b.latitude, b.longitude);
    }

    private static JSONArray pair(ParkingDetector.Fix f) throws JSONException {
        return new JSONArray().put(f.latitude).put(f.longitude);
    }
}
