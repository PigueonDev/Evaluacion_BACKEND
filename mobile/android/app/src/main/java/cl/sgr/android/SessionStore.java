package cl.sgr.android;

import android.content.Context;
import android.content.SharedPreferences;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import org.json.JSONObject;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

final class SessionStore {
    private static final String ALIAS = "sgr.jwt.v1";
    private static final String ACCESS_ALIAS = "sgr.acceso.v1";
    private final SharedPreferences preferences;

    SessionStore(Context context) {
        preferences = context.getSharedPreferences("session", Context.MODE_PRIVATE);
    }

    String origin() { return preferences.getString("origin", ""); }

    String savedServer() { return preferences.getString("server_hint", origin()); }

    void saveServer(String origin) {
        requireSaved(preferences.edit().putString("server_hint", origin));
    }

    boolean hasSavedAccess() { return preferences.contains("saved_access"); }

    JSONObject loadAccess(String origin) throws Exception {
        if (!origin.equals(preferences.getString("saved_access_origin", ""))) return null;
        return decrypt(preferences.getString("saved_access", null), origin, ACCESS_ALIAS);
    }

    void saveAccess(String origin, String username, String password) throws Exception {
        JSONObject access = new JSONObject().put("username", username).put("password", password);
        String encrypted = encrypt(access, origin, ACCESS_ALIAS);
        requireSaved(preferences.edit().putString("server_hint", origin)
            .putString("saved_access_origin", origin).putString("saved_access", encrypted));
    }

    void forgetAccess() throws Exception {
        keyStore().deleteEntry(ACCESS_ALIAS);
        requireSaved(preferences.edit().remove("saved_access_origin").remove("saved_access"));
    }

    JSONObject load(String origin) throws Exception {
        if (!origin.equals(origin())) return null;
        return decrypt(preferences.getString("jwt", null), origin, ALIAS);
    }

    void save(String origin, JSONObject tokens) throws Exception {
        String encrypted = encrypt(tokens, origin, ALIAS);
        requireSaved(preferences.edit().putString("origin", origin).putString("jwt", encrypted));
    }

    void clear() throws Exception {
        keyStore().deleteEntry(ALIAS);
        requireSaved(preferences.edit().remove("jwt"));
    }

    private static void requireSaved(SharedPreferences.Editor change) {
        if (!change.commit()) throw new IllegalStateException("No se pudo actualizar el almacenamiento local");
    }

    private static JSONObject decrypt(String encrypted, String origin, String alias) throws Exception {
        if (encrypted == null) return null;
        String[] values = encrypted.split(":", -1);
        if (values.length != 2) throw new IllegalStateException("Registro cifrado inválido");
        SecretKey key = (SecretKey) keyStore().getKey(alias, null);
        if (key == null) throw new IllegalStateException("No se encuentra la clave del registro");
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key, new GCMParameterSpec(128, Base64.decode(values[0], Base64.NO_WRAP)));
        cipher.updateAAD(origin.getBytes(StandardCharsets.UTF_8));
        byte[] plain = cipher.doFinal(Base64.decode(values[1], Base64.NO_WRAP));
        return new JSONObject(new String(plain, StandardCharsets.UTF_8));
    }

    private static String encrypt(JSONObject data, String origin, String alias) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key(alias));
        cipher.updateAAD(origin.getBytes(StandardCharsets.UTF_8));
        byte[] encrypted = cipher.doFinal(data.toString().getBytes(StandardCharsets.UTF_8));
        return Base64.encodeToString(cipher.getIV(), Base64.NO_WRAP) + ":"
            + Base64.encodeToString(encrypted, Base64.NO_WRAP);
    }

    private static KeyStore keyStore() throws Exception {
        KeyStore store = KeyStore.getInstance("AndroidKeyStore");
        store.load(null);
        return store;
    }

    private static SecretKey key(String alias) throws Exception {
        SecretKey saved = (SecretKey) keyStore().getKey(alias, null);
        if (saved != null) return saved;
        KeyGenerator generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
        generator.init(new KeyGenParameterSpec.Builder(alias, KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setKeySize(256).build());
        return generator.generateKey();
    }
}
