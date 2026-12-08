package com.finora.app;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.provider.Telephony;
import android.telephony.SmsMessage;

import org.json.JSONObject;

/**
 * Runs when a text message arrives (only if you turned on SMS capture). Only bank-style alerts are kept: they are read on the phone itself,
 * saved as "waiting for your OK", and a notification opens the small card. Chats, OTPs and everything else are dropped on the spot.
 */
public class SmsReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(final Context ctx, Intent intent) {
        if (intent == null || !"android.provider.Telephony.SMS_RECEIVED".equals(intent.getAction())) return;
        if (!Prefs.smsOn(ctx)) return;
        SmsMessage[] parts = Telephony.Sms.Intents.getMessagesFromIntent(intent);
        if (parts == null || parts.length == 0) return;
        String from = parts[0].getOriginatingAddress();
        StringBuilder sb = new StringBuilder();
        for (SmsMessage m : parts) {
            String t = m.getMessageBody();
            if (t != null) sb.append(t);
        }
        final String body = sb.toString();
        if (!SmsFilter.isBankSender(from) || !SmsFilter.isBankMessage(body)) return;   // never keep chats, OTPs or anything else
        final PendingResult pending = goAsync();
        new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    process(ctx.getApplicationContext(), body);
                } finally {
                    pending.finish();
                }
            }
        }).start();
    }

    /** Also used by the "Send a test" button. */
    /** Returns 1 when a payment was saved (or is waiting for your OK), 2 when it was already saved, 0 when it is not a payment. */
    static int process(Context c, String body) {
        try {
            boolean auto = Prefs.autoSave(c);
            JSONObject o = new JSONObject(Py.sms(c, body, auto));
            if (o.optBoolean("dup")) return 2;                      // the same payment was already saved from another message
            String shop = o.optString("merchant", "");
            boolean credit = "credit".equals(o.optString("type"));
            int id = Notifier.nextId();
            String amount = Money.inr(o.optDouble("amount", 0));
            if (o.optBoolean("auto")) {
                String cat = o.optString("category", "");
                String title = (credit ? "Received " : "Saved ") + amount + (shop.isEmpty() ? "" : " \u00B7 " + shop);
                Notifier.saved(c, id, o.optInt("id"), title, (cat.isEmpty() ? "Added to Finora" : "Added under " + cat) + ". Tap Edit to change it, or Undo.");
            } else {
                String title = (credit ? "Received " : "Spent ") + amount + (shop.isEmpty() ? "" : " \u00B7 " + shop);
                Notifier.show(c, id, title, "Tap to confirm in one step", Notifier.quick(c, id));
            }
            try {
                Smart.check(c);                                     // budget alerts right after a payment
            } catch (Exception ignored) {
                // the daily check will try again
            }
            return 1;
        } catch (Exception e) {
            return 0;                                               // not a payment we can read: nothing is saved and nothing is shown
        }
    }
}
