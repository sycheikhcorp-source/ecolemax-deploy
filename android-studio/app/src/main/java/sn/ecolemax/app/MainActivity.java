package sn.ecolemax.app;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.CookieManager;
import android.webkit.DownloadListener;
import android.webkit.MimeTypeMap;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.Toast;

public class MainActivity extends Activity {

    private static final int REQ_FICHIER = 1001;
    private static final String ACCUEIL = "file:///android_asset/www/index.html";
    // Adresse du serveur ÉcoleMax. Remplie par build_apk.sh au moment de la
    // compilation (elle doit rester identique à window.__ECOLEMAX_API__ dans
    // assets/www/index.html).
    private static final String API_BASE = "https://ecolemax-flask-sycheikhcorp.koyeb.app";

    private WebView web;
    private FrameLayout racine;
    private ValueCallback<Uri[]> rappelFichiers;

    @Override
    protected void onCreate(Bundle etat) {
        super.onCreate(etat);

        racine = new FrameLayout(this);
        racine.setBackgroundColor(Color.WHITE);
        racine.setLayoutParams(new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        web = new WebView(this);
        racine.addView(web, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        setContentView(racine);

        // Android 15+ (targetSdk 35+) impose le mode bord a bord : on gere les zones systeme.
        if (Build.VERSION.SDK_INT >= 30) {
            SystemBars.preparer(this, web);
        }

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setAllowFileAccess(true);
        s.setAllowContentAccess(true);
        // L'application est servie depuis file:///android_asset : on autorise l'acces
        // aux ressources locales et les appels API https (evite "failed to fetch").
        try { s.setAllowFileAccessFromFileURLs(true); } catch (Throwable ignore) { }
        try { s.setAllowUniversalAccessFromFileURLs(true); } catch (Throwable ignore) { }
        s.setJavaScriptCanOpenWindowsAutomatically(true);
        s.setSupportMultipleWindows(false);
        s.setLoadWithOverviewMode(true);
        s.setUseWideViewPort(true);
        s.setSupportZoom(false);
        s.setBuiltInZoomControls(false);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setCacheMode(WebSettings.LOAD_DEFAULT);
        s.setDatabaseEnabled(true);
        if (Build.VERSION.SDK_INT >= 21) {
            s.setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);
        }
        // Permet au serveur de reconnaitre l'application (statistiques / canal).
        s.setUserAgentString(s.getUserAgentString() + " EcoleMaxApp/" + versionNom());

        CookieManager cm = CookieManager.getInstance();
        cm.setAcceptCookie(true);
        if (Build.VERSION.SDK_INT >= 21) {
            cm.setAcceptThirdPartyCookies(web, true);
        }

        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView vue, WebResourceRequest requete) {
                return gererUrl(requete.getUrl().toString());
            }

            @Override
            @SuppressWarnings("deprecation")
            public boolean shouldOverrideUrlLoading(WebView vue, String url) {
                return gererUrl(url);
            }
        });

        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView vue, ValueCallback<Uri[]> rappel,
                                             FileChooserParams params) {
                if (rappelFichiers != null) {
                    rappelFichiers.onReceiveValue(null);
                }
                rappelFichiers = rappel;
                try {
                    Intent choix = new Intent(Intent.ACTION_GET_CONTENT);
                    choix.addCategory(Intent.CATEGORY_OPENABLE);
                    choix.setType("image/*");
                    startActivityForResult(Intent.createChooser(choix, "Choisir une photo"), REQ_FICHIER);
                    return true;
                } catch (Throwable e) {
                    rappelFichiers = null;
                    Toast.makeText(MainActivity.this, "Selection de photo indisponible",
                            Toast.LENGTH_SHORT).show();
                    return false;
                }
            }
        });

        web.setDownloadListener(new DownloadListener() {
            @Override
            public void onDownloadStart(String url, String agent, String disposition,
                                        String type, long taille) {
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
                } catch (Throwable e) {
                    Toast.makeText(MainActivity.this, "Telechargement impossible",
                            Toast.LENGTH_SHORT).show();
                }
            }
        });

        if (etat != null) {
            web.restoreState(etat);
        } else {
            web.loadUrl(ACCUEIL);
        }
    }

    private boolean gererUrl(String url) {
        if (url == null) return false;
        if (url.startsWith("file://") || url.startsWith("about:") || url.startsWith("data:")
                || url.startsWith("blob:")) {
            return false;
        }
        if (url.startsWith(API_BASE) || url.matches("https://[a-z0-9-]+\\.koyeb\\.app.*")
                || url.startsWith("https://ecolemax-flask-sycheikhcorp.koyeb.app")) {
            return false; // navigation interne a l'application
        }
        if (url.startsWith("http://") || url.startsWith("https://")) {
            try {
                startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
            } catch (Throwable ignore) { }
            return true;
        }
        if (url.startsWith("tel:") || url.startsWith("mailto:") || url.startsWith("whatsapp:")
                || url.startsWith("sms:")) {
            try {
                startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
            } catch (Throwable ignore) { }
            return true;
        }
        return false;
    }

    private String versionNom() {
        try {
            return getPackageManager().getPackageInfo(getPackageName(), 0).versionName;
        } catch (Throwable e) {
            return "1.0.2";
        }
    }

    @Override
    protected void onActivityResult(int req, int res, Intent data) {
        if (req == REQ_FICHIER) {
            if (rappelFichiers != null) {
                Uri[] resultat = null;
                if (res == RESULT_OK && data != null && data.getData() != null) {
                    resultat = new Uri[]{data.getData()};
                }
                rappelFichiers.onReceiveValue(resultat);
                rappelFichiers = null;
            }
            return;
        }
        super.onActivityResult(req, res, data);
    }

    @Override
    public boolean onKeyDown(int code, KeyEvent ev) {
        if (code == KeyEvent.KEYCODE_BACK && web != null && web.canGoBack()) {
            web.goBack();
            return true;
        }
        return super.onKeyDown(code, ev);
    }

    @Override
    protected void onSaveInstanceState(Bundle etat) {
        super.onSaveInstanceState(etat);
        if (web != null) {
            web.saveState(etat);
        }
    }

    @Override
    protected void onPause() {
        if (web != null) web.onPause();
        super.onPause();
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (web != null) web.onResume();
    }

    @Override
    protected void onDestroy() {
        if (web != null) {
            try {
                web.stopLoading();
                web.destroy();
            } catch (Throwable ignore) { }
            web = null;
        }
        super.onDestroy();
    }
}
