package pl.glosnybudzik.alarm;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/**
 * Po restarcie telefonu, aktualizacji aplikacji, zmianie czasu lub strefy i po przyznaniu
 * zgody na dokładne alarmy system zapomina (albo trzeba przeliczyć) nasze alarmy: ustaw je od nowa.
 */
public class BootReceiver extends BroadcastReceiver {

    @Override
    public void onReceive(Context c, Intent intent) {
        String a = intent.getAction();
        if (a == null) return;
        switch (a) {
            case Intent.ACTION_BOOT_COMPLETED:
            case Intent.ACTION_MY_PACKAGE_REPLACED:
            case Intent.ACTION_TIME_CHANGED:
            case Intent.ACTION_TIMEZONE_CHANGED:
            case "android.app.action.SCHEDULE_EXACT_ALARM_PERMISSION_STATE_CHANGED":
                AlarmScheduler.rescheduleAll(c);
                break;
            default:
                break;
        }
    }
}
