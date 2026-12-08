from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch

from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from laserena.permisos import GRUPO_SUPERVISOR, asignar_grupo
from servicios.informes import colaboradores_con_historial, colaboradores_visibles, filas_informe
from servicios.models import Actividad, Auditoria, DiaNoComputable, Evidencia, ItemMedicion, Meta, Periodo

from .tests import BaseAPI

HOY = date(2026, 6, 18)
RUTA = "/api/aprobaciones/"


class AprobacionesTest(BaseAPI):
    def setUp(self):
        super().setUp()
        self.enterContext(patch("django.utils.timezone.now", return_value=datetime(2026, 6, 18, 15, tzinfo=timezone.utc)))
        self.periodo = Periodo.objects.create(nombre="Período sintético", fecha_inicio=HOY - timedelta(days=20), fecha_termino=HOY)
        self.cerrado = Periodo.objects.create(nombre="Cerrado QA", fecha_inicio=HOY - timedelta(days=40), fecha_termino=HOY - timedelta(days=21), estado="cerrado")
        self.item = ItemMedicion.objects.create(codigo="BANDEJA-85", nombre="Ítem de prueba")
        self.autenticar(self.supervisor)

    def actividad(self, titular=None, *, fecha=HOY, periodo=None, estado="pendiente", completa=True):
        actividad = Actividad.objects.create(
            funcionario=titular or self.funcionario, periodo=periodo or self.periodo, fecha=fecha,
            item=self.item, estado=estado, solicitante="Solicitante sintético", telefono="12345678",
        )
        actividad.tareas.create(tipo="otra", descripcion="Tarea sintética", realizada=completa)
        return actividad

    def obtener(self, sufijo="", **filtros):
        respuesta = self.client.get(f"{RUTA}{sufijo}", filtros)
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        self.assertIn("no-store", respuesta["Cache-Control"])
        return respuesta.data

    def test_estados_ambito_bloqueos_y_decisiones(self):
        buena = self.actividad()
        antecedentes = self.actividad(estado="antecedentes", completa=False)
        fuera = self.actividad(fecha=HOY - timedelta(days=7))
        cerrada = self.actividad(periodo=self.cerrado)
        feriado = self.actividad(fecha=HOY - timedelta(days=1))
        revisada = self.actividad(estado="validada")
        self.actividad(self.ficha_delegada)
        self.actividad(self.supervisor_norte.perfil_sgr)
        self.actividad(estado="anulada")
        DiaNoComputable.objects.create(periodo=self.periodo, fecha=feriado.fecha, tipo="feriado", motivo="QA")
        filas = {f["id"]: f for f in self.obtener("actividades/")["resultados"]}
        self.assertEqual(set(filas), {x.pk for x in (buena, antecedentes, fuera, cerrada, feriado)})
        self.assertEqual(filas[buena.pk]["decisiones"], ["aprobar", "rechazar", "solicitar"])
        self.assertEqual(filas[antecedentes.pk]["decisiones"], ["rechazar", "solicitar"])
        for registro in (fuera, cerrada, feriado):
            self.assertEqual(filas[registro.pk]["situacion"], "bloqueada")
            self.assertIsNone(filas[registro.pk]["url_revision"])
        self.assertEqual(self.obtener("actividades/", situacion="revisada")["resultados"][0]["id"], revisada.pk)
        conteo = self.obtener()["actividades"]
        self.assertEqual((conteo["pendientes"], conteo["aprobables"], conteo["bloqueadas"]), (5, 1, 3))

    def test_web_y_api_comparten_bloqueos_y_revision_existente(self):
        buena = self.actividad()
        bloqueada = self.actividad(periodo=self.cerrado)
        web = Client()
        web.force_login(self.supervisor)
        html = web.get(reverse("servicios:aprobaciones"))
        self.assertNotContains(html, reverse("servicios:actividad_revisar", args=[bloqueada.pk]))
        self.assertContains(html, reverse("servicios:actividad_revisar", args=[buena.pk]))
        ruta = self.obtener("actividades/", situacion="revisable")["resultados"][0]["url_revision"]
        respuesta = self.client.post(ruta, {"decision": "aprobar"}, format="json")
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        self.assertTrue(Auditoria.objects.filter(accion="aprobar_actividad").exists())

    def test_evidencias_ajenas_y_reenvio(self):
        propia = self.actividad(self.ficha_delegada)
        ajena = self.actividad(self.supervisor_norte.perfil_sgr)
        actividad = self.actividad()
        for titular, autor in ((propia, self.administrativo), (ajena, self.supervisor_norte), (actividad, self.supervisor)):
            Evidencia.objects.create(actividad=titular, autor=autor, texto_tarea="Captura sintética")
        visible = Evidencia.objects.create(actividad=actividad, autor=self.administrativo, texto_tarea="Captura sintética")
        filas = self.obtener("evidencias/")["resultados"]
        self.assertEqual([f["id"] for f in filas], [visible.pk])
        respuesta = self.client.post(filas[0]["url_revision"], {"decision": "solicitar", "motivo": "Verificar fecha"}, format="json")
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        self.assertEqual(self.obtener("evidencias/", estado="antecedentes")["resultados"][0]["id"], visible.pk)
        self.autenticar(self.administrativo)
        self.assertEqual(self.client.post(f"/api/evidencias/{visible.pk}/reenviar/", {}, format="json").status_code, 200)

    def test_ti_funcionario_denegados_y_pyg_con_permiso_vigente(self):
        self.autenticar(self.administrativo)
        self.assertError(self.client.get(RUTA), 403)
        self.admin.is_staff = True
        self.admin.save(update_fields=["is_staff"])
        self.autenticar(self.admin)
        self.assertError(self.client.get(RUTA), 403)
        self.cargo.sigla = "PYG"
        self.cargo.save(update_fields=["sigla"])
        asignar_grupo(self.administrativo, GRUPO_SUPERVISOR)
        self.autenticar(self.administrativo)
        self.assertEqual(self.obtener()["actividades"]["pendientes"], 0)
        self.funcionario.activo = False
        self.funcionario.save(update_fields=["activo"])
        self.assertError(self.client.get(RUTA), 403)

    def test_rendimiento_y_esquema_jwt(self):
        self.actividad()
        with CaptureQueriesContext(connection) as inicial:
            self.obtener("actividades/")
        for _ in range(19):
            self.actividad()
        with CaptureQueriesContext(connection) as ampliada:
            self.assertEqual(self.obtener("actividades/")["total"], 20)
        self.assertEqual(len(inicial), len(ampliada))
        print(f"Bandeja actividad, consultas con 1 y 20 filas: {len(inicial)} / {len(ampliada)}")
        esquema = self.client.get("/api/esquema/", HTTP_ACCEPT="application/vnd.oai.openapi+json").json()
        rutas = [RUTA, RUTA + "actividades/", RUTA + "evidencias/", "/api/catalogos/"]
        rutas.extend(f["url"] for f in self.client.get("/api/catalogos/").data["catalogos"])
        for ruta in rutas:
            self.assertEqual(esquema["paths"][ruta]["get"]["security"], [{"BearerAuth": []}])
        for ruta in ("/api/swagger/", "/api/redoc/"):
            self.assertEqual(self.client.get(ruta).status_code, 200)

    def test_historico_atribuye_adscripcion_actual_y_conserva_detalle_inactivo(self):
        Meta.objects.create(periodo=self.cerrado, funcionario=self.funcionario, item=self.item, objetivo=1, ponderador=100)
        self.actividad(periodo=self.cerrado, fecha=self.cerrado.fecha_inicio, estado="validada")
        self.funcionario.delegacion = self.norte
        self.funcionario.save(update_fields=["delegacion"])
        self.autenticar(self.admin)
        params = {"periodo": self.cerrado.pk}
        centro = f"/api/indicadores/delegaciones/{self.centro.pk}/"
        norte = f"/api/indicadores/delegaciones/{self.norte.pk}/"
        self.assertEqual(self.client.get(centro, params).json()["colaboradores_con_metas"], 0)
        self.assertEqual(self.client.get(norte, params).json()["colaboradores_con_metas"], 1)
        self.funcionario.activo = False
        self.funcionario.save(update_fields=["activo"])
        self.assertEqual(self.client.get(norte, params).json()["colaboradores_con_metas"], 0)
        visibles = colaboradores_con_historial(colaboradores_visibles(self.admin), [self.cerrado.pk])
        fila = next(f for f in filas_informe(visibles.filter(pk=self.funcionario.pk), self.cerrado, None, HOY))
        detalle = self.client.get(f"/api/indicadores/funcionarios/{self.funcionario.pk}/", params)
        self.assertEqual(detalle.status_code, 200)
        self.assertEqual(Decimal(detalle.json()["total"]), fila["total_informe"])
