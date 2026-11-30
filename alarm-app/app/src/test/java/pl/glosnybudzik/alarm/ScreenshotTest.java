package pl.glosnybudzik.alarm;

import android.app.Activity;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.view.View;
import android.widget.EditText;
import android.widget.TextView;

import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;

import java.io.File;
import java.io.FileOutputStream;
import java.util.Arrays;

/**
 * Zrzuty ekranu do przeglądu wyglądu (nie sprawdzają niczego automatycznie).
 * Uruchomienie: ./gradlew testDebugUnitTest -Pscreenshots --tests '*ScreenshotTest*'
 */
@RunWith(RobolectricTestRunner.class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = 34, qualifiers = "pl-rPL-w411dp-h891dp-xxhdpi")
public class ScreenshotTest {

    @Test public void main() throws Exception {
        Activity a = Robolectric.buildActivity(MainActivity.class).get();
        new AlarmStore(a).saveAlarms(Arrays.asList(
                new Alarm(1, 6, 30, Alarm.WEEKDAYS, true, "Praca"),
                new Alarm(2, 9, 0, Alarm.WEEKEND, false, ""),
                new Alarm(3, 5, 15, Alarm.MON | Alarm.THU, true, "Siłownia")));
        a = Robolectric.buildActivity(MainActivity.class).setup().get();
        save(a.findViewById(R.id.root), a, "budzik-glowny.png");
    }

    @Test public void ringing() throws Exception {
        Activity a = Robolectric.buildActivity(RingActivity.class).setup().get();
        ((TextView) a.findViewById(R.id.label)).setText("Praca");
        ((TextView) a.findViewById(R.id.clock)).setText("6:30");
        save(a.findViewById(R.id.ringRoot), a, "budzik-dzwoni.png");

        // Potrząsanie (Robolectric nie ma akcelerometru, więc panel pokazujemy ręcznie).
        a.findViewById(R.id.shakePanel).setVisibility(View.VISIBLE);
        a.findViewById(R.id.dismiss).setVisibility(View.GONE);
        ((TextView) a.findViewById(R.id.shakeCount)).setText("12");
        android.widget.ProgressBar p = a.findViewById(R.id.shakeProgress);
        p.setMax(30);
        p.setProgress(18);
        save(a.findViewById(R.id.ringRoot), a, "budzik-potrzasanie.png");
        a.findViewById(R.id.shakePanel).setVisibility(View.GONE);
        a.findViewById(R.id.dismiss).setVisibility(View.VISIBLE);

        a.findViewById(R.id.buttons).setVisibility(View.GONE);
        a.findViewById(R.id.challengePanel).setVisibility(View.VISIBLE);
        ((TextView) a.findViewById(R.id.question)).setText(new Challenge(7, 14, 36).question());
        ((EditText) a.findViewById(R.id.answer)).setText("134");
        save(a.findViewById(R.id.ringRoot), a, "budzik-zadanie.png");
    }

    @Test public void icon() throws Exception {
        Activity a = Robolectric.buildActivity(MainActivity.class).get();
        android.graphics.drawable.Drawable d = a.getDrawable(R.drawable.ic_launcher);
        Bitmap bmp = Bitmap.createBitmap(432, 432, Bitmap.Config.ARGB_8888);
        d.setBounds(0, 0, 432, 432);
        d.draw(new Canvas(bmp));
        File dir = new File(System.getProperty("screenshots.dir", "screenshots"));
        //noinspection ResultOfMethodCallIgnored
        dir.mkdirs();
        try (FileOutputStream out = new FileOutputStream(new File(dir, "budzik-ikona.png"))) {
            bmp.compress(Bitmap.CompressFormat.PNG, 100, out);
        }
    }

    private static void save(View root, Activity a, String name) throws Exception {
        int w = Math.round(411 * a.getResources().getDisplayMetrics().density);
        int h = Math.round(891 * a.getResources().getDisplayMetrics().density);
        root.measure(View.MeasureSpec.makeMeasureSpec(w, View.MeasureSpec.EXACTLY),
                root.getId() == R.id.ringRoot
                        ? View.MeasureSpec.makeMeasureSpec(h, View.MeasureSpec.EXACTLY)
                        : View.MeasureSpec.makeMeasureSpec(0, View.MeasureSpec.UNSPECIFIED));
        root.layout(0, 0, w, root.getMeasuredHeight());
        Bitmap bmp = Bitmap.createBitmap(w, root.getMeasuredHeight(), Bitmap.Config.ARGB_8888);
        Canvas canvas = new Canvas(bmp);
        canvas.drawColor(a.getColor(R.color.bg));
        root.draw(canvas);
        File dir = new File(System.getProperty("screenshots.dir", "screenshots"));
        //noinspection ResultOfMethodCallIgnored
        dir.mkdirs();
        try (FileOutputStream out = new FileOutputStream(new File(dir, name))) {
            bmp.compress(Bitmap.CompressFormat.PNG, 100, out);
        }
    }
}
