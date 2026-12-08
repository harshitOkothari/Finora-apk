package com.finora.app;

import android.content.Context;
import android.content.res.AssetManager;

import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;

/** The door to Finora's brain. All the money logic is Python (in app/src/main/python) and runs inside the app, on the phone. */
final class Py {
    private Py() {}

    private static PyObject api;

    private static synchronized PyObject api(Context c) throws Exception {
        if (api == null) {
            Context app = c.getApplicationContext();
            if (!Python.isStarted()) Python.start(new AndroidPlatform(app));
            File fonts = new File(app.getFilesDir(), "fonts");
            fonts.mkdirs();
            AssetManager am = app.getAssets();
            String[] names = am.list("fonts");
            if (names != null) {
                for (String n : names) {
                    if (!n.endsWith(".ttf")) continue;
                    File out = new File(fonts, n);
                    if (out.exists()) continue;
                    InputStream in = am.open("fonts/" + n);
                    OutputStream o = new FileOutputStream(out);
                    byte[] buf = new byte[8192];
                    int k;
                    while ((k = in.read(buf)) > 0) o.write(buf, 0, k);
                    o.close();
                    in.close();
                }
            }
            PyObject mod = Python.getInstance().getModule("local_api");
            mod.callAttr("init", new File(app.getFilesDir(), "data").getAbsolutePath(), fonts.getAbsolutePath());
            api = mod;
        }
        return api;
    }

    /** One request from the screens. Returns JSON text: {"status":200,"data":...}. */
    static String handle(Context c, String method, String url, String body) throws Exception {
        return api(c).callAttr("handle", method, url, body).toString();
    }

    /** A bank message arrived. Saves it (straight away when auto, otherwise waiting for your OK) and returns the entry as JSON, or throws if it is not a payment. */
    static String sms(Context c, String text, boolean auto) throws Exception {
        return api(c).callAttr("sms", text, auto).toString();
    }

    /** Once a day: deletes payments older than 3 months and returns what is due soon (JSON list). */
    static String daily(Context c) throws Exception {
        return api(c).callAttr("daily").toString();
    }
}
