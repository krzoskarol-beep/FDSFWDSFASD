package pl.gps.pozycja;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.net.Uri;
import android.provider.MediaStore;
import android.widget.ImageView;
import android.widget.Toast;
import androidx.core.content.FileProvider;
import java.io.File;
import java.util.HashSet;
import java.util.Set;

final class ParkingPhoto {
    static final int REQUEST = 480;
    private static File folder(Context c, int id) {
        return new File(c.getNoBackupFilesDir(), "photos-" + id);
    }

    private static File photo(Context c, int id, long time) {
        return new File(folder(c, id), time + ".jpg");
    }

    static void prune(Context c, ParkingStore store) {
        File[] files = folder(c, store.vehicle).listFiles();
        if (files == null) return;
        Set<String> keep = new HashSet<>();
        ParkingStore.Spot current = store.load();
        if (current != null) keep.add(current.savedAt + ".jpg");
        for (ParkingStore.Spot s : store.history()) keep.add(s.savedAt + ".jpg");
        for (File f : files) if (!keep.contains(f.getName())) f.delete();
    }

    static void show(Activity a, int id, long time) {
        File f = photo(a, id, time);
        if (!f.exists()) {
            capture(a, id, time);
            return;
        }
        ImageView view = new ImageView(a);
        view.setAdjustViewBounds(true);
        view.setContentDescription(a.getString(R.string.photo));
        new Thread(() -> {
            Bitmap image = read(f);
            a.runOnUiThread(() -> {
                if (!a.isDestroyed() && !a.isFinishing()) view.setImageBitmap(image);
            });
        }, "parking-photo").start();
        new AlertDialog.Builder(a).setTitle(R.string.photo).setView(view)
                .setPositiveButton(android.R.string.ok, null)
                .setNegativeButton(R.string.delete_photo, (d,w) -> f.delete())
                .setNeutralButton(R.string.new_photo, (d,w) -> capture(a, id, time)).show();
    }

    private static Bitmap read(File f) {
        try {
            if (android.os.Build.VERSION.SDK_INT >= 28) {
                return android.graphics.ImageDecoder.decodeBitmap(android.graphics.ImageDecoder.createSource(f),
                        (decoder, info, source) -> decoder.setTargetSampleSize(Math.max(1,
                                Math.max(info.getSize().getWidth(), info.getSize().getHeight()) / 1400)));
            }
            BitmapFactory.Options o = new BitmapFactory.Options();
            o.inJustDecodeBounds = true;
            BitmapFactory.decodeFile(f.getPath(), o);
            o.inSampleSize = 1;
            while (Math.max(o.outWidth, o.outHeight) / o.inSampleSize > 1800) o.inSampleSize *= 2;
            o.inJustDecodeBounds = false;
            return BitmapFactory.decodeFile(f.getPath(), o);
        } catch (java.io.IOException | RuntimeException e) { return null; }
    }

    private static File temp(Context c) { return new File(c.getCacheDir(), "camera/parking.jpg"); }

    private static void capture(Activity a, int id, long time) {
        File file = temp(a);
        file.getParentFile().mkdirs();
        file.delete();
        Fleet.prefs(a).edit().putInt("photoId", id).putLong("photoTime", time).apply();
        try {
            Uri uri = FileProvider.getUriForFile(a, a.getPackageName() + ".camera", file);
            a.startActivityForResult(new Intent(MediaStore.ACTION_IMAGE_CAPTURE)
                    .putExtra(MediaStore.EXTRA_OUTPUT, uri)
                    .addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION), REQUEST);
        } catch (RuntimeException e) {
            Toast.makeText(a, R.string.photo_failed, Toast.LENGTH_SHORT).show();
        }
    }

    static void finish(Activity a, int result) {
        File f = temp(a);
        int id = Fleet.prefs(a).getInt("photoId", 0);
        long time = Fleet.prefs(a).getLong("photoTime", -1);
        if (result != Activity.RESULT_OK) { f.delete(); return; }
        folder(a, id).mkdirs();
        if (time < 0 || f.length() == 0 || !f.renameTo(photo(a, id, time))) {
            Toast.makeText(a, R.string.photo_failed, Toast.LENGTH_SHORT).show();
            f.delete();
            return;
        }
        prune(a, new ParkingStore(a, id));
        Toast.makeText(a, R.string.photo_saved, Toast.LENGTH_SHORT).show();
    }
}
