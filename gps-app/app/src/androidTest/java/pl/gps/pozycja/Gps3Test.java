package pl.gps.pozycja;

import static org.junit.Assert.*;
import android.content.Context;
import androidx.test.core.app.ApplicationProvider;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import org.junit.After;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;

@RunWith(AndroidJUnit4.class)
public class Gps3Test {
    private final Context context = ApplicationProvider.getApplicationContext();

    @Before @After public void reset() {
        Fleet.prefs(context).edit().clear().apply();
        AutoParking.clearInVehicle(context);
        for (int id=0;id<Fleet.NAMES.length;id++) {
            ParkingStore store = new ParkingStore(context,id);
            store.clear();
            store.clearHistory();
        }
    }

    @Test public void trailerAndTractorNeverShareHistory() {
        Fleet.select(context, 1);
        Fleet.start(context);
        Fleet.select(context, Fleet.TRAILER);
        ParkingStore trailer = new ParkingStore(context);
        trailer.save(new ParkingStore.Spot(42, -88, 4, 1, "B12"));
        assertEquals(1, Fleet.automatic(context));
        assertEquals(1, Fleet.ride(context));
        Fleet.select(context, 2);
        assertEquals(1, Fleet.ride(context));
        assertNull(new ParkingStore(context).load());
        ParkingStore truck = new ParkingStore(context, Fleet.ride(context));
        truck.save(new ParkingStore.Spot(43, -89, 4, 2, "C"));
        assertEquals("B12", trailer.load().note);
        assertEquals("B12", trailer.history().get(0).note);
        assertEquals("C", truck.history().get(0).note);
        Fleet.start(context);
        assertEquals(2,Fleet.ride(context));
    }

    @Test public void cancelledTripCannotOverwriteParkingOnLateExit() {
        ParkingStore store = new ParkingStore(context);
        store.save(new ParkingStore.Spot(42,-88,5,1,"A"));
        AutoParking.skipRide(context,true);
        AutoParking.setInVehicle(context,false);
        DrivingService.saveParking(context,new ParkingDetector.Fix(43,-89,5,0,
                android.os.SystemClock.elapsedRealtime()),true);
        assertEquals("A",store.load().note);
        assertEquals(1,store.history().size());
    }

    @Test public void tripCollectionRequiresOptInAndStopsAtParking() throws Exception {
        ParkingDetector.Fix start = new ParkingDetector.Fix(42,-88,5,12,1000);
        ParkingDetector.Fix stop = new ParkingDetector.Fix(42.01,-88,5,0,61000);
        TripLog log = new TripLog();
        log.add(context,start);
        log.finish(context,stop);
        assertEquals(0,TripLog.read(context,0).length());
        Fleet.prefs(context).edit().putBoolean("record",true).apply();
        log.add(context,start);
        log.add(context,new ParkingDetector.Fix(42.02,-88,5,1,90000));
        log.finish(context,stop);
        org.json.JSONArray path = TripLog.read(context,0).getJSONObject(0).getJSONArray("points");
        assertEquals(2,path.length());
        assertEquals(42.01,path.getJSONArray(1).getDouble(0),0.000001);
        assertEquals(0,TripLog.read(context,1).length());
    }

    @Test public void optOutDuringDriveDropsBufferedCoordinates() {
        Fleet.prefs(context).edit().putBoolean("record",true).apply();
        TripLog log = new TripLog();
        log.add(context,new ParkingDetector.Fix(42,-88,5,12,1000));
        Fleet.prefs(context).edit().putBoolean("record",false).putLong("generation",1).apply();
        log.finish(context,new ParkingDetector.Fix(42.01,-88,5,0,61000));
        assertEquals(0,TripLog.read(context,0).length());
    }
}
