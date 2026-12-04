from concurrent.futures import ThreadPoolExecutor
from datetime import date
from threading import Barrier

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError

from django.db import IntegrityError, connections, transaction
from django.test import SimpleTestCase, TestCase, TransactionTestCase, skipUnlessDBFeature

from institucional.models import Cargo, Delegacion, Funcionario

from .models import Actividad, ItemMedicion, Meta, Periodo, TareaPreparatoria
from .reglas import contar_dias_laborales
from .transacciones import actualizar_actividad, registrar_actividad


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
    def test_alta_y_traslado_compiten_por_el_ultimo_cupo(self):
        hoy = date(2026, 6, 17)
        usuario = get_user_model().objects.create_user(username="cupo-qa")
        funcionario = Funcionario.objects.create(
            usuario=usuario, identificador="cupo-qa", nombre_completo="Cupo sintético",
            cargo=Cargo.objects.create(nombre="QA concurrencia"),
            delegacion=Delegacion.objects.create(nombre="QA", slug="qa-cupo", territorio="QA"),
        )
        periodo = Periodo.objects.create(nombre="QA", fecha_inicio=date(2026, 6, 15), fecha_termino=hoy)
        item = ItemMedicion.objects.create(codigo="QA", nombre="QA")
        datos = {
            "periodo_id": periodo.pk, "item_id": item.pk, "descripcion": "Evento",
            "accion": "Coordinar", "solicitante": "Caso sintético",
        }
        for _ in range(6):
            Actividad.objects.create(funcionario=funcionario, fecha=hoy, **datos)
        anterior = Actividad.objects.create(funcionario=funcionario, fecha=date(2026, 6, 16), **datos)
        inicio = Barrier(2, timeout=10)

        def ocupar_cupo(editar):
            try:
                inicio.wait()
                if editar:
                    actividad = Actividad.objects.get(pk=anterior.pk)
                    actividad.fecha = hoy
                    actualizar_actividad(actividad, usuario, hoy=hoy)
                else:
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
            resultados = list(pool.map(ocupar_cupo, (False, True)))
        self.assertEqual(resultados.count("registrada"), 1)
        self.assertTrue(any("máximo diario" in resultado for resultado in resultados))
        self.assertEqual(Actividad.objects.filter(funcionario=funcionario, fecha=hoy).count(), 7)
