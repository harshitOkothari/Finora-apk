package com.finora.app;

import android.content.Context;
import android.net.Uri;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import androidx.webkit.WebViewAssetLoader;

/** Shared WebView setup. The screens are files inside the app, shown from a private address that only this app can reach. */
final class Web {
    private Web() {}

    static final String HOST = "appassets.androidplatform.net";
    static final String HOME = "https://" + HOST + "/index.html";
    static final String QUICK = "https://" + HOST + "/q.html";

    static boolean allowed(Uri u) {
        return u != null && "https".equals(u.getScheme()) && HOST.equalsIgnoreCase(u.getHost());
    }

    static void configure(WebView w) {
        WebSettings s = w.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setSupportZoom(false);
        s.setUserAgentString(s.getUserAgentString() + " FinoraApp/" + BuildConfig.VERSION_NAME);
    }

    /** Serves the app's own files and sends every other link (mail, WhatsApp, websites) to the phone's own apps. */
    abstract static class Client extends WebViewClient {
        private final WebViewAssetLoader loader;

        Client(Context c) {
            loader = new WebViewAssetLoader.Builder().setDomain(HOST).addPathHandler("/", new WebViewAssetLoader.AssetsPathHandler(c)).build();
        }

        @Override
        public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
            return loader.shouldInterceptRequest(r.getUrl());
        }

        @Override
        public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
            if (allowed(r.getUrl())) return false;
            external(r.getUrl());
            return true;
        }

        abstract void external(Uri u);
    }
}
