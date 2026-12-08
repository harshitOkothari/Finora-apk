package com.finora.app;

import android.content.Context;
import android.os.Build;
import android.telephony.SmsManager;

import java.util.ArrayList;

/** Sends a text message from the phone's own SIM (your carrier's normal SMS charges apply). Used for reminders to people who owe you. */
final class SmsSender {
    private SmsSender() {}

    /** Returns true when the message was handed to the phone's messaging system. */
    static boolean send(Context c, String phone, String text) {
        try {
            SmsManager sm = Build.VERSION.SDK_INT >= 31 ? c.getSystemService(SmsManager.class) : SmsManager.getDefault();
            ArrayList<String> parts = sm.divideMessage(text);
            if (parts.size() > 1) sm.sendMultipartTextMessage(phone, null, parts, null, null);
            else sm.sendTextMessage(phone, null, text, null, null);
            return true;
        } catch (Exception e) {
            return false;
        }
    }
}
