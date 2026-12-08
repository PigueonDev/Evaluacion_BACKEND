package cl.sgr.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.DatePickerDialog;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Bundle;
import android.text.InputType;
import android.view.View;
import android.view.ViewGroup;
import android.view.inputmethod.InputMethodManager;
import android.widget.Button;
import android.widget.EditText;
import android.widget.HorizontalScrollView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.TextView;
import androidx.core.content.FileProvider;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.File;
import java.math.BigDecimal;
import java.text.NumberFormat;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class MainActivity extends Activity {
    private static final int RED = 0xff8f2526, INK = 0xff242824, MUTED = 0xff535a53, PAPER = 0xfff8f5f2;
    private static final ZoneId CHILE = ZoneId.of("America/Santiago");
    private static final Locale LOCALE = Locale.forLanguageTag("es-CL");
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private SessionStore store;
    private SgrApi api;
    private JSONObject profile;
    private LinearLayout content;
    private TextView error;
    private ProgressBar loading;
    private boolean busy, demo, canReturnToPanel;
    private int generation;
    private Integer period;
    private int evidenceActivity;
    private String cameraPath;
    private TextView photoStatus;
    private ImageView evidencePreview;
    private byte[] jpeg;
    private SgrApi.Upload pendingUpload;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE);
        store = new SessionStore(this);
        clearCameraCache();
        showLogin();
        if (!store.origin().isEmpty()) {
            try {
                SgrApi restored = new SgrApi(store.origin(), store);
                run(restored::restore, result -> { if (result != null) enter(restored, result); });
            } catch (SgrApi.Failure e) { showError(e.getMessage()); }
        }
    }

    @Override protected void onDestroy() {
        generation++;
        worker.shutdownNow();
        super.onDestroy();
    }

    @Override public void onBackPressed() {
        if (busy) return;
        if (canReturnToPanel) {
            clearEvidence();
            showDashboard();
        } else {
            super.onBackPressed();
        }
    }

    private void showLogin() {
        screen("Sistema de Gestión de Resultados", false);
        ImageView crest = new ImageView(this);
        crest.setImageResource(R.drawable.escudo);
        crest.setScaleType(ImageView.ScaleType.FIT_CENTER);
        content.addView(crest, new LinearLayout.LayoutParams(-1, dp(108)));
        title("Ingresar al SGR");
        note("Usa la dirección HTTPS de la instalación de ensayo y tu cuenta autorizada.");
        EditText server = field("Servidor HTTPS", store.origin(), InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        EditText username = field("Usuario", "", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        EditText password = field("Contraseña", "", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        button("Ingresar", () -> {
            String user = value(username), secret = password.getText().toString();
            if (user.isEmpty() || secret.isEmpty()) { showError("Completa el usuario y la contraseña."); return; }
            try {
                SgrApi candidate = new SgrApi(value(server), store);
                password.setText("");
                hideKeyboard();
                run(() -> candidate.login(user, secret), result -> enter(candidate, result));
            } catch (SgrApi.Failure invalid) { showError(invalid.getMessage()); }
        });
        if (BuildConfig.DEBUG) button("Abrir demostración sin conexión", () -> {
            demo = true;
            getWindow().clearFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE);
            showDashboard();
        });
    }

    private void enter(SgrApi client, JSONObject account) {
        api = client;
        profile = account;
        showDashboard();
    }

    private void signOut() {
        if (demo) {
            demo = false;
            getWindow().addFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE);
            showLogin();
            return;
        }
        SgrApi previous = api;
        api = null;
        profile = null;
        period = null;
        clearEvidence();
        showLogin();
        run(() -> { previous.logout(); return null; }, ignored -> {});
    }

    private void screen(String name, boolean authenticated) {
        generation++;
        if (evidenceActivity != 0) clearEvidence();
        canReturnToPanel = (profile != null || demo) && !"Panel".equals(name);
        LinearLayout frame = column();
        frame.setBackgroundColor(PAPER);
        ViewCompat.setOnApplyWindowInsetsListener(frame, (view, insets) -> {
            var bars = insets.getInsets(WindowInsetsCompat.Type.systemBars() | WindowInsetsCompat.Type.displayCutout());
            var keyboard = insets.getInsets(WindowInsetsCompat.Type.ime());
            view.setPadding(bars.left, bars.top, bars.right, Math.max(bars.bottom, keyboard.bottom));
            return insets;
        });
        LinearLayout brand = column();
        brand.setPadding(dp(18), dp(14), dp(18), dp(12));
        brand.setBackgroundColor(RED);
        brand.addView(text("SGR · Municipalidad de La Serena", 15, Color.WHITE, true));
        brand.addView(text(name, 23, Color.WHITE, true));
        if (demo) brand.addView(text("DEMOSTRACIÓN · Datos sintéticos", 14, Color.WHITE, true));
        frame.addView(brand);
        if (authenticated) {
            HorizontalScrollView bar = new HorizontalScrollView(this);
            bar.setHorizontalScrollBarEnabled(false);
            LinearLayout tabs = new LinearLayout(this);
            tabs.setPadding(dp(8), dp(4), dp(8), dp(4));
            bar.addView(tabs);
            tab(tabs, "Panel", this::showDashboard);
            if (demo || cap("leer_tubo")) tab(tabs, "Tubo", this::showCommitments);
            if (demo || cap("leer_actividades")) tab(tabs, "Actividades", this::showWorks);
            if (cap("revisar")) tab(tabs, "Revisión", this::showReview);
            tab(tabs, "Avisos", this::showNotices);
            tab(tabs, "Perfil", this::showProfile);
            frame.addView(bar);
        } else if (profile != null || demo) {
            Button back = action("Volver al panel", this::showDashboard);
            frame.addView(back);
        }
        ScrollView scroller = new ScrollView(this);
        scroller.setFillViewport(true);
        content = column();
        content.setPadding(dp(16), dp(12), dp(16), dp(20));
        scroller.addView(content);
        frame.addView(scroller, new LinearLayout.LayoutParams(-1, 0, 1));
        error = text("", 16, RED, true);
        error.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        error.setVisibility(View.GONE);
        content.addView(error);
        loading = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        loading.setIndeterminate(true);
        loading.setContentDescription("Cargando");
        loading.setVisibility(View.GONE);
        content.addView(loading, new LinearLayout.LayoutParams(-1, dp(8)));
        setContentView(frame);
    }

    private void showDashboard() {
        screen("Panel", true);
        if (demo) {
            card("Cumplimiento personal", "Trimestre sintético · 65,25 %\nEsperado: 75 % · Semáforo: Ámbar\nConfiguración incompleta · Ponderadores: 85 %");
            return;
        }
        button("Actualizar cumplimiento", this::showDashboard);
        button("Elegir período", this::pickPeriod);
        run(() -> api.get("/api/indicadores/" + (period == null ? "" : "?periodo=" + period)), report -> {
            String periodName = jsonText(report.optJSONObject("periodo"), "nombre", "Período");
            boolean collective = report.has("ambito");
            String score = percent(report, collective ? "promedio" : "total");
            card(collective ? "Cumplimiento colectivo" : "Cumplimiento personal", periodName + "\n"
                + score + "\nEsperado: " + percent(report, "esperado") + "\nSemáforo: " + traffic(report.optString("semaforo")));
            if ("incompleta".equals(report.optString("configuracion"))) note("Configuración incompleta.");
            if (!report.isNull("suma_ponderadores")) note("Ponderadores: " + percent(report, "suma_ponderadores"));
            if (collective && id(profile, "funcionario_id") > 0) button("Ver cumplimiento personal", this::showPersonal);
        });
    }

    private void showPersonal() {
        screen("Cumplimiento personal", true);
        run(() -> api.get("/api/indicadores/personales/" + (period == null ? "" : "?periodo=" + period)), report -> {
            card(jsonText(report.optJSONObject("periodo"), "nombre", "Período"),
                percent(report, "total") + "\nEsperado: " + percent(report, "esperado")
                + "\nSemáforo: " + traffic(report.optString("semaforo")));
            if ("incompleta".equals(report.optString("configuracion"))) note("Configuración incompleta.");
        });
    }

    private void pickPeriod() {
        run(() -> all("/api/periodos/"), rows -> choose("Período", rows, "nombre", selected -> {
            period = selected.optInt("id");
            showDashboard();
        }));
    }

    private void showProfile() {
        screen("Perfil", true);
        if (demo) card("Funcionaria de ensayo", "Administrativo · Sector sintético");
        else card(profile.optString("nombre", profile.optString("usuario")), profile.optString("perfil") + "\n"
            + jsonText(profile, "cargo", "Sin cargo operativo") + " · " + jsonText(profile, "delegacion", "Sin delegación"));
        button("Cerrar sesión", this::signOut);
    }

    private void showNotices() {
        screen("Avisos", true);
        if (demo) { card("Aviso sintético", "La demostración funciona sin conexión."); return; }
        list("/api/notificaciones/", row -> card(row.optString("titulo"), row.optString("fecha")));
    }

    private void showCommitments() { showCommitments(""); }

    private void showCommitments(String filter) {
        screen("Tubo de compromisos", true);
        if (demo) { card("Compromiso sintético", "Sector de ensayo · Pendiente"); return; }
        if (cap("publicar_tubo")) button("Registrar compromiso", this::newCommitment);
        EditText search = string("Código o solicitante", filter);
        button("Buscar", () -> { hideKeyboard(); showCommitments(value(search)); });
        String route = "/api/compromisos/" + (filter.isEmpty() ? "" : "?q=" + SgrApi.query(filter));
        list(route, row -> item(row.optString("solicitante"), row.optString("codigo") + " · " + row.optString("fecha_comprometida")
            + " · " + state(row.optString("estado")), () -> showCommitment(row.optInt("id"))));
    }

    private void showCommitment(int id) {
        screen("Compromiso", false);
        button("Volver al Tubo", this::showCommitments);
        run(() -> api.get("/api/compromisos/" + id + "/"), row -> {
            card(row.optString("solicitante"), row.optString("descripcion") + "\n" + row.optString("territorio")
                + " · " + row.optString("fecha_comprometida") + " · " + state(row.optString("estado")));
            button("Historial", () -> {
                screen("Historial del compromiso", false);
                button("Volver al compromiso", () -> showCommitment(id));
                list("/api/compromisos/" + id + "/historial/", h -> card(state(h.optString("estado_nuevo")),
                    h.optString("fecha") + "\n" + h.optString("observacion")));
            });
            if (cap("leer_actividades")) button("Actividades vinculadas", () -> {
                screen("Actividades vinculadas", false);
                button("Volver al compromiso", () -> showCommitment(id));
                list("/api/compromisos/" + id + "/actividades/", this::workCard);
            });
            if (cap("registrar_actividades") && row.optBoolean("activo") && !"realizado".equals(row.optString("estado"))) {
                button("Registrar actividad vinculada", () -> newWork(row));
            }
        });
    }

    private void newCommitment() {
        screen("Registrar compromiso", false);
        Integer[] owner = {id(profile, "delegacion_id"), id(profile, "funcionario_id")};
        if (profile.optBoolean("es_administrador")) {
            Button delegation = button("Elegir delegación", () -> {});
            Button responsible = button("Elegir responsable", () -> {});
            delegation.setOnClickListener(v -> pick("/api/catalogos/delegaciones/", "Delegación", row -> {
                owner[0] = row.optInt("id");
                owner[1] = 0;
                delegation.setText(row.optString("nombre"));
                responsible.setText("Elegir responsable");
            }));
            responsible.setOnClickListener(v -> {
                if (owner[0] == 0) { showError("Elige una delegación."); return; }
                pick("/api/catalogos/funcionarios/?delegacion=" + owner[0], "Responsable", row -> {
                    owner[1] = row.optInt("id"); responsible.setText(row.optString("nombre"));
                });
            });
        }
        EditText source = string("Origen", "");
        EditText requester = string("Solicitante", "");
        EditText territory = string("Territorio o sector", "");
        EditText description = multiline("Descripción");
        EditText due = date("Fecha comprometida");
        button("Guardar compromiso", () -> {
            if (owner[0] == 0 || owner[1] == 0 || !complete(source, requester, territory, description)) {
                showError("Completa origen, solicitante, territorio, descripción y responsable.");
                return;
            }
            String sourceText = value(source), requesterText = value(requester), territoryText = value(territory);
            String details = value(description), dueDate = value(due);
            run(() -> api.write("POST", "/api/compromisos/", SgrApi.data(
                "delegacion", owner[0], "responsable", owner[1], "origen", sourceText,
                "solicitante", requesterText, "territorio", territoryText, "descripcion", details,
                "fecha_comprometida", dueDate), null), row -> showCommitment(row.optInt("id")));
        });
    }

    private void showWorks() {
        screen("Actividades", true);
        if (demo) { card("Actividad sintética", "Pendiente de revisión · Sin puntaje oficial"); return; }
        if (cap("registrar_actividades")) button("Registrar actividad", () -> newWork(null));
        list("/api/actividades/", this::workCard);
    }

    private void workCard(JSONObject row) {
        item(jsonText(row, "descripcion", "Actividad"), row.optString("fecha") + " · " + row.optString("estado_texto"),
            () -> showWork(row.optInt("id")));
    }

    private void newWork(JSONObject linked) {
        screen("Registrar actividad", false);
        if (linked != null) card("Compromiso vinculado", linked.optString("solicitante"));
        int[] selected = {id(profile, "funcionario_id"), 0, 0};
        Button item = button("Elegir ítem", () -> {});
        if (profile.optBoolean("es_administrador")) {
            Button official = button("Elegir funcionario", () -> {});
            official.setOnClickListener(v -> pick("/api/catalogos/funcionarios/", "Funcionario", row -> {
                selected[0] = row.optInt("id");
                selected[1] = 0;
                item.setText("Elegir ítem");
                official.setText(row.optString("nombre"));
            }));
        }
        item.setOnClickListener(v -> {
            if (selected[0] == 0) { showError("Elige un funcionario."); return; }
            String scope = profile.optBoolean("es_administrador") ? "?funcionario=" + selected[0] : "";
            pick("/api/catalogos/items/" + scope, "Ítem del cargo", row -> {
                selected[1] = row.optInt("id"); item.setText(row.optString("nombre"));
            });
        });
        Button periodButton = button("Elegir período", () -> {});
        periodButton.setOnClickListener(v -> pick("/api/periodos/?estado=abierto", "Período", row -> {
            selected[2] = row.optInt("id"); periodButton.setText(row.optString("nombre"));
        }));
        EditText day = date("Fecha de ejecución");
        EditText requester = string("Solicitante", linked == null ? "" : linked.optString("solicitante"));
        EditText description = multiline("Descripción");
        EditText action = multiline("Acción realizada");
        EditText phone = field("Teléfono del solicitante", "", InputType.TYPE_CLASS_PHONE);
        EditText reason = multiline("Motivo de ingreso tardío (si corresponde)");
        EditText task = string("Tarea preparatoria", "");
        button("Guardar actividad", () -> {
            if (selected[0] == 0 || selected[1] == 0 || selected[2] == 0 || !complete(description, action, task)) {
                showError("Completa período, ítem, descripción, acción y tarea."); return;
            }
            String workDate = value(day), requesterText = value(requester), details = value(description);
            String actionText = value(action), taskText = value(task), phoneText = value(phone), reasonText = value(reason);
            run(() -> {
                JSONObject input = SgrApi.data("fecha", workDate, "periodo", selected[2], "item", selected[1],
                    "solicitante", requesterText, "descripcion", details, "accion", actionText,
                    "tareas", new JSONArray().put(SgrApi.data("descripcion", taskText)));
                if (profile.optBoolean("es_administrador")) input.put("funcionario", selected[0]);
                if (linked != null) input.put("compromiso", linked.optInt("id"));
                if (!phoneText.isEmpty()) input.put("telefono", phoneText);
                if (!reasonText.isEmpty()) input.put("motivo_ingreso_tardio", reasonText);
                return api.write("POST", "/api/actividades/", input, null);
            }, row -> showWork(row.optInt("id")));
        });
        run(() -> api.page("/api/periodos/?vigente=true", null).rows(), rows -> {
            JSONObject active = rows.optJSONObject(0);
            if (active != null) {
                selected[2] = active.optInt("id");
                periodButton.setText(active.optString("nombre"));
            }
        });
    }

    private void showWork(int id) {
        screen("Actividad", false);
        button("Volver a actividades", this::showWorks);
        run(() -> api.get("/api/actividades/" + id + "/"), row -> {
            card(row.optString("descripcion"), row.optString("accion") + "\n" + row.optString("estado_texto"));
            JSONArray exclusions = row.optJSONArray("motivos_sin_puntaje");
            if (exclusions != null) for (int i = 0; i < exclusions.length(); i++) note(exclusions.optString(i));
            boolean mutable = "pendiente".equals(row.optString("estado")) || "antecedentes".equals(row.optString("estado"));
            boolean own = row.optInt("funcionario") == id(profile, "funcionario_id");
            JSONArray tasks = row.optJSONArray("tareas");
            if (tasks != null) for (int i = 0; i < tasks.length(); i++) {
                JSONObject task = tasks.optJSONObject(i);
                if (task == null) continue;
                boolean done = task.optBoolean("realizada");
                card(task.optString("descripcion"), done ? "Realizada" : "Pendiente");
                if (mutable && (own || profile.optBoolean("es_administrador")) && cap("marcar_tareas")) {
                    button(done ? "Marcar pendiente" : "Marcar realizada", () -> run(() ->
                        api.write("PUT", "/api/actividades/" + id + "/tareas/" + task.optInt("id") + "/",
                            SgrApi.data("realizada", !done), null), ignored -> showWork(id)));
                }
            }
            if (cap("leer_evidencias")) button("Evidencias", () -> showEvidenceList(id, mutable && own && cap("cargar_evidencias")));
        });
    }

    private void showEvidenceList(int id, boolean mayUpload) {
        clearEvidence();
        screen("Evidencias", false);
        button("Volver a la actividad", () -> showWork(id));
        if (mayUpload) button("Adjuntar fotografía", () -> addEvidence(id));
        list("/api/actividades/" + id + "/evidencias/", row ->
            item(row.optString("texto_tarea"), state(row.optString("estado")), () -> showPhoto(row)));
    }

    private void showPhoto(JSONObject row) {
        screen("Fotografía privada", false);
        card(row.optString("texto_tarea"), state(row.optString("estado")));
        run(() -> {
            byte[] bytes = api.photo(row.optInt("id"), row.optString("archivo"));
            Bitmap bitmap = Photos.preview(bytes);
            if (bitmap == null) throw new SgrApi.Failure("No se pudo mostrar la fotografía.");
            return bitmap;
        }, this::picture);
    }

    private void addEvidence(int id) {
        clearEvidence();
        screen("Adjuntar fotografía", false);
        evidenceActivity = id;
        EditText description = string("Tarea que acredita la fotografía", "");
        button("Elegir de la galería", () -> {
            Intent picker = new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("image/*").addCategory(Intent.CATEGORY_OPENABLE);
            launch(picker, 30);
        });
        button("Tomar fotografía", this::capturePhoto);
        button("Volver a evidencias", () -> showEvidenceList(id, true));
        photoStatus = text("Selecciona una fotografía.", 16, MUTED, false);
        content.addView(photoStatus);
        button("Confirmar y enviar", () -> {
            if (jpeg == null || value(description).isEmpty()) { showError("Elige una fotografía y describe la tarea."); return; }
            if (pendingUpload == null || !pendingUpload.task().equals(value(description))) {
                pendingUpload = new SgrApi.Upload(UUID.randomUUID(), value(description), jpeg);
            }
            SgrApi.Upload upload = pendingUpload;
            new AlertDialog.Builder(this).setTitle("Enviar fotografía privada")
                .setMessage("La evidencia quedará disponible para revisión de tu delegación.")
                .setNegativeButton("Cancelar", null).setPositiveButton("Enviar", (dialog, which) -> run(() -> {
                    api.upload("/api/actividades/" + id + "/evidencias/", upload);
                    return null;
                }, ignored -> showEvidenceList(id, true))).show();
        });
    }

    private void capturePhoto() {
        try {
            File directory = new File(getCacheDir(), "capturas");
            if (!directory.isDirectory() && !directory.mkdirs()) throw new IllegalStateException();
            File photo = File.createTempFile("sgr_", ".jpg", directory);
            cameraPath = photo.getAbsolutePath();
            Uri uri = FileProvider.getUriForFile(this, getPackageName() + ".capturas", photo);
            Intent camera = new Intent(android.provider.MediaStore.ACTION_IMAGE_CAPTURE)
                .putExtra(android.provider.MediaStore.EXTRA_OUTPUT, uri)
                .addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
            camera.setClipData(android.content.ClipData.newRawUri("Captura", uri));
            launch(camera, 31);
        } catch (Exception error) { showError("La cámara no está disponible."); }
    }

    private void launch(Intent intent, int code) {
        try { startActivityForResult(intent, code); }
        catch (android.content.ActivityNotFoundException missing) {
            if (code == 31) cleanPhotoFile();
            showError("No hay una aplicación disponible para realizar esta acción.");
        }
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if ((request != 30 && request != 31) || evidenceActivity == 0 || result != RESULT_OK) {
            if (request == 31) cleanPhotoFile();
            return;
        }
        File cameraFile = request == 31 && cameraPath != null ? new File(cameraPath) : null;
        Uri selected = cameraFile != null ? Uri.fromFile(cameraFile) : data == null ? null : data.getData();
        if (selected == null) return;
        run(() -> {
            try { return Photos.jpeg(getContentResolver(), selected); }
            finally { if (cameraFile != null) cameraFile.delete(); }
        }, bytes -> {
            if (cameraFile != null) cameraPath = null;
            pendingUpload = null;
            jpeg = bytes;
            photoStatus.setText("Fotografía preparada para envío.");
            if (evidencePreview != null) content.removeView(evidencePreview);
            evidencePreview = picture(Photos.preview(bytes));
        });
    }

    private void clearEvidence() {
        evidenceActivity = 0;
        jpeg = null;
        pendingUpload = null;
        photoStatus = null;
        evidencePreview = null;
        cleanPhotoFile();
    }

    private void cleanPhotoFile() {
        if (cameraPath != null) { new File(cameraPath).delete(); cameraPath = null; }
    }

    private void clearCameraCache() {
        File[] shots = new File(getCacheDir(), "capturas").listFiles();
        if (shots != null) for (File shot : shots) shot.delete();
    }

    private void showReview() {
        screen("Aprobaciones", true);
        button("Actividades pendientes", () -> reviewList("actividades"));
        button("Evidencias pendientes", () -> reviewList("evidencias"));
    }

    private void reviewList(String kind) {
        screen(kind.equals("actividades") ? "Revisión de actividades" : "Revisión de evidencias", true);
        list("/api/aprobaciones/" + kind + "/?situacion=revisable", row -> {
            int id = row.optInt("id");
            String details = row.optString("situacion") + " · " + jsonText(row, "fecha", jsonText(row, "cargada_en", ""));
            String label = (kind.equals("actividades") ? "Actividad " : "Evidencia ") + id;
            if (row.isNull("url_detalle")) card(label, details);
            else item(label, details, () -> reviewDetail(kind, row));
        });
    }

    private void reviewDetail(String kind, JSONObject row) {
        int id = row.optInt("id");
        screen("Revisión", false);
        button("Volver a la bandeja", () -> reviewList(kind));
        run(() -> api.get("/api/" + kind + "/" + id + "/"), detail -> {
            boolean evidence = kind.equals("evidencias");
            card(detail.optString(evidence ? "texto_tarea" : "descripcion"),
                detail.optString(evidence ? "estado" : "accion"));
            if (evidence) button("Consultar fotografía privada", () -> showPhoto(detail));
            JSONArray decisions = row.optJSONArray("decisiones");
            if (decisions == null || decisions.length() == 0) return;
            EditText reason = multiline("Motivo de la revisión (si se requiere)");
            for (int i = 0; i < decisions.length(); i++) {
                String decision = decisions.optString(i);
                button(state(decision), () -> {
                    String observation = value(reason);
                    if (!"aprobar".equals(decision) && observation.isEmpty()) {
                        showError("Ingresa el motivo de la revisión."); return;
                    }
                    new AlertDialog.Builder(this).setTitle(state(decision)).setMessage("Confirma la decisión sobre este registro.")
                        .setNegativeButton("Cancelar", null).setPositiveButton("Confirmar", (dialog, which) -> run(() ->
                            api.write("POST", "/api/" + kind + "/" + id + "/revision/",
                                SgrApi.data("decision", decision, evidence ? "motivo" : "observacion", observation), null),
                            ignored -> reviewList(kind))).show();
                });
            }
        });
    }

    private void list(String route, Use<JSONObject> render) { loadPage(route, null, render); }

    private void loadPage(String route, String next, Use<JSONObject> render) {
        run(() -> api.page(route, next), result -> {
            if (result.rows().length() == 0 && next == null) note("No hay registros para mostrar.");
            for (int i = 0; i < result.rows().length(); i++) {
                JSONObject row = result.rows().optJSONObject(i);
                if (row != null) render.accept(row);
            }
            if (result.next() != null && !result.next().equals(next)) {
                Button more = button("Cargar más", () -> {});
                more.setOnClickListener(v -> {
                    if (busy) return;
                    content.removeView(more);
                    loadPage(route, result.next(), render);
                });
            }
        });
    }

    private List<JSONObject> all(String route) throws Exception {
        List<JSONObject> values = new ArrayList<>();
        java.util.Set<String> visited = new java.util.HashSet<>();
        String next = null;
        do {
            SgrApi.Page page = api.page(route, next);
            for (int i = 0; i < page.rows().length(); i++) values.add(page.rows().getJSONObject(i));
            next = page.next();
            if (next != null && !visited.add(next)) throw new SgrApi.Failure("El catálogo devolvió una página repetida.");
        } while (next != null);
        return values;
    }

    private void pick(String route, String label, Use<JSONObject> choose) {
        run(() -> all(route), rows -> choose(label, rows, "nombre", choose));
    }

    private void choose(String name, List<JSONObject> rows, String label, Use<JSONObject> choose) {
        if (rows.isEmpty()) { showError("No hay opciones disponibles en " + name.toLowerCase(LOCALE) + "."); return; }
        String[] labels = new String[rows.size()];
        for (int i = 0; i < labels.length; i++) labels[i] = rows.get(i).optString(label);
        new AlertDialog.Builder(this).setTitle(name).setItems(labels, (ignored, i) -> choose.accept(rows.get(i)))
            .setNegativeButton("Cancelar", null).show();
    }

    private <T> void run(Job<T> job, Use<T> onResult) {
        if (busy) return;
        busy = true;
        error.setVisibility(View.GONE);
        loading.setVisibility(View.VISIBLE);
        int screen = generation;
        worker.submit(() -> {
            try {
                T result = job.compute();
                runOnUiThread(() -> {
                    busy = false;
                    if (screen != generation || isFinishing()) return;
                    loading.setVisibility(View.GONE);
                    onResult.accept(result);
                });
            } catch (Exception problem) {
                runOnUiThread(() -> {
                    busy = false;
                    if (screen != generation || isFinishing()) return;
                    loading.setVisibility(View.GONE);
                    if (problem instanceof SgrApi.Failure failure) {
                        if (failure.status == 401 && profile != null) {
                            profile = null; api = null; period = null; clearEvidence(); showLogin();
                        }
                        showError(failure.getMessage());
                    } else if (problem instanceof java.io.IOException) showError("No se pudo conectar. Revisa la red y el certificado HTTPS.");
                    else showError("No se pudo completar la operación.");
                });
            }
        });
    }

    private void showError(String message) { error.setText(message); error.setVisibility(View.VISIBLE); }
    private boolean cap(String key) {
        JSONObject capabilities = profile == null ? null : profile.optJSONObject("capacidades");
        return capabilities != null && capabilities.optBoolean(key);
    }

    private static int id(JSONObject row, String key) { return row == null ? 0 : row.optInt(key, 0); }
    private static String jsonText(JSONObject row, String key, String fallback) {
        return row == null || row.isNull(key) ? fallback : row.optString(key, fallback);
    }

    static String percent(JSONObject row, String key) {
        if (row.isNull(key)) return "Sin metas";
        try {
            BigDecimal decimal = new BigDecimal(row.optString(key));
            NumberFormat format = NumberFormat.getNumberInstance(LOCALE);
            format.setMaximumFractionDigits(Math.max(0, decimal.scale()));
            return format.format(decimal) + " %";
        } catch (NumberFormatException invalid) { return "Dato no disponible"; }
    }

    static String traffic(String raw) {
        return switch (raw) {
            case "verde" -> "Verde"; case "ambar" -> "Ámbar"; case "rojo" -> "Rojo";
            case "sin_metas" -> "Sin metas"; default -> "Sin información";
        };
    }

    private static String state(String raw) {
        return switch (raw) {
            case "aprobar" -> "Aprobar"; case "rechazar" -> "Rechazar"; case "solicitar" -> "Solicitar antecedentes";
            case "proceso" -> "En proceso"; case "antecedentes" -> "Con antecedentes pendientes";
            default -> raw.isEmpty() ? "Sin información" : raw.substring(0, 1).toUpperCase(LOCALE) + raw.substring(1);
        };
    }

    private int dp(int size) { return Math.round(size * getResources().getDisplayMetrics().density); }
    private LinearLayout column() {
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        return layout;
    }

    private TextView text(String label, int size, int color, boolean bold) {
        TextView text = new TextView(this);
        text.setText(label);
        text.setTextSize(size);
        text.setTextColor(color);
        if (bold) text.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        return text;
    }

    private void title(String value) {
        TextView heading = text(value, 23, INK, true);
        ViewCompat.setAccessibilityHeading(heading, true);
        content.addView(heading);
    }

    private void note(String label) {
        TextView note = text(label, 16, MUTED, false);
        note.setPadding(0, dp(6), 0, dp(6));
        content.addView(note);
    }

    private Button action(String name, Runnable click) {
        Button button = new Button(this);
        button.setText(name);
        button.setAllCaps(false);
        button.setMinHeight(dp(52));
        button.setOnClickListener(v -> { if (!busy) click.run(); });
        return button;
    }

    private Button button(String label, Runnable click) {
        Button button = action(label, click);
        content.addView(button, new LinearLayout.LayoutParams(-1, -2));
        return button;
    }

    private void tab(LinearLayout tabs, String label, Runnable click) {
        tabs.addView(action(label, click));
    }

    private void card(String title, String body) { row(title, body, null); }
    private void item(String title, String body, Runnable click) { row(title, body, click); }
    private void row(String title, String body, Runnable click) {
        LinearLayout box = column();
        GradientDrawable background = new GradientDrawable();
        background.setColor(Color.WHITE);
        background.setCornerRadius(dp(12));
        background.setStroke(dp(1), 0xffded8d2);
        box.setBackground(background);
        box.setPadding(dp(15), dp(12), dp(15), dp(12));
        box.addView(text(title, 18, INK, true));
        if (!body.trim().isEmpty()) box.addView(text(body, 15, MUTED, false));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, -2);
        params.setMargins(0, dp(6), 0, dp(6));
        if (click != null) {
            box.addView(text("Ver detalle", 15, RED, true));
            box.setContentDescription(title + ". " + body + ". Ver detalle.");
            box.setFocusable(true);
            box.setOnClickListener(v -> { if (!busy) click.run(); });
        }
        content.addView(box, params);
    }

    private EditText string(String label, String initial) { return field(label, initial, InputType.TYPE_CLASS_TEXT); }

    private EditText multiline(String label) {
        EditText edit = field(label, "", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE | InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
        edit.setMinLines(2);
        return edit;
    }

    private EditText field(String label, String initial, int type) {
        TextView name = text(label, 15, INK, true);
        EditText edit = new EditText(this);
        int identity = View.generateViewId();
        name.setLabelFor(identity);
        edit.setId(identity);
        edit.setText(initial);
        edit.setHint(label);
        edit.setTextColor(INK);
        edit.setInputType(type);
        edit.setSaveEnabled(false);
        edit.setMinHeight(dp(48));
        content.addView(name);
        content.addView(edit);
        return edit;
    }

    private EditText date(String name) {
        EditText edit = string(name, LocalDate.now(CHILE).toString());
        edit.setFocusable(false);
        edit.setOnClickListener(v -> {
            LocalDate selected = LocalDate.parse(value(edit));
            new DatePickerDialog(this, (picker, year, month, day) -> edit.setText(LocalDate.of(year, month + 1, day).toString()),
                selected.getYear(), selected.getMonthValue() - 1, selected.getDayOfMonth()).show();
        });
        return edit;
    }

    private ImageView picture(Bitmap bitmap) {
        ImageView image = new ImageView(this);
        image.setScaleType(ImageView.ScaleType.FIT_CENTER);
        image.setContentDescription("Fotografía de la evidencia");
        image.setImageBitmap(bitmap);
        content.addView(image, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(230)));
        return image;
    }

    private void hideKeyboard() {
        View focused = getCurrentFocus();
        if (focused != null) getSystemService(InputMethodManager.class).hideSoftInputFromWindow(focused.getWindowToken(), 0);
    }

    private static String value(EditText field) { return field.getText().toString().trim(); }
    private static boolean complete(EditText... inputs) {
        for (EditText input : inputs) if (value(input).isEmpty()) return false;
        return true;
    }

    interface Job<T> { T compute() throws Exception; }
    interface Use<T> { void accept(T result); }
}
