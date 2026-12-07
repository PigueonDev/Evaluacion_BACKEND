"""Comprobación Chromium de resultados y archivos sintéticos de SCRUM-70."""
import os
import shutil
import subprocess
from datetime import datetime, timezone
from unittest.mock import patch

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings
from openpyxl import load_workbook
from playwright.sync_api import expect, sync_playwright

from qa import etapa2_interfaz
from servicios import tests_scrum70


@override_settings(CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
                   PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class ConciliacionInterfazTest(StaticLiveServerTestCase):
    cuenta = classmethod(tests_scrum70.ConciliacionScrum70Test.cuenta.__func__)
    persona = classmethod(tests_scrum70.ConciliacionScrum70Test.persona.__func__)
    actividad = classmethod(tests_scrum70.ConciliacionScrum70Test.actividad.__func__)
    compromiso = classmethod(tests_scrum70.ConciliacionScrum70Test.compromiso.__func__)
    url = etapa2_interfaz.InterfazEtapaDosTest.url
    ingresar = etapa2_interfaz.InterfazEtapaDosTest.ingresar
    captura = etapa2_interfaz.InterfazEtapaDosTest.captura
    clave = etapa2_interfaz.InterfazEtapaDosTest.clave

    def setUp(self):
        tests_scrum70.ConciliacionScrum70Test.setUpTestData.__func__(type(self))
        for usuario in (self.pyg.usuario, self.delegado.usuario, self.cuenta_admin):
            usuario.set_password(self.clave)
            usuario.save(update_fields=["password"])

    @patch("django.utils.timezone.now", return_value=datetime(2026, 6, 19, 15, tzinfo=timezone.utc))
    def test_resultados_y_alertas(self, _reloj):
        with sync_playwright() as pw:
            navegador = pw.chromium.launch(executable_path=os.getenv("SGR_CHROMIUM") or shutil.which("chromium"))
            pagina = navegador.new_page(viewport={"width": 1440, "height": 950})
            pagina.route("**/*", lambda r: r.continue_() if r.request.url.startswith(self.live_server_url + "/") else r.abort())
            self.ingresar(pagina, self.pyg.usuario.username)
            expect(pagina.locator("#indicadores-funcionario .kpi-verde strong")).to_contain_text("92,00 %")
            self.captura(pagina, "70-01-funcionario")
            self.ingresar(pagina, self.delegado.usuario.username)
            expect(pagina.locator("#indicadores-equipo tfoot")).to_contain_text("84,50 %")
            expect(pagina.locator("#indicadores-equipo")).not_to_contain_text("Ponderadores:")
            self.captura(pagina, "70-02-delegado")
            self.ingresar(pagina, self.cuenta_admin.username)
            expect(pagina.get_by_text("Ponderadores: 85,00 % de 100 %", exact=True)).to_be_visible()
            expect(pagina.get_by_text("Metas faltantes: ICO, INV, LLP", exact=True)).to_be_visible()
            self.captura(pagina, "70-03-coordinacion")
            pagina.goto(f"{self.url('servicios:informe')}?periodo={self.periodo.pk}&funcionario={self.pyg.pk}")
            expect(pagina.locator("tbody")).to_contain_text("92,00 %")
            self.captura(pagina, "70-04-informe")
            with pagina.expect_download() as archivo:
                pagina.get_by_role("link", name="Descargar Excel").click()
            with archivo.value.path().open("rb") as entrada:
                libro = load_workbook(entrada, read_only=True)
                self.assertEqual(list(libro.active.values)[-1][9], 92)
                libro.close()
            with pagina.expect_download() as archivo:
                pagina.get_by_role("link", name="Descargar PDF").click()
            pdf = archivo.value.path()
            self.assertTrue(pdf.read_bytes().startswith(b"%PDF"))
            if shutil.which("pdftotext"):
                texto = subprocess.check_output(["pdftotext", str(pdf), "-"], text=True)
                self.assertIn("92.00", texto)
                self.assertIn("85.00", texto)
            navegador.close()
