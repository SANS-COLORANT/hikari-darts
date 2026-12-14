package fr.hikari.darts;

import android.bluetooth.BluetoothAdapter;
import android.bluetooth.BluetoothDevice;
import android.bluetooth.BluetoothSocket;

import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.zip.DataFormatException;
import java.util.zip.Deflater;
import java.util.zip.Inflater;

/**
 * Liaison Bluetooth série (RFCOMM, profil SPP) avec la borne HIKARI DARTS.
 *
 * Trames identiques à hikari/bt/frames.py : 1 octet de type (1 = JSON, 2 = JSON compressé zlib),
 * 4 octets de longueur (gros-boutiste), puis le contenu. Une seule connexion à la fois ;
 * c'est l'interface web qui redemande la connexion quand elle est perdue.
 */
final class BtLink {

    interface Listener {
        void onLinkOpen();

        void onLinkMessage(String text);

        void onLinkClosed(String why);
    }

    static final UUID SPP = UUID.fromString("00001101-0000-1000-8000-00805f9b34fb");
    private static final int T_JSON = 1;
    private static final int T_DEFLATE = 2;
    private static final int COMPRESS_OVER = 512;
    private static final int MAX_FRAME = 4 * 1024 * 1024;
    private static final long SILENCE_MS = 12000;

    private static final int IDLE = 0;
    private static final int CONNECTING = 1;
    private static final int OPEN = 2;

    private final BluetoothAdapter adapter;
    private final Listener listener;
    private final ExecutorService io = Executors.newSingleThreadExecutor();
    private final ScheduledExecutorService timer = Executors.newSingleThreadScheduledExecutor();
    private final Object lock = new Object();

    private BluetoothSocket socket;
    private OutputStream out;
    private int state = IDLE;
    private int generation = 0;
    private volatile long lastRx;

    BtLink(BluetoothAdapter adapter, Listener listener) {
        this.adapter = adapter;
        this.listener = listener;
        timer.scheduleWithFixedDelay(this::heartbeat, 3, 3, TimeUnit.SECONDS);
    }

    boolean isOpen() {
        synchronized (lock) {
            return state == OPEN;
        }
    }

    /** Connexion à la borne (adresse MAC). Déjà connecté : on redemande simplement l'état complet. */
    void connect(final String address) {
        final int gen;
        synchronized (lock) {
            if (state == CONNECTING) {
                return;
            }
            if (state == OPEN) {
                listener.onLinkOpen();
                send("{\"t\":\"resync\"}");
                return;
            }
            state = CONNECTING;
            gen = ++generation;
        }
        io.execute(() -> doConnect(address, gen));
    }

    /** Coupe la liaison en cours (changement de cible, fermeture de l'appli). */
    void disconnect(String why) {
        boolean wasActive;
        synchronized (lock) {
            wasActive = state != IDLE;
            generation++;
            state = IDLE;
            closeQuietly(socket);
            socket = null;
            out = null;
        }
        if (wasActive) {
            listener.onLinkClosed(why);
        }
    }

    void send(final String text) {
        io.execute(() -> {
            OutputStream o;
            int gen;
            synchronized (lock) {
                o = out;
                gen = generation;
            }
            if (o == null) {
                return;
            }
            try {
                writeFrame(o, text);
            } catch (IOException e) {
                fail(gen, "écriture : " + e.getMessage());
            }
        });
    }

    void shutdown() {
        disconnect("fermeture");
        timer.shutdownNow();
        io.shutdownNow();
    }

    // ------------------------------------------------------------------ connexion et lecture

    private void doConnect(String address, int gen) {
        BluetoothSocket s = null;
        try {
            try {
                adapter.cancelDiscovery();          // la recherche ralentit beaucoup la connexion
            } catch (SecurityException ignored) {
                // permission « rechercher » refusée : pas grave pour se connecter
            }
            BluetoothDevice dev = adapter.getRemoteDevice(address);
            try {
                // sans appairage : la borne accepte sans code
                s = dev.createInsecureRfcommSocketToServiceRecord(SPP);
                s.connect();
            } catch (IOException first) {
                closeQuietly(s);
                // repli : connexion sécurisée (Android propose alors d'associer la borne)
                s = dev.createRfcommSocketToServiceRecord(SPP);
                s.connect();
            }
            final BluetoothSocket connected = s;
            synchronized (lock) {
                if (gen != generation) {
                    closeQuietly(connected);
                    return;
                }
                socket = connected;
                out = new BufferedOutputStream(connected.getOutputStream(), 8192);
                state = OPEN;
                lastRx = System.currentTimeMillis();
            }
            Thread reader = new Thread(() -> readLoop(connected, gen), "hikari-bt-lecture");
            reader.setDaemon(true);
            reader.start();
            listener.onLinkOpen();
        } catch (IOException | SecurityException | IllegalArgumentException e) {
            closeQuietly(s);
            fail(gen, e.getMessage() == null ? e.getClass().getSimpleName() : e.getMessage());
        }
    }

    private void readLoop(BluetoothSocket s, int gen) {
        try {
            DataInputStream in = new DataInputStream(new BufferedInputStream(s.getInputStream(), 16384));
            while (true) {
                int kind = in.readUnsignedByte();
                int n = in.readInt();
                if (n < 0 || n > MAX_FRAME) {
                    throw new IOException("trame invalide");
                }
                byte[] payload = new byte[n];
                in.readFully(payload);
                lastRx = System.currentTimeMillis();
                String text = decode(kind, payload);
                if (text.startsWith("{\"t\": \"pong\"") || text.startsWith("{\"t\":\"pong\"")) {
                    continue;
                }
                synchronized (lock) {
                    if (gen != generation) {
                        return;
                    }
                }
                listener.onLinkMessage(text);
            }
        } catch (IOException e) {
            fail(gen, "lecture : " + e.getMessage());
        }
    }

    private void heartbeat() {
        int gen;
        synchronized (lock) {
            if (state != OPEN) {
                return;
            }
            gen = generation;
        }
        long now = System.currentTimeMillis();
        if (now - lastRx > SILENCE_MS) {
            fail(gen, "plus de nouvelles de la borne");
        } else {
            send("{\"t\":\"ping\",\"at\":" + now + "}");
        }
    }

    private void fail(int gen, String why) {
        synchronized (lock) {
            if (gen != generation || state == IDLE) {
                return;
            }
            state = IDLE;
            closeQuietly(socket);
            socket = null;
            out = null;
        }
        listener.onLinkClosed(why);
    }

    // ------------------------------------------------------------------ trames

    private static void writeFrame(OutputStream o, String text) throws IOException {
        byte[] raw = text.getBytes(StandardCharsets.UTF_8);
        int kind = T_JSON;
        byte[] payload = raw;
        if (raw.length > COMPRESS_OVER) {
            byte[] packed = deflate(raw);
            if (packed.length < raw.length) {
                kind = T_DEFLATE;
                payload = packed;
            }
        }
        int n = payload.length;
        o.write(kind);
        o.write((n >>> 24) & 0xFF);
        o.write((n >>> 16) & 0xFF);
        o.write((n >>> 8) & 0xFF);
        o.write(n & 0xFF);
        o.write(payload);
        o.flush();
    }

    private static String decode(int kind, byte[] payload) throws IOException {
        if (kind == T_JSON) {
            return new String(payload, StandardCharsets.UTF_8);
        }
        if (kind != T_DEFLATE) {
            throw new IOException("type de trame inconnu " + kind);
        }
        Inflater inf = new Inflater();
        try {
            inf.setInput(payload);
            ByteArrayOutputStream bos = new ByteArrayOutputStream(payload.length * 4);
            byte[] buf = new byte[16384];
            while (!inf.finished()) {
                int k = inf.inflate(buf);
                if (k == 0 && (inf.needsInput() || inf.needsDictionary())) {
                    break;
                }
                bos.write(buf, 0, k);
            }
            return new String(bos.toByteArray(), StandardCharsets.UTF_8);
        } catch (DataFormatException e) {
            throw new IOException("trame compressée illisible", e);
        } finally {
            inf.end();
        }
    }

    private static byte[] deflate(byte[] raw) {
        Deflater d = new Deflater(6);
        try {
            d.setInput(raw);
            d.finish();
            ByteArrayOutputStream bos = new ByteArrayOutputStream(raw.length / 2 + 64);
            byte[] buf = new byte[8192];
            while (!d.finished()) {
                int k = d.deflate(buf);
                bos.write(buf, 0, k);
            }
            return bos.toByteArray();
        } finally {
            d.end();
        }
    }

    private static void closeQuietly(BluetoothSocket s) {
        if (s != null) {
            try {
                s.close();
            } catch (IOException ignored) {
                // déjà fermée
            }
        }
    }
}
