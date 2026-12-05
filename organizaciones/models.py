from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

TERRITORIOS = [
	("ALFALFARES", "Alfalfares"),
	("ANTENA", "La Antena"),
	("AV DEL MAR", "Avenida del Mar"),
	("CENTRO", "Centro"),
	("CIAS", "Las Compañías"),
	("PAMPA", "La Pampa"),
	("RURAL", "Rural"),
	("SIN TERRITORIO", "Sin territorio"),
]


def territorio_por_defecto():
	from institucional.models import Territorio

	territorio, _ = Territorio.objects.get_or_create(
		codigo="SIN TERRITORIO", defaults={"nombre": "Sin territorio"},
	)
	return territorio.pk


def normalizar_territorio(valor, codigos=None):
	texto = " ".join(str(valor or "").upper().split())
	from institucional.models import Territorio

	if codigos is None:
		codigos = set(Territorio.objects.values_list("codigo", flat=True))
	codigos = codigos | {codigo for codigo, _ in TERRITORIOS}
	return texto if texto in codigos else "SIN TERRITORIO"


class OrganizacionComunitaria(models.Model):
	TIPOS = [("junta_vecinos", "Junta de vecinos"), ("funcional", "Organización funcional")]
	ESTADOS = [("sin_verificar", "Sin verificar"), ("verificada", "Verificada"), ("inactiva", "Inactiva")]

	nombre = models.CharField("nombre", max_length=200)
	tipo = models.CharField("tipo", max_length=20, choices=TIPOS, default="funcional")
	domicilio = models.CharField("domicilio legal", max_length=250, blank=True)
	territorio = models.ForeignKey(
		"institucional.Territorio", on_delete=models.PROTECT, related_name="organizaciones",
		verbose_name="territorio o delegación", default=territorio_por_defecto,
	)
	socios_activos = models.PositiveIntegerField("socios activos", null=True, blank=True)
	fecha_constitucion = models.DateField("fecha de constitución", null=True, blank=True)
	numero_registro_pj = models.PositiveIntegerField("N° registro personalidad jurídica", null=True, blank=True)
	fecha_inscripcion = models.DateField("fecha de inscripción en el registro", null=True, blank=True)
	registro_directiva = models.PositiveIntegerField("N° registro de directiva", null=True, blank=True)
	estado = models.CharField("estado", max_length=20, choices=ESTADOS, default="sin_verificar")
	verificada_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="organizaciones_verificadas")
	verificada_en = models.DateTimeField(null=True, blank=True)
	archivo_origen = models.CharField(max_length=120, blank=True)
	fila_origen = models.PositiveIntegerField(null=True, blank=True)
	creada_en = models.DateTimeField(auto_now_add=True)
	actualizada_en = models.DateTimeField(auto_now=True)

	class Meta:
		ordering = ["nombre"]
		verbose_name = "organización comunitaria"
		verbose_name_plural = "organizaciones comunitarias"
		permissions = [("verificar_organizacion", "Puede verificar organizaciones comunitarias")]
		constraints = [
			models.UniqueConstraint(fields=["archivo_origen", "fila_origen"], name="organizacion_fila_origen_unica"),
		]

	def __str__(self):
		return self.nombre

	def get_territorio_display(self):
		return self.territorio.nombre

	def clean(self):
		if self.fecha_constitucion and self.fecha_inscripcion and self.fecha_inscripcion < self.fecha_constitucion:
			raise ValidationError({"fecha_inscripcion": "La inscripción no puede ser anterior a la constitución."})

	def cambiar_estado(self, estado, usuario):
		if estado not in dict(self.ESTADOS):
			raise ValidationError("Estado de verificación no válido.")
		self.estado = estado
		if estado == "sin_verificar":
			self.verificada_por = None
			self.verificada_en = None
		else:
			self.verificada_por = usuario
			self.verificada_en = timezone.now()
		self.save(update_fields=["estado", "verificada_por", "verificada_en", "actualizada_en"])


def vigencias_superpuestas(registros, inicio, termino, pk):
	registros = registros.exclude(pk=pk).filter(models.Q(fecha_termino__isnull=True) | models.Q(fecha_termino__gte=inicio))
	if termino:
		registros = registros.filter(fecha_inicio__lte=termino)
	return registros


class Integrante(models.Model):
	organizacion = models.ForeignKey(OrganizacionComunitaria, on_delete=models.PROTECT, related_name="integrantes")
	referencia = models.CharField("referencia interna", max_length=40)

	class Meta:
		ordering = ["referencia"]
		constraints = [models.UniqueConstraint(fields=["organizacion", "referencia"], name="integrante_ref_unica_org")]

	def clean(self):
		self.referencia = (self.referencia or "").strip().upper()

	def __str__(self):
		return self.referencia


class Membresia(models.Model):
	integrante = models.ForeignKey(Integrante, on_delete=models.PROTECT, related_name="membresias")
	fecha_inicio = models.DateField("inicio de membresía")
	fecha_termino = models.DateField("término de membresía", null=True, blank=True)

	class Meta:
		ordering = ["-fecha_inicio", "pk"]
		constraints = [
			models.CheckConstraint(
				condition=models.Q(fecha_termino__isnull=True) | models.Q(fecha_termino__gte=models.F("fecha_inicio")),
				name="membresia_orden_vigencia",
			),
			models.UniqueConstraint(fields=["integrante", "fecha_inicio"], name="membresia_un_inicio_por_integrante"),
		]

	def clean(self):
		if not self.integrante_id or not self.fecha_inicio:
			return
		if vigencias_superpuestas(self.integrante.membresias.all(), self.fecha_inicio, self.fecha_termino, self.pk).exists():
			raise ValidationError("El integrante ya tiene una membresía que se cruza con esas fechas.")
		if self.pk:
			cargos = self.nombramientos.all()
			if cargos.filter(fecha_inicio__lt=self.fecha_inicio).exists() or (
				self.fecha_termino and cargos.filter(fecha_termino__gt=self.fecha_termino).exists()
			):
				raise ValidationError("La membresía debe cubrir todos sus nombramientos registrados.")

	def __str__(self):
		return f"{self.integrante} · {self.fecha_inicio:%d/%m/%Y}"


class Directiva(models.Model):
	organizacion = models.ForeignKey(OrganizacionComunitaria, on_delete=models.PROTECT, related_name="directivas")
	numero_registro = models.PositiveIntegerField("número de registro")
	fecha_inicio = models.DateField("inicio de vigencia", null=True, blank=True)
	fecha_termino = models.DateField("término de vigencia", null=True, blank=True)

	class Meta:
		ordering = ["-fecha_inicio", "numero_registro"]
		constraints = [
			models.UniqueConstraint(fields=["organizacion", "numero_registro"], name="directiva_registro_unico_org"),
			models.CheckConstraint(
				condition=models.Q(fecha_inicio__isnull=True, fecha_termino__isnull=True) | (
					models.Q(fecha_inicio__isnull=False, fecha_termino__isnull=False) & models.Q(fecha_termino__gte=models.F("fecha_inicio"))
				),
				name="directiva_orden_vigencia",
			),
		]

	def clean(self):
		if bool(self.fecha_inicio) != bool(self.fecha_termino):
			raise ValidationError("Informa ambas fechas de vigencia o conserva la directiva sin vigencia documentada.")
		if not self.organizacion_id:
			return
		if self.fecha_inicio and vigencias_superpuestas(
			self.organizacion.directivas.filter(fecha_inicio__isnull=False), self.fecha_inicio, self.fecha_termino, self.pk,
		).exists():
			raise ValidationError("Hay otra directiva con una vigencia que se cruza con esas fechas.")
		if self.pk and self.nombramientos.exists() and (
			not self.fecha_inicio
			or self.nombramientos.filter(
				models.Q(fecha_inicio__lt=self.fecha_inicio) | models.Q(fecha_termino__gt=self.fecha_termino)
			).exists()
		):
			raise ValidationError("La vigencia debe cubrir los nombramientos registrados.")

	def __str__(self):
		return f"Registro {self.numero_registro}"


class CargoDirectivo(models.Model):
	nombre = models.CharField(max_length=80, unique=True)

	class Meta:
		ordering = ["nombre"]

	def clean(self):
		self.nombre = (self.nombre or "").strip()

	def __str__(self):
		return self.nombre


class NombramientoDirectivo(models.Model):
	directiva = models.ForeignKey(Directiva, on_delete=models.PROTECT, related_name="nombramientos")
	membresia = models.ForeignKey(Membresia, on_delete=models.PROTECT, related_name="nombramientos")
	cargo = models.ForeignKey(CargoDirectivo, on_delete=models.PROTECT, related_name="nombramientos")
	fecha_inicio = models.DateField("inicio del nombramiento")
	fecha_termino = models.DateField("término del nombramiento")

	class Meta:
		ordering = ["-fecha_inicio", "pk"]
		constraints = [
			models.CheckConstraint(
				condition=models.Q(fecha_termino__gte=models.F("fecha_inicio")), name="nombramiento_orden_vigencia",
			),
			models.UniqueConstraint(
				fields=["directiva", "cargo", "fecha_inicio"], name="nombramiento_un_inicio_por_cargo",
			),
		]

	def clean(self):
		if not all((self.directiva_id, self.membresia_id, self.cargo_id, self.fecha_inicio, self.fecha_termino)):
			return
		if self.directiva.organizacion_id != self.membresia.integrante.organizacion_id:
			raise ValidationError({"membresia": "La membresía debe pertenecer a la organización de la directiva."})
		if not self.directiva.fecha_inicio or not (
			self.directiva.fecha_inicio <= self.fecha_inicio <= self.fecha_termino <= self.directiva.fecha_termino
		):
			raise ValidationError("El nombramiento debe quedar dentro de la vigencia documentada de la directiva.")
		if self.fecha_inicio < self.membresia.fecha_inicio or (
			self.membresia.fecha_termino and self.fecha_termino > self.membresia.fecha_termino
		):
			raise ValidationError("El nombramiento debe quedar dentro de la vigencia de la membresía.")
		if vigencias_superpuestas(
			self.directiva.nombramientos.filter(cargo=self.cargo), self.fecha_inicio, self.fecha_termino, self.pk,
		).exists():
			raise ValidationError({"cargo": "El cargo ya tiene una persona nombrada para esas fechas."})


def conservar_registro_declarado(organizacion):
	if organizacion.registro_directiva is not None:
		Directiva.objects.get_or_create(
			organizacion=organizacion, numero_registro=organizacion.registro_directiva,
		)
