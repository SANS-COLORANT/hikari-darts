package fr.hikari.darts;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.AlertDialog;
import android.bluetooth.BluetoothAdapter;
import android.bluetooth.BluetoothDevice;
import android.bluetooth.BluetoothManager;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.res.AssetManager;
import android.graphics.Bitmap;
import android.media.AudioManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.ArrayAdapter;
import android.widget.Toast;

import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/**
 * L'interface HIKARI dans une WebView, reliée à la borne par BtLink au lieu du WebSocket.
 * Sans écran branché sur la borne, la tablette est l'écran de jeu (plein écran, animations, sons) ;
 * avec un écran du haut, elle sert de télécommande. Le choix est fait par la page (réglages de la tablette).
 */
public class MainActivity extends Activity implements BtLink.Listener {

    static final String HOST = "appassets.androidplatform.net";
    static final String START_URL = "https://" + HOST + "/remote?app=1";
    private static final int REQ_PERMS = 1;
    private static final int REQ_ENABLE_BT = 2;
    private static final String PREF_ADDRESS = "address";
    private static final String PREF_NAME = "name";

    private WebView web;
    private BluetoothAdapter adapter;
    private BtLink link;
    private SharedPreferences prefs;

    private boolean pendingOpen;
    private boolean pendingPicker;
    private boolean askingPerms;
    private boolean askingEnable;
    private AlertDialog picker;
    private BroadcastReceiver scanReceiver;

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        setVolumeControlStream(AudioManager.STREAM_MUSIC);
        prefs = getSharedPreferences("hikari", MODE_PRIVATE);

        BluetoothManager bm = (BluetoothManager) getSystemService(Context.BLUETOOTH_SERVICE);
        adapter = bm != null ? bm.getAdapter() : null;
        if (adapter != null) {
            link = new BtLink(adapter, this);
        }

        web = new WebView(this);
        web.setBackgroundColor(0xFF050716);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setTextZoom(100);
        web.setWebViewClient(new AssetClient(getAssets()));
        // pas d'icône « vidéo » grise avant la première image d'une animation : affiche par défaut transparente
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public Bitmap getDefaultVideoPoster() {
                return Bitmap.createBitmap(1, 1, Bitmap.Config.ARGB_8888);
            }
        });
        web.setOverScrollMode(View.OVER_SCROLL_NEVER);         // pas de halo quand on glisse au bord
        web.setLongClickable(false);                           // pas de menu ni de vibration à l'appui long
        web.setOnLongClickListener(v -> true);
        web.setHapticFeedbackEnabled(false);
        web.addJavascriptInterface(new Bridge(), "HikariNative");
        setContentView(web);
        hideSystemBars();
        web.loadUrl(START_URL);
    }

    @Override
    protected void onDestroy() {
        stopScan();
        if (link != null) {
            link.shutdown();
        }
        if (web != null) {
            web.destroy();
        }
        super.onDestroy();
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) {
            hideSystemBars();
        }
    }

    /** Retour Android = touche Échap de l'interface (action « retour » de la borne). */
    @SuppressWarnings("deprecation")
    @Override
    public void onBackPressed() {
        js("window.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape'}))");
    }

    // ------------------------------------------------------------------ pont JavaScript

    public final class Bridge {
        @JavascriptInterface
        public void open() {
            runOnUiThread(MainActivity.this::requestOpen);
        }

        @JavascriptInterface
        public void send(String text) {
            if (link != null) {
                link.send(text);
            }
        }

        @JavascriptInterface
        public void close() {
            if (link != null) {
                link.disconnect("fermée par la page");
            }
        }

        @JavascriptInterface
        public void chooseDevice() {
            runOnUiThread(() -> showPicker(true));
        }

        @JavascriptInterface
        public String deviceName() {
            return prefs.getString(PREF_NAME, "");
        }
    }

    private void js(String code) {
        if (web != null) {
            web.evaluateJavascript(code, null);
        }
    }

    @Override
    public void onLinkOpen() {
        runOnUiThread(() -> js("window.__hikari&&window.__hikari.open()"));
    }

    @Override
    public void onLinkMessage(String text) {
        final String quoted = JSONObject.quote(text);
        runOnUiThread(() -> js("window.__hikari&&window.__hikari.msg(" + quoted + ")"));
    }

    @Override
    public void onLinkClosed(String why) {
        runOnUiThread(() -> js("window.__hikari&&window.__hikari.close()"));
    }

    // ------------------------------------------------------------------ connexion

    /** Demandée par la page : permissions, Bluetooth allumé, cible choisie, puis connexion. */
    private void requestOpen() {
        if (adapter == null) {
            toast("Ce téléphone n'a pas de Bluetooth.");
            return;
        }
        if (!hasConnectPermission()) {
            pendingOpen = true;
            askPermissions();
            return;
        }
        if (!adapter.isEnabled()) {
            pendingOpen = true;
            askEnableBluetooth();
            return;
        }
        String address = prefs.getString(PREF_ADDRESS, null);
        if (address == null) {
            pendingOpen = true;
            showPicker(true);
            return;
        }
        pendingOpen = false;
        link.connect(address);
    }

    private void select(String address, String name) {
        if (link == null) {
            return;
        }
        prefs.edit().putString(PREF_ADDRESS, address).putString(PREF_NAME, name).apply();
        stopScan();
        if (picker != null) {
            picker.dismiss();
            picker = null;
        }
        pendingOpen = false;
        link.disconnect("changement de cible");
        link.connect(address);
    }

    // ------------------------------------------------------------------ permissions

    private boolean granted(String perm) {
        return checkSelfPermission(perm) == PackageManager.PERMISSION_GRANTED;
    }

    private boolean hasConnectPermission() {
        return Build.VERSION.SDK_INT < 31 || granted(Manifest.permission.BLUETOOTH_CONNECT);
    }

    private boolean hasScanPermission() {
        if (Build.VERSION.SDK_INT >= 31) {
            return granted(Manifest.permission.BLUETOOTH_SCAN);
        }
        return granted(Manifest.permission.ACCESS_FINE_LOCATION);
    }

    private void askPermissions() {
        if (askingPerms) {
            return;
        }
        askingPerms = true;
        if (Build.VERSION.SDK_INT >= 31) {
            requestPermissions(new String[]{Manifest.permission.BLUETOOTH_CONNECT,
                    Manifest.permission.BLUETOOTH_SCAN}, REQ_PERMS);
        } else {
            requestPermissions(new String[]{Manifest.permission.ACCESS_FINE_LOCATION}, REQ_PERMS);
        }
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] results) {
        super.onRequestPermissionsResult(requestCode, permissions, results);
        if (requestCode != REQ_PERMS) {
            return;
        }
        askingPerms = false;
        if (!hasConnectPermission()) {
            toast("Sans l'accès aux « appareils à proximité », l'appli ne peut pas joindre la cible.");
            pendingOpen = false;
            pendingPicker = false;
            return;
        }
        if (pendingPicker) {
            pendingPicker = false;
            showPicker(hasScanPermission());       // refus : on n'insiste pas, le bouton Rechercher redemande
        } else if (pendingOpen) {
            requestOpen();
        }
    }

    @SuppressWarnings("deprecation")
    @SuppressLint("MissingPermission")
    private void askEnableBluetooth() {
        if (askingEnable) {
            return;
        }
        askingEnable = true;
        try {
            startActivityForResult(new Intent(BluetoothAdapter.ACTION_REQUEST_ENABLE), REQ_ENABLE_BT);
        } catch (SecurityException e) {
            askingEnable = false;
            toast("Allumez le Bluetooth du téléphone.");
        }
    }

    @SuppressWarnings("deprecation")
    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQ_ENABLE_BT) {
            askingEnable = false;
            if (adapter != null && adapter.isEnabled() && pendingOpen) {
                requestOpen();
            }
        }
    }

    // ------------------------------------------------------------------ choix de la cible

    @SuppressLint("MissingPermission")
    private static String nameOf(BluetoothDevice d, String fallback) {
        try {
            String n = d.getName();
            return n != null ? n : fallback;
        } catch (SecurityException e) {
            return fallback;
        }
    }

    private static boolean isHikari(String name) {
        return name != null && name.toUpperCase(Locale.ROOT).contains("HIKARI");
    }

    @SuppressLint("MissingPermission")
    private void showPicker(boolean autoScan) {
        if (adapter == null) {
            toast("Ce téléphone n'a pas de Bluetooth.");
            return;
        }
        if (picker != null && picker.isShowing()) {
            return;
        }
        if (!hasConnectPermission()) {
            pendingPicker = true;
            askPermissions();
            return;
        }
        if (!adapter.isEnabled()) {
            pendingOpen = true;
            askEnableBluetooth();
            return;
        }
        final ArrayList<String> labels = new ArrayList<>();
        final ArrayList<String> addresses = new ArrayList<>();
        final ArrayList<String> names = new ArrayList<>();
        try {
            Set<BluetoothDevice> bonded = adapter.getBondedDevices();
            if (bonded != null) {
                for (BluetoothDevice d : bonded) {
                    String n = nameOf(d, d.getAddress());
                    if (isHikari(n)) {
                        labels.add(n + "  (associée)");
                        addresses.add(d.getAddress());
                        names.add(n);
                    }
                }
            }
        } catch (SecurityException ignored) {
            // liste des appareils associés indisponible
        }
        String saved = prefs.getString(PREF_ADDRESS, null);
        if (saved != null && !addresses.contains(saved)) {
            String n = prefs.getString(PREF_NAME, "HIKARI DARTS");
            labels.add(n + "  (dernière utilisée)");
            addresses.add(saved);
            names.add(n);
        }
        final ArrayAdapter<String> list = new ArrayAdapter<>(this, android.R.layout.simple_list_item_1, labels);
        picker = new AlertDialog.Builder(this, android.R.style.Theme_DeviceDefault_Dialog_Alert)
                .setTitle("Choisir la cible")
                .setAdapter(list, (dialog, which) -> select(addresses.get(which), names.get(which)))
                .setPositiveButton("Rechercher", null)
                .setNegativeButton("Fermer", null)
                .setOnDismissListener(d -> stopScan())
                .create();
        picker.show();
        picker.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(
                v -> startScan(list, labels, addresses, names));
        if (labels.isEmpty() && autoScan) {
            startScan(list, labels, addresses, names);
        }
    }

    @SuppressLint("MissingPermission")
    private void startScan(final ArrayAdapter<String> list, final ArrayList<String> labels,
                           final ArrayList<String> addresses, final ArrayList<String> names) {
        if (!hasScanPermission()) {
            pendingPicker = true;
            if (picker != null) {
                picker.dismiss();
                picker = null;
            }
            askPermissions();
            return;
        }
        stopScan();
        scanReceiver = new BroadcastReceiver() {
            @Override
            public void onReceive(Context context, Intent intent) {
                String action = intent.getAction();
                if (BluetoothDevice.ACTION_FOUND.equals(action)) {
                    BluetoothDevice d = intent.getParcelableExtra(BluetoothDevice.EXTRA_DEVICE);
                    if (d == null) {
                        return;
                    }
                    String n = intent.getStringExtra(BluetoothDevice.EXTRA_NAME);
                    if (n == null) {
                        n = nameOf(d, null);
                    }
                    if (isHikari(n) && !addresses.contains(d.getAddress())) {
                        labels.add(n);
                        addresses.add(d.getAddress());
                        names.add(n);
                        list.notifyDataSetChanged();
                    }
                } else if (BluetoothAdapter.ACTION_DISCOVERY_FINISHED.equals(action)) {
                    if (picker != null && picker.isShowing()) {
                        picker.setTitle(labels.isEmpty()
                                ? "Aucune cible trouvée : borne allumée ?"
                                : "Choisir la cible");
                    }
                }
            }
        };
        IntentFilter f = new IntentFilter(BluetoothDevice.ACTION_FOUND);
        f.addAction(BluetoothAdapter.ACTION_DISCOVERY_FINISHED);
        if (Build.VERSION.SDK_INT >= 33) {
            registerReceiver(scanReceiver, f, Context.RECEIVER_EXPORTED);
        } else {
            registerReceiver(scanReceiver, f);
        }
        try {
            adapter.startDiscovery();
            if (picker != null) {
                picker.setTitle("Recherche de la cible…");
            }
        } catch (SecurityException e) {
            toast("Recherche Bluetooth refusée.");
        }
    }

    @SuppressLint("MissingPermission")
    private void stopScan() {
        if (scanReceiver != null) {
            try {
                unregisterReceiver(scanReceiver);
            } catch (IllegalArgumentException ignored) {
                // déjà retiré
            }
            scanReceiver = null;
            try {
                if (adapter != null) {
                    adapter.cancelDiscovery();
                }
            } catch (SecurityException ignored) {
                // sans permission de recherche
            }
        }
    }

    // ------------------------------------------------------------------ affichage

    @SuppressWarnings("deprecation")
    private void hideSystemBars() {
        if (Build.VERSION.SDK_INT >= 28) {
            WindowManager.LayoutParams lp = getWindow().getAttributes();
            if (lp.layoutInDisplayCutoutMode != WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES) {
                lp.layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
                getWindow().setAttributes(lp);
            }
        }
        if (Build.VERSION.SDK_INT >= 30) {
            getWindow().setDecorFitsSystemWindows(false);
            WindowInsetsController c = getWindow().getInsetsController();
            if (c != null) {
                c.hide(WindowInsets.Type.systemBars());
                c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
            }
        } else {
            getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                    | View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                    | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                    | View.SYSTEM_UI_FLAG_LAYOUT_STABLE);
        }
    }

    private void toast(String msg) {
        Toast.makeText(this, msg, Toast.LENGTH_LONG).show();
    }

    // ------------------------------------------------------------------ fichiers de l'interface

    /** Sert le dossier web/ embarqué comme le ferait le Raspberry : /remote et /static/… */
    static final class AssetClient extends WebViewClient {
        private final AssetManager assets;

        AssetClient(AssetManager assets) {
            this.assets = assets;
        }

        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            return !HOST.equals(request.getUrl().getHost());   // aucune navigation vers l'extérieur
        }

        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
            Uri u = request.getUrl();
            if (!HOST.equals(u.getHost())) {
                return null;
            }
            String path = u.getPath() == null ? "/" : u.getPath();
            String asset;
            if (path.equals("/") || path.equals("/remote") || path.equals("/remote/") || path.equals("/borne")) {
                asset = "web/index.html";
            } else if (path.startsWith("/static/")) {
                asset = "web/" + path.substring("/static/".length());
            } else {
                return notFound();
            }
            if (asset.contains("..")) {
                return notFound();
            }
            try {
                String mime = mimeOf(asset);
                if (mime.startsWith("video/")) {
                    Map<String, String> rh = request.getRequestHeaders();
                    return media(asset, mime, rh == null ? null : rh.get("Range"));
                }
                InputStream in = assets.open(asset);
                WebResourceResponse r = new WebResourceResponse(mime,
                        mime.startsWith("text/") || mime.endsWith("json") || mime.endsWith("svg+xml") ? "utf-8" : null, in);
                Map<String, String> headers = new HashMap<>();
                headers.put("Cache-Control", "no-cache");
                r.setResponseHeaders(headers);
                return r;
            } catch (IOException e) {
                return notFound();
            }
        }

        // Vidéos : le lecteur d'Android les lit par morceaux (en-tête Range) ; on répond 206 avec le morceau demandé.
        // La dernière vidéo lue reste en mémoire (quelques Mo) : ses morceaux suivants ne relisent pas l'APK.
        private String cachedName;
        private byte[] cachedBytes;

        private synchronized byte[] bytesOf(String asset) throws IOException {
            if (!asset.equals(cachedName)) {
                try (InputStream in = assets.open(asset)) {
                    ByteArrayOutputStream out = new ByteArrayOutputStream(4 * 1024 * 1024);
                    byte[] buf = new byte[64 * 1024];
                    int n;
                    while ((n = in.read(buf)) > 0) {
                        out.write(buf, 0, n);
                    }
                    cachedBytes = out.toByteArray();
                    cachedName = asset;
                }
            }
            return cachedBytes;
        }

        private WebResourceResponse media(String asset, String mime, String range) throws IOException {
            byte[] all = bytesOf(asset);
            int len = all.length;
            Map<String, String> h = new HashMap<>();
            h.put("Accept-Ranges", "bytes");
            h.put("Cache-Control", "no-cache");
            if (range != null && range.startsWith("bytes=")) {
                long start;
                long end = len - 1;
                try {
                    String[] p = range.substring(6).split(",")[0].trim().split("-", 2);
                    if (p[0].isEmpty()) {                                   // « bytes=-500 » : les 500 derniers
                        start = Math.max(0, len - Long.parseLong(p[1].trim()));
                    } else {
                        start = Long.parseLong(p[0].trim());
                        if (p.length > 1 && !p[1].trim().isEmpty()) {
                            end = Math.min(Long.parseLong(p[1].trim()), len - 1);
                        }
                    }
                } catch (NumberFormatException | ArrayIndexOutOfBoundsException e) {
                    start = 0;
                }
                if (start >= len || start > end) {
                    h.put("Content-Range", "bytes */" + len);
                    return new WebResourceResponse(mime, null, 416, "Range Not Satisfiable", h,
                            new ByteArrayInputStream(new byte[0]));
                }
                int n = (int) (end - start + 1);
                h.put("Content-Range", "bytes " + start + "-" + end + "/" + len);
                h.put("Content-Length", String.valueOf(n));
                return new WebResourceResponse(mime, null, 206, "Partial Content", h,
                        new ByteArrayInputStream(all, (int) start, n));
            }
            h.put("Content-Length", String.valueOf(len));
            return new WebResourceResponse(mime, null, 200, "OK", h, new ByteArrayInputStream(all));
        }

        private static WebResourceResponse notFound() {
            return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found",
                    new HashMap<>(), new ByteArrayInputStream(new byte[0]));
        }

        static String mimeOf(String name) {
            String n = name.toLowerCase(Locale.ROOT);
            if (n.endsWith(".html")) return "text/html";
            if (n.endsWith(".js") || n.endsWith(".mjs")) return "text/javascript";
            if (n.endsWith(".css")) return "text/css";
            if (n.endsWith(".json")) return "application/json";
            if (n.endsWith(".svg")) return "image/svg+xml";
            if (n.endsWith(".woff2")) return "font/woff2";
            if (n.endsWith(".woff")) return "font/woff";
            if (n.endsWith(".png")) return "image/png";
            if (n.endsWith(".jpg") || n.endsWith(".jpeg")) return "image/jpeg";
            if (n.endsWith(".webp")) return "image/webp";
            if (n.endsWith(".mp3")) return "audio/mpeg";
            if (n.endsWith(".ogg")) return "audio/ogg";
            if (n.endsWith(".wav")) return "audio/wav";
            if (n.endsWith(".m4a")) return "audio/mp4";
            if (n.endsWith(".mp4") || n.endsWith(".m4v")) return "video/mp4";
            if (n.endsWith(".webm")) return "video/webm";
            return "application/octet-stream";
        }
    }
}
