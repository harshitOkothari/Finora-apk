package com.finora.app;

import android.Manifest;
import android.content.Context;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.provider.ContactsContract;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.HashSet;
import java.util.Set;

/** Suggests names and phone numbers from your contacts while you type. Read only, on demand, and nothing is copied except the number you choose. */
final class ContactsLookup {
    private ContactsLookup() {}

    static boolean allowed(Context c) {
        return c.checkSelfPermission(Manifest.permission.READ_CONTACTS) == PackageManager.PERMISSION_GRANTED;
    }

    /** "98765 43210" or "+91-98765-43210" becomes "+919876543210" or "9876543210". */
    static String clean(String raw) {
        if (raw == null) return "";
        String s = raw.replaceAll("[^0-9+]", "");
        return s.startsWith("+") ? "+" + s.substring(1).replace("+", "") : s.replace("+", "");
    }

    /** Up to 8 matches as a JSON list: [{"name":"Ramu","phone":"+919876543210"}]. */
    static String search(Context c, String query) {
        JSONArray out = new JSONArray();
        if (!allowed(c) || query == null || query.trim().length() < 2) return out.toString();
        Cursor cur = null;
        try {
            cur = c.getContentResolver().query(ContactsContract.CommonDataKinds.Phone.CONTENT_URI,
                    new String[]{ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME, ContactsContract.CommonDataKinds.Phone.NUMBER},
                    ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME + " LIKE ?", new String[]{"%" + query.trim() + "%"},
                    ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME + " ASC");
            Set<String> seen = new HashSet<String>();
            while (cur != null && cur.moveToNext() && out.length() < 8) {
                String phone = clean(cur.getString(1));
                String tail = phone.length() > 10 ? phone.substring(phone.length() - 10) : phone;
                if (phone.length() < 10 || !seen.add(tail)) continue;          // skip short codes and the same number saved twice
                out.put(new JSONObject().put("name", cur.getString(0)).put("phone", phone));
            }
        } catch (Exception ignored) {
            // no suggestions
        } finally {
            if (cur != null) cur.close();
        }
        return out.toString();
    }
}
