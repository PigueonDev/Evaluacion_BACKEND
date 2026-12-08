import re
import uuid
from datetime import datetime
from decimal import Decimal, ROUND_HALF_EVEN

from django.db import models, router, transaction
from django.db.models import Count, Q
from django.db.models.functions import Trim
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.utils.functional import cached_property


from .reglas import contar_dias_laborales


TOPE_ITEM = 120
User = get_user_model()

EXTENSIONES_EVIDENCIA = ["jpg", "jpeg", "png", "webp"]
FORMATOS_IMAGEN_EVIDENCIA = {"jpg": "JPEG", "jpeg": "JPEG", "png": "PNG", "webp": "WEBP"}
TAMANO_MAXIMO_EVIDENCIA = 5 * 1024 * 1024
MOTIVO_RECHAZO_MAX = 280
TELEFONO_ACTIVIDAD = re.compile(r"^\+?[0-9][0-9\s-]{7,18}$")
CODIGO_VERIFICADOR = re.compile(r"^[A-Z0-9]{2,10}-\d{4}-\d{3,}$")
MAXIMO_GESTIONES_POR_CASO = 3
DIAS_COMPROMISO_PROXIMO = 7
TRANSICIONES_COMPROMISO = {
	"ingresado": {"pendiente"},
	"pendiente": {"proceso"},
	"proceso": {"realizado"},
	"realizado": set(),
}


def validar_tamano_evidencia(archivo):
	if archivo.size > TAMANO_MAXIMO_EVIDENCIA:
		raise ValidationError("La evidencia no puede superar los 5 MB.")


def validar_imagen_evidencia(archivo):
	"""Captura de pantalla: solo PNG, JPG o WebP, y que el contenido sea esa imagen."""
	validar_tamano_evidencia(archivo)
	from PIL import Image, UnidentifiedImageError

	try:
		if hasattr(archivo, "seek"):
			archivo.seek(0)
		with Image.open(archivo, formats=list(set(FORMATOS_IMAGEN_EVIDENCIA.values()))) as imagen:
			formato = imagen.format
			if Image.MAX_IMAGE_PIXELS and imagen.width * imagen.height > Image.MAX_IMAGE_PIXELS:
				raise ValidationError("La imagen tiene demasiados píxeles.")
			imagen.verify()
		archivo.seek(0)
		with Image.open(archivo, formats=[formato]) as imagen:
			imagen.load()
	except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
		raise ValidationError("El archivo no es una imagen PNG, JPG o WebP válida.")
	finally:
		if hasattr(archivo, "seek"):
			archivo.seek(0)
	extension = archivo.name.rsplit(".", 1)[-1].lower()
	if FORMATOS_IMAGEN_EVIDENCIA.get(extension) != formato:
		raise ValidationError("La extensión no coincide con el formato de la imagen.")


class Servicio(models.Model):
	slug = models.SlugField(max_length=120, unique=True)
	nombre = models.CharField(max_length=160)
	categoria = models.CharField("categoría", max_length=80)
	unidad = models.CharField(max_length=160)
	descripcion = models.TextField("descripción")
	activo = models.BooleanField(default=True)

	class Meta:
		verbose_name = "servicio"
		verbose_name_plural = "servicios"
		ordering = ["nombre"]

	def __str__(self):
		return self.nombre


class ItemMedicion(models.Model):
	TIPOS_MEDICION = [
		("conteo", "Conteo de actividades aprobadas"),
		("tasa_tubo", "Porcentaje de ingresos al tubo realizados"),
		("emergencia", "Emergencia: cumple si atendió al menos una"),
		("sin_puntaje", "Otra gestión: se registra, no puntúa"),
	]
	codigo = models.CharField("código", max_length=30, unique=True)
	nombre = models.CharField(max_length=160)
	descripcion = models.TextField("descripción", blank=True)
	unidad = models.CharField(max_length=40, default="cantidad")
	tipo_medicion = models.CharField("tipo de medición", max_length=20, choices=TIPOS_MEDICION, default="conteo")
	activo = models.BooleanField(default=True)

	class Meta:
		verbose_name = "ítem de medición"
		verbose_name_plural = "ítems de medición"
		ordering = ["codigo"]

	def __str__(self):
		return f"{self.codigo} - {self.nombre}"


class Periodo(models.Model):
	ESTADOS = [("abierto", "Abierto"), ("cerrado", "Cerrado")]
	nombre = models.CharField(max_length=120, unique=True)
	fecha_inicio = models.DateField("fecha de inicio")
	fecha_termino = models.DateField("fecha de término")
	estado = models.CharField(max_length=20, choices=ESTADOS, default="abierto")
	tope_cumplimiento = models.DecimalField("tope de cumplimiento", max_digits=5, decimal_places=2, default=150)
	tope_item = models.DecimalField("tope por ítem", max_digits=5, decimal_places=2, default=TOPE_ITEM)
	umbral_colectivo = models.DecimalField("umbral colectivo", max_digits=5, decimal_places=2, default=80)
	umbral_ambar = models.DecimalField("umbral naranjo", max_digits=5, decimal_places=2, default=60)
	bono_felicitacion = models.DecimalField("puntos por felicitación", max_digits=5, decimal_places=2, default=10)
	maximo_felicitaciones = models.PositiveSmallIntegerField("felicitaciones que suman como máximo", default=3)
	descuento_reclamo = models.DecimalField("puntos que descuenta cada reclamo", max_digits=5, decimal_places=2, default=20)

	class Meta:
		verbose_name = "período"
		verbose_name_plural = "períodos"
		ordering = ["-fecha_inicio"]

	def clean(self):
		if self.fecha_inicio and self.fecha_termino:
			if self.fecha_termino < self.fecha_inicio:
				raise ValidationError("La fecha de término no puede ser anterior al inicio.")
			if not self.dias_totales:
				raise ValidationError("El período debe incluir al menos un día laboral.")

	@property
	def dias_totales(self):
		return self.contar_dias_laborales(self.fecha_inicio, self.fecha_termino)

	def dias_transcurridos(self, fecha=None):
		fecha = fecha or timezone.localdate()
		return self.contar_dias_laborales(self.fecha_inicio, min(fecha, self.fecha_termino))

	@cached_property
	def fechas_no_computables(self):
		if self.pk is None:
			return frozenset()
		return frozenset(dia.fecha for dia in self.dias_no_computables.all())

	def contar_dias_laborales(self, desde, hasta):
		return contar_dias_laborales(desde, hasta, self.fechas_no_computables)

	@property
	def calendario_editable(self):
		return self.estado == "abierto" and not self.actividades.exists() and not self.ausencias.exists()

	def avance_esperado(self, fecha=None):
		"""Porcentaje del período transcurrido: el «objetivo al día de hoy» de la hoja SEMAFORO."""
		return float(self.avance_esperado_decimal(fecha))

	def avance_esperado_decimal(self, fecha=None):
		total = self.dias_totales
		return Decimal(self.dias_transcurridos(fecha) * 100) / total if total else Decimal(0)

	def semaforo(self, cumplimiento, fecha=None):
		cumplimiento = Decimal(str(cumplimiento))
		dias, total = self.dias_transcurridos(fecha), self.dias_totales
		esperado = Decimal(dias * 100) / total if total else Decimal(0)
		umbral = dias * Decimal(str(self.umbral_ambar)) / total if total else Decimal(0)
		if cumplimiento >= esperado:
			return "verde"
		if cumplimiento >= umbral:
			return "ambar"
		return "rojo"

	def anterior(self):
		return Periodo.objects.filter(fecha_termino__lt=self.fecha_inicio).order_by("-fecha_termino").first()

	def __str__(self):
		return self.nombre


class DiaNoComputable(models.Model):
	TIPOS = [("feriado", "Feriado"), ("jornada_excluida", "Jornada no computable")]
	periodo = models.ForeignKey(Periodo, on_delete=models.PROTECT, related_name="dias_no_computables")
	fecha = models.DateField()
	tipo = models.CharField(max_length=20, choices=TIPOS)
	motivo = models.CharField(max_length=160)

	class Meta:
		ordering = ["fecha"]
		constraints = [models.UniqueConstraint(fields=["periodo", "fecha"], name="dia_no_comp_unico_periodo")]

	def clean(self):
		if self.periodo_id and self.fecha:
			if not self.periodo.fecha_inicio <= self.fecha <= self.periodo.fecha_termino:
				raise ValidationError({"fecha": "La fecha debe pertenecer a este período."})
			excluidas = self.periodo.fechas_no_computables | {self.fecha}
			if not contar_dias_laborales(self.periodo.fecha_inicio, self.periodo.fecha_termino, excluidas):
				raise ValidationError({"fecha": "El período debe conservar al menos un día laboral."})


class Meta(models.Model):
	periodo = models.ForeignKey(Periodo, on_delete=models.PROTECT, related_name="metas", verbose_name="período")
	item = models.ForeignKey(ItemMedicion, on_delete=models.PROTECT, related_name="metas", verbose_name="ítem de medición")
	cargo = models.ForeignKey("institucional.Cargo", on_delete=models.PROTECT, null=True, blank=True, related_name="metas")
	funcionario = models.ForeignKey("institucional.Funcionario", on_delete=models.PROTECT, null=True, blank=True, related_name="metas")
	objetivo = models.DecimalField(max_digits=10, decimal_places=2)
	objetivo_base_ausencia = models.DecimalField(max_digits=18, decimal_places=6, null=True, blank=True, editable=False)
	ponderador = models.DecimalField(max_digits=5, decimal_places=2)
	version = models.PositiveIntegerField("versión", default=1)

	class Meta:
		verbose_name = "meta"
		verbose_name_plural = "metas"
		constraints = [
			models.CheckConstraint(check=(
				Q(cargo__isnull=False, funcionario__isnull=True) | Q(cargo__isnull=True, funcionario__isnull=False)
			), name="meta_responsable_exclusivo"),
			models.CheckConstraint(check=Q(objetivo__gt=0), name="meta_objetivo_positivo"),
			models.CheckConstraint(check=Q(ponderador__gte=0, ponderador__lte=100), name="meta_ponderador_rango"),
			models.UniqueConstraint(fields=["periodo", "item", "cargo"], name="meta_unica_cargo_item_periodo"),
			models.UniqueConstraint(fields=["periodo", "item", "funcionario"], name="meta_unica_func_item_periodo"),
		]

	def save(self, *, force_insert=False, force_update=False, using=None, update_fields=None):
		"""Versiona objetivo y ponderador dentro de la misma transacción que la meta."""
		using = using or router.db_for_write(type(self), instance=self)
		metas = type(self).objects.using(using)
		with transaction.atomic(using=using):
			anterior = metas.select_for_update().filter(pk=self.pk).first() if self.pk else None
			cambios = {"objetivo", "ponderador"} if update_fields is None else set(update_fields)
			if anterior is not None:
				objetivo = self.objetivo if "objetivo" in cambios else anterior.objetivo
				ponderador = self.ponderador if "ponderador" in cambios else anterior.ponderador
				version_manual = (update_fields is not None and "version" in cambios and self.version > anterior.version)
				nueva_version = version_manual or (objetivo, ponderador) != (anterior.objetivo, anterior.ponderador)
				self.version = anterior.version + int(nueva_version)
				if update_fields is not None and nueva_version:
					update_fields = cambios | {"version"}
			super().save(force_insert=force_insert, force_update=force_update, using=using, update_fields=update_fields)
			if anterior is None or nueva_version:
				actual = metas.get(pk=self.pk)
				VersionMeta.objects.using(using).create(
					meta=actual, version=actual.version, objetivo=actual.objetivo, ponderador=actual.ponderador,
				)

	def clean(self):
		if self.objetivo is not None and self.objetivo <= 0:
			raise ValidationError({"objetivo": "La meta debe ser mayor que cero."})
		if bool(self.cargo_id) == bool(self.funcionario_id):
			raise ValidationError("La meta debe asociarse a un solo cargo o funcionario.")

	def __str__(self):
		return f"{self.item} - {self.periodo}"

	def _filtrar_responsable(self, queryset, campo):
		if self.funcionario_id:
			return queryset.filter(**{campo: self.funcionario})
		if self.cargo_id:
			return queryset.filter(**{f"{campo}__cargo": self.cargo})
		return queryset.none()

	@staticmethod
	def compromisos_computables(periodo):
		compromisos = Compromiso.objects.filter(
			activo=True, fecha_comprometida__range=(periodo.fecha_inicio, periodo.fecha_termino),
		)
		# Las solicitudes cuyo responsable es el delegado no entran a la tasa del tubo.
		return compromisos.exclude(responsable__cargo__nombre__iexact="Delegado")

	def compromisos_del_periodo(self):
		return self._filtrar_responsable(self.compromisos_computables(self.periodo), "responsable")

	@staticmethod
	def tasa_tubo(total, realizados):
		if not total:
			return Decimal(0)
		return (Decimal(realizados * 100) / total).quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)

	@property
	def avance_aprobado(self):
		"""Avance en la unidad del ítem: actividades aprobadas o, en «tasa_tubo», % de ingresos al tubo realizados."""
		if self.item.tipo_medicion == "tasa_tubo":
			compromisos = self.compromisos_del_periodo()
			conteos = compromisos.aggregate(total=Count("pk"), realizados=Count("pk", filter=Q(estado="realizado")))
			return self.tasa_tubo(conteos["total"], conteos["realizados"])
		actividades = Actividad.objects.puntuables().filter(periodo=self.periodo, item=self.item)
		return self._filtrar_responsable(actividades, "funcionario").count()

	@property
	def cumplimiento(self):
		return self.calcular_cumplimiento()

	def calcular_cumplimiento(self, avance=None):
		return float(self.cumplimiento_decimal(avance))

	def cumplimiento_decimal(self, avance=None):
		tipo = self.item.tipo_medicion
		if tipo == "sin_puntaje":
			return Decimal(0)
		avance = Decimal(str(self.avance_aprobado if avance is None else avance))
		tope = min(Decimal(TOPE_ITEM), max(Decimal(0), Decimal(str(self.periodo.tope_item))))
		objetivo = Decimal(str(self.objetivo))
		if tipo == "emergencia":
			if avance:
				return min(Decimal(100), tope)
			# Una ausencia reduce el objetivo y cubre la fracción no exigida.
			return min(tope, max(Decimal(0), (1 - objetivo) * 100))
		return min(avance * 100 / objetivo, tope)

	@property
	def resultado_ponderado(self):
		return float(Decimal(str(self.ponderador)) * self.cumplimiento_decimal() / 100)

	def semaforo(self, fecha=None):
		return self.periodo.semaforo(self.cumplimiento_decimal(), fecha)


CAMPOS_TEMPORALES_INMUTABLES = ("fecha", "periodo_id", "creada_en", "motivo_ingreso_tardio")


class VersionMeta(models.Model):
	meta = models.ForeignKey(Meta, on_delete=models.PROTECT, related_name="versiones")
	version = models.PositiveIntegerField()
	objetivo = models.DecimalField(max_digits=10, decimal_places=2)
	ponderador = models.DecimalField(max_digits=5, decimal_places=2)
	registrada_en = models.DateTimeField(auto_now_add=True)

	class Meta:
		verbose_name = "versión de meta"
		verbose_name_plural = "versiones de meta"
		default_permissions = ("view",)
		ordering = ["meta_id", "version"]
		constraints = [models.UniqueConstraint(fields=["meta", "version"], name="version_meta_unica")]


class ActividadQuerySet(models.QuerySet):
	def update(self, **kwargs):
		if kwargs.keys() & {*CAMPOS_TEMPORALES_INMUTABLES, "periodo"}:
			raise ValidationError("Las fechas y el período de una actividad registrada son inmutables.")
		return super().update(**kwargs)

	def puntuables(self):
		"""Aprobado, con tareas hechas, nombre y teléfono, y cuyo funcionario no es el delegado.

		Sin nombre o sin teléfono no hay puntaje. Las actividades del cargo Delegado no contabilizan.
		"""
		return (
			self.filter(estado="validada")
			.exclude(tareas__realizada=False)
			.exclude(funcionario__cargo__nombre__iexact="Delegado")
			.alias(solicitante_limpio=Trim("solicitante"), telefono_limpio=Trim("telefono"))
			.exclude(Q(solicitante_limpio="") | Q(telefono_limpio=""))
		)


class Actividad(models.Model):
	ESTADOS = [
		("pendiente", "Pendiente"),
		("validada", "Aprobada"),
		("rechazada", "Rechazada"),
		("antecedentes", "Solicitud de más antecedentes"),
		("anulada", "Anulada"),
	]
	codigo_evidencia = models.UUIDField("código de evidencia", default=uuid.uuid4, unique=True, editable=False)
	funcionario = models.ForeignKey("institucional.Funcionario", on_delete=models.PROTECT, related_name="actividades")
	periodo = models.ForeignKey(Periodo, on_delete=models.PROTECT, related_name="actividades", verbose_name="período")
	item = models.ForeignKey(ItemMedicion, on_delete=models.PROTECT, related_name="actividades", verbose_name="ítem de medición")
	servicio = models.ForeignKey(Servicio, on_delete=models.PROTECT, null=True, blank=True, related_name="actividades")
	compromiso = models.ForeignKey("Compromiso", on_delete=models.SET_NULL, null=True, blank=True, related_name="actividades")
	codigo_verificador = models.CharField("código verificador", max_length=30, unique=True, null=True, blank=True, editable=False)
	fecha = models.DateField("fecha de ejecución", default=timezone.localdate)
	motivo_ingreso_tardio = models.CharField(max_length=250, blank=True)
	descripcion = models.TextField("descripción")
	accion = models.TextField("acción")
	contacto = models.CharField(max_length=160, blank=True)
	telefono = models.CharField("teléfono", max_length=30, blank=True)
	solicitante = models.CharField(
		"solicitante",
		max_length=160,
		blank=True,
		help_text="Nombre de quien solicita. Si hay un ingreso al tubo, es el mismo nombre.",
	)
	derivado_a = models.ForeignKey("institucional.UnidadMunicipal", on_delete=models.SET_NULL, null=True, blank=True, related_name="actividades_derivadas", verbose_name="derivado a")
	estado = models.CharField(max_length=20, choices=ESTADOS, default="pendiente")
	creada_en = models.DateTimeField("registrada el", auto_now_add=True)
	revisada_por = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="actividades_revisadas", verbose_name="revisada por")
	revisada_en = models.DateTimeField("revisada el", null=True, blank=True)
	observacion_revision = models.TextField("observación de la revisión", blank=True)

	objects = ActividadQuerySet.as_manager()

	class Meta:
		verbose_name = "actividad"
		verbose_name_plural = "actividades"
		ordering = ["-fecha", "-creada_en"]
		permissions = [("aprobar_actividad", "Puede aprobar o rechazar actividades")]
		indexes = [
			models.Index(fields=["funcionario", "fecha"], name="actividad_func_fecha_idx"),
			models.Index(fields=["periodo", "item", "estado"], name="actividad_periodo_item_idx"),
		]

	@property
	def aprobada_en(self):
		return self.revisada_en if self.estado == "validada" else None

	@property
	def total_tareas(self):
		return self.tareas.count()

	@property
	def tareas_realizadas(self):
		return self.tareas.filter(realizada=True).count()

	@property
	def tareas_completas(self):
		return all(tarea.realizada for tarea in self.tareas.all()) if "tareas" in getattr(
			self, "_prefetched_objects_cache", {}
		) else not self.tareas.filter(realizada=False).exists()

	@cached_property
	def motivos_sin_puntaje(self):
		motivos = []
		if self.estado != "validada":
			motivos.append(f"Estado: {self.get_estado_display()}.")
		if not self.tareas_completas:
			motivos.append("Hay tareas preparatorias pendientes.")
		if self.item.tipo_medicion == "sin_puntaje":
			motivos.append("El ítem se registra sin puntaje.")
		elif self.item.tipo_medicion == "tasa_tubo":
			motivos.append("El ítem se mide por compromisos del Tubo.")
		if self.funcionario.cargo.nombre.casefold() == "delegado":
			motivos.append("La regla vigente excluye actividades del cargo Delegado.")
		if not self.solicitante.strip(" "):
			motivos.append("Falta el nombre del solicitante.")
		if not self.telefono.strip(" "):
			motivos.append("Falta el teléfono del solicitante.")
		if not motivos and not Meta.objects.filter(periodo_id=self.periodo_id, item_id=self.item_id).filter(
			Q(funcionario_id=self.funcionario_id) | Q(funcionario__isnull=True, cargo_id=self.funcionario.cargo_id)
		).exists():
			motivos.append("No hay una meta para este ítem, cargo o funcionario en el período.")
		return motivos

	@property
	def puntua(self):
		return not self.motivos_sin_puntaje

	def clean(self):
		errores = {}
		if not (self.descripcion or "").strip():
			errores["descripcion"] = "Indica la actividad o el problema."
		if not (self.accion or "").strip():
			errores["accion"] = "Indica la acción realizada."
		telefono = (self.telefono or "").strip()
		self.telefono = telefono
		if telefono and not TELEFONO_ACTIVIDAD.match(telefono):
			errores["telefono"] = "El teléfono debe contener entre 8 y 15 dígitos."
		fecha = self.fecha.date() if isinstance(self.fecha, datetime) else self.fecha
		if self.periodo_id:
			if self.periodo.estado != "abierto":
				errores["periodo"] = "Solo se puede registrar en un período abierto."
			elif fecha and (fecha < self.periodo.fecha_inicio or fecha > self.periodo.fecha_termino):
				errores["fecha"] = "La fecha debe estar dentro del período seleccionado."
		if self.item_id and not self.item.activo:
			errores["item"] = "El ítem de medición no está vigente."
		if self.compromiso_id and self.funcionario_id and self.compromiso.delegacion_id != self.funcionario.delegacion_id:
			errores["compromiso"] = "El compromiso debe pertenecer a la misma delegación."
		elif self.compromiso_id and not self.compromiso.abierto:
			if not self.pk or not Actividad.objects.filter(pk=self.pk, compromiso_id=self.compromiso_id).exists():
				errores["compromiso"] = "Selecciona un compromiso abierto y activo."
		nombre = (self.solicitante or "").strip()
		if self.compromiso_id:
			del_tubo = (self.compromiso.solicitante or "").strip()
			if not nombre:
				nombre = del_tubo
			elif nombre.casefold() != del_tubo.casefold():
				errores["solicitante"] = f"Debe coincidir con el solicitante del ingreso al tubo ({del_tubo})."
		if self.pk and nombre:
			gestion = Gestion.objects.filter(actividad_id=self.pk).select_related("caso").first()
			if gestion is not None:
				del_caso = (gestion.caso.solicitante or "").strip()
				if del_caso and nombre.casefold() != del_caso.casefold():
					errores["solicitante"] = f"Debe coincidir con el solicitante del caso ({del_caso})."
		if not nombre:
			errores["solicitante"] = "Indica el nombre del solicitante."
		else:
			self.solicitante = nombre
		if errores:
			raise ValidationError(errores)

	def save(self, *args, **kwargs):
		if self.pk:
			anterior = Actividad.objects.filter(pk=self.pk).values("codigo_evidencia", *CAMPOS_TEMPORALES_INMUTABLES).first()
			if anterior:
				if self.codigo_evidencia != anterior["codigo_evidencia"]:
					raise ValidationError("El código de evidencia es inmutable y no se reutiliza.")
				if any(getattr(self, campo) != anterior[campo] for campo in CAMPOS_TEMPORALES_INMUTABLES):
					raise ValidationError("Las fechas, el período y la justificación de ingreso de una actividad registrada son inmutables.")
		if not self.codigo_verificador and self.funcionario_id and self.periodo_id:
			self.codigo_verificador = self._siguiente_codigo_verificador()
		super().save(*args, **kwargs)
		if self.pk and self.solicitante:
			Caso.objects.filter(gestiones__actividad_id=self.pk, solicitante="").update(solicitante=self.solicitante)
			from .personas import recordar_persona

			recordar_persona(self.funcionario.delegacion, self.solicitante, "", self.telefono)

	@classmethod
	def asignar_codigos_pendientes(cls):
		"""Da código verificador a las actividades anteriores a la matriz cuyo funcionario ya tiene sigla."""
		asignados = 0
		for actividad in cls.objects.filter(codigo_verificador__isnull=True).select_related("funcionario__cargo").order_by("fecha", "pk"):
			codigo = actividad._siguiente_codigo_verificador()
			if codigo:
				actividad.codigo_verificador = codigo
				actividad.save(update_fields=["codigo_verificador"])
				asignados += 1
		return asignados

	def _siguiente_codigo_verificador(self):
		"""Código de la matriz: área + mes + día + correlativo del área en el período (COM1-1006-004)."""
		prefijo = self.funcionario.prefijo_codigo
		if not prefijo:
			return None
		fecha = self.fecha.date() if isinstance(self.fecha, datetime) else self.fecha
		usados = Actividad.objects.filter(periodo_id=self.periodo_id, codigo_verificador__startswith=f"{prefijo}-").count()
		correlativo = usados + 1
		while True:
			codigo = f"{prefijo}-{fecha:%m%d}-{correlativo:03d}"
			if not Actividad.objects.filter(codigo_verificador=codigo).exists():
				return codigo
			correlativo += 1

	def __str__(self):
		return f"{self.codigo_verificador or self.codigo_evidencia} - {self.funcionario.nombre_completo}"


class TareaPreparatoria(models.Model):
	"""Tarea escrita por quien registra la actividad. Nunca suma al cumplimiento por sí sola.

	No hay catálogo ni desplegable: el texto es la tarea (por ejemplo «Gestión de sillas»).
	El campo tipo queda fijo en «otra» para las filas antiguas; no se elige.
	"""

	TIPOS = [("otra", "Otra gestión")]
	actividad = models.ForeignKey(Actividad, on_delete=models.CASCADE, related_name="tareas")
	tipo = models.CharField(
		"tipo de gestión",
		max_length=20,
		choices=TIPOS,
		default="otra",
		error_messages={"invalid_choice": "La única opción es «Otra gestión». Escribe el nombre de la tarea en el texto."},
	)
	descripcion = models.CharField(
		"gestión",
		max_length=280,
		error_messages={"blank": "Escribe la gestión, por ejemplo «Gestión de sillas»."},
	)
	realizada = models.BooleanField(default=False)
	realizada_en = models.DateTimeField(null=True, blank=True)

	class Meta:
		ordering = ["pk"]
		verbose_name = "tarea preparatoria"
		verbose_name_plural = "tareas preparatorias"

	def clean(self):
		self.descripcion = (self.descripcion or "").strip()
		if not self.descripcion:
			raise ValidationError({"descripcion": "Escribe la gestión, por ejemplo «Gestión de sillas»."})

	def __str__(self):
		return self.descripcion or self.get_tipo_display()


TIPOS_ATENCION_SOCIAL = [
	("informes_sociales", "Informes sociales"),
	("gestion_subsidios", "Gestión de subsidios"),
	("derivaciones", "Derivaciones"),
	("otras_gestiones", "Otras gestiones sociales"),
	("entrega_emergencia", "Entrega de emergencia"),
]
SUBATENCIONES_SOCIALES = [
	("informe_aporte_economico", "Informe aporte económico"),
	("informe_aporte_material", "Informe aporte material"),
	("informe_institucion", "Informe institución"),
	("ips", "IPS"),
	("pgu", "PGU"),
	("suf", "SUF"),
	("sap", "SAP"),
	("derivacion", "Derivación a otra unidad"),
	("orientacion_social", "Orientación social"),
	("exencion_aseo", "Exención pago aseo domiciliario"),
	("emergencia", "Emergencia"),
	("otros", "Otros"),
]
SUBATENCIONES_POR_TIPO = {
	"informes_sociales": ("informe_aporte_economico", "informe_aporte_material", "informe_institucion"),
	"gestion_subsidios": ("ips", "pgu", "suf", "sap"),
	"derivaciones": ("derivacion",),
	"otras_gestiones": ("orientacion_social", "exencion_aseo", "otros"),
	"entrega_emergencia": ("emergencia",),
}
FORMA_POR_SUBATENCION = {
	"informe_aporte_economico": "Dinero",
	"informe_aporte_material": "Material",
	"informe_institucion": "Documento",
	"ips": "Documento",
	"pgu": "Aporte",
	"suf": "Aporte",
	"sap": "Aporte",
}
class TipoAtencion(models.Model):
	"""Tipo de atención social. El mantenedor reemplaza la lista fija."""

	codigo = models.SlugField("código", max_length=40, unique=True)
	nombre = models.CharField(max_length=120, unique=True)
	activo = models.BooleanField(default=True)

	class Meta:
		verbose_name = "tipo de atención"
		verbose_name_plural = "tipos de atención"
		ordering = ["nombre"]

	def __str__(self):
		return self.nombre


class SubtipoAtencion(models.Model):
	tipo = models.ForeignKey(TipoAtencion, on_delete=models.PROTECT, related_name="subtipos")
	codigo = models.SlugField("código", max_length=40)
	nombre = models.CharField(max_length=120)
	forma = models.CharField("forma de entrega", max_length=40, blank=True)
	activo = models.BooleanField(default=True)

	class Meta:
		verbose_name = "subtipo de atención"
		verbose_name_plural = "subtipos de atención"
		ordering = ["tipo__nombre", "nombre"]
		constraints = [
			models.UniqueConstraint(fields=["tipo", "codigo"], name="subtipo_codigo_unico_por_tipo"),
		]

	def __str__(self):
		return f"{self.tipo.nombre} · {self.nombre}"


def _subtipo_corresponde(tipo_codigo, sub_codigo):
	from .catalogos import subtipos_activos, tipos_activos

	if tipos_activos().exists():
		return subtipos_activos().filter(tipo__codigo=tipo_codigo, codigo=sub_codigo).exists()
	return sub_codigo in SUBATENCIONES_POR_TIPO.get(tipo_codigo, ())


# Plazos de las hojas de Gestor Social: (desde, hasta, días máximos, etiqueta).
PLAZOS_ATENCION_SOCIAL = (
	("fecha_ingreso", "fecha_programada_visita", 10, "Ingreso a visita programada"),
	("fecha_programada_visita", "fecha_visita", 0, "Visita programada a visita realizada"),
	("fecha_visita", "fecha_entrega_informe", 4, "Visita a entrega del informe"),
	("fecha_entrega_informe", "fecha_entrega_beneficio", 4, "Informe a entrega del beneficio"),
	("fecha_ingreso", "fecha_entrega_beneficio", 20, "Ingreso a entrega del beneficio"),
)


class Caso(models.Model):
	identificacion = models.CharField("identificación", max_length=30, unique=True)
	nombre = models.CharField(max_length=160)
	delegacion = models.ForeignKey("institucional.Delegacion", on_delete=models.PROTECT, related_name="casos")
	titular = models.ForeignKey(
		"institucional.Funcionario", on_delete=models.SET_NULL, null=True, blank=True, editable=False,
		related_name="casos_propios",
	)
	tipo_atencion = models.CharField("tipo de atención", max_length=40, blank=True)
	sub_atencion = models.CharField("subatención", max_length=40, blank=True)
	rut = models.CharField("RUT", max_length=12, blank=True)
	telefono = models.CharField("teléfono", max_length=30, blank=True)
	solicitante = models.CharField(
		"solicitante",
		max_length=160,
		blank=True,
		help_text="Nombre de quien solicita. Es el mismo de la actividad y del ingreso al tubo cuando están asociados.",
	)
	requiere_visita = models.BooleanField("requiere visita", default=False)
	fecha_ingreso = models.DateField("fecha de ingreso", default=timezone.localdate)
	fecha_programada_visita = models.DateField("fecha programada de visita", null=True, blank=True)
	fecha_visita = models.DateField("fecha de visita", null=True, blank=True)
	fecha_entrega_informe = models.DateField("fecha de entrega del informe", null=True, blank=True)
	fecha_entrega_beneficio = models.DateField("fecha de entrega del beneficio", null=True, blank=True)
	devoluciones_informe = models.PositiveSmallIntegerField("devoluciones del informe", default=0)
	observacion = models.TextField("observación", blank=True)
	activo = models.BooleanField(default=True)
	creado_en = models.DateTimeField(auto_now_add=True)

	class Meta:
		ordering = ["nombre"]
		verbose_name = "caso de atención"
		verbose_name_plural = "casos de atención"

	def __str__(self):
		return f"{self.identificacion} — {self.nombre}"

	@property
	def gestiones_vigentes(self):
		return self.gestiones.filter(activa=True).order_by("numero")

	def atenciones_contadas(self):
		"""Cada gestión vigente aporta una sola vez al informe del caso."""
		return self.gestiones_vigentes.count()

	def get_tipo_atencion_display(self):
		tipo = TipoAtencion.objects.filter(codigo=self.tipo_atencion).first()
		if tipo is not None:
			return tipo.nombre
		return dict(TIPOS_ATENCION_SOCIAL).get(self.tipo_atencion, self.tipo_atencion)

	def get_sub_atencion_display(self):
		subtipo = SubtipoAtencion.objects.filter(tipo__codigo=self.tipo_atencion, codigo=self.sub_atencion).first()
		if subtipo is not None:
			return subtipo.nombre
		return dict(SUBATENCIONES_SOCIALES).get(self.sub_atencion, self.sub_atencion)

	@property
	def forma(self):
		subtipo = SubtipoAtencion.objects.filter(tipo__codigo=self.tipo_atencion, codigo=self.sub_atencion).first()
		if subtipo is not None and subtipo.forma:
			return subtipo.forma
		return FORMA_POR_SUBATENCION.get(self.sub_atencion, "")

	def plazos(self):
		"""Tramos de la atención social con sus días y si exceden el máximo de la matriz."""
		tramos = []
		for desde, hasta, maximo, etiqueta in PLAZOS_ATENCION_SOCIAL:
			inicio, fin = getattr(self, desde), getattr(self, hasta)
			if inicio and fin:
				dias = (fin - inicio).days
				tramos.append({"etiqueta": etiqueta, "dias": dias, "maximo": maximo, "excedido": dias > maximo})
		return tramos

	@property
	def plazos_excedidos(self):
		return [tramo for tramo in self.plazos() if tramo["excedido"]]

	def clean(self):
		from laserena.rut import normalizar_rut

		errores = {}
		if self.sub_atencion and not self.tipo_atencion:
			errores["tipo_atencion"] = "Indica el tipo de atención de la subatención."
		elif self.sub_atencion and not _subtipo_corresponde(self.tipo_atencion, self.sub_atencion):
			errores["sub_atencion"] = "La subatención no corresponde al tipo de atención elegido."
		if self.rut:
			try:
				self.rut = normalizar_rut(self.rut)
			except ValidationError as error:
				errores["rut"] = error.messages
		telefono = (self.telefono or "").strip()
		if telefono and not TELEFONO_ACTIVIDAD.match(telefono):
			errores["telefono"] = "El teléfono debe contener entre 8 y 15 dígitos."
		orden = ("fecha_ingreso", "fecha_programada_visita", "fecha_visita", "fecha_entrega_informe", "fecha_entrega_beneficio")
		anteriores = []
		for campo in orden:
			valor = getattr(self, campo)
			if valor and any(valor < previo for previo in anteriores):
				errores[campo] = "Esta fecha no puede ser anterior a las etapas previas de la atención."
			if valor:
				anteriores.append(valor)
		if (self.fecha_programada_visita or self.fecha_visita) and not self.requiere_visita:
			errores["requiere_visita"] = "Marca «requiere visita» si registras fechas de visita."
		if errores:
			raise ValidationError(errores)

	def save(self, *args, **kwargs):
		super().save(*args, **kwargs)
		from .personas import recordar_persona

		recordar_persona(self.delegacion, self.solicitante, self.rut, self.telefono)


class Gestion(models.Model):
	caso = models.ForeignKey(Caso, on_delete=models.CASCADE, related_name="gestiones")
	actividad = models.OneToOneField(Actividad, on_delete=models.PROTECT, null=True, blank=True, related_name="gestion")
	numero = models.PositiveSmallIntegerField("número")
	fecha = models.DateField(default=timezone.now)
	descripcion = models.TextField("descripción")
	activa = models.BooleanField(default=True)

	class Meta:
		ordering = ["numero"]
		verbose_name = "gestión de atención"
		verbose_name_plural = "gestiones de atención"
		constraints = [
			models.UniqueConstraint(fields=["caso", "numero"], name="gestion_numero_unico_por_caso"),
			models.CheckConstraint(check=models.Q(numero__gte=1) & models.Q(numero__lte=MAXIMO_GESTIONES_POR_CASO), name="gestion_numero_entre_1_y_3"),
		]

	def clean(self):
		errores = {}
		if self.numero < 1 or self.numero > MAXIMO_GESTIONES_POR_CASO:
			errores["numero"] = "La gestión debe numerarse entre 1 y 3."
		if self.caso_id:
			existentes = Gestion.objects.filter(caso_id=self.caso_id)
			if self.pk:
				existentes = existentes.exclude(pk=self.pk)
			if existentes.count() >= MAXIMO_GESTIONES_POR_CASO:
				raise ValidationError("Un caso admite como máximo tres gestiones.")
			if self.numero and existentes.filter(numero=self.numero).exists():
				errores["numero"] = "Ese número de gestión ya está usado en el caso."
		if self.actividad_id and self.caso_id and self.actividad.funcionario.delegacion_id != self.caso.delegacion_id:
			errores["actividad"] = "La actividad debe ser de la misma delegación del caso."
		if self.actividad_id and self.caso_id:
			nombre_act = (self.actividad.solicitante or "").strip()
			if not nombre_act and self.actividad.compromiso_id:
				nombre_act = (self.actividad.compromiso.solicitante or "").strip()
			nombre_caso = (self.caso.solicitante or "").strip()
			if nombre_act and nombre_caso and nombre_act.casefold() != nombre_caso.casefold():
				errores["actividad"] = f"El solicitante del caso ({nombre_caso}) debe coincidir con el de la actividad ({nombre_act})."
		if errores:
			raise ValidationError(errores)

	def save(self, *args, **kwargs):
		super().save(*args, **kwargs)
		if not self.actividad_id or not self.caso_id:
			return
		nombre_act = (self.actividad.solicitante or "").strip()
		if not nombre_act and self.actividad.compromiso_id:
			nombre_act = (self.actividad.compromiso.solicitante or "").strip()
		nombre_caso = (self.caso.solicitante or "").strip()
		if nombre_act and not nombre_caso:
			Caso.objects.filter(pk=self.caso_id).update(solicitante=nombre_act)
		elif nombre_caso and not nombre_act:
			Actividad.objects.filter(pk=self.actividad_id).exclude(estado__in=("validada", "anulada")).update(solicitante=nombre_caso)

	def __str__(self):
		return f"Gestión {self.numero} de {self.caso.identificacion}"


class Evidencia(models.Model):
	"""Captura del trabajo ya hecho. Acredita una actividad y el texto de una de sus tareas."""

	ESTADOS = [
		("pendiente", "Pendiente"),
		("aprobada", "Aprobada"),
		("rechazada", "Rechazada"),
		("antecedentes", "Solicitud de más antecedentes"),
	]
	actividad = models.ForeignKey(Actividad, on_delete=models.CASCADE, related_name="evidencias")
	tarea = models.ForeignKey(
		TareaPreparatoria,
		on_delete=models.SET_NULL,
		null=True,
		blank=True,
		related_name="evidencias",
		verbose_name="tarea que acredita",
	)
	texto_tarea = models.CharField(
		"tarea que acredita",
		max_length=280,
		blank=True,
		default="",
		help_text="Texto de la tarea al momento de adjuntar la captura. No cambia si después se edita la tarea.",
	)
	archivo = models.FileField(
		"captura",
		upload_to="evidencias/%Y/%m/",
		validators=[FileExtensionValidator(EXTENSIONES_EVIDENCIA), validar_imagen_evidencia],
	)
	autor = models.ForeignKey(User, on_delete=models.PROTECT, related_name="evidencias_cargadas")
	estado = models.CharField(max_length=20, choices=ESTADOS, default="pendiente")
	observacion = models.TextField("motivo del rechazo", blank=True)
	cargada_en = models.DateTimeField(auto_now_add=True)
	clave_carga = models.UUIDField(null=True, blank=True, editable=False)
	huella_carga = models.CharField(max_length=64, null=True, blank=True, editable=False)

	class Meta:
		verbose_name = "evidencia"
		verbose_name_plural = "evidencias"
		ordering = ["-cargada_en"]
		permissions = [("aprobar_evidencia", "Puede aprobar o rechazar evidencias")]
		constraints = [
			models.UniqueConstraint(fields=["actividad", "autor", "clave_carga"], name="evidencia_carga_unica"),
		]

	def clean(self):
		errores = {}
		if self.tarea_id and self.actividad_id and self.tarea.actividad_id != self.actividad_id:
			errores["tarea"] = "La tarea debe pertenecer a la actividad."
		if self.tarea_id and not (self.texto_tarea or "").strip():
			self.texto_tarea = self.tarea.descripcion
		self.texto_tarea = (self.texto_tarea or "").strip()
		self.observacion = (self.observacion or "").strip()
		if not self.pk:
			if self.actividad_id and self.actividad.estado == "anulada":
				errores["actividad"] = "No se adjunta evidencia a una actividad anulada."
			if self.tarea_id and not self.tarea.realizada:
				errores["texto_tarea"] = "Solo puedes adjuntar la captura de una tarea ya realizada."
			if self.estado == "pendiente" and self.tarea_id and Evidencia.objects.filter(tarea_id=self.tarea_id, estado="pendiente").exists():
				errores["texto_tarea"] = "Esta tarea ya tiene una evidencia pendiente de revisión."
			elif (
				self.estado == "pendiente"
				and not self.tarea_id
				and self.actividad_id
				and self.texto_tarea
				and Evidencia.objects.filter(actividad_id=self.actividad_id, texto_tarea__iexact=self.texto_tarea, estado="pendiente").exists()
			):
				errores["texto_tarea"] = "Esta tarea ya tiene una evidencia pendiente de revisión."
		if not self.texto_tarea:
			errores["texto_tarea"] = "Escribe la tarea que esta captura acredita."
		if self.estado in ("rechazada", "antecedentes"):
			etiqueta = "del rechazo" if self.estado == "rechazada" else "de la solicitud de antecedentes"
			if not self.observacion:
				errores["observacion"] = f"Indica un motivo breve {etiqueta}."
			elif len(self.observacion) > MOTIVO_RECHAZO_MAX:
				errores["observacion"] = "El motivo no puede superar los 280 caracteres."
		elif self.estado not in ("pendiente", "aprobada"):
			errores["estado"] = "El estado debe ser pendiente, aprobada, rechazada o solicitud de más antecedentes."
		if errores:
			raise ValidationError(errores)

	def __str__(self):
		return f"Evidencia de {self.texto_tarea or self.actividad}"


class Validacion(models.Model):
	DECISIONES = [
		("aprobada", "Aprobada"),
		("rechazada", "Rechazada"),
		("antecedentes", "Solicitud de más antecedentes"),
	]
	evidencia = models.ForeignKey(Evidencia, on_delete=models.CASCADE, related_name="validaciones")
	verificador = models.ForeignKey(User, on_delete=models.PROTECT, related_name="validaciones_realizadas")
	decision = models.CharField("decisión", max_length=20, choices=DECISIONES)
	observacion = models.TextField("observación", blank=True)
	fecha = models.DateTimeField(auto_now_add=True)

	class Meta:
		verbose_name = "validación"
		verbose_name_plural = "validaciones"


def normalizar_solicitante_tubo(nombre):
	return " ".join((nombre or "").split()).casefold()


class CompromisoQuerySet(models.QuerySet):
	def abiertos(self):
		return self.filter(activo=True, estado__in=self.model.ESTADOS_ABIERTOS)


class Compromiso(models.Model):
	"""Ingreso al tubo de trabajo de la delegación."""

	ESTADOS = [("ingresado", "Ingresado"), ("pendiente", "Pendiente"), ("proceso", "En proceso"), ("realizado", "Realizado")]
	ESTADOS_ABIERTOS = ("ingresado", "pendiente", "proceso")
	AMBITOS = [("interno", "Interno (INT)"), ("externo", "Externo (EXT)")]
	codigo = models.CharField("código", max_length=20, unique=True, null=True, blank=True, editable=False)
	delegacion = models.ForeignKey("institucional.Delegacion", on_delete=models.PROTECT, related_name="compromisos")
	responsable = models.ForeignKey("institucional.Funcionario", on_delete=models.PROTECT, related_name="compromisos")
	fecha_solicitud = models.DateField("fecha de solicitud", default=timezone.localdate)
	ambito = models.CharField("interno o externo", max_length=10, choices=AMBITOS, default="externo")
	origen = models.CharField(max_length=160)
	solicitante = models.CharField(max_length=160)
	rut = models.CharField("RUT", max_length=12, blank=True)
	telefono = models.CharField("teléfono", max_length=30, blank=True)
	territorio_catalogo = models.ForeignKey(
		"institucional.Territorio", on_delete=models.PROTECT, related_name="compromisos", verbose_name="territorio",
	)
	area_apoyo = models.ForeignKey("institucional.UnidadMunicipal", on_delete=models.SET_NULL, null=True, blank=True, related_name="compromisos_apoyados", verbose_name="área de apoyo")
	descripcion = models.TextField("descripción")
	fecha_comprometida = models.DateField()
	estado = models.CharField(max_length=20, choices=ESTADOS, default="ingresado")
	observacion = models.TextField("observación", blank=True)
	activo = models.BooleanField(default=True)
	creado_en = models.DateTimeField(auto_now_add=True)

	objects = CompromisoQuerySet.as_manager()

	class Meta:
		verbose_name = "compromiso"
		verbose_name_plural = "compromisos"
		ordering = ["fecha_comprometida", "creado_en"]

	@property
	def abierto(self):
		return self.activo and self.estado in self.ESTADOS_ABIERTOS

	@property
	def territorio(self):
		return self.territorio_catalogo.nombre

	@property
	def vencido(self):
		return self.estado != "realizado" and self.fecha_comprometida < timezone.localdate()

	def transiciones_disponibles(self):
		return TRANSICIONES_COMPROMISO.get(self.estado, set())

	def puede_transitar(self, estado_nuevo):
		return estado_nuevo == self.estado or estado_nuevo in self.transiciones_disponibles()

	def aplicar_estado(self, estado_nuevo, autor, observacion=""):
		"""Cambia el estado solo si la transición está permitida y deja historial.

		No abre un flujo aparte: es la validación del mantenedor al editar el registro.
		"""
		if not self.puede_transitar(estado_nuevo):
			etiqueta = dict(self.ESTADOS).get(estado_nuevo, estado_nuevo)
			raise ValidationError({"estado": f"No se puede pasar de {self.get_estado_display()} a {etiqueta}."})
		anterior = self.estado
		self.estado = estado_nuevo
		self.save()
		if anterior != estado_nuevo:
			HistorialCompromiso.objects.create(
				compromiso=self,
				estado_anterior=anterior,
				estado_nuevo=estado_nuevo,
				autor=autor,
				observacion=observacion,
			)
		return self

	def _datos_de_solicitud(self):
		return (
			self.delegacion_id, self.responsable_id, self.territorio_catalogo_id,
			self.fecha_solicitud, self.fecha_comprometida, self.ambito, self.area_apoyo_id,
			normalizar_solicitante_tubo(self.solicitante), normalizar_solicitante_tubo(self.origen),
			normalizar_solicitante_tubo(self.descripcion), self.rut, self.telefono,
		)

	def _duplicado_abierto(self):
		if not (self.abierto and self.delegacion_id and self.responsable_id and self.territorio_catalogo_id
				and self.fecha_solicitud and self.fecha_comprometida):
			return False
		datos = self._datos_de_solicitud()
		if self.pk:
			anterior = Compromiso.objects.abiertos().filter(pk=self.pk).first()
			if anterior and anterior._datos_de_solicitud() == datos:
				# Los compromisos históricos pueden seguir tramitándose.
				return False
		candidatos = Compromiso.objects.abiertos().filter(
			delegacion_id=self.delegacion_id, responsable_id=self.responsable_id,
			territorio_catalogo_id=self.territorio_catalogo_id, fecha_solicitud=self.fecha_solicitud,
			fecha_comprometida=self.fecha_comprometida,
		).exclude(pk=self.pk)
		return any(candidato._datos_de_solicitud() == datos for candidato in candidatos)

	def clean(self):
		from laserena.rut import normalizar_rut

		errores = {}
		if self.rut:
			try:
				self.rut = normalizar_rut(self.rut)
			except ValidationError as error:
				errores["rut"] = error.messages
		telefono = (self.telefono or "").strip()
		self.telefono = telefono
		if telefono and not TELEFONO_ACTIVIDAD.match(telefono):
			errores["telefono"] = "El teléfono debe contener entre 8 y 15 dígitos."
		if not (self.solicitante or "").strip():
			errores["solicitante"] = "Indica el nombre del solicitante."
		if errores:
			raise ValidationError(errores)

	def validar_solicitud_abierta_unica(self):
		if self._duplicado_abierto():
			raise ValidationError("Ya existe un compromiso abierto con los mismos datos de solicitud.")

	def save(self, *args, **kwargs):
		self.solicitante = (self.solicitante or "").strip()
		super().save(*args, **kwargs)
		if not self.codigo and self.pk:
			anio = (self.fecha_solicitud or timezone.localdate()).year
			self.codigo = f"TB-{anio}-{self.pk:04d}"
			super().save(update_fields=["codigo"])
		if not self.pk or not self.solicitante:
			return
		Actividad.objects.filter(compromiso_id=self.pk, funcionario__delegacion_id=self.delegacion_id).exclude(
			estado__in=("validada", "anulada"),
		).exclude(solicitante=self.solicitante).update(solicitante=self.solicitante)
		Caso.objects.filter(delegacion_id=self.delegacion_id, gestiones__actividad__compromiso_id=self.pk).exclude(
			solicitante=self.solicitante,
		).update(solicitante=self.solicitante)
		from .personas import recordar_persona

		recordar_persona(self.delegacion, self.solicitante, self.rut, self.telefono)

	@property
	def fuera_de_plazo(self):
		cierre = self.historial.filter(estado_nuevo="realizado").order_by("fecha").first()
		if cierre is None:
			return self.vencido
		return timezone.localtime(cierre.fecha).date() > self.fecha_comprometida

	def __str__(self):
		return f"{self.solicitante} - {self.fecha_comprometida}"


class HistorialCompromiso(models.Model):
	compromiso = models.ForeignKey(Compromiso, on_delete=models.CASCADE, related_name="historial")
	estado_anterior = models.CharField("estado anterior", max_length=20, blank=True)
	estado_nuevo = models.CharField("estado nuevo", max_length=20)
	autor = models.ForeignKey(User, on_delete=models.PROTECT)
	observacion = models.TextField("observación", blank=True)
	fecha = models.DateTimeField(auto_now_add=True)

	class Meta:
		verbose_name = "historial de compromiso"
		verbose_name_plural = "historiales de compromiso"
		ordering = ["fecha"]


class Auditoria(models.Model):
	usuario = models.ForeignKey(User, on_delete=models.PROTECT)
	accion = models.CharField("acción", max_length=80)
	entidad = models.CharField(max_length=120)
	identificador = models.CharField(max_length=80)
	valor_anterior = models.JSONField("valor anterior", null=True, blank=True)
	valor_nuevo = models.JSONField("valor nuevo", null=True, blank=True)
	fecha = models.DateTimeField(auto_now_add=True)

	class Meta:
		verbose_name = "registro de auditoría"
		verbose_name_plural = "registros de auditoría"
		ordering = ["-fecha"]
