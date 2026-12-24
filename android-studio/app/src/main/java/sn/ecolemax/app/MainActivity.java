package sn.ecolemax.app;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.MediaStore;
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

import java.io.File;

public class MainActivity extends Activity {

    private static final int REQ_FICHIER = 1001;
    private static final int REQ_PHOTO = 1002;
    private static final int REQ_PERM_CAMERA = 1003;
    private static final String ACCUEIL = "file:///android_asset/www/index.html";
    // Adresse du serveur ÉcoleMax. Remplie par build_apk.sh au moment de la
    // compilation (elle doit rester identique à window.__ECOLEMAX_API__ dans
    // assets/www/index.html).
    private static final String API_BASE = "https://ecolemax.onrender.com";

    private WebView web;
    private FrameLayout racine;
    private ValueCallback<Uri[]> rappelFichiers;
    private Uri uriCapture;
    private boolean photoEnAttente;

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

        // Autorisation appareil photo (Android 6+) : demandee des le demarrage.
        demanderCameraAuDemarrage();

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
                boolean demandePhoto = false;
                try {
                    demandePhoto = params != null && params.isCaptureEnabled();
                } catch (Throwable ignore) { }
                if (demandePhoto) {
                    // Le bouton "Prendre une photo" du site demande l'appareil photo.
                    return lancerAppareilPhoto();
                }
                return ouvrirGalerie();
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

    /** L'appareil photo est-il deja autorise ? */
    private boolean cameraAutorisee() {
        if (Build.VERSION.SDK_INT < 23) return true;
        try {
            return checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED;
        } catch (Throwable e) {
            return false;
        }
    }

    /** Demande l'autorisation d'utiliser l'appareil photo (fenetre Android). */
    private void demanderCameraAuDemarrage() {
        if (Build.VERSION.SDK_INT < 23 || cameraAutorisee()) return;
        try {
            requestPermissions(new String[]{Manifest.permission.CAMERA}, REQ_PERM_CAMERA);
        } catch (Throwable ignore) { }
    }

    /** Ouvre l'appareil photo pour photographier l'exercice (photo pleine resolution). */
    private boolean lancerAppareilPhoto() {
        if (!cameraAutorisee()) {
            photoEnAttente = true;
            try {
                requestPermissions(new String[]{Manifest.permission.CAMERA}, REQ_PERM_CAMERA);
                return true;
            } catch (Throwable e) {
                photoEnAttente = false;
                return ouvrirGalerie();
            }
        }
        try {
            File sortie = PhotoProvider.fichierPhoto(this);
            if (sortie.exists()) sortie.delete();
            uriCapture = PhotoProvider.uriPhoto(this);
            Intent prise = new Intent(MediaStore.ACTION_IMAGE_CAPTURE);
            prise.putExtra(MediaStore.EXTRA_OUTPUT, uriCapture);
            prise.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION
                    | Intent.FLAG_GRANT_READ_URI_PERMISSION);
            if (prise.resolveActivity(getPackageManager()) == null) {
                Toast.makeText(this, "Aucun appareil photo sur ce telephone",
                        Toast.LENGTH_SHORT).show();
                return ouvrirGalerie();
            }
            startActivityForResult(prise, REQ_PHOTO);
            return true;
        } catch (Throwable e) {
            return ouvrirGalerie();
        }
    }

    /** Selecteur de fichiers / galerie : choisir une photo deja presente. */
    private boolean ouvrirGalerie() {
        try {
            Intent choix = new Intent(Intent.ACTION_GET_CONTENT);
            choix.addCategory(Intent.CATEGORY_OPENABLE);
            choix.setType("image/*");
            startActivityForResult(Intent.createChooser(choix, "Choisir une photo"), REQ_FICHIER);
            return true;
        } catch (Throwable e) {
            rappelFichiers = null;
            Toast.makeText(this, "Selection de photo indisponible",
                    Toast.LENGTH_SHORT).show();
            return false;
        }
    }

    @Override
    public void onRequestPermissionsResult(int req, String[] permissions, int[] resultats) {
        super.onRequestPermissionsResult(req, permissions, resultats);
        if (req != REQ_PERM_CAMERA) return;
        boolean accordee = cameraAutorisee();
        if (photoEnAttente) {
            photoEnAttente = false;
            if (accordee) {
                lancerAppareilPhoto();
            } else {
                Toast.makeText(this, "Appareil photo refuse : choisis une photo dans la galerie",
                        Toast.LENGTH_LONG).show();
                if (rappelFichiers != null) ouvrirGalerie();
            }
        } else if (!accordee) {
            Toast.makeText(this, "Sans appareil photo, tu peux choisir une photo dans la galerie",
                    Toast.LENGTH_LONG).show();
        }
    }

    private boolean gererUrl(String url) {
        if (url == null) return false;
        if (url.startsWith("file://") || url.startsWith("about:") || url.startsWith("data:")
                || url.startsWith("blob:")) {
            return false;
        }
        if (url.startsWith(API_BASE) || url.matches("https://[a-z0-9-]+\\.koyeb\\.app.*")
                || url.startsWith("https://ecolemax.onrender.com")) {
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
        if (req == REQ_PHOTO) {
            Uri[] resultat = null;
            if (res == RESULT_OK) {
                File f = PhotoProvider.fichierPhoto(this);
                if (f.exists() && f.length() > 0) {
                    resultat = new Uri[]{ uriCapture != null ? uriCapture : PhotoProvider.uriPhoto(this) };
                }
            }
            if (rappelFichiers != null) {
                rappelFichiers.onReceiveValue(resultat);
                rappelFichiers = null;
            }
            uriCapture = null;
            return;
        }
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
