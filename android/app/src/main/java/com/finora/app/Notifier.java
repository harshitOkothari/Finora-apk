package com.finora.app;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.os.Build;

/** Shows notifications and builds the taps that open the small quick-add card or the app. */
final class Notifier {
    private Notifier() {}

    private static final String CHANNEL = "finora_alerts";
    private static final String PIN_CHANNEL = "finora_quick";
    private static final int PIN_ID = 4242;

    static int nextId() {
        return (int) (System.currentTimeMillis() & 0x7fffffff);
    }

    private static void ensureChannel(Context c) {
        if (Build.VERSION.SDK_INT >= 26) {
            NotificationManager nm = (NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE);
            nm.createNotificationChannel(new NotificationChannel(CHANNEL, "Payments and reminders", NotificationManager.IMPORTANCE_HIGH));
        }
    }

    static void show(Context c, int id, String title, String text, PendingIntent tap) {
        ensureChannel(c);
        Notification.Builder b = Build.VERSION.SDK_INT >= 26 ? new Notification.Builder(c, CHANNEL) : new Notification.Builder(c);
        b.setSmallIcon(R.drawable.ic_stat_f).setContentTitle(title).setContentText(text).setAutoCancel(true)
                .setStyle(new Notification.BigTextStyle().bigText(text));
        if (tap != null) b.setContentIntent(tap);
        if (Build.VERSION.SDK_INT < 26) b.setPriority(Notification.PRIORITY_HIGH);
        NotificationManager nm = (NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE);
        nm.notify(id, b.build());
    }

    /** Tap opens the small quick-add card. If an entry is waiting (from a bank message), the card shows it. */
    static PendingIntent quick(Context c, int req) {
        Intent i = new Intent(c, QuickActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        return PendingIntent.getActivity(c, req, i, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    }

    /** A quiet notification that stays in the shade. Tap it from anywhere to add a payment. */
    static void pin(Context c, boolean on) {
        NotificationManager nm = (NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE);
        if (!on) {
            nm.cancel(PIN_ID);
            return;
        }
        if (Build.VERSION.SDK_INT >= 26) nm.createNotificationChannel(new NotificationChannel(PIN_CHANNEL, "Quick add", NotificationManager.IMPORTANCE_LOW));
        Notification.Builder b = Build.VERSION.SDK_INT >= 26 ? new Notification.Builder(c, PIN_CHANNEL) : new Notification.Builder(c);
        b.setSmallIcon(R.drawable.ic_stat_f).setContentTitle("Finora").setContentText("Tap to add a payment").setOngoing(true).setShowWhen(false)
                .setContentIntent(quick(c, PIN_ID));
        if (Build.VERSION.SDK_INT < 26) b.setPriority(Notification.PRIORITY_LOW);
        nm.notify(PIN_ID, b.build());
    }

    /** Opens the small card with one saved payment loaded, so it can be corrected. */
    static PendingIntent edit(Context c, int req, int txnId) {
        Intent i = new Intent(c, QuickActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP).putExtra("edit", txnId);
        return PendingIntent.getActivity(c, req, i, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    }

    /** "Saved automatically" notification with Edit and Undo, so an auto-saved entry is never a surprise. */
    static void saved(Context c, int id, int txnId, String title, String text) {
        ensureChannel(c);
        Notification.Builder b = Build.VERSION.SDK_INT >= 26 ? new Notification.Builder(c, CHANNEL) : new Notification.Builder(c);
        PendingIntent editPi = edit(c, id, txnId);
        Intent u = new Intent(c, UndoReceiver.class).putExtra("txn", txnId).putExtra("nid", id);
        PendingIntent undoPi = PendingIntent.getBroadcast(c, id, u, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        b.setSmallIcon(R.drawable.ic_stat_f).setContentTitle(title).setContentText(text).setAutoCancel(true).setContentIntent(editPi)
                .setStyle(new Notification.BigTextStyle().bigText(text))
                .addAction(new Notification.Action.Builder(null, "Edit", editPi).build())
                .addAction(new Notification.Action.Builder(null, "Undo", undoPi).build());
        if (Build.VERSION.SDK_INT < 26) b.setPriority(Notification.PRIORITY_HIGH);
        ((NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE)).notify(id, b.build());
    }

    static void cancel(Context c, int id) {
        ((NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE)).cancel(id);
    }

    /** Opens the app straight into the Wrap story. */
    static PendingIntent wrap(Context c, int req) {
        Intent i = new Intent(c, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP).putExtra("wrap", true);
        return PendingIntent.getActivity(c, req, i, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    }

    static PendingIntent openApp(Context c, int req) {
        Intent i = new Intent(c, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        return PendingIntent.getActivity(c, req, i, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    }
}
