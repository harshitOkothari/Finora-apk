package com.finora.app;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;

import java.util.Calendar;

/** Schedules the once-a-day job (about 9 am): tidies payments older than 3 months and shows reminders if you turned them on. */
final class Alerts {
    private Alerts() {}

    private static PendingIntent pi(Context c) {
        return PendingIntent.getBroadcast(c, 7, new Intent(c, AlertReceiver.class), PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    }

    /** Every hour: only sends the texts to people you set an hourly (or every-few-hours) reminder for. The server side keeps quiet between 9 pm and 8 am. */
    private static PendingIntent hourly(Context c) {
        return PendingIntent.getBroadcast(c, 8, new Intent(c, AlertReceiver.class).putExtra("hourly", true), PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    }

    static void schedule(Context c) {
        AlarmManager hm = (AlarmManager) c.getSystemService(Context.ALARM_SERVICE);
        hm.setInexactRepeating(AlarmManager.RTC_WAKEUP, System.currentTimeMillis() + AlarmManager.INTERVAL_HOUR, AlarmManager.INTERVAL_HOUR, hourly(c));
        AlarmManager am = (AlarmManager) c.getSystemService(Context.ALARM_SERVICE);
        Calendar cal = Calendar.getInstance();
        cal.set(Calendar.HOUR_OF_DAY, 9);
        cal.set(Calendar.MINUTE, 0);
        cal.set(Calendar.SECOND, 0);
        if (cal.getTimeInMillis() < System.currentTimeMillis()) cal.add(Calendar.DAY_OF_YEAR, 1);
        am.setInexactRepeating(AlarmManager.RTC_WAKEUP, cal.getTimeInMillis(), AlarmManager.INTERVAL_DAY, pi(c));
    }

    static void cancel(Context c) {
        AlarmManager am = (AlarmManager) c.getSystemService(Context.ALARM_SERVICE);
        am.cancel(pi(c));
        am.cancel(hourly(c));
    }
}
