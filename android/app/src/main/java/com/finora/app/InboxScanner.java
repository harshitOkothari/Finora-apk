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
        return scan(c, false);
    }

    /** test = true looks back one hour and ignores the last-run mark (the duplicate guard still stops double entries). */
    static int scan(Context c, boolean test) {
        if (!allowed(c)) return -1;
        long now = System.currentTimeMillis();
        long since = test ? now - 60 * 60 * 1000L : Math.max(Prefs.lastScan(c), now - 10 * 60 * 1000L);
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
        if (!test) Prefs.setLastScan(c, Math.max(newest, now - 1000));
        return saved;
    }

    /** What a routine would see right now, as JSON. Saves nothing. */
    static String diagnose(Context c) {
        org.json.JSONObject o = new org.json.JSONObject();
        Cursor cur = null;
        try {
            boolean ok = allowed(c);
            o.put("allowed", ok);
            int total = 0, bank = 0;
            long newestBank = 0;
            if (ok) {
                cur = c.getContentResolver().query(Telephony.Sms.Inbox.CONTENT_URI, new String[]{"address", "body", "date"}, "date > ?",
                        new String[]{String.valueOf(System.currentTimeMillis() - 60 * 60 * 1000L)}, "date DESC");
                while (cur != null && cur.moveToNext()) {
                    total++;
                    if (SmsFilter.isBankSender(cur.getString(0)) && SmsFilter.isBankMessage(cur.getString(1))) {
                        bank++;
                        if (newestBank == 0) newestBank = cur.getLong(2);
                    }
                }
            }
            o.put("total", total);
            o.put("bank", bank);
            o.put("minutes", newestBank == 0 ? -1 : (System.currentTimeMillis() - newestBank) / 60000L);
        } catch (Throwable e) {
            try { o.put("error", String.valueOf(e.getMessage())); } catch (Exception ignored) { }
        } finally {
            if (cur != null) cur.close();
        }
        return o.toString();
    }
}
