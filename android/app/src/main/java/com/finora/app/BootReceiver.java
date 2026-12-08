package com.finora.app;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/** After the phone restarts, put the daily check (and the quick-add notification, if you chose it) back. */
public class BootReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context ctx, Intent intent) {
        if (intent == null || !"android.intent.action.BOOT_COMPLETED".equals(intent.getAction())) return;
        Alerts.schedule(ctx);                         // also tidies old payments every day, so this is always on
        if (Prefs.pinOn(ctx)) Notifier.pin(ctx, true);
    }
}
