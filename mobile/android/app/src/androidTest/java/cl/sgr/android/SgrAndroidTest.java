package cl.sgr.android;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertThrows;
import static org.junit.Assert.assertTrue;

import android.app.Activity;
import android.content.Context;
import android.graphics.Bitmap;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.TextView;
import androidx.test.core.app.ActivityScenario;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import org.json.JSONObject;
import org.junit.Test;
import org.junit.runner.RunWith;
import java.io.ByteArrayInputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.net.URI;

@RunWith(AndroidJUnit4.class)
public final class SgrAndroidTest {
    @Test public void onlyConfiguredHttpsOriginAndSafeApiPaths() throws Exception {
        URI origin = SgrApi.origin("https://sgr.example.invalid:8443/");
        assertEquals("https://sgr.example.invalid:8443/api/periodos/?pagina=2",
            SgrApi.endpoint(origin, "/api/periodos/?pagina=2").toString());
        for (String url : new String[]{"http://sgr.example.invalid:8443/api/yo/",
            "//externo.example.invalid/api/yo/", "https://sgr.example.invalid/api/yo/",
            "https://sgr.example.invalid:8443@externo.example.invalid/api/yo/",
            "/api/%2e%2e/acceso/", "/acceso/"}) {
            assertThrows(SgrApi.Failure.class, () -> SgrApi.endpoint(origin, url));
        }
        assertThrows(SgrApi.Failure.class, () -> SgrApi.origin("http://sgr.example.invalid"));
    }

    @Test public void percentPreservesNullZeroAndIncompleteWeight() throws Exception {
        JSONObject report = new JSONObject("{\"total\":null,\"suma_ponderadores\":\"85.00\",\"esperado\":\"0.00\"}");
        assertEquals("Sin metas", MainActivity.percent(report, "total"));
        assertEquals("85 %", MainActivity.percent(report, "suma_ponderadores"));
        assertEquals("0 %", MainActivity.percent(report, "esperado"));
        assertEquals("Ámbar", MainActivity.traffic("ambar"));
    }

    @Test public void percentagesUseAtMostTwoChileanDecimalsAcrossAllPanels() throws Exception {
        JSONObject report = SgrApi.data("total", "21.084375", "promedio", "8.39609375",
            "esperado", "78.78787878787878787878787879", "suma_ponderadores", "100.000",
            "limite", "120.005", "invalido", "texto");
        assertEquals("21,08 %", MainActivity.percent(report, "total"));
        assertEquals("8,4 %", MainActivity.percent(report, "promedio"));
        assertEquals("78,79 %", MainActivity.percent(report, "esperado"));
        assertEquals("100 %", MainActivity.percent(report, "suma_ponderadores"));
        assertEquals("120,01 %", MainActivity.percent(report, "limite"));
        assertEquals("Dato no disponible", MainActivity.percent(report, "invalido"));
        assertEquals("21.084375", report.getString("total"));
    }

    @Test public void protectedSessionStoresBothTokensAndClears() throws Exception {
        Context target = InstrumentationRegistry.getInstrumentation().getTargetContext();
        SessionStore store = new SessionStore(target);
        String origin = "https://sgr.example.invalid";
        store.clear();
        try {
            JSONObject pair = SgrApi.data("access", "acceso-sintetico", "refresh", "renovacion-sintetica");
            store.save(origin, pair);
            assertEquals("acceso-sintetico", store.load(origin).getString("access"));
            assertEquals("renovacion-sintetica", store.load(origin).getString("refresh"));
            assertNull(store.load("https://otro.example.invalid"));
            String disk = target.getSharedPreferences("session", Context.MODE_PRIVATE).getString("jwt", "");
            assertFalse(disk.contains("acceso-sintetico"));
            assertFalse(disk.contains("renovacion-sintetica"));
        } finally { store.clear(); }
        assertNull(store.load(origin));
    }

    @Test public void imageDownloadRespectsLimit() throws Exception {
        assertEquals(8, SgrApi.read(new ByteArrayInputStream(new byte[8]), 8).length);
        assertThrows(SgrApi.Failure.class, () -> SgrApi.read(new ByteArrayInputStream(new byte[9]), 8));
    }

    @Test public void rememberedAccessIsEncryptedBoundToOriginAndSeparateFromJwt() throws Exception {
        Context target = InstrumentationRegistry.getInstrumentation().getTargetContext();
        SessionStore store = new SessionStore(target);
        String origin = "https://sgr.example.invalid";
        store.clear();
        store.forgetAccess();
        try {
            store.saveServer(origin);
            assertEquals(origin, store.savedServer());
            assertNull(store.load(origin));
            store.saveAccess(origin, "cuenta-sintetica", "clave-sintetica");
            assertNull(store.loadAccess("https://otro.example.invalid"));
            assertEquals("cuenta-sintetica", store.loadAccess(origin).getString("username"));
            assertEquals("clave-sintetica", store.loadAccess(origin).getString("password"));
            String disk = target.getSharedPreferences("session", Context.MODE_PRIVATE).getString("saved_access", "");
            assertFalse(disk.contains("cuenta-sintetica"));
            assertFalse(disk.contains("clave-sintetica"));
            store.save(origin, SgrApi.data("access", "acceso-sintetico", "refresh", "renovacion-sintetica"));
            store.clear();
            assertNull(store.load(origin));
            assertNotNull(store.loadAccess(origin));
            store.saveServer("https://otro.example.invalid");
            assertNull(store.loadAccess(store.savedServer()));
            store.forgetAccess();
            assertNull(store.loadAccess(origin));
        } finally {
            store.clear();
            store.forgetAccess();
        }
    }

    @Test public void nativeDemoPanelAndLogout() throws Exception {
        InstrumentationRegistry.getInstrumentation().getTargetContext()
            .getSharedPreferences("session", Context.MODE_PRIVATE).edit().clear().commit();
        try (ActivityScenario<MainActivity> scenario = ActivityScenario.launch(MainActivity.class)) {
            scenario.onActivity(activity -> {
                View root = activity.findViewById(android.R.id.content);
                assertNotNull(find(root, "Guardar servidor"));
                assertNotNull(find(root, "Guardar acceso e ingresar"));
                click(activity, "Abrir demostración sin conexión");
                assertNotNull(find(activity.findViewById(android.R.id.content), "DEMOSTRACIÓN · Datos sintéticos"));
                assertNotNull(find(activity.findViewById(android.R.id.content), "65,25 %"));
                assertTrue(find(activity.findViewById(android.R.id.content), "Panel").isSelected());
            });
            captureDemo("panel");
            scenario.onActivity(activity -> {
                click(activity, "Tubo");
                assertNotNull(find(activity.findViewById(android.R.id.content), "Compromiso sintético"));
            });
            captureDemo("tubo");
            scenario.onActivity(activity -> {
                click(activity, "Perfil");
                click(activity, "Cerrar sesión");
                assertNotNull(find(activity.findViewById(android.R.id.content), "Ingresar al SGR"));
            });
        }
    }

    private static void captureDemo(String name) throws Exception {
        if (!"true".equals(InstrumentationRegistry.getArguments().getString("captureUi"))) return;
        var instrumentation = InstrumentationRegistry.getInstrumentation();
        instrumentation.waitForIdleSync();
        Bitmap bitmap = instrumentation.getUiAutomation().takeScreenshot();
        assertNotNull(bitmap);
        File file = new File(instrumentation.getTargetContext().getFilesDir(), "demo-" + name + ".png");
        try (FileOutputStream output = new FileOutputStream(file)) {
            assertTrue(bitmap.compress(Bitmap.CompressFormat.PNG, 100, output));
        } finally {
            bitmap.recycle();
        }
    }

    private static void click(Activity activity, String name) {
        TextView view = find(activity.findViewById(android.R.id.content), name);
        assertTrue(name, view instanceof Button);
        view.performClick();
    }

    private static TextView find(View view, String name) {
        if (view instanceof TextView text && name.contentEquals(text.getText())) return text;
        if (view instanceof ViewGroup group) for (int i = 0; i < group.getChildCount(); i++) {
            TextView match = find(group.getChildAt(i), name);
            if (match != null) return match;
        }
        return null;
    }
}
