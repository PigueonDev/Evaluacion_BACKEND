"""Capturas reproducibles de las herramientas de etapa 4 con datos sintéticos."""
import os
import shutil
from datetime import date, datetime, timezone
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings
from playwright.sync_api import expect, sync_playwright

from institucional.models import Funcionario
from qa import etapa2_interfaz
from servicios.models import Actividad, Meta, Periodo


@override_settings(CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
                   PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class HerramientasInterfazTest(StaticLiveServerTestCase):
    url = etapa2_interfaz.InterfazEtapaDosTest.url
    ingresar = etapa2_interfaz.InterfazEtapaDosTest.ingresar
    captura = etapa2_interfaz.InterfazEtapaDosTest.captura
    clave = etapa2_interfaz.InterfazEtapaDosTest.clave

    def setUp(self):
        etapa2_interfaz.InterfazEtapaDosTest.setUp(self)
        raiz_media = self.enterContext(TemporaryDirectory())
        self.enterContext(override_settings(MEDIA_ROOT=raiz_media))
        self.ficha = Funcionario.objects.get(identificador="operador-qa")
        self.anterior = Periodo.objects.create(nombre="Trimestre anterior QA", estado="cerrado",
                                               fecha_inicio=date(2026, 3, 1), fecha_termino=date(2026, 3, 31))
        for periodo in (self.periodo, self.anterior):
            Meta.objects.create(periodo=periodo, item=self.item, cargo=self.ficha.cargo, objetivo=4, ponderador=100)
        Actividad.objects.create(funcionario=self.ficha, item=self.item, periodo=self.periodo,
                                 fecha=date(2026, 6, 17), descripcion="Actividad sintética pendiente")

    @patch("django.utils.timezone.now", return_value=datetime(2026, 6, 17, 15, tzinfo=timezone.utc))
    def test_informes_notificaciones_importacion_y_salud(self, _reloj):
        with sync_playwright() as pw:
            navegador = pw.chromium.launch(executable_path=os.getenv("SGR_CHROMIUM") or shutil.which("chromium"))
            pagina = navegador.new_page(viewport={"width": 1280, "height": 850})
            pagina.route("**/*", lambda r: r.continue_() if r.request.url.startswith(self.live_server_url + "/") else r.abort())
            self.ingresar(pagina, "supervisor-qa")
            pagina.get_by_role("link", name="Informes de desempeño").click()
            pagina.locator("#id_comparar").select_option(str(self.anterior.pk))
            pagina.locator("#id_funcionario").select_option(str(self.ficha.pk))
            pagina.get_by_role("button", name="Consultar").click()
            expect(pagina.get_by_text("Comparación con Trimestre anterior QA", exact=False)).to_be_visible()
            for enlace, extension in [("Descargar Excel", ".xlsx"), ("Descargar PDF", ".pdf")]:
                with pagina.expect_download() as descarga:
                    pagina.get_by_role("link", name=enlace).click()
                assert descarga.value.suggested_filename.endswith(extension)
                assert descarga.value.path().stat().st_size > 100
            self.captura(pagina, "01-informe-comparativo")
            pagina.get_by_role("link", name="Informe de cierre trimestral").click()
            expect(pagina.get_by_role("heading", name="Trimestre anterior QA · Cerrado")).to_be_visible()
            self.captura(pagina, "02-cierre-trimestral")
            pagina.set_viewport_size({"width": 390, "height": 844})
            pagina.get_by_role("link", name="Notificaciones", exact=True).click()
            expect(pagina.locator("#centro-notificaciones .badge")).to_have_text("1")
            expect(pagina.locator("#centro-notificaciones").get_by_text("Rojo", exact=False).first).to_be_visible()
            self.assertLessEqual(pagina.evaluate("document.documentElement.scrollWidth"), 390)
            self.captura(pagina, "03-notificaciones-movil")

            pagina.set_viewport_size({"width": 1280, "height": 850})
            self.ingresar(pagina, "admin-qa")
            pagina.get_by_role("link", name="Importar metas personales").click()
            for objetivo, captura in [("0", "04-informe-de-errores"), ("2", "05-vista-previa-valida")]:
                linea = f"funcionario,item,objetivo,ponderador\noperador-qa,QA,{objetivo},10\n"
                pagina.locator("#id_periodo").select_option(str(self.periodo.pk))
                pagina.locator("#id_archivo").set_input_files({"name": "metas-qa.csv", "mimeType": "text/csv", "buffer": linea.encode()})
                pagina.get_by_role("button", name="Validar y ver vista previa").click()
                expect(pagina.get_by_role("heading", name="Vista previa · Período QA")).to_be_visible()
                self.captura(pagina, captura)
            pagina.get_by_role("button", name="Confirmar 1 metas").click()
            expect(pagina.get_by_text("Se incorporaron 1 metas personales.")).to_be_visible()
            pagina.goto(self.url("institucional:salud"))
            expect(pagina.locator("main").get_by_text("Disponible", exact=True)).to_have_count(2)
            self.captura(pagina, "06-salud-administrativa")
            navegador.close()
