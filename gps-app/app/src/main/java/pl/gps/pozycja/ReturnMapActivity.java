package pl.gps.pozycja;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.os.SystemClock;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import org.json.JSONArray;
import org.json.JSONObject;
import org.osmdroid.config.Configuration;
import org.osmdroid.tileprovider.tilesource.XYTileSource;
import org.osmdroid.util.BoundingBox;
import org.osmdroid.util.GeoPoint;
import org.osmdroid.views.MapView;
import org.osmdroid.views.overlay.Marker;
import org.osmdroid.views.overlay.Polyline;

/** Mapa uruchamiana tylko na życzenie. Wyznaczenie trasy jest pojedynczym zapytaniem. */
public class ReturnMapActivity extends Activity {
    private static final String AGENT = "MojaPozycjaGPS/3.0 (+https://github.com/krzoskarol-beep/FDSFWDSFASD)";
    private static long nextRequest;
    private MapView map;
    private TextView status;
    private volatile HttpURLConnection connection;
    private volatile boolean closed;

    @Override protected void attachBaseContext(Context base) { super.attachBaseContext(ThemePrefs.wrap(base)); }

    static void ask(Activity a, android.location.Location here, ParkingStore.Spot target) {
        Intent i = new Intent(a, ReturnMapActivity.class)
                .putExtra("lat", target.latitude).putExtra("lon", target.longitude);
        if (here != null && here.hasAccuracy() && here.getAccuracy() <= 50
                && SystemClock.elapsedRealtime() - here.getElapsedRealtimeNanos()/1000000 < 30000) {
            i.putExtra("fromLat", here.getLatitude()).putExtra("fromLon", here.getLongitude());
        }
        consent(a, i, i.hasExtra("fromLat") ? R.string.route_consent : R.string.tiles_consent);
    }

    static void consent(Activity a, Intent i, int message) {
        new AlertDialog.Builder(a).setTitle(R.string.map).setMessage(message)
                .setNegativeButton(android.R.string.cancel, null)
                .setPositiveButton(R.string.open_map, (d,w) -> a.startActivity(i)).show();
    }

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setBackgroundColor(getColor(R.color.asphalt));
        setContentView(box);
        MainActivity.applySystemBarInsets(box);
        status = label(box, R.string.map_wait);
        status.setTextColor(getColor(R.color.lane_yellow));
        Configuration.getInstance().setUserAgentValue(AGENT);
        Configuration.getInstance().setOsmdroidBasePath(new File(getCacheDir(), "osm"));
        Configuration.getInstance().setOsmdroidTileCache(new File(getCacheDir(), "osm/tiles"));
        Configuration.getInstance().setExpirationExtendedDuration(7L * 86400000);
        map = new MapView(this);
        map.setTileSource(new XYTileSource("OSM", 1, 19, 256, ".png",
                new String[]{"https://tile.openstreetmap.org/"}));
        map.setMultiTouchControls(true);
        box.addView(map, new LinearLayout.LayoutParams(-1, 0, 1f));
        label(box, R.string.attribution).setOnClickListener(v -> {
            try { startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse("https://www.openstreetmap.org/copyright"))); }
            catch (android.content.ActivityNotFoundException ignored) {}
        });
        Fonts.apply(box);
        Intent i = getIntent();
        if (i.hasExtra("track")) {
            try {
                JSONObject item = TripLog.read(this, i.getIntExtra("vehicle", 0)).getJSONObject(i.getIntExtra("track", 0));
                JSONArray path = item.getJSONArray("points");
                List<GeoPoint> points = new ArrayList<>();
                for (int k=0;k<path.length();k++) {
                    JSONArray p = path.getJSONArray(k);
                    points.add(new GeoPoint(p.getDouble(0), p.getDouble(1)));
                }
                draw(points, Formatters.formatDistance(item.getDouble("meters")), R.string.track);
                pin(points.get(0), R.string.start);
                pin(points.get(points.size()-1), R.string.destination);
            } catch (Exception e) { status.setText(R.string.no_routes); }
            return;
        }
        GeoPoint target = new GeoPoint(i.getDoubleExtra("lat",0), i.getDoubleExtra("lon",0));
        map.getController().setZoom(17.0);
        map.getController().setCenter(target);
        pin(target, R.string.destination);
        if (!i.hasExtra("fromLat")) { status.setText(R.string.no_route); return; }
        GeoPoint from = new GeoPoint(i.getDoubleExtra("fromLat",0), i.getDoubleExtra("fromLon",0));
        pin(from, R.string.start);
        if (SystemClock.elapsedRealtime() < nextRequest || from.distanceToAsDouble(target) > 50000) {
            status.setText(R.string.no_route);
            return;
        }
        nextRequest = SystemClock.elapsedRealtime() + 1500;
        new Thread(() -> route(from, target), "walk-route").start();
    }

    private TextView label(LinearLayout box, int id) {
        TextView text = new TextView(this);
        text.setText(id);
        text.setTextSize(16);
        text.setTextColor(getColor(R.color.on_asphalt));
        int pad = Math.round(getResources().getDisplayMetrics().density*14);
        text.setPadding(pad,pad,pad,pad);
        box.addView(text, -1, -2);
        return text;
    }

    private void pin(GeoPoint at, int title) {
        Marker marker = new Marker(map);
        marker.setTitle(getString(title));
        marker.setPosition(at);
        marker.setAnchor(Marker.ANCHOR_CENTER, Marker.ANCHOR_BOTTOM);
        map.getOverlays().add(marker);
        if (title == R.string.destination) marker.showInfoWindow();
        map.invalidate();
    }

    private void draw(List<GeoPoint> points, String distance, int caption) {
        if (points.size()<2) { status.setText(R.string.no_route); return; }
        Polyline line = new Polyline();
        line.setPoints(points);
        line.getOutlinePaint().setColor(0xff1554a5);
        line.getOutlinePaint().setStrokeWidth(5*getResources().getDisplayMetrics().density);
        map.getOverlays().add(0,line);
        status.setText(getString(caption,distance));
        map.post(() -> {
            if (!closed) {
                map.zoomToBoundingBox(BoundingBox.fromGeoPoints(points), false, 80);
                if (map.getZoomLevelDouble()>18) map.getController().setZoom(18.0);
                map.invalidate();
            }
        });
    }

    private void route(GeoPoint from, GeoPoint target) {
        try {
            String path = String.format(Locale.US,
                    "https://routing.openstreetmap.de/routed-foot/route/v1/driving/%.6f,%.6f;%.6f,%.6f?overview=full&geometries=geojson",
                    from.getLongitude(),from.getLatitude(),target.getLongitude(),target.getLatitude());
            HttpURLConnection c = (HttpURLConnection)new URL(path).openConnection();
            connection = c;
            if (closed) return;
            c.setInstanceFollowRedirects(false);
            c.setConnectTimeout(7000);
            c.setReadTimeout(10000);
            c.setRequestProperty("User-Agent", AGENT);
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            try (InputStream in = c.getInputStream()) {
                byte[] buf = new byte[8192];
                int n;
                while ((n=in.read(buf))!=-1) {
                    if (closed || out.size()+n > 1500000) throw new java.io.IOException();
                    out.write(buf,0,n);
                }
            }
            JSONObject route = new JSONObject(out.toString("UTF-8")).getJSONArray("routes").getJSONObject(0);
            JSONArray pathPoints = route.getJSONObject("geometry").getJSONArray("coordinates");
            List<GeoPoint> points = new ArrayList<>();
            for (int k=0;k<pathPoints.length();k++) {
                JSONArray p = pathPoints.getJSONArray(k);
                points.add(new GeoPoint(p.getDouble(1), p.getDouble(0)));
            }
            String distance = Formatters.formatDistance(route.getDouble("distance"));
            runOnUiThread(() -> { if (!closed) draw(points, distance, R.string.walk); });
        } catch (Exception e) {
            runOnUiThread(() -> { if (!closed) status.setText(R.string.no_route); });
        } finally {
            if (connection != null) connection.disconnect();
        }
    }

    @Override protected void onResume() { super.onResume(); map.onResume(); }
    @Override protected void onPause() { map.onPause(); super.onPause(); }
    @Override protected void onDestroy() {
        closed = true;
        map.onDetach();
        super.onDestroy();
    }
}
