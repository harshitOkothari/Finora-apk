package com.finora.app;

import android.content.Context;
import android.content.SharedPreferences;

/** Small private switches kept on the phone. Your payments are NOT stored here, they live in Finora's database. */
final class Prefs {
    private Prefs() {}

    private static SharedPreferences p(Context c) {
        return c.getSharedPreferences("finora", Context.MODE_PRIVATE);
    }

    static int remindDays(Context c) { return p(c).getInt("remindDays", 3); }

    static void saveRemindDays(Context c, int remindDays) {
        p(c).edit().putInt("remindDays", Math.max(0, Math.min(remindDays, 14))).apply();
    }

    static boolean smsOn(Context c) { return p(c).getBoolean("smsOn", false); }
    static void setSmsOn(Context c, boolean on) { p(c).edit().putBoolean("smsOn", on).apply(); }
    static boolean alertsOn(Context c) { return p(c).getBoolean("alertsOn", false); }
    static void setAlertsOn(Context c, boolean on) { p(c).edit().putBoolean("alertsOn", on).apply(); }
    static boolean pinOn(Context c) { return p(c).getBoolean("pinOn", false); }
    static void setPinOn(Context c, boolean on) { p(c).edit().putBoolean("pinOn", on).apply(); }

    /** Save bank messages without asking (you can still Edit or Undo from the notification). On by default. */
    static boolean autoSave(Context c) { return p(c).getBoolean("autoSave", true); }
    static void setAutoSave(Context c, boolean on) { p(c).edit().putBoolean("autoSave", on).apply(); }
    /** Let Finora text people who owe you money. */
    static boolean autoSend(Context c) { return p(c).getBoolean("autoSend", false); }
    static void setAutoSend(Context c, boolean on) { p(c).edit().putBoolean("autoSend", on).apply(); }
    /** Hide Finora in the recent-apps list and block screenshots and screen recording. */
    static boolean secure(Context c) { return p(c).getBoolean("secure", false); }
    static void setSecure(Context c, boolean on) { p(c).edit().putBoolean("secure", on).apply(); }

    /** Newest inbox message already looked at by the routine scan (so nothing is saved twice). */
    static long lastScan(Context c) { return p(c).getLong("lastScan", 0); }
    static void setLastScan(Context c, long t) { p(c).edit().putLong("lastScan", t).apply(); }
    static boolean budgetOn(Context c) { return p(c).getBoolean("budgetOn", true); }
    static void setBudgetOn(Context c, boolean on) { p(c).edit().putBoolean("budgetOn", on).apply(); }
    static boolean weeklyOn(Context c) { return p(c).getBoolean("weeklyOn", true); }
    static void setWeeklyOn(Context c, boolean on) { p(c).edit().putBoolean("weeklyOn", on).apply(); }

    static boolean seen(Context c, String key) { return p(c).getBoolean("seen_" + key, false); }
    static void markSeen(Context c, String key) { p(c).edit().putBoolean("seen_" + key, true).apply(); }
}
