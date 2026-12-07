"""Prueba Chromium de la segunda etapa sobre la base descartable de Django."""

import os
import shutil
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings
from django.urls import reverse

from institucional.models import Cargo, Delegacion, Funcionario, Territorio
from laserena.permisos import GRUPO_ADMINISTRADOR, GRUPO_ADMINISTRATIVO, GRUPO_SUPERVISOR, asegurar_grupos, asignar_grupo
from organizaciones.models import CargoDirectivo, OrganizacionComunitaria
from servicios.models import Compromiso, ItemMedicion, Periodo


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
)
class InterfazEtapaDosTest(StaticLiveServerTestCase):
    clave = "SGR-only-fixture-2026-secure"

    def setUp(self):
        asegurar_grupos()
        CargoDirectivo.objects.get_or_create(nombre="Secretaría")
        self.territorio, _ = Territorio.objects.get_or_create(codigo="CENTRO-QA", defaults={"nombre": "Centro QA"})
        self.delegacion = Delegacion.objects.create(nombre="Delegación QA", slug="delegacion-qa", territorio=self.territorio)
        cargo = Cargo.objects.create(nombre="Cargo QA")
        for identificador, grupo in (
            ("admin-qa", GRUPO_ADMINISTRADOR), ("operador-qa", GRUPO_ADMINISTRATIVO), ("supervisor-qa", GRUPO_SUPERVISOR),
        ):
            usuario = get_user_model().objects.create_user(username=identificador, password=self.clave)
            asignar_grupo(usuario, grupo)
            if grupo != GRUPO_ADMINISTRADOR:
                Funcionario.objects.create(
                    usuario=usuario, identificador=identificador, nombre_completo=identificador, cargo=cargo, delegacion=self.delegacion,
                )
        self.periodo = Periodo.objects.create(nombre="Período QA", fecha_inicio=date(2026, 6, 15), fecha_termino=date(2026, 6, 30))
        self.item = ItemMedicion.objects.create(codigo="QA", nombre="Trabajo QA")
        self.organizacion = OrganizacionComunitaria.objects.create(nombre="Organización sintética QA", territorio=self.territorio)
        self.compromiso = Compromiso.objects.create(
            delegacion=self.delegacion, responsable=Funcionario.objects.get(identificador="operador-qa"),
            fecha_solicitud=date(2026, 6, 15), fecha_comprometida=date(2026, 6, 19),
            territorio_catalogo=self.territorio, descripcion="Compromiso sintético",
            solicitante="Caso sintético QA", origen="Fixture QA",
        )

    def url(self, nombre, *args):
        return self.live_server_url + reverse(nombre, args=args)

    def ingresar(self, pagina, usuario):
        pagina.context.clear_cookies()
        pagina.goto(self.url("institucional:acceso"))
        pagina.locator('[name="username"]').fill(usuario)
        pagina.locator('[name="password"]').fill(self.clave)
        pagina.locator('main button[type="submit"]').first.click()
        pagina.wait_for_url(lambda url: "/acceso/" not in url)

    def captura(self, pagina, nombre):
        if destino := os.getenv("SGR_EVIDENCIAS_DIR"):
            ruta = Path(destino)
            ruta.mkdir(parents=True, exist_ok=True)
            pagina.screenshot(path=str(ruta / f"{nombre}.png"), full_page=True, animations="disabled")

    @patch("django.utils.timezone.now", return_value=datetime(2026, 6, 17, 15, tzinfo=timezone.utc))
    def test_calendario_actividad_gobernanza_territorio_y_swagger(self, _reloj):
        from playwright.sync_api import expect, sync_playwright

        ejecutable = os.getenv("SGR_CHROMIUM") or shutil.which("chromium")
        with sync_playwright() as playwright:
            navegador = playwright.chromium.launch(executable_path=ejecutable, headless=True)
            pagina = navegador.new_page(viewport={"width": 1440, "height": 950})
            pagina.route("**/*", lambda ruta: ruta.continue_() if ruta.request.url.startswith(self.live_server_url) else ruta.abort())

            self.ingresar(pagina, "admin-qa")
            pagina.goto(self.url("institucional:calendario_periodo", self.periodo.pk))
            pagina.locator("#id_fecha").fill("2026-06-16")
            pagina.locator("#id_tipo").select_option("feriado")
            pagina.locator("#id_motivo").fill("Feriado simulado QA")
            pagina.get_by_role("button", name="Agregar día no computable").click()
            expect(pagina.get_by_text("Feriado simulado QA", exact=False)).to_be_visible()
            self.captura(pagina, "01-calendario")

            self.ingresar(pagina, "operador-qa")
            pagina.goto(self.url("servicios:actividad_nueva"))
            pagina.locator("#id_fecha").fill("2026-06-16")
            pagina.locator("#id_periodo").select_option(str(self.periodo.pk))
            pagina.locator("#id_item").select_option(str(self.item.pk))
            pagina.locator("#id_descripcion").fill("Trabajo territorial ficticio")
            pagina.locator("#id_accion").fill("Coordinar una actividad ficticia")
            pagina.locator("#id_solicitante").fill("Caso sintético QA")
            pagina.locator("#id_telefono").fill("000000000")
            pagina.locator("#id_tareas-0-descripcion").fill("Preparar registro sintético")
            pagina.get_by_role("button", name="Guardar actividad").click()
            expect(pagina.get_by_text("La fecha de ejecución es un día no computable.")).to_be_visible()
            self.captura(pagina, "02-feriado-rechazado")
            pagina.locator("#id_fecha").fill("2026-06-15")
            pagina.get_by_role("button", name="Guardar actividad").click()
            expect(pagina.get_by_text("Justifica el ingreso", exact=False)).to_be_visible()
            pagina.locator("#id_motivo_ingreso_tardio").fill("Carga posterior documentada, fixture QA")
            pagina.get_by_role("button", name="Guardar actividad").click()
            expect(pagina.get_by_role("heading", name="Actividad registrada")).to_be_visible()
            actividad_pk = int(pagina.url.rstrip("/").rsplit("/", 1)[-1])
            pagina.goto(self.url("servicios:actividad_editar", actividad_pk))
            expect(pagina.locator("#id_fecha")).to_be_disabled()
            expect(pagina.locator("#id_periodo")).to_be_disabled()
            self.captura(pagina, "03-edicion-inmutable")
            pagina.goto(self.url("servicios:actividad_detalle", actividad_pk))
            pagina.get_by_role("button", name="Marcar realizada").click()
            expect(pagina.get_by_text("Realizada", exact=True)).to_be_visible()

            _reloj.return_value = datetime(2026, 6, 18, 16, tzinfo=timezone.utc)
            self.ingresar(pagina, "supervisor-qa")
            pagina.goto(self.url("servicios:aprobaciones"))
            pagina.get_by_role("button", name="Aprobar", exact=True).click()
            expect(pagina.get_by_text("Aprobada", exact=True)).to_be_visible()
            self.ingresar(pagina, "operador-qa")
            pagina.goto(self.url("servicios:actividad_detalle", actividad_pk))
            for hito in ("Fecha de ejecución", "Fecha de ingreso", "Fecha de aprobación"):
                expect(pagina.get_by_text(hito, exact=True)).to_be_visible()
            expect(pagina.get_by_text("17/06/2026 11:00", exact=True)).to_be_visible()
            expect(pagina.get_by_text("18/06/2026 12:00", exact=True)).to_be_visible()
            self.captura(pagina, "04-trazabilidad-aprobada")

            self.ingresar(pagina, "admin-qa")
            org = self.organizacion.pk
            pagina.goto(self.url("organizaciones:gobernanza_nueva", org, "integrante"))
            pagina.locator("#id_referencia").fill("SOCIO-QA-001")
            pagina.get_by_role("button", name="Guardar").click()
            expect(pagina.get_by_text("SOCIO-QA-001", exact=True)).to_be_visible()
            pagina.goto(self.url("organizaciones:gobernanza_nueva", org, "membresia"))
            pagina.locator("#id_integrante").select_option(label="SOCIO-QA-001")
            pagina.locator("#id_fecha_inicio").fill("2026-01-01")
            pagina.get_by_role("button", name="Guardar").click()
            expect(pagina.get_by_text("Registro guardado.")).to_be_visible()
            pagina.goto(self.url("organizaciones:gobernanza_nueva", org, "directiva"))
            pagina.locator("#id_numero_registro").fill("7001")
            pagina.locator("#id_fecha_inicio").fill("2026-02-01")
            pagina.locator("#id_fecha_termino").fill("2026-12-31")
            pagina.get_by_role("button", name="Guardar").click()
            expect(pagina.get_by_text("Registro guardado.")).to_be_visible()
            pagina.goto(self.url("organizaciones:gobernanza_nueva", org, "nombramiento"))
            pagina.locator("#id_directiva").select_option(label="Registro 7001")
            pagina.locator("#id_membresia").select_option(label="SOCIO-QA-001 · 01/01/2026")
            pagina.locator("#id_cargo").select_option(label="Secretaría")
            pagina.locator("#id_fecha_inicio").fill("2026-01-01")
            pagina.locator("#id_fecha_termino").fill("2026-12-31")
            pagina.get_by_role("button", name="Guardar").click()
            expect(pagina.get_by_text("El nombramiento debe quedar dentro de la vigencia documentada de la directiva.")).to_be_visible()
            pagina.locator("#id_fecha_inicio").fill("2026-02-01")
            pagina.get_by_role("button", name="Guardar").click()
            expect(pagina.get_by_text("Secretaría · SOCIO-QA-001", exact=False)).to_be_visible()
            self.captura(pagina, "05-vigencias-y-nombramiento")

            pagina.goto(self.url("institucional:territorio_editar", self.territorio.pk))
            pagina.locator("#id_nombre").fill("Centro QA renombrado")
            pagina.get_by_role("button", name="Guardar").click()
            expect(pagina.get_by_text("Centro QA renombrado", exact=True)).to_be_visible()
            pagina.goto(self.url("institucional:delegaciones"))
            expect(pagina.get_by_text("Centro QA renombrado", exact=True)).to_be_visible()
            pagina.goto(self.url("servicios:compromiso_detalle", self.compromiso.pk))
            expect(pagina.get_by_text("Centro QA renombrado", exact=True)).to_be_visible()
            self.captura(pagina, "06-territorio-relacionado")

            pagina.goto(self.live_server_url + "/api/schema/swagger/")
            expect(pagina.get_by_text("Obtener el token de acceso y el de renovación", exact=False).first).to_be_visible(timeout=15000)
            self.captura(pagina, "07-swagger")
            navegador.close()
