package cl.sgr.android;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertThrows;
import static org.junit.Assert.assertTrue;

import android.app.Activity;
import android.content.Context;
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

    @Test public void nativeDemoPanelAndLogout() {
        InstrumentationRegistry.getInstrumentation().getTargetContext()
            .getSharedPreferences("session", Context.MODE_PRIVATE).edit().clear().commit();
        try (ActivityScenario<MainActivity> scenario = ActivityScenario.launch(MainActivity.class)) {
            scenario.onActivity(activity -> {
                click(activity, "Abrir demostración sin conexión");
                assertNotNull(find(activity.findViewById(android.R.id.content), "DEMOSTRACIÓN · Datos sintéticos"));
                click(activity, "Tubo");
                assertNotNull(find(activity.findViewById(android.R.id.content), "Compromiso sintético"));
                click(activity, "Perfil");
                click(activity, "Cerrar sesión");
                assertNotNull(find(activity.findViewById(android.R.id.content), "Ingresar al SGR"));
            });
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
