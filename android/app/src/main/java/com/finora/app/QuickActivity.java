package com.finora.app;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import org.json.JSONObject;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * The small "quick add" card. It floats over whatever you were doing instead of opening the whole app.
 * Opened from a bank-message notification, the Quick add tile, the icon's long-press menu, the "Finora Quick" icon or a double-tap on Home.
 */
public class QuickActivity extends Activity {
    private static final ExecutorService WORK = Executors.newSingleThreadExecutor();
    private WebView web;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        web = new WebView(this);
        web.setBackgroundColor(Color.TRANSPARENT);
        Web.configure(web);
        web.addJavascriptInterface(new QuickBridge(), "FinoraApp");
        web.setWebViewClient(new Web.Client(this) {
            @Override
            void external(Uri u) {
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, u));
                } catch (Exception ignored) {
                    // nothing can open this link
                }
            }
        });
        final android.widget.FrameLayout root = new android.widget.FrameLayout(this);
        root.addView(web, new android.widget.FrameLayout.LayoutParams(-1, -1));
        setContentView(root);
        // The card floats in a see-through window, where Android does not always shrink the page for the keyboard.
        // So we measure what the keyboard covers ourselves and lift the card above it.
        root.getViewTreeObserver().addOnGlobalLayoutListener(new android.view.ViewTreeObserver.OnGlobalLayoutListener() {
            @Override
            public void onGlobalLayout() {
                android.graphics.Rect r = new android.graphics.Rect();
                root.getWindowVisibleDisplayFrame(r);
                int[] at = new int[2];
                root.getLocationOnScreen(at);
                int covered = Math.max(0, at[1] + root.getHeight() - r.bottom);
                if (covered < 120 * getResources().getDisplayMetrics().density) covered = 0;      // not a keyboard
                if (root.getPaddingBottom() != covered) {
                    root.setPadding(0, 0, 0, covered);
                    web.post(new Runnable() {
                        @Override
                        public void run() {
                            if (web != null) web.evaluateJavascript("window.__kbd && window.__kbd()", null);
                        }
                    });
                }
            }
        });
        applySecure();
        int edit = getIntent().getIntExtra("edit", 0);
        web.loadUrl(edit > 0 ? Web.QUICK + "?edit=" + edit : Web.QUICK);
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        int edit = intent.getIntExtra("edit", 0);
        if (web != null) web.loadUrl(edit > 0 ? Web.QUICK + "?edit=" + edit : Web.QUICK);
    }

    private void applySecure() {
        if (Prefs.secure(this)) getWindow().setFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE, android.view.WindowManager.LayoutParams.FLAG_SECURE);
    }

    /** What the card needs from the phone: answers from the database, and a way to close itself. */
    private class QuickBridge {
        @JavascriptInterface
        public boolean isApp() {
            return true;
        }

        @JavascriptInterface
        public void call(final int id, final String method, final String url, final String body) {
            WORK.execute(new Runnable() {
                @Override
                public void run() {
                    String res;
                    try {
                        res = Py.handle(getApplicationContext(), method, url, body);
                    } catch (Throwable e) {
                        res = "{\"status\":500,\"detail\":\"Something went wrong. Please try again.\"}";
                    }
                    final String js = "window.__finReply(" + id + "," + JSONObject.quote(res) + ")";
                    web.post(new Runnable() {
                        @Override
                        public void run() {
                            if (web != null) web.evaluateJavascript(js, null);
                        }
                    });
                }
            });
        }

        @JavascriptInterface
        public void openMain() {
            startActivity(new Intent(QuickActivity.this, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            finish();
        }

        @JavascriptInterface
        public void close() {
            runOnUiThread(new Runnable() {
                @Override
                public void run() {
                    finish();
                }
            });
        }

        @JavascriptInterface
        public void openUrl(final String url) {
            Uri u = Uri.parse(url);
            if ("https".equals(u.getScheme()) || "mailto".equals(u.getScheme())) startActivity(new Intent(Intent.ACTION_VIEW, u).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        }

        @JavascriptInterface
        public void saveFile(String a, String b, String c) {
            // the small card never saves files
        }
    }

    @Override
    protected void onDestroy() {
        if (web != null) {
            web.destroy();
            web = null;
        }
        super.onDestroy();
    }
}
