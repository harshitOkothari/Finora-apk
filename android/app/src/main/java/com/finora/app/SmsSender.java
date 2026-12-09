package com.finora.app;

import android.content.Context;
import android.os.Build;
import android.telephony.SmsManager;

import java.util.ArrayList;

/** Sends a text message from the phone's own SIM (your carrier's normal SMS charges apply). Used for reminders to people who owe you. */
final class SmsSender {
    private SmsSender() {}

    /** One clean number: digits only, 10-digit Indian numbers get +91. Returns "" when it cannot be a phone number. */
    static String clean(String raw) {
        if (raw == null) return "";
        String s = raw.replaceAll("[^0-9+]", "");
        boolean plus = s.startsWith("+");
        s = s.replaceAll("[^0-9]", "");
        if (!plus && s.startsWith("00") && s.length() > 12) { s = s.substring(2); plus = true; }
        if (!plus && s.length() == 11 && s.startsWith("0")) s = s.substring(1);
        if (!plus && s.length() == 12 && s.startsWith("91")) plus = true;
        if (s.length() < 10 || s.length() > 13) return "";
        if (!plus && s.length() == 10) return "+91" + s;
        return "+" + s;
    }

    private static SmsManager manager(Context c) {
        try {
            if (Build.VERSION.SDK_INT >= 22) {
                int sub = android.telephony.SubscriptionManager.getDefaultSmsSubscriptionId();
                if (sub != android.telephony.SubscriptionManager.INVALID_SUBSCRIPTION_ID) return SmsManager.getSmsManagerForSubscriptionId(sub);
            }
        } catch (Throwable ignored) {
            // fall back to the plain manager
        }
        try {
            if (Build.VERSION.SDK_INT >= 31) {
                SmsManager m = c.getSystemService(SmsManager.class);
                if (m != null) return m;
            }
        } catch (Throwable ignored) {
            // fall back
        }
        return SmsManager.getDefault();
    }

    /** Returns "" when the message was handed to the phone's messaging system, otherwise a short reason. */
    static String sendWhy(Context c, String phone, String text) {
        String to = clean(phone);
        if (to.isEmpty()) return "That does not look like a phone number";
        try {
            SmsManager sm = manager(c);
            if (sm == null) return "This phone cannot send text messages";
            ArrayList<String> parts = sm.divideMessage(text);
            if (parts.size() > 1) sm.sendMultipartTextMessage(to, null, parts, null, null);
            else sm.sendTextMessage(to, null, text, null, null);
            return "";
        } catch (Throwable e) {
            String m = e.getMessage();
            return m == null || m.length() > 80 ? "Android refused to send" : m;
        }
    }

    static boolean send(Context c, String phone, String text) {
        return sendWhy(c, phone, text).isEmpty();
    }
}
