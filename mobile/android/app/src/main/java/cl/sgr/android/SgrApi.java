package cl.sgr.android;

import org.json.JSONArray;
import org.json.JSONObject;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.UUID;
import javax.net.ssl.HttpsURLConnection;

final class SgrApi {
    static final int MAX_PHOTO = 5 * 1024 * 1024;
    private final URI origin;
    private final SessionStore store;
    private JSONObject tokens;

    SgrApi(String url, SessionStore store) throws Failure {
        this.origin = origin(url);
        this.store = store;
    }

    static URI origin(String url) throws Failure {
        try {
            URI value = URI.create(url.trim());
            if (!"https".equalsIgnoreCase(value.getScheme()) || value.getHost() == null
                || value.getRawUserInfo() != null || value.getRawQuery() != null || value.getRawFragment() != null
                || !(value.getPath().isEmpty() || "/".equals(value.getPath()))
                || value.getPort() == 0 || value.getPort() > 65535) throw new IllegalArgumentException();
            return new URI("https", null, value.getHost().toLowerCase(Locale.ROOT),
                value.getPort() == 443 ? -1 : value.getPort(), null, null, null);
        } catch (Exception ignored) { throw new Failure("Ingresa el origen HTTPS del servidor sin rutas ni credenciales."); }
    }

    static URI endpoint(URI origin, String unsafe) throws Failure {
        try {
            URI resolved = origin.resolve(unsafe);
            String path = resolved.getRawPath();
            if (!"https".equalsIgnoreCase(resolved.getScheme()) || resolved.getHost() == null
                || !origin.getHost().equalsIgnoreCase(resolved.getHost()) || port(origin) != port(resolved)
                || resolved.getRawUserInfo() != null || resolved.getRawFragment() != null
                || path == null || !path.matches("/api/(?:[a-zA-Z0-9_-]+/)+")) throw new IllegalArgumentException();
            return resolved;
        } catch (IllegalArgumentException | NullPointerException ignored) {
            throw new Failure("La dirección no pertenece al servidor autorizado.");
        }
    }

    static String query(String value) {
        try { return URLEncoder.encode(value, "UTF-8"); }
        catch (java.io.UnsupportedEncodingException impossible) { throw new AssertionError(impossible); }
    }

    static JSONObject data(Object... entries) throws Exception {
        JSONObject obj = new JSONObject();
        for (int i = 0; i < entries.length; i += 2) obj.put((String) entries[i], entries[i + 1]);
        return obj;
    }

    synchronized JSONObject login(String username, String password) throws Exception {
        JSONObject pair = tokenPair(rawJson("POST", "/api/token/", data("username", username, "password", password), null, null));
        JSONObject profile = rawJson("GET", "/api/yo/", null, pair.getString("access"), null);
        persist(pair);
        return profile;
    }

    synchronized JSONObject restore() throws Exception {
        try { tokens = store.load(origin.toString()); }
        catch (Exception error) {
            invalidate();
            throw new Failure("La sesión guardada no se pudo recuperar. Ingresa nuevamente.");
        }
        if (tokens == null) return null;
        return get("/api/yo/");
    }

    synchronized void logout() throws Exception {
        String refresh = tokens == null ? null : tokens.optString("refresh", null);
        invalidate();
        if (refresh != null) try {
            rawJson("POST", "/api/token/revocar/", data("refresh", refresh), null, null);
        } catch (Exception ignored) { /* El borrado local siempre precede a la revocación remota. */ }
    }

    JSONObject get(String path) throws Exception { return write("GET", path, null, null); }

    synchronized JSONObject write(String method, String path, JSONObject payload, String etag) throws Exception {
        return authorized(access -> rawJson(method, path, payload, access, etag));
    }

    Page page(String initial, String next) throws Exception {
        String route = endpoint(origin, initial).getPath();
        if (next != null && !route.equals(endpoint(origin, next).getPath())) throw new Failure("Página inválida.");
        JSONObject body = get(next == null ? initial : next);
        return new Page(body.getJSONArray("resultados"), body.isNull("siguiente") ? null : body.getString("siguiente"));
    }

    synchronized byte[] photo(int id, String url) throws Exception {
        if (!("/api/evidencias/" + id + "/archivo/").equals(endpoint(origin, url).getPath())) {
            throw new Failure("La fotografía no corresponde a la evidencia seleccionada.");
        }
        Response result = authorized(access -> request("GET", url, null, null, access, null, null, true));
        String mime = result.type == null ? "" : result.type.split(";", 2)[0].trim().toLowerCase(Locale.ROOT);
        if (!("image/jpeg".equals(mime) || "image/png".equals(mime) || "image/webp".equals(mime))) {
            throw new Failure("El servidor devolvió un archivo inesperado.");
        }
        return result.body;
    }

    synchronized void upload(String path, Upload upload) throws Exception {
        String boundary = UUID.randomUUID().toString();
        ByteArrayOutputStream body = new ByteArrayOutputStream();
        body.write(("--" + boundary + "\r\nContent-Disposition: form-data; name=\"texto_tarea\"\r\n\r\n"
            + upload.task + "\r\n--" + boundary + "\r\nContent-Disposition: form-data; name=\"archivo\"; filename=\"captura.jpg\""
            + "\r\nContent-Type: image/jpeg\r\n\r\n").getBytes(StandardCharsets.UTF_8));
        body.write(upload.jpeg);
        body.write(("\r\n--" + boundary + "--\r\n").getBytes(StandardCharsets.UTF_8));
        authorized(access -> request("POST", path, body.toByteArray(), "multipart/form-data; boundary=" + boundary,
            access, null, upload.key.toString(), false));
    }

    private <T> T authorized(Call<T> call) throws Exception {
        if (tokens == null) throw new Failure(401);
        try { return call.send(tokens.getString("access")); }
        catch (Failure error) { if (error.status != 401) throw error; }
        try {
            JSONObject pair = tokenPair(rawJson("POST", "/api/token/renovar/", data("refresh", tokens.getString("refresh")), null, null));
            persist(pair);
        } catch (Failure error) {
            if (error.status == 429 || error.status >= 500) throw error;
            invalidate();
            throw new Failure(401);
        }
        try { return call.send(tokens.getString("access")); }
        catch (Failure error) {
            if (error.status == 401) invalidate();
            throw error;
        }
    }

    private JSONObject tokenPair(JSONObject response) throws Failure {
        for (String name : new String[]{"access", "refresh"}) {
            String token = response.optString(name);
            if (!token.matches("[A-Za-z0-9_-]+\\.[A-Za-z0-9_-]+\\.[A-Za-z0-9_-]+")) {
                throw new Failure("No se recibió una sesión válida.");
            }
        }
        return response;
    }

    private void persist(JSONObject pair) throws Failure {
        try {
            store.save(origin.toString(), pair);
            tokens = pair;
        } catch (Exception error) {
            invalidate();
            throw new Failure("El almacenamiento protegido del dispositivo no está disponible.");
        }
    }

    private void invalidate() throws Failure {
        tokens = null;
        try { store.clear(); }
        catch (Exception error) { throw new Failure("No se pudo borrar la sesión local. Reintenta el cierre."); }
    }

    private JSONObject rawJson(String method, String path, JSONObject body, String access, String etag) throws Exception {
        byte[] input = body == null ? null : body.toString().getBytes(StandardCharsets.UTF_8);
        byte[] output = request(method, path, input, "application/json", access, etag, null, false).body;
        return output.length == 0 ? new JSONObject() : new JSONObject(new String(output, StandardCharsets.UTF_8));
    }

    private Response request(String method, String path, byte[] input, String type,
                             String access, String etag, String key, boolean binary) throws Exception {
        HttpsURLConnection connection = (HttpsURLConnection) endpoint(origin, path).toURL().openConnection();
        connection.setInstanceFollowRedirects(false);
        connection.setUseCaches(false);
        connection.setConnectTimeout(15_000);
        connection.setReadTimeout(25_000);
        try {
            connection.setRequestMethod(method);
            connection.setRequestProperty("Accept", binary ? "image/jpeg,image/png,image/webp" : "application/json");
            if (access != null) connection.setRequestProperty("Authorization", "Bearer " + access);
            if (etag != null) connection.setRequestProperty("If-Match", etag);
            if (key != null) connection.setRequestProperty("Idempotency-Key", key);
            if (input != null) {
                connection.setRequestProperty("Content-Type", type);
                connection.setFixedLengthStreamingMode(input.length);
                connection.setDoOutput(true);
                try (var stream = connection.getOutputStream()) { stream.write(input); }
            }
            int code = connection.getResponseCode();
            if (code < 200 || code >= 300) throw new Failure(code);
            try (InputStream stream = connection.getInputStream()) {
                return new Response(read(stream, binary ? MAX_PHOTO : 2 * 1024 * 1024), connection.getContentType());
            }
        } finally { connection.disconnect(); }
    }

    static byte[] read(InputStream stream, int limit) throws IOException, Failure {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        byte[] buffer = new byte[8192];
        int count;
        while ((count = stream.read(buffer)) != -1) {
            if (bytes.size() + count > limit) throw new Failure(413);
            bytes.write(buffer, 0, count);
        }
        return bytes.toByteArray();
    }

    private static int port(URI value) { return value.getPort() == -1 ? 443 : value.getPort(); }

    record Page(JSONArray rows, String next) {}
    record Response(byte[] body, String type) {}
    record Upload(UUID key, String task, byte[] jpeg) {}
    interface Call<T> { T send(String access) throws Exception; }

    static final class Failure extends Exception {
        final int status;
        Failure(String message) { super(message); status = 0; }
        Failure(int status) { super(message(status)); this.status = status; }

        private static String message(int status) {
            return switch (status) {
                case 400 -> "Revisa los campos y las reglas del registro.";
                case 401 -> "Revisa tus credenciales o vuelve a iniciar sesión.";
                case 403 -> "Tu perfil no tiene permiso para esta operación.";
                case 404 -> "El registro no está disponible.";
                case 409, 412 -> "El registro cambió. Actualiza antes de reintentar.";
                case 413 -> "El archivo supera el tamaño permitido.";
                case 415 -> "El formato del archivo no está admitido.";
                case 429 -> "Demasiadas solicitudes. Espera antes de reintentar.";
                default -> status >= 500 ? "El servidor no está disponible por el momento." : "Respuesta inesperada del servidor.";
            };
        }
    }
}
