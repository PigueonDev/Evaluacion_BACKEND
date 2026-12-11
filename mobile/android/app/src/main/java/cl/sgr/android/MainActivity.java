package cl.sgr.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.DatePickerDialog;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.StateListDrawable;
import android.view.Gravity;
import android.widget.FrameLayout;
import android.widget.Toast;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.text.InputType;
import android.view.View;
import android.view.ViewGroup;
import android.view.inputmethod.InputMethodManager;
import android.widget.Button;
import android.widget.EditText;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.TextView;
import androidx.core.content.FileProvider;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;
import static cl.sgr.android.SgrUi.*;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.File;
import java.math.BigDecimal;
import java.math.RoundingMode;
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
    private final SgrUi ui = new SgrUi(this);
    private static final ZoneId CHILE = ZoneId.of("America/Santiago");
    private static final Locale LOCALE = Locale.forLanguageTag("es-CL");
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final Handler refreshHandler = new Handler(Looper.getMainLooper());
    private final Runnable refreshIndicators = this::pollDashboard;
    private static final long REFRESH_INTERVAL_MS = 30_000;
    private Dashboard dashboard;
    private String displayedReport;
    private boolean foreground, refreshingDashboard;
    private SessionStore store;
    private SgrApi api;
    private JSONObject profile;
    private LinearLayout content;
    private ScrollView scroller;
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

    @Override protected void onResume() {
        super.onResume();
        foreground = true;
        if (dashboard != null) pollDashboard();
    }

    @Override protected void onPause() {
        foreground = false;
        refreshHandler.removeCallbacks(refreshIndicators);
        super.onPause();
    }

    @Override protected void onDestroy() {
        refreshHandler.removeCallbacks(refreshIndicators);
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
        screen("Ingresar al SGR", false);
        LinearLayout page = content;
        LinearLayout form = column();
        form.setBackground(ui.shape(SURFACE, 24, LINE));
        form.setPadding(dp(20), dp(18), dp(20), dp(20));
        page.addView(form, spaced(14, 8));
        content = form;
        note("Usa tu cuenta municipal para acceder al sistema.");
        EditText server = field("Servidor HTTPS", store.savedServer(), InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        server.setHint("https://");
        Button saveServer = button("Guardar servidor", () -> {
            try {
                String origin = SgrApi.origin(value(server)).toString();
                run(() -> { store.saveServer(origin); return origin; }, saved -> {
                    server.setText(saved);
                    Toast.makeText(this, "Servidor guardado", Toast.LENGTH_SHORT).show();
                });
            } catch (SgrApi.Failure invalid) { showError(invalid.getMessage()); }
        }, Tone.TEXT);
        saveServer.setGravity(Gravity.START | Gravity.CENTER_VERTICAL);
        EditText username = field("Usuario", "", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        username.setAutofillHints(View.AUTOFILL_HINT_USERNAME);
        EditText password = field("Contraseña", "", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        password.setAutofillHints(View.AUTOFILL_HINT_PASSWORD);
        button("Ingresar", () -> login(server, username, password, false), Tone.PRIMARY);
        button("Guardar acceso e ingresar", () -> login(server, username, password, true), Tone.SECONDARY);
        if (store.hasSavedAccess()) {
            button("Usar acceso guardado", () -> useSavedAccess(server));
            button("Olvidar acceso guardado", this::forgetAccess, Tone.TEXT);
        }
        content = page;
        if (BuildConfig.DEBUG) button("Abrir demostración sin conexión", () -> {
            demo = true;
            getWindow().clearFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE);
            showDashboard();
        }, Tone.TEXT);
    }

    private void login(EditText server, EditText username, EditText password, boolean remember) {
        String user = value(username), secret = password.getText().toString();
        if (user.isEmpty() || secret.isEmpty()) {
            showError("Completa el usuario y la contraseña.");
            return;
        }
        try {
            String origin = SgrApi.origin(value(server)).toString();
            SgrApi candidate = new SgrApi(origin, store);
            password.setText("");
            hideKeyboard();
            run(() -> {
                JSONObject account = candidate.login(user, secret);
                boolean saved = false;
                if (remember) {
                    try { store.saveAccess(origin, user, secret); saved = true; }
                    catch (Exception ignored) { /* La sesión ya es válida. */ }
                }
                return new LoginResult(account, saved);
            }, result -> {
                enter(candidate, result.account());
                if (remember) Toast.makeText(this, result.saved() ? "Acceso guardado en este dispositivo"
                    : "Sesión iniciada. El acceso no se pudo guardar.", Toast.LENGTH_LONG).show();
            });
        } catch (SgrApi.Failure invalid) { showError(invalid.getMessage()); }
    }

    private void useSavedAccess(EditText server) {
        try {
            String origin = SgrApi.origin(value(server)).toString();
            SgrApi candidate = new SgrApi(origin, store);
            hideKeyboard();
            run(() -> {
                JSONObject saved = store.loadAccess(origin);
                if (saved == null) throw new SgrApi.Failure("El acceso guardado corresponde a otro servidor.");
                return candidate.login(saved.getString("username"), saved.getString("password"));
            }, account -> enter(candidate, account));
        } catch (SgrApi.Failure invalid) { showError(invalid.getMessage()); }
    }

    private void forgetAccess() {
        run(() -> { store.forgetAccess(); return null; }, ignored -> {
            if (profile == null) showLogin();
            else showProfile();
            Toast.makeText(this, "Acceso guardado eliminado", Toast.LENGTH_SHORT).show();
        });
    }

    private record LoginResult(JSONObject account, boolean saved) {}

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
        refreshHandler.removeCallbacks(refreshIndicators);
        dashboard = null;
        displayedReport = null;
        if (evidenceActivity != 0) clearEvidence();
        boolean hasSession = profile != null || demo;
        canReturnToPanel = hasSession && !"Panel".equals(name);
        LinearLayout frame = column();
        frame.setBackgroundColor(PAPER);
        LinearLayout nav = authenticated ? navigation(name) : null;
        if (hasSession) frame.addView(toolbar(authenticated));
        ViewCompat.setOnApplyWindowInsetsListener(frame, (view, insets) -> {
            var bars = insets.getInsets(WindowInsetsCompat.Type.systemBars() | WindowInsetsCompat.Type.displayCutout());
            var keyboard = insets.getInsets(WindowInsetsCompat.Type.ime());
            view.setPadding(bars.left, bars.top, bars.right, Math.max(bars.bottom, keyboard.bottom));
            if (nav != null) nav.setVisibility(keyboard.bottom > bars.bottom ? View.GONE : View.VISIBLE);
            return insets;
        });
        scroller = new ScrollView(this);
        scroller.setFillViewport(true);
        scroller.setClipToPadding(false);
        content = column();
        content.setPadding(dp(20), dp(hasSession ? 18 : 30), dp(20), dp(26));
        FrameLayout lane = new FrameLayout(this);
        lane.addView(content, new FrameLayout.LayoutParams(-1, -2, Gravity.TOP | Gravity.CENTER_HORIZONTAL));
        lane.addOnLayoutChangeListener((view, left, top, right, bottom, oldLeft, oldTop, oldRight, oldBottom) -> {
            int width = Math.min(right - left, dp(660));
            ViewGroup.LayoutParams params = lane.getChildAt(0).getLayoutParams();
            if (width > 0 && params.width != width) {
                params.width = width;
                lane.getChildAt(0).setLayoutParams(params);
            }
        });
        scroller.addView(lane);
        frame.addView(scroller, new LinearLayout.LayoutParams(-1, 0, 1));
        if (nav != null) frame.addView(nav);
        if (!hasSession) loginBrand();
        title(name.equals("Panel") ? "Panel de gestión" : name);
        if (demo) content.addView(pill("DEMOSTRACIÓN · Datos sintéticos", RED, TINT), spaced(6, 10));

        error = text("", 15, ERROR, true);
        error.setBackground(ui.shape(0xfff9e9e8, 12, Color.TRANSPARENT));
        error.setPadding(dp(14), dp(12), dp(14), dp(12));
        error.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        error.setVisibility(View.GONE);
        content.addView(error, spaced(10, 6));
        loading = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        loading.setIndeterminate(true);
        loading.setContentDescription("Cargando");
        loading.setVisibility(View.GONE);
        content.addView(loading, new LinearLayout.LayoutParams(-1, dp(4)));
        setContentView(frame);
        ViewCompat.requestApplyInsets(frame);
    }

    private void loginBrand() {
        LinearLayout row = new LinearLayout(this);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.addView(crest(52), new LinearLayout.LayoutParams(dp(64), dp(64)));
        LinearLayout identity = column();
        identity.setPadding(dp(14), 0, 0, 0);
        identity.addView(text("Municipalidad de La Serena", 17, INK, true));
        identity.addView(text("Sistema de Gestión de Resultados", 13, MUTED, false));
        row.addView(identity, new LinearLayout.LayoutParams(0, -2, 1));
        content.addView(row, spaced(4, 24));
    }

    private ImageView crest(int size) {
        ImageView logo = new ImageView(this);
        int padding = dp(Math.max(4, size / 8));
        logo.setPadding(padding, padding, padding, padding);
        logo.setBackground(ui.shape(SURFACE, 12, LINE));
        logo.setImageResource(R.drawable.escudo);
        logo.setScaleType(ImageView.ScaleType.FIT_CENTER);
        logo.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        return logo;
    }

    private LinearLayout toolbar(boolean authenticated) {
        LinearLayout bar = new LinearLayout(this);
        bar.setGravity(Gravity.CENTER_VERTICAL);
        bar.setBackgroundColor(SURFACE);
        bar.setPadding(dp(16), dp(7), dp(12), dp(7));
        bar.addView(crest(28), new LinearLayout.LayoutParams(dp(42), dp(42)));
        LinearLayout identity = column();
        identity.setPadding(dp(10), 0, dp(4), 0);
        identity.addView(text("SGR La Serena", 17, INK, true));
        identity.addView(text("Gestión municipal", 12, MUTED, false));
        bar.addView(identity, new LinearLayout.LayoutParams(0, -2, 1));
        String label = authenticated ? "Perfil" : "Panel";
        Button control = action(label, authenticated ? this::showProfile : this::showDashboard, Tone.TEXT);
        ui.icon(control, authenticated ? R.drawable.ic_perfil : R.drawable.ic_volver, RED, 18, false);
        bar.addView(control);
        return bar;
    }

    private LinearLayout navigation(String current) {
        LinearLayout nav = new LinearLayout(this);
        nav.setGravity(Gravity.CENTER);
        nav.setPadding(dp(8), dp(3), dp(8), dp(5));
        nav.setBackground(ui.shape(SURFACE, 0, LINE));
        tab(nav, "Panel", R.drawable.ic_panel, current.equals("Panel") || current.equals("Cumplimiento personal"), this::showDashboard);
        if (demo || cap("leer_tubo")) tab(nav, "Tubo", R.drawable.ic_tubo, current.equals("Tubo de compromisos"), this::showCommitments);
        if (demo || cap("leer_actividades")) tab(nav, "Actividades", R.drawable.ic_actividad, current.equals("Actividades"), this::showWorks);
        if (cap("revisar")) tab(nav, "Revisión", R.drawable.ic_revision, current.startsWith("Revisión") || current.equals("Aprobaciones"), this::showReview);
        tab(nav, "Avisos", R.drawable.ic_aviso, current.equals("Avisos"), this::showNotices);
        return nav;
    }

    private void showDashboard() {
        screen("Panel", true);
        if (demo) {
            renderDashboard("Trimestre sintético", false, "65,25 %", "75 %", "ambar", 65.25, true, "85 %", false);
            dashboardActions(false);
            return;
        }
        Button select = button("Elegir período", this::pickPeriod);
        ui.icon(select, R.drawable.ic_calendario, RED, 19, false);
        select.setGravity(Gravity.START | Gravity.CENTER_VERTICAL);
        startDashboard(false);
        dashboardActions(true);
    }

    private void showPersonal() {
        screen("Cumplimiento personal", true);
        startDashboard(true);
        button("Actualizar cumplimiento", this::refreshDashboard);
    }

    private record Dashboard(LinearLayout summary, String route, boolean personal) {}

    private void startDashboard(boolean personal) {
        String route = personal ? "/api/indicadores/personales/" : "/api/indicadores/";
        if (period != null) route += "?periodo=" + period;
        LinearLayout summary = column();
        content.addView(summary);
        dashboard = new Dashboard(summary, route, personal);
        refreshDashboard();
    }

    private void refreshDashboard() {
        Dashboard current = dashboard;
        if (current == null) return;
        SgrApi client = api;
        run(() -> client.get(current.route()), report -> updateDashboard(current, report));
        scheduleDashboardRefresh();
    }

    private void scheduleDashboardRefresh() {
        refreshHandler.removeCallbacks(refreshIndicators);
        if (foreground && dashboard != null) refreshHandler.postDelayed(refreshIndicators, REFRESH_INTERVAL_MS);
    }

    private void pollDashboard() {
        if (!foreground || dashboard == null) return;
        scheduleDashboardRefresh();
        if (busy || refreshingDashboard) return;
        Dashboard current = dashboard;
        SgrApi client = api;
        refreshingDashboard = true;
        worker.submit(() -> {
            try {
                JSONObject report = client.get(current.route());
                runOnUiThread(() -> {
                    refreshingDashboard = false;
                    if (foreground && dashboard == current && !isFinishing()) updateDashboard(current, report);
                });
            } catch (Exception failure) {
                // Una consulta transitoria fallida conserva el último indicador visible.
                runOnUiThread(() -> {
                    refreshingDashboard = false;
                    if (foreground && dashboard == current && !busy && !isFinishing()
                        && failure instanceof SgrApi.Failure apiError && apiError.status == 401) {
                        endExpiredSession(apiError.getMessage());
                    }
                });
            }
        });
    }

    private void updateDashboard(Dashboard current, JSONObject report) {
        if (dashboard != current) return;
        error.setVisibility(View.GONE);
        String rendered = report.toString();
        if (rendered.equals(displayedReport)) return;
        displayedReport = rendered;
        current.summary().removeAllViews();
        LinearLayout page = content;
        content = current.summary();
        renderReport(report, current.personal());
        content = page;
    }

    private void renderReport(JSONObject report, boolean personal) {
        String name = jsonText(report.optJSONObject("periodo"), "nombre", "Período");
        boolean collective = !personal && report.has("ambito");
        String key = collective ? "promedio" : "total";
        renderDashboard(name, collective, percent(report, key), percent(report, "esperado"),
            report.optString("semaforo"), report.optDouble(key), "incompleta".equals(report.optString("configuracion")),
            report.isNull("suma_ponderadores") ? "" : percent(report, "suma_ponderadores"),
            collective && id(profile, "funcionario_id") > 0);
    }

    private void renderDashboard(String periodName, boolean collective, String score, String expected,
                                 String status, double amount, boolean incomplete, String weights, boolean showPersonal) {
        LinearLayout hero = column();
        GradientDrawable gradient = new GradientDrawable(GradientDrawable.Orientation.TL_BR, new int[]{WINE, RED});
        gradient.setCornerRadius(dp(22));
        hero.setBackground(gradient);
        hero.setPadding(dp(20), dp(18), dp(20), dp(18));
        hero.addView(ui.label(collective ? "Cumplimiento colectivo" : "Cumplimiento personal", PALE));
        TextView number = text(score, Double.isNaN(amount) ? 33 : 48, Color.WHITE, true);
        hero.addView(number, spaced(4, 1));
        hero.addView(text(periodName, 15, PALE, false));
        if (Double.isFinite(amount)) {
            ProgressBar rail = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
            rail.setMax(1000);
            rail.setProgress((int) Math.round(Math.max(0, Math.min(100, amount)) * 10));
            rail.setProgressTintList(android.content.res.ColorStateList.valueOf(GOLD));
            rail.setProgressBackgroundTintList(android.content.res.ColorStateList.valueOf(0x55ffffff));
            rail.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
            hero.addView(rail, new LinearLayout.LayoutParams(-1, dp(26)));
        }
        TextView chip = switch (status) {
            case "verde" -> pill("Semáforo: Verde", 0xff225238, 0xffe3f0e7);
            case "ambar" -> pill("Semáforo: Ámbar", 0xff744600, 0xffffebbf);
            case "rojo" -> pill("Semáforo: Rojo", ERROR, 0xfff9e2e3);
            default -> pill("Semáforo: " + traffic(status), WINE, PALE);
        };
        hero.addView(chip, spaced(8, 0));
        content.addView(hero, spaced(12, 9));
        card("Cumplimiento esperado al día", expected);
        if (!weights.isEmpty()) card("Ponderación configurada", weights);
        if (incomplete) note("La configuración de metas del período está incompleta.");
        if (showPersonal) button("Ver cumplimiento personal", this::showPersonal);
    }

    private void dashboardActions(boolean live) {
        if (live) {
            Button refresh = button("Actualizar cumplimiento", this::refreshDashboard);
            ui.icon(refresh, R.drawable.ic_actualizar, RED, 18, false);
        }
        section("Accesos directos");
        if (demo || cap("leer_tubo")) item("Tubo de compromisos", "Consulta compromisos y su historial.", this::showCommitments);
        if (demo || cap("leer_actividades")) item("Actividades", "Consulta actividades, tareas y evidencias.", this::showWorks);
        if (cap("revisar")) item("Aprobaciones", "Abre las bandejas de revisión.", this::showReview);
        item("Avisos del SGR", "Consulta avisos de tu cuenta.", this::showNotices);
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
        if (!demo && store.hasSavedAccess()) button("Olvidar acceso guardado", this::forgetAccess, Tone.TEXT);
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
        if (demo) {
            section("Compromisos de ensayo");
            row("Compromiso sintético", "ENS-001 · 15 dic 2026", "Pendiente", null);
            row("Mejoramiento de área verde", "ENS-002 · 18 dic 2026", "En proceso", null);
            row("Inspección de luminarias", "ENS-003 · 9 dic 2026", "Realizado", null);
            return;
        }
        if (cap("publicar_tubo")) button("Registrar compromiso", this::newCommitment, Tone.PRIMARY);
        EditText search = string("Código o solicitante", filter);
        button("Buscar", () -> { hideKeyboard(); showCommitments(value(search)); });
        String route = "/api/compromisos/" + (filter.isEmpty() ? "" : "?q=" + SgrApi.query(filter));
        list(route, record -> row(record.optString("solicitante"),
            record.optString("codigo") + " · " + record.optString("fecha_comprometida"),
            state(record.optString("estado")), () -> showCommitment(record.optInt("id"))));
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
                responsible.setText(R.string.choose_officer);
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
        }, Tone.PRIMARY);
    }

    private void showWorks() {
        screen("Actividades", true);
        if (demo) {
            row("Actividad sintética", "Sin puntaje oficial", "Pendiente de revisión", null);
            return;
        }
        if (cap("registrar_actividades")) button("Registrar actividad", () -> newWork(null), Tone.PRIMARY);
        list("/api/actividades/", this::workCard);
    }

    private void workCard(JSONObject row) {
        row(jsonText(row, "descripcion", "Actividad"), row.optString("fecha"), row.optString("estado_texto"),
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
                item.setText(R.string.choose_item);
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
            }, row -> {
                Toast.makeText(this, "Actividad registrada. Pendiente de aprobación.", Toast.LENGTH_LONG).show();
                showWork(row.optInt("id"));
            });
        }, Tone.PRIMARY);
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
            row(row.optString("descripcion"), row.optString("accion"), row.optString("estado_texto"), null);
            String status = row.optString("estado");
            if ("pendiente".equals(status) || "antecedentes".equals(status)) {
                card("Pendiente de aprobación", "Si es puntuable, esta actividad se reflejará en el cumplimiento cuando se apruebe.");
            }
            JSONArray exclusions = row.optJSONArray("motivos_sin_puntaje");
            if (exclusions != null && exclusions.length() > 0) {
                section("Motivos por los que no suma");
                for (int i = 0; i < exclusions.length(); i++) note(exclusions.optString(i));
            }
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
        }, Tone.PRIMARY);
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
            photoStatus.setText(R.string.photo_prepared);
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
                            ignored -> {
                                if ("aprobar".equals(decision)) {
                                    Toast.makeText(this, evidence ? "Evidencia aprobada. La actividad se revisa por separado."
                                        : "Actividad aprobada. El panel consultará el cumplimiento oficial.", Toast.LENGTH_LONG).show();
                                }
                                reviewList(kind);
                            })).show();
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
                            endExpiredSession(failure.getMessage());
                        } else showError(failure.getMessage());
                    } else if (problem instanceof java.io.IOException) showError("No se pudo conectar. Revisa la red y el certificado HTTPS.");
                    else showError("No se pudo completar la operación.");
                });
            }
        });
    }

    private void endExpiredSession(String message) {
        profile = null;
        api = null;
        period = null;
        clearEvidence();
        showLogin();
        showError(message);
    }

    private void showError(String message) {
        error.setText(message);
        error.setVisibility(View.VISIBLE);
        scroller.smoothScrollTo(0, 0);
    }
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
            format.setMaximumFractionDigits(2);
            format.setRoundingMode(RoundingMode.HALF_UP);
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

    private int dp(int size) { return ui.dp(size); }
    private LinearLayout column() { return ui.column(); }
    private TextView text(String label, int size, int color, boolean bold) { return ui.text(label, size, color, bold); }

    private LinearLayout.LayoutParams spaced(int top, int bottom) {
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, -2);
        params.setMargins(0, dp(top), 0, dp(bottom));
        return params;
    }

    private void title(String value) {
        TextView heading = text(value, 30, INK, true);
        ViewCompat.setAccessibilityHeading(heading, true);
        content.addView(heading, spaced(0, 6));
    }

    private void section(String label) {
        TextView heading = text(label, 20, INK, true);
        ViewCompat.setAccessibilityHeading(heading, true);
        content.addView(heading, spaced(18, 4));
    }

    private void note(String label) {
        TextView note = text(label, 15, MUTED, false);
        content.addView(note, spaced(5, 7));
    }

    private TextView pill(String label, int color, int background) {
        TextView view = ui.label(label, color);
        view.setBackground(ui.shape(background, 10, Color.TRANSPARENT));
        view.setPadding(dp(10), dp(5), dp(10), dp(5));
        return view;
    }

    private Button action(String name, Runnable click, Tone tone) {
        return ui.button(name, tone, () -> { if (!busy) click.run(); });
    }

    private Button button(String label, Runnable click) { return button(label, click, Tone.SECONDARY); }

    private Button button(String label, Runnable click, Tone tone) {
        Button button = action(label, click, tone);
        content.addView(button, spaced(6, 3));
        return button;
    }

    private void tab(LinearLayout nav, String label, int icon, boolean selected, Runnable click) {
        Button button = action(label, click, Tone.TEXT);
        button.setTextSize(11);
        button.setMinHeight(dp(54));
        button.setPadding(dp(3), dp(7), dp(3), dp(6));
        button.setGravity(Gravity.CENTER);
        button.setSelected(selected);
        button.setBackground(ui.pressable(selected ? TINT : SURFACE, 12, Color.TRANSPARENT, 0x22802b35));
        button.setTextColor(selected ? RED : MUTED);
        ui.icon(button, icon, selected ? RED : MUTED, 21, true);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(0, -2, 1);
        params.setMargins(dp(1), 0, dp(1), 0);
        nav.addView(button, params);
    }

    private void card(String title, String body) { row(title, body, "", null); }
    private void item(String title, String body, Runnable click) { row(title, body, "", click); }
    private void row(String title, String body, String status, Runnable click) {
        LinearLayout box = column();
        box.setBackground(click == null ? ui.shape(SURFACE, 16, LINE)
            : ui.pressable(SURFACE, 16, LINE, 0x22802b35));
        box.setPadding(dp(16), dp(13), dp(16), dp(13));
        LinearLayout header = new LinearLayout(this);
        header.setGravity(Gravity.CENTER_VERTICAL);
        header.addView(text(title, 17, INK, true), new LinearLayout.LayoutParams(0, -2, 1));
        if (click != null) {
            ImageView arrow = new ImageView(this);
            arrow.setImageResource(R.drawable.ic_flecha);
            arrow.setColorFilter(RED);
            arrow.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
            LinearLayout.LayoutParams icon = new LinearLayout.LayoutParams(dp(18), dp(18));
            icon.setMarginStart(dp(8));
            header.addView(arrow, icon);
            box.setContentDescription(title + ". " + body + ". " + status + ". Ver detalle.");
            box.setFocusable(true);
            box.setOnClickListener(v -> { if (!busy) click.run(); });
        }
        box.addView(header);
        if (!body.trim().isEmpty()) box.addView(text(body, 14, MUTED, false), spaced(4, 0));
        if (!status.isEmpty()) {
            TextView badge = pill(status, RED, TINT);
            LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-2, -2);
            params.topMargin = dp(7);
            box.addView(badge, params);
        }
        content.addView(box, spaced(5, 5));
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
        edit.setMinHeight(dp(49));
        edit.setTextSize(16);
        edit.setHintTextColor(MUTED);
        edit.setPadding(dp(13), dp(10), dp(13), dp(10));
        StateListDrawable outline = new StateListDrawable();
        outline.addState(new int[]{android.R.attr.state_focused}, ui.shape(SURFACE, 12, RED));
        outline.addState(new int[]{}, ui.shape(SURFACE, 12, LINE));
        edit.setBackground(outline);
        content.addView(name, spaced(9, 4));
        content.addView(edit, spaced(0, 4));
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
        image.setBackground(ui.shape(SURFACE, 16, LINE));
        LinearLayout.LayoutParams params = spaced(9, 7);
        params.height = dp(250);
        content.addView(image, params);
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
