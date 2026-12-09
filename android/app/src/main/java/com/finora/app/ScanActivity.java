package com.finora.app;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.widget.Toast;

/**
 * "Auto-add" for Samsung Modes and Routines (and any app shortcut). It has no screen of its own: it reads the newest bank message,
 * saves it, shows the Edit/Undo notification, and closes. If there is nothing new it opens the small card for manual entry instead.
 */
public class ScanActivity extends Activity {
    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        final android.content.Context c = getApplicationContext();
        new Thread(new Runnable() {
            @Override
            public void run() {
                final int saved = InboxScanner.scan(c, getIntent().getBooleanExtra("test", false));
                runOnUiThread(new Runnable() {
                    @Override
                    public void run() {
                        if (saved > 0) {
                            Toast.makeText(ScanActivity.this, saved == 1 ? "Payment saved. Edit or Undo from the notification." : saved + " payments saved", Toast.LENGTH_LONG).show();
                        } else if (saved < 0) {
                            Toast.makeText(ScanActivity.this, "Allow Finora to read recent messages: Settings, then Automation", Toast.LENGTH_LONG).show();
                            startActivity(new Intent(ScanActivity.this, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                        } else if (getIntent().getBooleanExtra("test", false)) {
                            Toast.makeText(ScanActivity.this, "Test done. No new bank message in the last hour, so nothing was added.", Toast.LENGTH_LONG).show();
                        } else {
                            startActivity(new Intent(ScanActivity.this, QuickActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                        }
                        finish();
                    }
                });
            }
        }).start();
    }
}
