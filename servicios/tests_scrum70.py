from datetime import date
from decimal import Decimal
from io import BytesIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, SimpleTestCase, TestCase
from django.urls import reverse
from openpyxl import load_workbook
from rest_framework.test import APIClient

from institucional.models import Cargo, Delegacion, Funcionario, Territorio
from laserena.permisos import GRUPO_ADMINISTRADOR, GRUPO_ADMINISTRATIVO, GRUPO_SUPERVISOR, asignar_grupo
from oficina.models import Ausencia, Reconocimiento
from oficina.transacciones import anular_ausencia, registrar_ausencia
from servicios.desempeno import resumen_equipo, resumen_funcionario
from servicios.models import Actividad, Compromiso, DiaNoComputable, ItemMedicion, Meta, Periodo

D = Decimal
LUNES, JUEVES, VIERNES = date(2026, 6, 15), date(2026, 6, 18), date(2026, 6, 19)


class VectoresScrum70Test(SimpleTestCase):
    def test_tipos_topes_y_ponderados(self):
        # Valores esperados calculados independientemente de la implementación.
        casos = [
            ("conteo", "7", "1", "120", "14.285714285714"),
            ("conteo", "10", "18", "125", "120"),
            ("conteo", "10", "18", "110", "110"),
            ("tasa_tubo", "80", "100", "125", "120"),
            ("tasa_tubo", "80", "75", "120", "93.75"),
            ("tasa_tubo", "80", "0", "120", "0"),
            ("emergencia", "1.00", "0", "120", "0"),
            ("emergencia", "1.00", "4", "120", "100"),
            ("emergencia", "0.75", "0", "120", "25"),
            ("sin_puntaje", "1", "200", "120", "0"),
        ]
        for tipo, objetivo, avance, tope, esperado in casos:
            with self.subTest(tipo=tipo, objetivo=objetivo, avance=avance, tope=tope):
                meta = Meta(periodo=Periodo(tope_item=D(tope)), item=ItemMedicion(tipo_medicion=tipo), objetivo=D(objetivo))
                self.assertAlmostEqual(meta.cumplimiento_decimal(D(avance)), D(esperado), places=12)

    def test_semaforo_en_limites_exactos(self):
        periodo = Periodo(fecha_inicio=LUNES, fecha_termino=VIERNES)
        periodo.fechas_no_computables = frozenset({date(2026, 6, 17), date(2026, 6, 16)})
        self.assertEqual(periodo.avance_esperado_decimal(LUNES), D(100) / 3)
        for cumplimiento, estado in (("19.999", "rojo"), ("20", "ambar"), ("33.33", "ambar"), ("33.34", "verde")):
            self.assertEqual(periodo.semaforo(D(cumplimiento), LUNES), estado)


class ConciliacionScrum70Test(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.territorio = Territorio.objects.create(codigo="QA70", nombre="Territorio sintético")
        cls.delegacion = Delegacion.objects.create(nombre="Delegación QA Norte", slug="qa-norte-70", territorio=cls.territorio)
        cls.ajena = Delegacion.objects.create(nombre="Delegación QA Sur", slug="qa-sur-70", territorio=cls.territorio)
        cls.cargo = Cargo.objects.create(nombre="Profesional de Planificación y Gestión", sigla="PYG")
        cls.apoyo = Cargo.objects.create(nombre="Apoyo Administrativo", sigla="APA")
        cls.cargo_delegado = Cargo.objects.create(nombre="Delegado", sigla="DEL")
        cls.periodo = Periodo.objects.create(nombre="Conciliación sintética QA", fecha_inicio=LUNES, fecha_termino=VIERNES)
        cls.cuenta_admin = cls.cuenta("coord-qa70", GRUPO_ADMINISTRADOR)
        cls.pyg = cls.persona("plan-qa70", cls.cargo, cls.delegacion)
        cls.apa = cls.persona("apoyo-qa70", cls.apoyo, cls.delegacion)
        cls.delegado = cls.persona("delegado-qa70", cls.cargo_delegado, cls.delegacion, GRUPO_SUPERVISOR)
        cls.otro = cls.persona("sin-meta-qa70", Cargo.objects.create(nombre="Cargo QA sin matriz"), cls.ajena)
        cls.supervisor_sin_ficha = cls.cuenta("sin-ficha-qa70", GRUPO_SUPERVISOR)
        cls.actividad("TUB", "tasa_tubo", cls.cargo, 80, 35)
        cls.actividad("SPU", "conteo", cls.cargo, 1, 30, cls.pyg)
        cls.actividad("RSE", "conteo", cls.cargo, 1, 15, cls.pyg)
        cls.emergencia = cls.actividad("EME", "emergencia", cls.cargo, 1, 5, cls.pyg)
        cls.actividad("ATU", "conteo", cls.apoyo, 1, 60, cls.apa, 2)
        cls.actividad("EME", "emergencia", cls.apoyo, 1, 5, cls.apa)
        cls.compromiso(cls.pyg, "realizado", VIERNES)
        cls.compromiso(cls.pyg, "pendiente", date(2026, 6, 22))
        cls.compromiso(cls.pyg, "pendiente", VIERNES, activo=False)

    @classmethod
    def cuenta(cls, nombre, grupo):
        usuario = get_user_model().objects.create_user(username=nombre)
        asignar_grupo(usuario, grupo)
        return usuario

    @classmethod
    def persona(cls, nombre, cargo, delegacion, grupo=GRUPO_ADMINISTRATIVO):
        return Funcionario.objects.create(
            usuario=cls.cuenta(nombre, grupo), nombre_completo=f"Ficha sintética {nombre}",
            identificador=nombre, cargo=cargo, delegacion=delegacion,
        )

    @classmethod
    def actividad(cls, codigo, tipo, cargo, objetivo, ponderador, funcionario=None, cantidad=1):
        item, _ = ItemMedicion.objects.get_or_create(codigo=codigo, defaults={"nombre": codigo, "tipo_medicion": tipo})
        meta = Meta.objects.create(periodo=cls.periodo, item=item, cargo=cargo, objetivo=objetivo, ponderador=ponderador)
        if funcionario:
            for _ in range(cantidad):
                Actividad.objects.create(
                    funcionario=funcionario, periodo=cls.periodo, item=item, fecha=LUNES,
                    estado="validada", solicitante="Solicitante QA", telefono="000000000",
                )
        return meta

    @classmethod
    def compromiso(cls, funcionario, estado, fecha, activo=True):
        return Compromiso.objects.create(
            responsable=funcionario, delegacion=funcionario.delegacion, territorio_catalogo=cls.territorio,
            fecha_comprometida=fecha, estado=estado, activo=activo, descripcion="Compromiso sintético",
        )

    def test_subtotales_distintos_incluyen_emergencia_y_promedio(self):
        pyg = resumen_funcionario(self.pyg, self.periodo, VIERNES)
        apa = resumen_funcionario(self.apa, self.periodo, VIERNES)
        self.assertEqual(pyg["suma_ponderadores"], 85)
        self.assertEqual(pyg["gestion"], 92)  # 35 × 1,2 + 30 + 15 + 5
        self.assertEqual(apa["gestion"], 77)  # 60 × 1,2 + 5
        self.assertEqual(apa["items_faltantes"], ["ICO", "INV", "LLP"])
        equipo = resumen_equipo([self.pyg, self.apa, self.delegado], self.periodo, VIERNES)
        self.assertEqual(equipo["promedio"], D("84.5"))
        self.assertTrue(equipo["cumple_colectivo"])
        self.assertEqual([fila["ranking"] for fila in equipo["filas"]], [1, 2, None])
        self.assertFalse(resumen_equipo([self.delegado], self.periodo, VIERNES)["cumple_colectivo"])

    def test_coordinacion_diserco_distingue_gestion_y_total(self):
        cargo = Cargo.objects.create(nombre="Coordinador de Servicios Comunitarios", sigla="COS")
        coordinador = self.persona("cos-qa70", cargo, self.delegacion)
        self.actividad("ODE", "conteo", cargo, 1, 15, coordinador)
        self.actividad("TUB", "tasa_tubo", cargo, 80, 15)
        self.actividad("EME", "emergencia", cargo, 1, 5, coordinador)
        self.compromiso(coordinador, "realizado", VIERNES)
        Reconocimiento.objects.create(funcionario=coordinador, periodo=self.periodo, tipo="reclamo",
                                      fecha=LUNES, registrado_por=self.cuenta_admin)
        fila = resumen_funcionario(coordinador, self.periodo, VIERNES)
        self.assertEqual((fila["gestion"], fila["descuento"], fila["total"]), (38, 20, 18))

    def test_ausencia_feriado_y_restitucion(self):
        DiaNoComputable.objects.create(periodo=self.periodo, fecha=date(2026, 6, 17), tipo="feriado", motivo="QA")
        ausencia = registrar_ausencia(Ausencia(funcionario=self.pyg, periodo=self.periodo,
                                             fecha_inicio=LUNES, fecha_termino=LUNES, motivo="compensatorio"),
                                     self.cuenta_admin, hoy=JUEVES)
        metas = dict(Meta.objects.filter(periodo=self.periodo, funcionario=self.pyg).values_list("item__codigo", "objetivo"))
        self.assertEqual(metas, {"EME": D("0.75"), "RSE": D("0.75"), "SPU": D("0.75"), "TUB": D("60")})
        anular_ausencia(ausencia, self.cuenta_admin, hoy=JUEVES)
        self.assertEqual(Meta.objects.get(periodo=self.periodo, funcionario=self.pyg, item__codigo="TUB").objetivo, 80)
        item = ItemMedicion.objects.get(codigo="ATU")
        Meta.objects.create(periodo=self.periodo, item=item, funcionario=self.apa, objetivo=D("2.01"), ponderador=60)
        registrar_ausencia(Ausencia(funcionario=self.apa, periodo=self.periodo, fecha_inicio=LUNES,
                                   fecha_termino=date(2026, 6, 16), motivo="compensatorio"),
                           self.cuenta_admin, hoy=JUEVES)
        self.assertEqual(Meta.objects.get(periodo=self.periodo, funcionario=self.apa, item=item).objetivo, D("1.01"))

    def test_reconocimientos_limites_y_parametro_de_reclamos(self):
        for tipo, cantidad, respaldo in (("felicitacion", 4, "reconocimientos/qa.pdf"), ("felicitacion", 1, ""), ("reclamo", 1, "")):
            for _ in range(cantidad):
                Reconocimiento.objects.create(funcionario=self.pyg, periodo=self.periodo, tipo=tipo,
                    fecha=LUNES, registrado_por=self.cuenta_admin, respaldo=respaldo)
        resumen = resumen_funcionario(self.pyg, self.periodo, VIERNES)
        self.assertEqual((resumen["felicitaciones"], resumen["bono"], resumen["descuento"], resumen["total"]), (4, 30, 20, 102))
        self.periodo.descuento_reclamo = D(30)
        self.assertEqual(resumen_funcionario(self.pyg, self.periodo, VIERNES)["total"], 92)
        self.periodo.tope_cumplimiento = D(80)
        self.assertEqual(resumen_funcionario(self.pyg, self.periodo, VIERNES)["total"], 80)
        self.periodo.descuento_reclamo = D(150)
        self.assertEqual(resumen_funcionario(self.pyg, self.periodo, VIERNES)["total"], 0)

    def test_tubo_redondeo_centesima_y_denominador(self):
        self.compromiso(self.pyg, "pendiente", VIERNES)
        self.compromiso(self.pyg, "pendiente", VIERNES)
        fila = next(f for f in resumen_funcionario(self.pyg, self.periodo, VIERNES)["filas"] if f["meta"].item.codigo == "TUB")
        self.assertEqual(fila["avance"], D("33.33"))
        self.assertEqual(fila["cumplimiento"], D("41.6625"))
        self.assertEqual(fila["ponderado"], D("14.581875"))
        # 1 de 32 = 3,125 %. El empate se resuelve al par antes de dividir por la meta.
        for _ in range(29):
            self.compromiso(self.pyg, "pendiente", VIERNES)
        meta = Meta(periodo=self.periodo, funcionario=self.pyg, item=ItemMedicion.objects.get(codigo="TUB"))
        self.assertEqual(meta.avance_aprobado, D("3.12"))

    @patch("django.utils.timezone.localdate", return_value=VIERNES)
    def test_paneles_alertas_y_excel_comparten_resultado(self, _hoy):
        cliente = Client()
        for cuenta, vista, esperado in (
            (self.pyg.usuario, "institucional:mi_panel", "92,00 %"),
            (self.delegado.usuario, "institucional:mi_panel", "84,50 %"),
            (self.cuenta_admin, "institucional:panel", "84,50 %"),
            (self.cuenta_admin, "servicios:panel_municipal", "84,50 %"),
        ):
            cliente.force_login(cuenta)
            respuesta = cliente.get(reverse(vista))
            self.assertContains(respuesta, esperado)
            if cuenta == self.cuenta_admin:
                self.assertContains(respuesta, "Ponderadores: 85,00 % de 100 %")
                self.assertContains(respuesta, "Metas faltantes:")
            else:
                self.assertNotContains(respuesta, "Ponderadores: 85,00 % de 100 %")
        cliente.force_login(self.delegado.usuario)
        url = reverse("servicios:informe_exportar", args=["excel"])
        xlsx = cliente.get(url, {"periodo": self.periodo.pk, "funcionario": self.pyg.pk})
        filas = list(load_workbook(BytesIO(xlsx.content)).active.values)
        self.assertEqual(filas[-1][9], 92)
        self.assertEqual(filas[-1][12], 85)
        self.assertEqual(cliente.get(url, {"periodo": self.periodo.pk, "delegacion": self.ajena.pk}).status_code, 400)

    def test_aislamiento_web_api_y_metodos(self):
        web, api = Client(enforce_csrf_checks=True), APIClient()
        carta = reverse("api:cartas_lista")
        consulta = reverse("oficina:carta_crear")
        for usuario in (self.supervisor_sin_ficha, self.delegado.usuario):
            if usuario == self.delegado.usuario:
                self.delegado.activo = False
                self.delegado.save(update_fields=["activo"])
            web.force_login(usuario)
            api.force_authenticate(usuario)
            self.assertEqual(web.get(consulta).status_code, 403)
            self.assertEqual(api.get(carta).status_code, 403)
            self.assertEqual(api.post(carta, {}, format="json").status_code, 403)
        web.force_login(self.cuenta_admin)
        importar = reverse("institucional:importar_metas")
        self.assertEqual(web.post(importar, {}).status_code, 403)
        self.assertEqual(web.get(importar).status_code, 200)
        csrf = web.cookies["csrftoken"].value
        self.assertEqual(web.post(reverse("servicios:informe"), {}, HTTP_X_CSRFTOKEN=csrf).status_code, 405)
