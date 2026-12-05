from django.db import IntegrityError, transaction
from django.test import TestCase

from laserena.rut import digito_verificador

from .models import Delegacion, Territorio, Vecino


class VecinoRutTest(TestCase):
	def test_rut_canonico_unico_por_delegacion_y_vacios_multiples(self):
		zona = Territorio.desde_texto("Sector sintético")
		centro = Delegacion.objects.create(nombre="QA Centro", slug="qa-centro", territorio=zona)
		norte = Delegacion.objects.create(nombre="QA Norte", slug="qa-norte", territorio=zona)
		cuerpo = "87654321"
		digito = digito_verificador(cuerpo)
		rut = f"{cuerpo}-{digito}"
		for i in range(2):
			self.assertIsNone(Vecino.objects.create(delegacion=centro, nombre=f"Ficha QA {i}", rut="").rut)
		vecino = Vecino.objects.create(delegacion=centro, nombre="Ficha QA RUT", rut=f"87.654.321-{digito}")
		self.assertEqual(vecino.rut, rut)
		with self.assertRaises(IntegrityError), transaction.atomic():
			Vecino.objects.bulk_create([Vecino(delegacion=centro, nombre="Duplicado QA", rut=rut)])
		Vecino.objects.create(delegacion=norte, nombre="Otra delegación QA", rut=rut)
