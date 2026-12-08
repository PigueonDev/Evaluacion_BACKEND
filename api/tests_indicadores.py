from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch

from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework_simplejwt.tokens import AccessToken

from institucional.models import Cargo, Funcionario
from laserena.permisos import GRUPO_SUPERVISOR, asignar_grupo
from oficina.models import Ausencia, Reconocimiento
from oficina.transacciones import registrar_ausencia
from servicios.desempeno import resumen_equipo, resumen_funcionario
from servicios.models import Actividad, Compromiso, DiaNoComputable, Evidencia, ItemMedicion, Meta, Periodo

from .tests import BaseAPI

LUNES = date(2026, 6, 15)
VIERNES = date(2026, 6, 19)
AHORA = datetime(2026, 6, 19, 16, tzinfo=timezone.utc)
PERSONAL = "/api/indicadores/personales/"


class IndicadoresAPITest(BaseAPI):
    def setUp(self):
        super().setUp()
        self.enterContext(patch("api.indicadores.timezone.now", return_value=AHORA))
        self.periodo = Periodo.objects.create(nombre="Semana sintética", fecha_inicio=LUNES, fecha_termino=VIERNES)
        self.previo = Periodo.objects.create(
            nombre="Trimestre sintético cerrado", fecha_inicio=date(2026, 1, 1), fecha_termino=date(2026, 3, 31), estado="cerrado",
        )
        self.item = ItemMedicion.objects.create(codigo="QA-84", nombre="Ítem sintético", tipo_medicion="conteo")
        self.autenticar(self.administrativo)

    def meta(self, *, personal=False, periodo=None, objetivo="1", ponderador="100"):
        titular = {"funcionario": self.funcionario} if personal else {"cargo": self.cargo}
        return Meta.objects.create(periodo=periodo or self.periodo, item=self.item, objetivo=objetivo, ponderador=ponderador, **titular)

    def actividad(self, estado="validada", funcionario=None, **campos):
        datos = {"solicitante": "Persona sintética", "telefono": "12345678", **campos}
        return Actividad.objects.create(
            periodo=self.periodo, item=self.item, funcionario=funcionario or self.funcionario, estado=estado, fecha=LUNES,
            **datos,
        )

    def datos(self, ruta, **filtros):
        respuesta = self.client.get(ruta, filtros)
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        self.assertIn("no-store", respuesta["Cache-Control"])
        return respuesta.json()

    def test_periodos_autenticados_vigente_historico_y_filtros_invalidos(self):
        self.assertEqual(self.datos("/api/periodos/")["total"], 2)
        vigente = self.datos("/api/periodos/", vigente="true")["resultados"]
        self.assertEqual([fila["id"] for fila in vigente], [self.periodo.pk])
        anterior = self.datos("/api/periodos/", estado="cerrado", vigente="false")["resultados"]
        self.assertEqual([fila["id"] for fila in anterior], [self.previo.pk])
        self.assertEqual(self.datos(f"/api/periodos/{self.previo.pk}/")["estado"], "cerrado")
        self.assertError(self.client.get("/api/periodos/", {"vigente": "no-valido"}), 400)
        self.assertError(self.client.get(PERSONAL, {"periodo": "abc"}), 400)
        self.assertError(self.client.get(PERSONAL, {"periodo": 8989}), 404)
        self.client.credentials()
        self.assertError(self.client.get("/api/periodos/"), 401)

    def test_periodo_historico_usa_configuracion_y_corte_propios(self):
        self.meta(personal=True, ponderador="90")
        meta = self.meta(personal=True, periodo=self.previo, objetivo="7", ponderador="45")
        fila = self.datos(PERSONAL, periodo=self.previo.pk)
        self.assertEqual(fila["fecha_corte"], self.previo.fecha_termino.isoformat())
        self.assertEqual(fila["periodo"]["id"], self.previo.pk)
        self.assertEqual(fila["filas"][0]["meta"]["id"], meta.pk)
        self.assertEqual(Decimal(fila["suma_ponderadores"]), 45)
        self.assertEqual(Decimal(fila["esperado"]), 100)

    def test_meta_personal_prevalece_y_detalle_muestra_versiones(self):
        cargo = self.meta(ponderador="30")
        propia = self.meta(personal=True, ponderador="80")
        propia.ponderador = Decimal(85)
        propia.save(update_fields=["ponderador"])
        metas = self.datos("/api/metas/")["resultados"]
        self.assertEqual([fila["id"] for fila in metas], [propia.pk])
        self.assertEqual(metas[0]["funcionario"], self.funcionario.pk)
        detalle = self.datos(f"/api/metas/{propia.pk}/")
        self.assertEqual([Decimal(v["ponderador"]) for v in detalle["versiones"]], [80, 85])
        self.assertError(self.client.get(f"/api/metas/{cargo.pk}/"), 404)
        self.autenticar(self.administrativo_2)
        self.assertEqual(self.datos("/api/metas/")["resultados"][0]["cargo"], self.cargo.pk)
        self.assertError(self.client.get(f"/api/metas/{propia.pk}/"), 404)

    def test_ausencia_y_feriado_usan_ajuste_oficial(self):
        self.meta(objetivo="8")
        DiaNoComputable.objects.create(periodo=self.periodo, fecha=LUNES, tipo="feriado", motivo="Feriado sintético")
        registrar_ausencia(
            Ausencia(
                funcionario=self.funcionario, periodo=self.periodo, motivo="permiso",
                fecha_inicio=LUNES + timedelta(days=1), fecha_termino=LUNES + timedelta(days=1),
            ),
            self.supervisor, hoy=VIERNES,
        )
        fila = self.datos(PERSONAL)
        meta = fila["filas"][0]["meta"]
        self.assertEqual(Decimal(meta["meta_original"]), 8)
        self.assertEqual(Decimal(meta["meta_ajustada"]), 6)
        self.assertEqual(fila["ausencias_computables"], 1)
        self.assertEqual(fila["periodo"]["dias_laborales"], 4)
        self.assertEqual(Decimal(fila["ajustes_autorizados"][0]["objetivo_nuevo"]), 6)

    def test_estados_evidencias_y_tareas_no_puntuan_sin_actividad_elegible(self):
        self.meta()
        pendiente = self.actividad("pendiente")
        self.actividad("rechazada")
        self.actividad("anulada")
        self.actividad("validada", telefono="")
        incompleta = self.actividad()
        incompleta.tareas.create(tipo="otra", descripcion="Tarea sintética", realizada=False)
        Evidencia.objects.create(actividad=pendiente, autor=self.administrativo, estado="aprobada", texto_tarea="Prueba")
        fila = self.datos(PERSONAL)
        self.assertEqual(fila["puntuables"], 0)
        self.assertEqual(Decimal(fila["filas"][0]["avance"]), 0)
        self.assertEqual(Decimal(fila["total"]), 0)
        self.assertEqual(fila["semaforo"], "rojo")
        self.actividad()
        oficial = resumen_funcionario(self.funcionario, self.periodo, VIERNES)
        fila = self.datos(PERSONAL)
        self.assertEqual(fila["puntuables"], 1)
        self.assertEqual(Decimal(fila["total"]), oficial["total"])
        self.assertEqual(fila["semaforo"], oficial["semaforo"])

    def test_tope_120_y_ponderadores_pyg_no_se_completan(self):
        pyg = Cargo.objects.create(nombre="Profesional de Planificación y Gestión", sigla="PYG")
        self.funcionario.cargo = pyg
        self.funcionario.save(update_fields=["cargo"])
        self.meta(personal=True, ponderador="85")
        self.actividad()
        self.actividad()
        asignar_grupo(self.administrativo, GRUPO_SUPERVISOR)
        self.autenticar(self.administrativo)
        fila = self.datos(PERSONAL)
        self.assertEqual(Decimal(fila["filas"][0]["cumplimiento"]), 120)
        self.assertEqual(Decimal(fila["suma_ponderadores"]), 85)
        self.assertEqual(Decimal(fila["total"]), 102)
        self.assertEqual(fila["configuracion"], "incompleta")
        self.assertTrue(fila["items_faltantes"])
        self.assertEqual(self.datos("/api/indicadores/")["delegacion"]["id"], self.centro.pk)

    def test_tubo_decimal_y_reconocimientos_siguen_configuracion_del_periodo(self):
        tubo = ItemMedicion.objects.create(codigo="TUB-QA84", nombre="Tubo sintético", tipo_medicion="tasa_tubo")
        Meta.objects.create(periodo=self.periodo, item=tubo, funcionario=self.funcionario, objetivo=80, ponderador=100)
        for estado, activo in (("realizado", True), ("pendiente", True), ("pendiente", True), ("pendiente", False)):
            Compromiso.objects.create(
                responsable=self.funcionario, delegacion=self.centro, territorio_catalogo=self.centro.territorio,
                fecha_comprometida=VIERNES, descripcion="Compromiso sintético", estado=estado, activo=activo,
            )
        for tipo, periodo, respaldo in (
            ("felicitacion", self.periodo, "reconocimientos/sintetico.pdf"),
            ("felicitacion", self.periodo, ""),
            ("reclamo", self.periodo, ""),
            ("reclamo", self.previo, ""),
        ):
            Reconocimiento.objects.create(
                funcionario=self.funcionario, periodo=periodo, tipo=tipo, registrado_por=self.admin, respaldo=respaldo,
            )
        fila = self.datos(PERSONAL)
        self.assertEqual(fila["filas"][0]["avance"], "33.33")
        self.assertEqual(Decimal(fila["filas"][0]["cumplimiento"]), Decimal("41.6625"))
        self.assertEqual(fila["felicitaciones"], 1)
        self.assertEqual(Decimal(fila["bono"]), 10)
        self.assertEqual(Decimal(fila["descuento"]), 20)
        self.assertEqual(Decimal(fila["total"]), Decimal("31.6625"))
        self.assertTrue(fila["alerta_rrhh"])

    def test_sin_metas_tiene_nulos_en_vez_de_cero_ficticio(self):
        fila = self.datos(PERSONAL)
        self.assertIsNone(fila["total"])
        self.assertIsNone(fila["suma_ponderadores"])
        self.assertIsNone(fila["cumple_minimo"])
        self.assertEqual(fila["semaforo"], "sin_metas")
        self.assertEqual(fila["filas"], [])
        self.assertEqual(self.datos("/api/metas/")["total"], 0)
        self.autenticar(self.admin)
        municipal = self.datos("/api/indicadores/")
        self.assertIsNone(municipal["promedio"])
        self.assertIsNone(municipal["cumple_colectivo"])

    def test_colectivo_y_municipal_coinciden_con_motor(self):
        self.meta()
        self.actividad()
        self.autenticar(self.supervisor)
        ruta = f"/api/indicadores/delegaciones/{self.centro.pk}/"
        equipo = self.datos(ruta)
        esperado = resumen_equipo([self.funcionario, self.funcionario_2, self.ficha_delegada], self.periodo, VIERNES)
        self.assertEqual(Decimal(equipo["promedio"]), esperado["promedio"])
        self.assertEqual(equipo["cumple_colectivo"], esperado["cumple_colectivo"])
        self.assertEqual(equipo["semaforo"], esperado["semaforo_promedio"])
        self.assertEqual(self.datos("/api/indicadores/delegaciones/", semaforo=equipo["semaforo"])["total"], 1)
        self.autenticar(self.admin)
        municipal = self.datos("/api/indicadores/")
        self.assertEqual(municipal["ambito"], "municipal")
        self.assertEqual(municipal["colaboradores_con_metas"], 2)
        self.assertEqual(self.datos("/api/indicadores/delegaciones/", tamano=1)["total"], 2)

    def test_aislamiento_entre_funcionarios_y_delegaciones(self):
        ajeno = self.supervisor_norte.perfil_sgr
        ruta = f"/api/indicadores/funcionarios/{ajeno.pk}/"
        delegacion = f"/api/indicadores/delegaciones/{self.norte.pk}/"
        self.assertError(self.client.get(f"/api/indicadores/funcionarios/{self.funcionario_2.pk}/"), 404)
        self.assertError(self.client.get("/api/indicadores/delegaciones/"), 403)
        self.autenticar(self.supervisor)
        for url in (ruta, delegacion, f"/api/metas/?funcionario={ajeno.pk}", f"/api/indicadores/?delegacion={self.norte.pk}"):
            self.assertError(self.client.get(url), 404)
        self.assertEqual(self.datos(f"/api/indicadores/funcionarios/{self.funcionario_2.pk}/")["funcionario"]["id"], self.funcionario_2.pk)
        self.autenticar(self.admin)
        self.assertEqual(self.datos(ruta)["funcionario"]["id"], ajeno.pk)
        self.assertEqual(self.datos(delegacion)["delegacion"]["id"], self.norte.pk)

    def test_ti_ficha_inactiva_y_token_vencido_invalidan_acceso(self):
        self.funcionario.activo = False
        self.funcionario.save(update_fields=["activo"])
        self.assertError(self.client.get(PERSONAL), 403)
        self.admin.is_staff = True
        self.admin.save(update_fields=["is_staff"])
        self.autenticar(self.admin)
        self.assertError(self.client.get("/api/indicadores/"), 403)
        self.administrativo_2.is_active = False
        self.administrativo_2.save(update_fields=["is_active"])
        self.autenticar(self.administrativo_2)
        self.assertError(self.client.get("/api/periodos/"), 401)
        vencido = AccessToken.for_user(self.administrativo)
        vencido.set_exp(lifetime=-timedelta(minutes=2))
        for token in ("invalido", str(vencido)):
            self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
            self.assertError(self.client.get("/api/periodos/"), 401)

    def test_notificaciones_dinamicas_usan_origen_y_ambito(self):
        self.meta(personal=True, ponderador="80")
        antecedente = self.actividad("antecedentes")
        oculta = self.actividad("pendiente", funcionario=self.supervisor_norte.perfil_sgr)
        compromiso = Compromiso.objects.create(
            responsable=self.funcionario, delegacion=self.centro, territorio_catalogo=self.centro.territorio,
            fecha_comprometida=LUNES, descripcion="Compromiso sintético",
        )
        alertas = self.datos("/api/notificaciones/")["resultados"]
        por_tipo = {n["tipo"]: n for n in alertas}
        self.assertEqual(por_tipo["actividad_antecedentes"]["recurso_id"], antecedente.pk)
        self.assertEqual(por_tipo["compromiso_vencido"]["recurso_id"], compromiso.pk)
        self.assertEqual(por_tipo["cumplimiento_bajo"]["semaforo"], "rojo")
        self.assertIn("ponderadores_incompletos", por_tipo)
        self.assertNotIn("leida", por_tipo["cumplimiento_bajo"])
        self.assertEqual(self.client.get(por_tipo["actividad_antecedentes"]["url"]).status_code, 200)
        self.assertEqual(self.datos("/api/notificaciones/", tipo="compromiso_vencido")["total"], 1)
        self.autenticar(self.supervisor)
        alertas = self.datos("/api/notificaciones/")["resultados"]
        self.assertFalse(any(n["recurso"] == "actividad" and n["recurso_id"] == oculta.pk for n in alertas))
        self.assertTrue(any(n["tipo"] == "metas_faltantes" for n in alertas))

    def test_consultas_colectivas_y_notificaciones_no_crecen_por_ficha(self):
        self.meta()
        self.actividad()
        self.autenticar(self.admin)
        rutas = ("/api/indicadores/", "/api/indicadores/delegaciones/", "/api/notificaciones/")
        fichas_iniciales = Funcionario.objects.count()
        inicial = []
        for ruta in rutas:
            with CaptureQueriesContext(connection) as captura:
                self.datos(ruta)
            inicial.append(len(captura))
        Funcionario.objects.bulk_create([
            Funcionario(identificador=f"QA84-{i}", nombre_completo=f"Ficha QA {i}", delegacion=self.centro, cargo=self.cargo)
            for i in range(24)
        ])
        ampliado = []
        for ruta in rutas:
            with CaptureQueriesContext(connection) as captura:
                self.datos(ruta)
            ampliado.append(len(captura))
        self.assertEqual(ampliado, inicial)
        self.assertLessEqual(max(ampliado), 24)
        print(f"Consultas con {fichas_iniciales} y {Funcionario.objects.count()} fichas: {inicial} / {ampliado}")

    def test_esquema_jwt_decimales_y_vistas(self):
        esquema = self.client.get("/api/esquema/", HTTP_ACCEPT="application/vnd.oai.openapi+json").json()
        rutas = esquema["paths"]
        for ruta in (
            "/api/periodos/", "/api/periodos/{id}/", "/api/metas/", "/api/metas/{id}/", "/api/indicadores/",
            "/api/indicadores/personales/", "/api/indicadores/funcionarios/{id}/", "/api/indicadores/delegaciones/",
            "/api/indicadores/delegaciones/{id}/", "/api/notificaciones/",
        ):
            self.assertEqual(set(rutas[ruta]), {"get"})
            self.assertEqual(rutas[ruta]["get"]["security"], [{"BearerAuth": []}])
        campos = esquema["components"]["schemas"]["IndicadorPersonal"]["properties"]
        self.assertEqual(campos["total"]["type"], "string")
        self.assertTrue(campos["total"]["nullable"])
        for ruta in ("/api/swagger/", "/api/redoc/"):
            self.assertEqual(self.client.get(ruta).status_code, 200)
