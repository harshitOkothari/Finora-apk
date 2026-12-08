package com.finora.app;

import android.content.Context;

import org.json.JSONArray;
import org.json.JSONObject;

/** Helpful nudges: "Food budget 85% used" right after a payment, and a short summary of your week on Sundays. */
final class Smart {
    private Smart() {}

    static void check(Context c) throws Exception {
        JSONObject res = new JSONObject(Py.handle(c, "GET", "/api/alerts/smart", ""));
        if (res.optInt("status") != 200) return;
        JSONObject d = res.getJSONObject("data");
        JSONArray done = new JSONArray();
        if (Prefs.budgetOn(c)) {
            JSONArray list = d.getJSONArray("budget");
            for (int i = 0; i < list.length(); i++) {
                JSONObject a = list.getJSONObject(i);
                Notifier.show(c, Notifier.nextId() + 300 + i, a.optString("title"), a.optString("text"), Notifier.openApp(c, 3));
                done.put(a.optString("key"));
            }
        }
        JSONObject w = d.optJSONObject("weekly");
        if (w != null && Prefs.weeklyOn(c)) {
            Notifier.show(c, Notifier.nextId() + 400, w.optString("title"), w.optString("text"), Notifier.wrap(c, 4));
            done.put(w.optString("key"));
        }
        if (done.length() > 0) Py.handle(c, "POST", "/api/reminders/people/sent", new JSONObject().put("keys", done).toString());
    }
}
