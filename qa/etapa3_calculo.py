"""Vectores independientes del catálogo transcrito; requieren cotejo con la planilla fuente."""
from datetime import date
from decimal import Decimal

from django.test import SimpleTestCase

from servicios.models import ItemMedicion, Meta, Periodo


class VectoresTest(SimpleTestCase):
    def setUp(self):
        self.periodo = Periodo(fecha_inicio=date(2026, 6, 15), fecha_termino=date(2026, 6, 19))
        self.periodo.fechas_no_computables = frozenset()

    def test_vectores_por_tipo(self):
        # Tipo, objetivo, avance ya agregado, cumplimiento esperado en puntos.
        casos = [
            ("conteo", "90", 45, 50), ("conteo", "1", 3, 120),
            ("tasa_tubo", "80", 75, 93.75), ("tasa_tubo", "80", 0, 0),
            ("tasa_tubo", "80", 100, 120), ("emergencia", "1", 0, 0),
            ("emergencia", "1", 2, 100), ("emergencia", "0.8", 0, 20),
            ("sin_puntaje", "1", 12, 0),
        ]
        for tipo, objetivo, avance, esperado in casos:
            with self.subTest(tipo=tipo, objetivo=objetivo, avance=avance):
                meta = Meta(periodo=self.periodo, item=ItemMedicion(tipo_medicion=tipo), objetivo=Decimal(objetivo))
                self.assertAlmostEqual(meta.calcular_cumplimiento(avance), esperado)

    def test_umbrales_miercoles(self):
        fecha = date(2026, 6, 17)
        self.assertEqual(self.periodo.avance_esperado(fecha), 60)
        for obtenido, esperado in ((35.99, "rojo"), (36, "ambar"), (59.99, "ambar"), (60, "verde")):
            with self.subTest(obtenido=obtenido):
                self.assertEqual(self.periodo.semaforo(obtenido, fecha), esperado)
