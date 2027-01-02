package pl.gps.pozycja;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.widget.RemoteViews;
import java.util.Locale;

public class ParkingWidget extends AppWidgetProvider {
    static void refresh(Context c) {
        AppWidgetManager m = AppWidgetManager.getInstance(c);
        if (m != null) new ParkingWidget().onUpdate(c, m, m.getAppWidgetIds(new ComponentName(c, ParkingWidget.class)));
    }

    @Override public void onUpdate(Context c, AppWidgetManager manager, int[] ids) {
        if (ids.length == 0) return;
        ParkingStore store = new ParkingStore(c);
        ParkingStore.Spot spot = store.load();
        RemoteViews v = new RemoteViews(c.getPackageName(), R.layout.parking_widget);
        v.setTextViewText(R.id.widgetVehicle, Fleet.NAMES[store.vehicle]);
        String where = c.getString(R.string.widget_empty);
        if (spot != null) {
            where = spot.address.isEmpty()
                    ? String.format(Locale.US, "%.5f, %.5f", spot.latitude, spot.longitude) : spot.address;
            where += "\n" + android.text.format.DateFormat.format("dd.MM • HH:mm", spot.savedAt);
        }
        v.setTextViewText(R.id.widgetLocation, where);
        v.setOnClickPendingIntent(R.id.widgetBox, PendingIntent.getActivity(c, 40,
                new Intent(c, MainActivity.class).setAction(Intent.ACTION_MAIN),
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE));
        manager.updateAppWidget(ids, v);
    }
}
