"""Recorridos complementarios de lectura. Ejecutar explícitamente en la BD de pruebas."""
import json
import os
import shutil
from pathlib import Path
from urllib.parse import urlsplit

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings
from playwright.sync_api import sync_playwright

from qa import etapa2_interfaz

# Usuario, destino, estado final, ruta final cuando existe una redirección.
CASOS = [
    ("", "/acceso/", 200, ""),
    ("", "/panel/", 200, "/acceso/"),
    ("", "/acceso/recuperar/", 200, ""),
    ("admin-qa", "/administracion/usuarios/", 200, ""),
    ("admin-qa", "/administracion/grupos/", 200, ""),
    ("admin-qa", "/servicios/panel-municipal/", 200, ""),
    ("admin-qa", "/administracion/delegaciones/", 200, ""),
    ("admin-qa", "/administracion/territorios/", 200, ""),
    ("admin-qa", "/administracion/trimestres/", 200, ""),
    ("supervisor-qa", "/servicios/aprobaciones/", 200, ""),
    ("supervisor-qa", "/oficina/ausencias/registrar/", 200, ""),
    ("supervisor-qa", "/oficina/felicitaciones-y-reclamos/", 200, ""),
    ("supervisor-qa", "/oficina/cartas/", 200, ""),
    ("supervisor-qa", "/organizaciones/", 200, ""),
    ("supervisor-qa", "/administracion/usuarios/", 403, ""),
    ("operador-qa", "/servicios/actividades/nueva/", 200, ""),
    ("operador-qa", "/servicios/casos/", 200, ""),
    ("operador-qa", "/oficina/beneficios/", 200, ""),
    ("operador-qa", "/oficina/ausencias/", 200, ""),
    ("operador-qa", "/servicios/aprobaciones/", 403, ""),
    ("operador-qa", "/administracion/grupos/", 403, ""),
    ("operador-qa", "/organizaciones/", 200, ""),
]


# Filtro introducido por teclado y texto visible que debe producir el recorrido.
RESULTADOS = [
    ("", "Acceso funcionarios"), ("", "Acceso funcionarios"), ("", "Revisa tu correo"),
    ("operador-qa", "operador-qa"), ("Supervisor", "Supervisor"), ("", "Actividades registradas"),
    ("Delegación QA", "Delegación QA"), ("CENTRO-QA", "Centro QA"), ("", "Período QA"),
    ("", "No hay actividades pendientes esta semana."), ("", "Funcionario"),
    ("", "No hay felicitaciones ni reclamos registrados."), ("QA-vacío", "No hay cartas con esos filtros."),
    ("Organización sintética QA", "Organización sintética QA"), ("", "Acceso restringido"),
    ("", "Guardar actividad"), ("QA-vacío", "No hay casos para este filtro."),
    ("QA-vacío", "No hay beneficios con esos filtros."), ("QA-vacío", "No hay ausencias registradas."),
    ("", "Acceso restringido"), ("", "Acceso restringido"), ("Organización sintética QA", "Organización sintética QA"),
]


@override_settings(CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
                   PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class PantallasTest(StaticLiveServerTestCase):
    setUp = etapa2_interfaz.InterfazEtapaDosTest.setUp
    ingresar = etapa2_interfaz.InterfazEtapaDosTest.ingresar
    url = etapa2_interfaz.InterfazEtapaDosTest.url
    clave = etapa2_interfaz.InterfazEtapaDosTest.clave

    def test_recorridos(self):
        destino = Path(os.environ["SGR_EVIDENCIAS_DIR"])
        destino.mkdir(parents=True, exist_ok=True)
        resultados = []
        with sync_playwright() as pw:
            navegador = pw.chromium.launch(executable_path=shutil.which("chromium"))
            for numero, (usuario, ruta, esperado, redireccion) in enumerate(CASOS, 1):
                with self.subTest(numero=numero, ruta=ruta):
                    pagina = navegador.new_page(viewport={"width": 390 if numero % 2 else 1366, "height": 800})
                    pagina.route("**/*", lambda req: req.continue_() if req.request.url.startswith(self.live_server_url + "/") else req.abort())
                    if usuario:
                        self.ingresar(pagina, usuario)
                    respuesta = pagina.goto(self.live_server_url + ruta)
                    consulta, marca = RESULTADOS[numero - 1]
                    if consulta:
                        filtro = pagina.locator('main input[name="q"]')
                        filtro.fill(consulta)
                        with pagina.expect_navigation() as navegacion:
                            filtro.press("Enter")
                        respuesta = navegacion.value
                    if numero == 3:
                        pagina.locator('input[name="email"]').fill("recuperacion@example.invalid")
                        with pagina.expect_navigation() as navegacion:
                            pagina.get_by_role("button", name="Enviar enlace").click()
                        respuesta = navegacion.value
                        redireccion = "/acceso/recuperar/enviado/"
                    captura = f"UI-{numero:02}.png"
                    pagina.screenshot(path=destino / captura)
                    ancho = pagina.evaluate("document.documentElement.scrollWidth")
                    idioma = pagina.locator("html").get_attribute("lang")
                    final = urlsplit(pagina.url).path
                    visible = marca.casefold() in pagina.locator("main").inner_text().casefold()
                    correcto = visible and respuesta.status == esperado and final == (redireccion or ruta)
                    fila = dict(caso=numero, usuario=usuario or "anónimo", ruta=ruta,
                                esperado=[esperado, redireccion or ruta], obtenido=[respuesta.status, final],
                                estado="aprobado" if correcto else "fallido", captura=captura,
                                filtro=consulta, texto_esperado=marca, texto_visible=visible,
                                viewport=pagina.viewport_size["width"], ancho=ancho, idioma=idioma)
                    if axe := os.getenv("SGR_AXE"):
                        pagina.evaluate(Path(axe).read_text())
                        auditoria = pagina.evaluate("""async () => (await axe.run(document, {runOnly:
                            {type:'tag', values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}})).violations
                            .map(v => ({id:v.id, elementos:v.nodes.map(n=>n.target)}))""")
                        fila["hallazgos_axe"] = auditoria
                    resultados.append(fila)
                    (destino / "interfaz.json").write_text(json.dumps(resultados, ensure_ascii=False, indent=2) + "\n")
                    pagina.close()
                    self.assertTrue(correcto, fila)
            navegador.close()
