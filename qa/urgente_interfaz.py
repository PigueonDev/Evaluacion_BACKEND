"""Regresión Chromium con usuarios y fotografía sintéticos."""
import io
import os
import shutil
from datetime import date, datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.staticfiles.handlers import StaticFilesHandler
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings
from PIL import Image
from playwright.sync_api import expect, sync_playwright

from institucional.models import Delegacion, Funcionario
from laserena.permisos import GRUPO_SUPERVISOR, asignar_grupo
from qa import etapa2_interfaz
from servicios.desempeno import resumen_funcionario
from servicios.models import Actividad, Auditoria, Evidencia, Meta, Periodo


@override_settings(CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
                   PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"], MEDIA_X_ACCEL=False)
class FlujoUrgenteTest(StaticLiveServerTestCase):
    @staticmethod
    def static_handler(media_handler):
        # Servir estáticos de prueba y dejar /media/ bajo la autorización real.
        return StaticFilesHandler(media_handler.application)

    url = etapa2_interfaz.InterfazEtapaDosTest.url
    ingresar = etapa2_interfaz.InterfazEtapaDosTest.ingresar
    captura = etapa2_interfaz.InterfazEtapaDosTest.captura
    clave = etapa2_interfaz.InterfazEtapaDosTest.clave

    def setUp(self):
        etapa2_interfaz.InterfazEtapaDosTest.setUp(self)
        directorio = self.enterContext(TemporaryDirectory())
        self.enterContext(override_settings(MEDIA_ROOT=directorio))
        self.titular = Funcionario.objects.get(identificador="operador-qa")
        Meta.objects.create(periodo=self.periodo, item=self.item, cargo=self.titular.cargo, objetivo=2, ponderador=100)
        Periodo.objects.create(nombre="Período futuro QA", fecha_inicio=date(2026, 7, 1), fecha_termino=date(2026, 9, 30))
        otro = get_user_model().objects.create_user(username="otra-delegacion-qa", password=self.clave)
        asignar_grupo(otro, GRUPO_SUPERVISOR)
        delegacion = Delegacion.objects.create(nombre="Otra delegación QA", slug="otra-qa", territorio=self.territorio)
        Funcionario.objects.create(usuario=otro, identificador="otra-qa", nombre_completo="Otro supervisor QA",
                                   cargo=self.titular.cargo, delegacion=delegacion)

    @patch.dict(os.environ, {"DJANGO_ALLOW_ASYNC_UNSAFE": "true"})
    @patch("django.utils.timezone.now", return_value=datetime(2026, 6, 17, 15, tzinfo=timezone.utc))
    def test_registro_foto_aprobacion_y_paneles(self, _reloj):
        with sync_playwright() as pw:
            navegador = pw.chromium.launch(executable_path=os.getenv("SGR_CHROMIUM") or shutil.which("chromium"))

            def pagina(usuario, ruta):
                pantalla = navegador.new_page(viewport={"width": 1440, "height": 980})
                pantalla.clock.install()
                # Chromium puede ocultar las otras páginas del ensayo al abrir el revisor.
                pantalla.add_init_script("Object.defineProperty(document, 'hidden', {get: () => false})")
                pantalla.route("**/*", lambda r: r.continue_() if r.request.url.startswith(self.live_server_url + "/") else r.abort())
                if usuario:
                    self.ingresar(pantalla, usuario)
                pantalla.goto(self.live_server_url + ruta)
                return pantalla

            operador = pagina("operador-qa", "/servicios/actividades/nueva/")
            operador.locator("#id_periodo").select_option(str(self.periodo.pk))
            operador.locator("#id_item").select_option(str(self.item.pk))
            for campo, texto in {
                "descripcion": "Actividad operativa QA", "accion": "Comprobar una luminaria ficticia",
                "solicitante": "Solicitante sintético QA", "telefono": "000000000",
                "tareas-0-descripcion": "Revisar luminaria QA",
            }.items():
                operador.locator(f"#id_{campo}").fill(texto)
            operador.get_by_role("button", name="Guardar actividad").click()
            expect(operador.get_by_role("heading", name="Actividad registrada")).to_be_visible()
            actividad = Actividad.objects.get(descripcion="Actividad operativa QA")
            inicial = pagina("operador-qa", "/panel/")
            expect(inicial.get_by_text("1 / 7", exact=True)).to_be_visible()
            expect(inicial.locator(".kpi-verde strong")).to_contain_text("0,00 %")
            self.captura(inicial, "01-registro-sin-puntaje")

            operador.get_by_role("button", name="Marcar realizada").click()
            imagen = io.BytesIO()
            Image.new("RGB", (240, 130), "#245580").save(imagen, format="PNG")
            operador.locator('input[name="archivo"]').set_input_files(
                {"name": "fotografia-ficticia.png", "mimeType": "image/png", "buffer": imagen.getvalue()}
            )
            operador.locator('input[name="texto_tarea"]').fill("Revisar luminaria QA")
            operador.locator('input[name="archivo"]').locator("xpath=ancestor::form").locator('button[type="submit"]').click()
            expect(operador.get_by_text("Captura enviada.", exact=False)).to_be_visible()
            evidencia = Evidencia.objects.get(actividad=actividad)
            self.assertEqual(Path(evidencia.archivo.path).stat().st_mode & 0o777, 0o640)

            delegado = pagina("supervisor-qa", "/servicios/evidencias/")
            foto = delegado.locator("img.captura-evidencia")
            expect(foto).to_be_visible()
            self.assertTrue(foto.evaluate("(img) => img.complete && img.naturalWidth > 0"))
            self.captura(delegado, "02-delegado-visualiza-foto")
            delegado.get_by_role("button", name="Aprobar", exact=True).click()
            expect(delegado.get_by_text("Evidencia aprobada.", exact=True)).to_be_visible()
            actividad.refresh_from_db()
            self.assertEqual(actividad.estado, "pendiente")
            self.assertEqual(resumen_funcionario(self.titular, self.periodo)["total"], 0)

            supervisor = pagina("supervisor-qa", "/panel/")
            coordinador = pagina("admin-qa", "/administracion/")
            selector = f'#indicadores-equipo [data-funcionario="{self.titular.pk}"]'
            expect(supervisor.locator(selector)).to_contain_text("0,00 %")
            expect(coordinador.locator(selector)).to_contain_text("0,00 %")

            delegado.goto(self.url("servicios:aprobaciones"))
            aprobar = delegado.get_by_role("button", name="Aprobar", exact=True)
            formulario = aprobar.locator("xpath=ancestor::form")
            token = formulario.locator('[name="csrfmiddlewaretoken"]').input_value()
            aprobar.click()
            expect(delegado.get_by_text("Entra en el cálculo de su meta.", exact=False)).to_be_visible()
            actividad.refresh_from_db()
            self.assertIsNotNone(actividad.aprobada_en)
            sello = actividad.aprobada_en
            repeticion = delegado.request.post(self.url("servicios:actividad_revisar", actividad.pk), form={
                "csrfmiddlewaretoken": token, "decision": "aprobar", "observacion": "",
            }, max_redirects=0)
            self.assertEqual(repeticion.status, 302)
            actividad.refresh_from_db()
            self.assertEqual(actividad.aprobada_en, sello)
            self.assertEqual(Auditoria.objects.filter(accion="aprobar_actividad").count(), 1)

            for numero, pantalla, indicador in (
                (3, inicial, ".kpi-verde strong"), (4, supervisor, selector), (5, coordinador, selector),
            ):
                pantalla.clock.fast_forward(60001)
                expect(pantalla.locator(indicador)).to_contain_text("50,00 %")
                self.captura(pantalla, f"0{numero}-cumplimiento")

            datos = dict(funcionario=self.titular, periodo=self.periodo, item=self.item, fecha=actividad.fecha,
                         descripcion="Caso excluido QA", solicitante="QA", telefono="000000000")
            Actividad.objects.create(**datos, estado="rechazada")
            Actividad.objects.create(**(datos | {"telefono": " "}), estado="validada")
            incompleta = Actividad.objects.create(**datos, estado="validada")
            incompleta.tareas.create(tipo="otra", descripcion="Pendiente QA")
            resumen = resumen_funcionario(self.titular, self.periodo)
            self.assertEqual((resumen["aprobadas"], resumen["puntuables"], resumen["total"]), (3, 1, 50))
            ajeno = pagina("otra-delegacion-qa", "/panel/")
            expect(ajeno.locator(selector)).to_have_count(0)
            self.assertEqual(ajeno.request.get(self.live_server_url + evidencia.archivo.url).status, 404)
            self.assertEqual(coordinador.request.get(self.live_server_url + evidencia.archivo.url).status, 200)
            navegador.close()
