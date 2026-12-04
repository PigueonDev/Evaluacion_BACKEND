from concurrent.futures import ThreadPoolExecutor
from datetime import date
from threading import Barrier

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError

from django.db import IntegrityError, connections, transaction
from django.test import SimpleTestCase, TestCase, TransactionTestCase, skipUnlessDBFeature

from institucional.models import Cargo, Delegacion, Funcionario, Territorio

from .models import Actividad, ItemMedicion, Meta, Periodo, TareaPreparatoria
from .reglas import contar_dias_laborales
from .transacciones import registrar_actividad


class CalendarioLaboralTest(SimpleTestCase):
    def test_semana_y_periodo_con_extremos_en_fin_de_semana(self):
        periodo = Periodo(fecha_inicio=date(2026, 6, 13), fecha_termino=date(2026, 6, 21))
        self.assertEqual(periodo.dias_totales, 5)
        self.assertEqual(periodo.avance_esperado(date(2026, 6, 14)), 0)
        self.assertEqual(periodo.avance_esperado(date(2026, 6, 15)), 20)
        self.assertEqual(periodo.avance_esperado(date(2026, 6, 19)), 100)
        self.assertEqual(periodo.avance_esperado(date(2026, 6, 21)), 100)
        self.assertEqual(contar_dias_laborales(date(2026, 6, 19), date(2026, 6, 22)), 2)
        self.assertEqual(contar_dias_laborales(date(2026, 6, 22), date(2026, 6, 19)), 0)


class IntegridadMetasTest(TestCase):
    def test_base_de_datos_rechaza_duplicados_y_metas_invalidas(self):
        periodo = Periodo.objects.create(nombre="Auditoría", fecha_inicio=date(2026, 6, 15), fecha_termino=date(2026, 6, 19))
        item = ItemMedicion.objects.create(codigo="QA", nombre="Ítem sintético")
        cargo = Cargo.objects.create(nombre="Cargo sintético")
        datos = {"periodo": periodo, "item": item, "cargo": cargo, "objetivo": 3, "ponderador": 30}
        Meta.objects.create(**datos)
        for cambios in ({}, {"cargo": None}, {"objetivo": 0}, {"ponderador": 101}):
            with self.subTest(cambios=cambios), self.assertRaises(IntegrityError), transaction.atomic():
                Meta.objects.create(**(datos | cambios))


class CupoConcurrenteTest(TransactionTestCase):
    @skipUnlessDBFeature("has_select_for_update")
    def test_dos_altas_compiten_por_el_ultimo_cupo(self):
        hoy = date(2026, 6, 17)
        usuario = get_user_model().objects.create_user(username="cupo-qa")
        funcionario = Funcionario.objects.create(
            usuario=usuario, identificador="cupo-qa", nombre_completo="Cupo sintético",
            cargo=Cargo.objects.create(nombre="QA concurrencia"),
            delegacion=Delegacion.objects.create(nombre="QA", slug="qa-cupo", territorio=Territorio.desde_texto("QA")),
        )
        periodo = Periodo.objects.create(nombre="QA", fecha_inicio=date(2026, 6, 15), fecha_termino=hoy)
        item = ItemMedicion.objects.create(codigo="QA", nombre="QA")
        datos = {
            "periodo_id": periodo.pk, "item_id": item.pk, "descripcion": "Evento",
            "accion": "Coordinar", "solicitante": "Caso sintético",
        }
        for _ in range(6):
            Actividad.objects.create(funcionario=funcionario, fecha=hoy, **datos)
        inicio = Barrier(2, timeout=10)

        def ocupar_cupo():
            try:
                inicio.wait()
                registrar_actividad(
                    Actividad(fecha=hoy, **datos),
                    [TareaPreparatoria(tipo="otra", descripcion="Tarea sintética")],
                    funcionario, usuario, hoy=hoy,
                )
            except ValidationError as error:
                return error.messages[0]
            finally:
                connections.close_all()
            return "registrada"

        with ThreadPoolExecutor(max_workers=2) as pool:
            futuros = [pool.submit(ocupar_cupo) for _ in range(2)]
            resultados = [futuro.result() for futuro in futuros]
        self.assertEqual(resultados.count("registrada"), 1)
        self.assertTrue(any("máximo diario" in resultado for resultado in resultados))
        self.assertEqual(Actividad.objects.filter(funcionario=funcionario, fecha=hoy).count(), 7)


class TrazabilidadCalendarioTest(TestCase):
    def setUp(self):
        self.hoy = date(2026, 6, 17)
        self.periodo = Periodo.objects.create(nombre="QA temporal", fecha_inicio=date(2026, 6, 15), fecha_termino=date(2026, 6, 19))
        self.item = ItemMedicion.objects.create(codigo="TEMP", nombre="Prueba temporal")
        self.usuario = get_user_model().objects.create_user(username="operador-temporal")
        self.revisor = get_user_model().objects.create_user(username="revisor-temporal")
        self.funcionario = Funcionario.objects.create(
            identificador="F-TEMP", nombre_completo="Ficha sintética",
            cargo=Cargo.objects.create(nombre="Cargo temporal"),
            delegacion=Delegacion.objects.create(nombre="Delegación temporal", slug="qa-temp", territorio=Territorio.desde_texto("Centro")),
        )

    def alta(self, fecha, motivo=""):
        return registrar_actividad(
            Actividad(periodo=self.periodo, item=self.item, fecha=fecha, motivo_ingreso_tardio=motivo,
                      descripcion="Actividad sintética", accion="Coordinar", solicitante="Caso QA"),
            [TareaPreparatoria(tipo="otra", descripcion="Registrar reunión QA")],
            self.funcionario, self.usuario, hoy=self.hoy,
        )

    def test_feriados_y_jornada_excluida_afectan_ingreso_semaforo_y_ausencia(self):
        from oficina.models import Ausencia
        from oficina.transacciones import registrar_ausencia
        from .models import DiaNoComputable

        martes, jueves = date(2026, 6, 16), date(2026, 6, 18)
        DiaNoComputable.objects.create(periodo=self.periodo, fecha=martes, tipo="feriado", motivo="Feriado de prueba")
        DiaNoComputable.objects.create(periodo=self.periodo, fecha=jueves, tipo="jornada_excluida", motivo="Jornada de prueba")
        self.assertEqual(self.periodo.dias_totales, 3)
        self.assertAlmostEqual(self.periodo.avance_esperado(self.hoy), 200 / 3)
        with self.assertRaisesMessage(ValidationError, "día no computable"):
            self.alta(martes, "Caso de prueba")
        self.hoy = jueves
        with self.assertRaisesMessage(ValidationError, "Hoy es un día no computable"):
            self.alta(date(2026, 6, 17), "Caso de prueba")
        meta = Meta.objects.create(periodo=self.periodo, item=self.item, funcionario=self.funcionario, objetivo=30, ponderador=100)
        ausencia = registrar_ausencia(Ausencia(
            funcionario=self.funcionario, periodo=self.periodo, fecha_inicio=martes,
            fecha_termino=jueves, motivo="permiso",
        ), self.usuario, hoy=self.hoy)
        meta.refresh_from_db()
        self.assertEqual(ausencia.dias, 1)
        self.assertEqual(meta.objetivo, 20)

    def test_ingreso_tardio_conserva_tres_hitos_y_el_auditor(self):
        from datetime import datetime, timezone
        from unittest.mock import patch
        from .desempeno import resumen_funcionario
        from .models import Auditoria
        from .transacciones import marcar_tarea, revisar_actividad

        ejecucion = date(2026, 6, 16)
        with self.assertRaisesMessage(ValidationError, "Justifica el ingreso"):
            self.alta(ejecucion)
        with self.assertRaisesMessage(ValidationError, "ya cerró"):
            self.alta(date(2026, 6, 12), "Trabajo sintético")
        instante_ingreso = datetime(2026, 6, 17, 14, tzinfo=timezone.utc)
        instante_aprobacion = datetime(2026, 6, 18, 14, tzinfo=timezone.utc)
        with patch("django.utils.timezone.now", return_value=instante_ingreso):
            actividad = self.alta(ejecucion, "Trabajo sintético ejecutado antes del ingreso.")
            marcar_tarea(actividad.tareas.get(), True, self.usuario, hoy=self.hoy)
        with patch("django.utils.timezone.now", return_value=instante_aprobacion):
            aprobada = revisar_actividad(actividad, "aprobar", self.revisor, hoy=date(2026, 6, 18))
        self.assertEqual((aprobada.fecha, aprobada.creada_en, aprobada.aprobada_en), (ejecucion, instante_ingreso, instante_aprobacion))
        registro = Auditoria.objects.get(accion="registrar_actividad")
        revision = Auditoria.objects.get(accion="aprobar_actividad")
        self.assertEqual((registro.usuario, revision.usuario), (self.usuario, self.revisor))
        self.assertEqual(revision.valor_nuevo["aprobada_en"], instante_aprobacion.isoformat())
        resumen = resumen_funcionario(self.funcionario, self.periodo, date(2026, 6, 18))
        self.assertEqual(resumen["ultimo_ingreso"], self.hoy)
        self.assertEqual(resumen["ultima_ejecucion"], ejecucion)
        with self.assertRaisesMessage(ValidationError, "son inmutables"):
            Actividad.objects.filter(pk=actividad.pk).update(fecha=self.hoy)

    def test_configuracion_del_calendario_queda_fija_al_registrar(self):
        from django.urls import reverse
        from laserena.permisos import GRUPO_ADMINISTRADOR, asignar_grupo
        from .models import DiaNoComputable

        asignar_grupo(self.usuario, GRUPO_ADMINISTRADOR)
        self.client.force_login(self.usuario)
        url = reverse("institucional:calendario_periodo", args=[self.periodo.pk])
        datos = {"fecha": "2026-06-19", "tipo": "feriado", "motivo": "Feriado sintético"}
        self.assertRedirects(self.client.post(url, datos), url)
        dia = DiaNoComputable.objects.get()
        self.alta(self.hoy)
        self.assertContains(self.client.post(url, {"quitar": dia.pk}, follow=True), "El calendario ya está en uso")
        self.assertTrue(DiaNoComputable.objects.filter(pk=dia.pk).exists())
