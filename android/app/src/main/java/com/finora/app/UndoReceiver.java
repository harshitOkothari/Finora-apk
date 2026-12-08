package com.finora.app;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.os.Handler;
import android.os.Looper;
import android.widget.Toast;

/** The "Undo" button on an automatically saved payment: deletes that entry. */
public class UndoReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(final Context ctx, final Intent intent) {
        final int txn = intent.getIntExtra("txn", 0);
        final int nid = intent.getIntExtra("nid", 0);
        final PendingResult pending = goAsync();
        new Thread(new Runnable() {
            @Override
            public void run() {
                boolean ok = false;
                try {
                    ok = txn > 0 && Py.handle(ctx.getApplicationContext(), "DELETE", "/api/transactions/" + txn, "").contains("\"status\": 200");
                } catch (Exception ignored) {
                    // shown below
                }
                final boolean done = ok;
                Notifier.cancel(ctx, nid);
                new Handler(Looper.getMainLooper()).post(new Runnable() {
                    @Override
                    public void run() {
                        Toast.makeText(ctx, done ? "Entry removed" : "Could not remove it. Open Finora to delete it.", Toast.LENGTH_SHORT).show();
                    }
                });
                pending.finish();
            }
        }).start();
    }
}
