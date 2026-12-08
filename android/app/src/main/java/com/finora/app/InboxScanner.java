package com.finora.app;

import android.Manifest;
import android.content.Context;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.provider.Telephony;

/**
 * Used by Samsung Modes and Routines. The routine opens Finora's "Auto-add" shortcut when a bank message arrives. Samsung does not pass the
 * message along, so this looks at the last few minutes of the inbox, keeps only bank-style alerts and saves them. Everything else is ignored.
 */
final class InboxScanner {
    private InboxScanner() {}

    static boolean allowed(Context c) {
        return c.checkSelfPermission(Manifest.permission.READ_SMS) == PackageManager.PERMISSION_GRANTED;
    }

    /** Returns how many payments were saved, or -1 when Finora has no permission to read recent messages. */
    static int scan(Context c) {
        if (!allowed(c)) return -1;
        long now = System.currentTimeMillis();
        long since = Math.max(Prefs.lastScan(c), now - 10 * 60 * 1000L);
        int saved = 0;
        long newest = since;
        Cursor cur = null;
        try {
            cur = c.getContentResolver().query(Telephony.Sms.Inbox.CONTENT_URI, new String[]{"address", "body", "date"}, "date > ?", new String[]{String.valueOf(since)}, "date ASC");
            while (cur != null && cur.moveToNext()) {
                String from = cur.getString(0), body = cur.getString(1);
                long when = cur.getLong(2);
                if (when > newest) newest = when;
                if (!SmsFilter.isBankSender(from) || !SmsFilter.isBankMessage(body)) continue;   // chats, OTPs and offers are never kept
                if (SmsReceiver.process(c, body) == 1) saved++;
            }
        } catch (Exception ignored) {
            // nothing saved; the routine will fall back to the manual card
        } finally {
            if (cur != null) cur.close();
        }
        Prefs.setLastScan(c, Math.max(newest, now - 1000));
        return saved;
    }
}
