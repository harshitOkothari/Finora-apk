package com.finora.app;

import android.Manifest;
import android.app.Activity;
import android.content.ContentValues;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.provider.MediaStore;
import android.provider.Settings;
import android.util.Base64;
import android.view.View;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import android.widget.Toast;

import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.OutputStream;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** The Finora app: the screens (HTML files inside the app) plus the phone features a web page cannot do on its own. */
public class MainActivity extends Activity {
    private static final int REQ_SMS = 11;
    private static final int REQ_NOTIF = 12;
    private static final int REQ_PIN = 13;
    private static final int REQ_SEND = 14;
    private static final int REQ_READ = 15;
    private static final int REQ_CONTACTS = 16;
    private static final int REQ_PICK = 21;
    private static final String SAMPLE_SMS = "Rs 249.00 debited from a/c XX1234 to demo-shop@upi. UPI Ref 1. This is a Finora test message.";
    private static final ExecutorService WORK = Executors.newSingleThreadExecutor();     // one request at a time, in order
    private WebView web;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        applySecure();
        Alerts.schedule(this);                       // the daily check also removes payments older than 3 months
        web = new WebView(this);
        Web.configure(web);
        web.addJavascriptInterface(new Bridge(), "FinoraApp");
        web.setWebViewClient(new Web.Client(this) {
            @Override
            void external(Uri u) {
                openExternal(u);
            }
        });
        setContentView(web);
        if (state == null) web.loadUrl(getIntent().getBooleanExtra("wrap", false) ? Web.HOME + "#wrap" : Web.HOME);
        else web.restoreState(state);
        WORK.execute(new Runnable() {            // start Python while the screen draws
            @Override
            public void run() {
                try {
                    Py.handle(getApplicationContext(), "GET", "/api/health", "");
                } catch (Exception ignored) {
                    // the first real request will report the problem
                }
            }
        });
    }

    /** "Privacy screen": hides Finora in recent apps and blocks screenshots and screen recording. */
    private void applySecure() {
        if (Prefs.secure(this)) getWindow().setFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE, android.view.WindowManager.LayoutParams.FLAG_SECURE);
        else getWindow().clearFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE);
    }

    /** Result of the system contact picker (needs no permission): hands the chosen name and number to the page. */
    @Override
    protected void onActivityResult(int req, int result, Intent data) {
        super.onActivityResult(req, result, data);
        if (req != REQ_PICK || result != RESULT_OK || data == null || data.getData() == null) return;
        android.database.Cursor cur = null;
        try {
            cur = getContentResolver().query(data.getData(), new String[]{android.provider.ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME, android.provider.ContactsContract.CommonDataKinds.Phone.NUMBER}, null, null, null);
            if (cur != null && cur.moveToFirst()) {
                final String js = "window.onContactPicked&&window.onContactPicked(" + JSONObject.quote(cur.getString(0)) + "," + JSONObject.quote(ContactsLookup.clean(cur.getString(1))) + ")";
                web.post(new Runnable() {
                    @Override
                    public void run() {
                        web.evaluateJavascript(js, null);
                    }
                });
            }
        } catch (Exception ignored) {
            Toast.makeText(this, "Could not read that contact", Toast.LENGTH_SHORT).show();
        } finally {
            if (cur != null) cur.close();
        }
    }

    /** Tapping the Sunday notification while Finora is already open goes straight to the Wrap. */
    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        if (intent.getBooleanExtra("wrap", false)) web.evaluateJavascript("window.openWrap&&window.openWrap('week')", null);
    }

    @Override
    protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        web.saveState(out);
    }

    @Override
    public void onBackPressed() {
        web.evaluateJavascript("(function(){return window.finoraBack?window.finoraBack():false})()", new android.webkit.ValueCallback<String>() {
            @Override
            public void onReceiveValue(String value) {
                if (!"true".equals(value)) moveTaskToBack(true);
            }
        });
    }

    private void openExternal(Uri u) {
        try {
            String s = u.getScheme() == null ? "" : u.getScheme();
            Intent i = new Intent("mailto".equals(s) ? Intent.ACTION_SENDTO : Intent.ACTION_VIEW, u);
            startActivity(i);
        } catch (Exception e) {
            Toast.makeText(this, "No app can open this link", Toast.LENGTH_SHORT).show();
        }
    }

    private void tellWeb(final String what, final boolean ok) {
        web.post(new Runnable() {
            @Override
            public void run() {
                web.evaluateJavascript("window.onFinoraNative&&window.onFinoraNative('" + what + "'," + ok + ")", null);
            }
        });
    }

    private boolean hasSmsPermission() {
        return checkSelfPermission(Manifest.permission.RECEIVE_SMS) == PackageManager.PERMISSION_GRANTED;
    }

    private boolean notifGranted() {
        return Build.VERSION.SDK_INT < 33 || checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED;
    }

    @Override
    public void onRequestPermissionsResult(int code, String[] perms, int[] results) {
        super.onRequestPermissionsResult(code, perms, results);
        boolean ok = results.length > 0 && results[0] == PackageManager.PERMISSION_GRANTED;
        if (code == REQ_SMS) {
            Prefs.setSmsOn(this, ok);
            tellWeb("sms", ok);
        } else if (code == REQ_NOTIF) {
            Prefs.setAlertsOn(this, ok);
            tellWeb("alerts", ok);
        } else if (code == REQ_CONTACTS) {
            tellWeb("contacts", ok);
        } else if (code == REQ_READ) {
            tellWeb("read", ok);
        } else if (code == REQ_SEND) {
            Prefs.setAutoSend(this, ok);
            tellWeb("send", ok);
        } else if (code == REQ_PIN) {
            Prefs.setPinOn(this, ok);
            if (ok) Notifier.pin(this, true);
            tellWeb("pin", ok);
        }
    }

    /** Saves a PDF or backup in Downloads. On modern Android this needs no permission; PDFs are opened straight away. */
    private void saveToDownloads(String name, String mime, byte[] data) {
        try {
            Uri saved = null;
            if (Build.VERSION.SDK_INT >= 29) {
                ContentValues v = new ContentValues();
                v.put(MediaStore.Downloads.DISPLAY_NAME, name);
                v.put(MediaStore.Downloads.MIME_TYPE, mime);
                v.put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS);
                saved = getContentResolver().insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, v);
                if (saved == null) throw new Exception("no space");
                OutputStream o = getContentResolver().openOutputStream(saved);
                o.write(data);
                o.close();
            } else {
                File dir = Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS);
                dir.mkdirs();
                FileOutputStream o = new FileOutputStream(new File(dir, name));
                o.write(data);
                o.close();
            }
            Toast.makeText(this, "Saved in Downloads: " + name, Toast.LENGTH_LONG).show();
            if (saved != null && mime.startsWith("image/")) {                       // a Wrap picture: open the share sheet
                try {
                    Intent send = new Intent(Intent.ACTION_SEND).setType(mime).putExtra(Intent.EXTRA_STREAM, saved).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                    startActivity(Intent.createChooser(send, "Share your Wrap").addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION));
                } catch (Exception ignored) {
                    // saved in Downloads anyway
                }
            }
            if (saved != null && "application/pdf".equals(mime)) {
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW).setDataAndType(saved, mime).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION));
                } catch (Exception ignored) {
                    // no PDF viewer installed: the file is still in Downloads
                }
            }
        } catch (Exception e) {
            Toast.makeText(this, "Could not save the file", Toast.LENGTH_SHORT).show();
        }
    }

    /** Everything the screens can ask the phone to do. Only Finora's own pages can reach this. */
    private class Bridge {
        @JavascriptInterface
        public boolean isApp() {
            return true;
        }

        /** One request from the screens, answered by the Python inside the app. The answer comes back through window.__finReply. */
        @JavascriptInterface
        public void call(final int id, final String method, final String url, final String body) {
            WORK.execute(new Runnable() {
                @Override
                public void run() {
                    String res;
                    try {
                        res = Py.handle(getApplicationContext(), method, url, body);
                    } catch (Throwable e) {
                        res = "{\"status\":500,\"detail\":\"Something went wrong. Please close and open the app again.\"}";
                    }
                    final String js = "window.__finReply(" + id + "," + JSONObject.quote(res) + ")";
                    web.post(new Runnable() {
                        @Override
                        public void run() {
                            web.evaluateJavascript(js, null);
                        }
                    });
                }
            });
        }

        @JavascriptInterface
        public void saveFile(final String name, final String mime, final String b64) {
            final byte[] data = Base64.decode(b64, Base64.DEFAULT);
            runOnUiThread(new Runnable() {
                @Override
                public void run() {
                    saveToDownloads(name.replaceAll("[^A-Za-z0-9._-]", "_"), mime, data);
                }
            });
        }

        @JavascriptInterface
        public void openUrl(final String url) {
            runOnUiThread(new Runnable() {
                @Override
                public void run() {
                    Uri u = Uri.parse(url);
                    String s = u.getScheme();
                    if ("https".equals(s) || "http".equals(s) || "mailto".equals(s)) openExternal(u);
                }
            });
        }

        @JavascriptInterface
        public void saveSession(String token, String smsKey, int remindDays) {
            Prefs.saveRemindDays(MainActivity.this, remindDays);
        }

        @JavascriptInterface
        public void clearSession() {
            // nothing to sign out of: there is no account
        }

        @JavascriptInterface
        public boolean smsEnabled() {
            return Prefs.smsOn(MainActivity.this) && hasSmsPermission();
        }

        /** Returns "granted", or "asked" when Android is showing its permission question. The answer arrives through onFinoraNative. */
        @JavascriptInterface
        public String enableSms() {
            if (hasSmsPermission()) {
                Prefs.setSmsOn(MainActivity.this, true);
                return "granted";
            }
            runOnUiThread(new Runnable() {
                @Override
                public void run() {
                    requestPermissions(new String[]{Manifest.permission.RECEIVE_SMS}, REQ_SMS);
                }
            });
            return "asked";
        }

        @JavascriptInterface
        public void disableSms() {
            Prefs.setSmsOn(MainActivity.this, false);
        }

        @JavascriptInterface
        public boolean alertsEnabled() {
            return Prefs.alertsOn(MainActivity.this) && notifGranted();
        }

        @JavascriptInterface
        public String enableAlerts() {
            if (!notifGranted()) {
                runOnUiThread(new Runnable() {
                    @Override
                    public void run() {
                        requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, REQ_NOTIF);
                    }
                });
                return "asked";
            }
            Prefs.setAlertsOn(MainActivity.this, true);
            Alerts.schedule(MainActivity.this);
            return "granted";
        }

        @JavascriptInterface
        public void disableAlerts() {
            Prefs.setAlertsOn(MainActivity.this, false);           // the daily tidy-up keeps running, only the notifications stop
        }

        /** True when bank messages are saved without asking (Edit and Undo stay on the notification). */
        @JavascriptInterface
        public boolean autoSave() {
            return Prefs.autoSave(MainActivity.this);
        }

        @JavascriptInterface
        public void setAutoSave(boolean on) {
            Prefs.setAutoSave(MainActivity.this, on);
        }

        @JavascriptInterface
        public boolean autoSendEnabled() {
            return Prefs.autoSend(MainActivity.this) && checkSelfPermission(Manifest.permission.SEND_SMS) == PackageManager.PERMISSION_GRANTED;
        }

        /** Asks Android for permission to send text messages. Returns "granted" or "asked". */
        @JavascriptInterface
        public String enableAutoSend() {
            if (checkSelfPermission(Manifest.permission.SEND_SMS) == PackageManager.PERMISSION_GRANTED) {
                Prefs.setAutoSend(MainActivity.this, true);
                return "granted";
            }
            runOnUiThread(new Runnable() {
                @Override
                public void run() {
                    requestPermissions(new String[]{Manifest.permission.SEND_SMS}, REQ_SEND);
                }
            });
            return "asked";
        }

        @JavascriptInterface
        public void disableAutoSend() {
            Prefs.setAutoSend(MainActivity.this, false);
        }

        /** "Remind now": sends the message from the SIM if allowed. If that fails, or there is no permission, the messages app opens with it filled in.
         *  Returns "sent", "composer" or "failed: reason". */
        @JavascriptInterface
        public String sendSms(final String phone, final String text) {
            String why = "";
            if (checkSelfPermission(Manifest.permission.SEND_SMS) == PackageManager.PERMISSION_GRANTED) {
                why = SmsSender.sendWhy(MainActivity.this, phone, text);
                if (why.isEmpty()) return "sent";
            }
            String to = SmsSender.clean(phone);
            if (to.isEmpty()) return "failed: That does not look like a phone number";
            try {
                startActivity(new Intent(Intent.ACTION_SENDTO, Uri.parse("smsto:" + Uri.encode(to))).putExtra("sms_body", text).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                return "composer";
            } catch (Exception e) {
                return "failed: " + (why.isEmpty() ? "No messaging app found" : why);
            }
        }

        /** Samsung Modes and Routines: Finora needs to read the last few minutes of messages when the routine opens it. */
        @JavascriptInterface
        public boolean readSmsEnabled() {
            return InboxScanner.allowed(MainActivity.this);
        }

        @JavascriptInterface
        public String enableReadSms() {
            if (InboxScanner.allowed(MainActivity.this)) return "granted";
            runOnUiThread(new Runnable() {
                @Override
                public void run() {
                    requestPermissions(new String[]{Manifest.permission.READ_SMS}, REQ_READ);
                }
            });
            return "asked";
        }

        /** Opens Samsung's Modes and Routines app. Returns false when this phone does not have it. */
        @JavascriptInterface
        public boolean openRoutines() {
            String[] pk = {"com.samsung.android.app.routines", "com.samsung.android.app.routine"};
            for (String p : pk) {
                try {
                    Intent i = getPackageManager().getLaunchIntentForPackage(p);
                    if (i != null) {
                        startActivity(i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                        return true;
                    }
                } catch (Exception ignored) {
                    // try the next one
                }
            }
            return false;
        }

        /** Tells you what the routine would see: permission, recent messages, bank messages. Nothing is saved. Returns JSON. */
        @JavascriptInterface
        public String routineCheck() {
            return InboxScanner.diagnose(MainActivity.this);
        }

        /** Runs exactly what a routine runs, but looks back one hour so a test works even right after a real run. */
        @JavascriptInterface
        public void runRoutineTest() {
            startActivity(new Intent(MainActivity.this, ScanActivity.class).putExtra("test", true).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        }

        /** Asks Android to put the Quick add widget on the home screen. Returns "asked" or "manual" (add it from the widgets list). */
        @JavascriptInterface
        public String pinWidget() {
            try {
                android.appwidget.AppWidgetManager m = android.appwidget.AppWidgetManager.getInstance(MainActivity.this);
                if (Build.VERSION.SDK_INT >= 26 && m.isRequestPinAppWidgetSupported()) {
                    m.requestPinAppWidget(new android.content.ComponentName(MainActivity.this, QuickWidget.class), null, null);
                    return "asked";
                }
            } catch (Exception ignored) {
                // fall through
            }
            return "manual";
        }

        @JavascriptInterface
        public boolean smartBudget() {
            return Prefs.budgetOn(MainActivity.this);
        }

        @JavascriptInterface
        public void setSmartBudget(boolean on) {
            Prefs.setBudgetOn(MainActivity.this, on);
        }

        @JavascriptInterface
        public boolean smartWeekly() {
            return Prefs.weeklyOn(MainActivity.this);
        }

        @JavascriptInterface
        public void setSmartWeekly(boolean on) {
            Prefs.setWeeklyOn(MainActivity.this, on);
        }

        @JavascriptInterface
        public boolean contactsEnabled() {
            return ContactsLookup.allowed(MainActivity.this);
        }

        /** Asks Android for permission to look up contacts while you type. */
        @JavascriptInterface
        public String enableContacts() {
            if (ContactsLookup.allowed(MainActivity.this)) return "granted";
            runOnUiThread(new Runnable() {
                @Override
                public void run() {
                    requestPermissions(new String[]{Manifest.permission.READ_CONTACTS}, REQ_CONTACTS);
                }
            });
            return "asked";
        }

        @JavascriptInterface
        public String searchContacts(String query) {
            return ContactsLookup.search(MainActivity.this, query);
        }

        /** Opens the phone's own contact list. Needs no permission: you pick one contact and only that one is shared with Finora. */
        @JavascriptInterface
        public void pickContact() {
            runOnUiThread(new Runnable() {
                @Override
                public void run() {
                    try {
                        startActivityForResult(new Intent(Intent.ACTION_PICK, android.provider.ContactsContract.CommonDataKinds.Phone.CONTENT_URI), REQ_PICK);
                    } catch (Exception e) {
                        Toast.makeText(MainActivity.this, "No contacts app found", Toast.LENGTH_SHORT).show();
                    }
                }
            });
        }

        @JavascriptInterface
        public boolean secureEnabled() {
            return Prefs.secure(MainActivity.this);
        }

        @JavascriptInterface
        public void setSecure(boolean on) {
            Prefs.setSecure(MainActivity.this, on);
            runOnUiThread(new Runnable() {
                @Override
                public void run() {
                    applySecure();
                }
            });
        }

        @JavascriptInterface
        public boolean pinEnabled() {
            return Prefs.pinOn(MainActivity.this) && notifGranted();
        }

        @JavascriptInterface
        public String enablePin() {
            if (!notifGranted()) {
                runOnUiThread(new Runnable() {
                    @Override
                    public void run() {
                        requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, REQ_PIN);
                    }
                });
                return "asked";
            }
            Prefs.setPinOn(MainActivity.this, true);
            Notifier.pin(MainActivity.this, true);
            return "granted";
        }

        @JavascriptInterface
        public void disablePin() {
            Prefs.setPinOn(MainActivity.this, false);
            Notifier.pin(MainActivity.this, false);
        }

        @JavascriptInterface
        public void notify(String title, String body) {
            Notifier.show(MainActivity.this, Notifier.nextId(), title, body, Notifier.openApp(MainActivity.this, 1));
        }

        /** Sends a sample bank message through the real pipeline so you can see the notification and the card. */
        @JavascriptInterface
        public void testSms() {
            new Thread(new Runnable() {
                @Override
                public void run() {
                    SmsReceiver.process(getApplicationContext(), SAMPLE_SMS + " " + System.currentTimeMillis() % 1000);
                }
            }).start();
        }

        @JavascriptInterface
        public void openQuick() {
            startActivity(new Intent(MainActivity.this, QuickActivity.class));
        }

        @JavascriptInterface
        public void openAppSettings() {
            startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", getPackageName(), null)));
        }

        @JavascriptInterface
        public void setTheme(final boolean dark) {
            runOnUiThread(new Runnable() {
                @Override
                public void run() {
                    int bar = Color.parseColor(dark ? "#0B0C0E" : "#F7F7F5");
                    getWindow().setStatusBarColor(bar);
                    getWindow().setNavigationBarColor(bar);
                    View d = getWindow().getDecorView();
                    int flags = d.getSystemUiVisibility();
                    d.setSystemUiVisibility(dark ? (flags & ~View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR) : (flags | View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR));
                }
            });
        }
    }
}
