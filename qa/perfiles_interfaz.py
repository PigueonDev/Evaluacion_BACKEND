"""Prueba de segregación y responsabilidades con Chromium y datos sintéticos."""

import os
import shutil
from unittest.mock import patch

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings
from playwright.sync_api import expect, sync_playwright

from qa.etapa2_interfaz import InterfazEtapaDosTest
from servicios.models import Actividad, Meta
from servicios.tests_perfiles import RELOJ, crear_escenario


@override_settings(CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
                   PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class PerfilesInterfazTest(StaticLiveServerTestCase):
    url = InterfazEtapaDosTest.url
    ingresar = InterfazEtapaDosTest.ingresar
    captura = InterfazEtapaDosTest.captura
    clave = InterfazEtapaDosTest.clave

    def setUp(self):
        crear_escenario(self, self.clave)

    @patch("django.utils.timezone.now", return_value=RELOJ)
    def test_pyg_registro_del_reasignacion_y_cdd_supervision(self, _reloj):
        Meta.objects.create(periodo=self.periodo, funcionario=self.fichas["PYG"], item=self.item, objetivo=2, ponderador=30)
        with sync_playwright() as pw:
            navegador = pw.chromium.launch(executable_path=os.getenv("SGR_CHROMIUM") or shutil.which("chromium"))
            registro = navegador.new_page(viewport={"width": 1440, "height": 950})
            supervision = navegador.new_page(viewport={"width": 1440, "height": 950})
            for pagina in (registro, supervision):
                pagina.route("**/*", lambda ruta: ruta.continue_() if ruta.request.url.startswith(self.live_server_url + "/") else ruta.abort())

            self.ingresar(registro, self.fichas["PYG"].usuario.username)
            registro.goto(self.url("institucional:mi_panel"))
            registro.get_by_role("link", name="Registrar actividad").click()
            registro.select_option("#id_periodo", str(self.periodo.pk))
            registro.select_option("#id_item", str(self.item.pk))
            registro.fill("#id_descripcion", "Registro web sintético PYG")
            registro.fill("#id_accion", "Acción de prueba")
            registro.fill("#id_solicitante", "Organización sintética")
            registro.fill("#id_telefono", "000000000")
            registro.fill("#id_tareas-0-descripcion", "Coordinar prueba sintética")
            registro.locator('main button[type="submit"]').first.click()
            expect(registro.get_by_role("button", name="Marcar realizada")).to_be_visible()
            registro.get_by_role("button", name="Marcar realizada").click()
            registro.goto(self.url("institucional:mi_panel"))
            expect(registro.locator("#indicadores-pyg")).to_contain_text("1 / 7")
            expect(registro.locator("#indicadores-pyg")).to_contain_text("0,00 %")
            self.captura(registro, "perfiles-01-pyg-pendiente")
            registro.goto(self.url("servicios:aprobaciones"))
            expect(registro.locator("main")).not_to_contain_text("Registro web sintético PYG")
            self.assertEqual(registro.goto(self.url("servicios:caso_nuevo")).status, 403)
            registro.clock.install()
            registro.goto(self.url("institucional:mi_panel"))

            self.ingresar(supervision, self.fichas["DEL"].usuario.username)
            self.assertEqual(supervision.goto(self.url("servicios:actividad_nueva")).status, 403)
            supervision.goto(self.url("servicios:aprobaciones"))
            fila = supervision.get_by_role("row").filter(has_text="Registro web sintético PYG")
            fila.get_by_role("button", name="Aprobar").click()
            expect(supervision.get_by_role("row").filter(has_text="Registro web sintético PYG")).to_contain_text("Aprobada")
            registro.bring_to_front()
            registro.clock.run_for(61_000)
            expect(registro.locator("#indicadores-pyg")).to_contain_text("15,00 %")
            self.captura(registro, "perfiles-02-pyg-aprobado")

            supervision.goto(self.url("servicios:compromiso_detalle", self.compromiso.pk))
            supervision.get_by_role("link", name="Reasignar responsable").click()
            supervision.select_option("#id_responsable", str(self.fichas["COS"].pk))
            supervision.fill("#id_motivo", "Continuidad operativa sintética")
            supervision.get_by_role("button", name="Guardar").click()
            expect(supervision.locator("main")).to_contain_text("Continuidad operativa sintética")
            self.captura(supervision, "perfiles-03-del-reasignacion")
            self.assertEqual(supervision.goto(self.url("organizaciones:detalle", self.organizaciones[1].pk)).status, 404)

            self.ingresar(supervision, self.fichas["COS"].usuario.username)
            expect(supervision.locator("h1")).to_contain_text("Mi panel")
            self.assertEqual(supervision.goto(self.url("institucional:trimestres")).status, 403)
            self.captura(supervision, "perfiles-04-cos-denegacion")
            self.ingresar(supervision, self.fichas["CDD"].usuario.username)
            self.assertEqual(supervision.goto(self.url("organizaciones:detalle", self.organizaciones[1].pk)).status, 200)
            self.assertEqual(supervision.goto(self.url("institucional:usuario_editar", self.ti.pk)).status, 404)
            navegador.close()
        self.assertEqual(Actividad.objects.get(descripcion="Registro web sintético PYG").estado, "validada")
