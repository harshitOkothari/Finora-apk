package com.finora.app;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

import org.json.JSONArray;
import org.json.JSONObject;

import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

/** Once a day: tidies old payments (keeps 3 months), then looks at what is due soon (card bills, money owed to you, your own reminders). */
public class AlertReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(final Context ctx, Intent intent) {
        final boolean hourly = intent != null && intent.getBooleanExtra("hourly", false);
        final PendingResult pending = goAsync();
        new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    if (hourly) remindPeople(ctx.getApplicationContext());       // the hourly tick only sends the few-hours reminders
                    else check(ctx.getApplicationContext());
                } catch (Exception ignored) {
                    // we simply try again tomorrow
                } finally {
                    pending.finish();
                }
            }
        }).start();
    }

    static void check(Context c) throws Exception {
        JSONArray list = new JSONArray(Py.daily(c));          // always runs, so old payments are removed even if alerts are off
        remindPeople(c);
        try {
            Smart.check(c);
        } catch (Exception ignored) {
            // tried again tomorrow
        }
        if (!Prefs.alertsOn(c)) return;
        String today = new SimpleDateFormat("yyyyMMdd", Locale.US).format(new Date());
        int limit = Prefs.remindDays(c);
        for (int i = 0; i < list.length(); i++) {
            JSONObject a = list.getJSONObject(i);
            int days = a.optInt("days", 99);
            if (days > limit) continue;
            String key = a.optString("kind") + a.optInt("ref") + a.optString("date") + today;
            if (Prefs.seen(c, key)) continue;
            Prefs.markSeen(c, key);
            double amt = a.optDouble("amount", 0);
            String when = days < 0 ? (-days) + " days overdue" : days == 0 ? "due today" : days == 1 ? "due tomorrow" : "due in " + days + " days";
            int id = Notifier.nextId() + i;
            Notifier.show(c, id, a.optString("title", "Reminder"), (amt > 0 ? Money.inr(amt) + " \u00B7 " : "") + when, Notifier.openApp(c, id));
        }
    }

    /** Texts the people you switched "auto-remind" on for, once per due date, with your message. */
    static void remindPeople(Context c) throws Exception {
        if (!Prefs.autoSend(c) || c.checkSelfPermission(android.Manifest.permission.SEND_SMS) != android.content.pm.PackageManager.PERMISSION_GRANTED) return;
        JSONObject res = new JSONObject(Py.handle(c, "GET", "/api/reminders/people?days=" + Prefs.remindDays(c), ""));
        if (res.optInt("status") != 200) return;
        JSONArray due = res.getJSONArray("data");
        JSONArray sent = new JSONArray();
        for (int i = 0; i < due.length(); i++) {
            JSONObject d = due.getJSONObject(i);
            if (!SmsSender.send(c, d.optString("phone"), d.optString("text"))) continue;
            sent.put(d.optString("key"));
            Notifier.show(c, Notifier.nextId() + 100 + i, "Reminder sent to " + d.optString("name"), Money.inr(d.optDouble("amount", 0)) + " \u00B7 sent by text message", Notifier.openApp(c, 2));
        }
        if (sent.length() > 0) Py.handle(c, "POST", "/api/reminders/people/sent", new JSONObject().put("keys", sent).toString());
    }
}
