from datetime import date

from django.core.exceptions import ValidationError
from django.test import TestCase

from .models import CargoDirectivo, Directiva, Integrante, Membresia, NombramientoDirectivo, OrganizacionComunitaria


class GobernanzaTest(TestCase):
	def setUp(self):
		self.organizacion = OrganizacionComunitaria.objects.create(nombre="Organización sintética")
		self.otro = OrganizacionComunitaria.objects.create(nombre="Otra organización sintética")
		self.inicio = date(2026, 1, 1)
		self.termino = date(2026, 12, 31)
		self.directiva = Directiva.objects.create(
			organizacion=self.organizacion, numero_registro=10, fecha_inicio=self.inicio, fecha_termino=self.termino,
		)
		self.cargo = CargoDirectivo.objects.get(nombre="Secretaría")

	def membresia(self, organizacion, referencia):
		integrante = Integrante.objects.create(organizacion=organizacion, referencia=referencia)
		return Membresia.objects.create(integrante=integrante, fecha_inicio=self.inicio)

	def test_nombramiento_requiere_membresia_de_organizacion_y_vigencia(self):
		nombramiento = NombramientoDirectivo(
			directiva=self.directiva, cargo=self.cargo, membresia=self.membresia(self.otro, "QA-1"),
			fecha_inicio=self.inicio, fecha_termino=self.termino,
		)
		with self.assertRaisesMessage(ValidationError, "debe pertenecer a la organización"):
			nombramiento.full_clean()
		nombramiento.membresia = self.membresia(self.organizacion, "QA-2")
		nombramiento.fecha_termino = date(2027, 1, 1)
		with self.assertRaisesMessage(ValidationError, "vigencia documentada"):
			nombramiento.full_clean()
		nombramiento.fecha_termino = self.termino
		nombramiento.full_clean()
		nombramiento.save()
		nombramiento.membresia.fecha_termino = date(2026, 1, 31)
		with self.assertRaisesMessage(ValidationError, "debe cubrir todos"):
			nombramiento.membresia.full_clean()
		segunda = NombramientoDirectivo(
			directiva=self.directiva, cargo=self.cargo, membresia=self.membresia(self.organizacion, "QA-3"),
			fecha_inicio=date(2026, 2, 1), fecha_termino=self.termino,
		)
		with self.assertRaisesMessage(ValidationError, "ya tiene una persona nombrada"):
			segunda.full_clean()

	def test_directiva_legacy_no_inventa_miembros_ni_vigencia(self):
		from .models import conservar_registro_declarado

		self.organizacion.registro_directiva = 20
		self.organizacion.save(update_fields=["registro_directiva"])
		conservar_registro_declarado(self.organizacion)
		directiva = self.organizacion.directivas.get(numero_registro=20)
		self.assertIsNone(directiva.fecha_inicio)
		self.assertIsNone(directiva.fecha_termino)
		self.assertFalse(self.organizacion.integrantes.exists())
		self.assertFalse(directiva.nombramientos.exists())
