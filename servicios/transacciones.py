"""Transacción «Registrar actividad»: actividad + tareas preparatorias + auditoría en una sola unidad."""

import logging
from hashlib import file_digest, sha256
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.base import ContentFile
from django.http import Http404
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from institucional.models import Delegacion, Funcionario
from laserena.permisos import (
	acotar_ambito, es_administrador, es_administrativo, perfil_delegado, perfil_funcionario,
	permiso_operativo, puede_registrar_actividades, tiene_ambito_operativo,
)

from laserena.archivos import ruta_privada

from .models import validar_tamano_evidencia, MOTIVO_RECHAZO_MAX, Actividad, Auditoria, Compromiso, Evidencia, HistorialCompromiso, Periodo, TareaPreparatoria, Validacion
from .reglas import validar_cupo_diario, validar_fecha_ingreso, validar_semana_editable


def _auditar(usuario, accion, actividad, anterior=None):
	Auditoria.objects.create(
		usuario=usuario,
		accion=accion,
		entidad="Actividad",
		identificador=str(actividad.codigo_evidencia),
		valor_anterior=anterior,
		valor_nuevo={
			"estado": actividad.estado, "fecha": actividad.fecha.isoformat(), "periodo": actividad.periodo_id,
			"creada_en": actividad.creada_en.isoformat(),
			"revisada_en": actividad.revisada_en.isoformat() if actividad.revisada_en else None,
			"aprobada_en": actividad.aprobada_en.isoformat() if actividad.aprobada_en else None,
			"motivo_ingreso_tardio": actividad.motivo_ingreso_tardio,
			"tareas": actividad.tareas.count(),
		},
	)


def _bloquear_nuevo_compromiso(actividad):
	if actividad.compromiso_id:
		try:
			actividad.compromiso = Compromiso.objects.select_for_update().get(pk=actividad.compromiso_id)
		except Compromiso.DoesNotExist as error:
			raise ValidationError({"compromiso": "El compromiso ya no está disponible."}) from error


@transaction.atomic
def registrar_actividad(actividad, tareas, funcionario, usuario, hoy=None):
	"""Guarda la actividad y sus tareas. Si una regla falla no queda nada a medias.

	`actividad` es una instancia sin guardar; `tareas` es una lista de TareaPreparatoria sin guardar.
	"""
	# Bloquea la fila del funcionario para que dos ingresos simultáneos no superen el cupo diario.
	funcionario = Funcionario.objects.select_for_update().get(pk=funcionario.pk)
	actividad.periodo = Periodo.objects.select_for_update().get(pk=actividad.periodo_id)
	hoy = hoy or timezone.localdate()
	validar_fecha_ingreso(actividad.fecha, hoy, actividad.periodo.fechas_no_computables)
	actividad.motivo_ingreso_tardio = (actividad.motivo_ingreso_tardio or "").strip()
	if actividad.fecha < hoy and not actividad.motivo_ingreso_tardio:
		raise ValidationError({"motivo_ingreso_tardio": "Justifica el ingreso de un trabajo ya ejecutado en otro día de esta semana."})
	if actividad.fecha == hoy:
		actividad.motivo_ingreso_tardio = ""
	validar_cupo_diario(funcionario, actividad.fecha)
	if not tareas:
		raise ValidationError("Agrega al menos una tarea preparatoria.")
	actividad.funcionario = funcionario
	actividad.estado = "pendiente"
	actividad.revisada_por = None
	actividad.revisada_en = None
	actividad.observacion_revision = ""
	_bloquear_nuevo_compromiso(actividad)
	actividad.full_clean()
	actividad.save()
	for tarea in tareas:
		tarea.actividad = actividad
		tarea.realizada = False
		tarea.full_clean()
		tarea.save()
	_auditar(usuario, "registrar_actividad", actividad)
	return actividad


@transaction.atomic
def actualizar_actividad(actividad, usuario, hoy=None):
	funcionario = Funcionario.objects.select_for_update().get(pk=actividad.funcionario_id)
	anterior = Actividad.objects.select_for_update().get(pk=actividad.pk)
	if anterior.funcionario_id != funcionario.pk:
		raise ValidationError("No se puede cambiar el responsable de una actividad.")
	actividad.funcionario = funcionario
	anterior.periodo = Periodo.objects.select_for_update().get(pk=anterior.periodo_id)
	validar_semana_editable(anterior, hoy)
	if anterior.estado == "validada":
		raise ValidationError("Un registro aprobado no se modifica.")
	if anterior.estado not in ("pendiente", "antecedentes"):
		raise ValidationError("Solo se modifica una actividad pendiente o con solicitud de más antecedentes.")
	if actividad.fecha != anterior.fecha or actividad.periodo_id != anterior.periodo_id:
		raise ValidationError({"fecha": "La fecha de ejecución y el período son inmutables después del ingreso."})
	actividad.periodo = anterior.periodo
	actividad.creada_en = anterior.creada_en
	actividad.motivo_ingreso_tardio = anterior.motivo_ingreso_tardio
	actividad.estado = "pendiente"
	actividad.revisada_por_id = anterior.revisada_por_id
	actividad.revisada_en = anterior.revisada_en
	actividad.observacion_revision = anterior.observacion_revision
	if actividad.compromiso_id != anterior.compromiso_id:
		_bloquear_nuevo_compromiso(actividad)
	actividad.full_clean()
	actividad.save()
	_auditar(usuario, "editar_actividad", actividad, {"fecha": anterior.fecha.isoformat()})
	return actividad


@transaction.atomic
def anular_actividad(actividad, usuario, hoy=None):
	actividad = Actividad.objects.select_for_update().get(pk=actividad.pk)
	actividad.periodo = Periodo.objects.select_for_update().get(pk=actividad.periodo_id)
	validar_semana_editable(actividad, hoy)
	if actividad.estado == "validada":
		raise ValidationError("Una actividad aprobada no se anula.")
	if actividad.estado == "anulada":
		raise ValidationError("La actividad ya estaba anulada.")
	anterior = actividad.estado
	actividad.estado = "anulada"
	actividad.save(update_fields=["estado"])
	_auditar(usuario, "anular_actividad", actividad, {"estado": anterior})
	return actividad


@transaction.atomic
def marcar_tarea(tarea, realizada, usuario, hoy=None):
	actividad = Actividad.objects.select_for_update().get(pk=tarea.actividad_id)
	actividad.periodo = Periodo.objects.select_for_update().get(pk=actividad.periodo_id)
	validar_semana_editable(actividad, hoy)
	if actividad.estado == "validada":
		raise ValidationError("Un registro aprobado no se modifica.")
	if actividad.estado not in ("pendiente", "antecedentes"):
		raise ValidationError("La actividad ya fue revisada; sus tareas no cambian.")
	tarea.realizada = realizada
	tarea.realizada_en = timezone.now() if realizada else None
	tarea.save(update_fields=["realizada", "realizada_en"])
	return tarea


@transaction.atomic
def revisar_actividad(actividad, decision, usuario, observacion="", hoy=None):
	"""El Supervisor aprueba o rechaza. Solo se aprueba con todas las tareas realizadas."""
	actividad = Actividad.objects.select_for_update().get(pk=actividad.pk)
	if actividad.funcionario_id == getattr(perfil_funcionario(usuario), "pk", None):
		raise ValidationError("La actividad debe revisarla otra persona autorizada.")
	actividad.periodo = Periodo.objects.select_for_update().get(pk=actividad.periodo_id)
	validar_semana_editable(actividad, hoy)
	if actividad.estado == "validada":
		raise ValidationError("Un registro aprobado no se modifica.")
	if actividad.estado not in ("pendiente", "antecedentes"):
		raise ValidationError("La actividad ya fue revisada.")
	estado_anterior = actividad.estado
	if decision == "aprobar":
		if not actividad.tareas_completas:
			raise ValidationError("No se puede aprobar: hay tareas preparatorias sin realizar.")
		actividad.estado = "validada"
	elif decision == "rechazar":
		if not observacion.strip():
			raise ValidationError("Indica el motivo del rechazo.")
		actividad.estado = "rechazada"
	elif decision == "solicitar":
		if not observacion.strip():
			raise ValidationError("Indica qué antecedentes faltan.")
		actividad.estado = "antecedentes"
	else:
		raise ValidationError("Decisión no válida.")
	actividad.revisada_por = usuario
	actividad.revisada_en = timezone.now()
	if actividad.revisada_en < actividad.creada_en:
		raise ValidationError("No se puede guardar una revisión anterior al sello de ingreso.")
	actividad.observacion_revision = observacion.strip()
	actividad.save(update_fields=["estado", "revisada_por", "revisada_en", "observacion_revision"])
	_auditar(usuario, f"{decision}_actividad", actividad, {"estado": estado_anterior})
	return actividad


class ConflictoCargaEvidencia(ValidationError):
	pass


def _bloquear_actividad_evidencia(actividad, usuario):
	"""Fija titular y ámbito antes de bloquear la actividad, como en su edición."""
	fichas = Funcionario.objects.select_for_update().filter(
		Q(pk=actividad.funcionario_id) | Q(usuario_id=usuario.pk),
	).order_by("pk")
	fichas = list(fichas)
	titular = next((ficha for ficha in fichas if ficha.pk == actividad.funcionario_id), None)
	perfil = next((ficha for ficha in fichas if ficha.usuario_id == usuario.pk), None)
	actual = Actividad.objects.select_for_update().filter(pk=actividad.pk, funcionario_id=actividad.funcionario_id).first()
	if actual is None or titular is None:
		raise Http404
	if not es_administrador(usuario) and (
		not perfil or not perfil.activo or perfil.delegacion_id != titular.delegacion_id
	):
		raise Http404
	actual.funcionario = titular
	return actual


def _bloquear_evidencia(evidencia, usuario):
	actividad = _bloquear_actividad_evidencia(evidencia.actividad, usuario)
	evidencia = Evidencia.objects.select_for_update().filter(pk=evidencia.pk, actividad=actividad).first()
	if evidencia is None:
		raise Http404
	evidencia.actividad = actividad
	return evidencia


def _huella_evidencia(texto, archivo):
	validar_tamano_evidencia(archivo)
	extension = archivo.name.rsplit(".", 1)[-1].lower()
	huella = sha256(f"{extension}\0{texto}\0".encode())
	for bloque in archivo.chunks():
		huella.update(bloque)
	archivo.seek(0)
	return huella.hexdigest()


def _sin_metadatos_personales(archivo):
	"""Conserva el original si no contiene etiquetas personales conocidas."""
	from PIL import Image, ImageOps, ImageSequence

	with Image.open(archivo) as imagen:
		claves = {"exif", "xmp", "XML:com.adobe.xmp", "comment", "photoshop", "iptc"}
		if not (claves.intersection(imagen.info) or getattr(imagen, "text", {})):
			archivo.seek(0)
			return archivo
		formato = imagen.format
		if Image.MAX_IMAGE_PIXELS and imagen.width * imagen.height * getattr(imagen, "n_frames", 1) > Image.MAX_IMAGE_PIXELS:
			raise ValidationError({"archivo": "La imagen con metadatos es demasiado grande para procesarla."})
		cuadros, duraciones = [], []
		for cuadro in ImageSequence.Iterator(imagen):
			duraciones.append(cuadro.info.get("duration", 0))
			limpio = ImageOps.exif_transpose(cuadro).convert("RGB" if formato == "JPEG" else "RGBA")
			limpio.info.clear()
			cuadros.append(limpio)
		opciones = {}
		if formato == "JPEG":
			opciones["quality"] = 90
		if len(cuadros) > 1:
			opciones.update(save_all=True, append_images=cuadros[1:], duration=duraciones, loop=imagen.info.get("loop", 0))
		with BytesIO() as salida:
			cuadros[0].save(salida, formato, **opciones)
			copia = ContentFile(salida.getvalue(), name=archivo.name)
	validar_tamano_evidencia(copia)
	return copia


def _puede_modificar_evidencia_propia(usuario, actividad):
	return es_administrador(usuario) or actividad.funcionario.usuario_id == usuario.pk


def cargar_evidencia(actividad, texto, archivo, usuario, *, clave=None):
	"""Devuelve la evidencia y si se creó. Compensa el archivo si la escritura se revierte."""
	texto = (texto or "").strip()
	if not texto:
		raise ValidationError("Escribe la tarea que esta captura acredita.")
	huella = _huella_evidencia(texto, archivo) if clave else None
	almacenamiento = Evidencia._meta.get_field("archivo").storage
	nombre = None
	try:
		with transaction.atomic(durable=True):
			actividad = _bloquear_actividad_evidencia(actividad, usuario)
			if not permiso_operativo(usuario, "servicios.add_evidencia") or not _puede_modificar_evidencia_propia(usuario, actividad):
				raise PermissionDenied
			if clave:
				preexistente = Evidencia.objects.filter(actividad=actividad, autor=usuario, clave_carga=clave).first()
				if preexistente:
					if preexistente.huella_carga != huella:
						raise ConflictoCargaEvidencia("La clave ya se usó para una carga diferente.")
					return preexistente, False
			evidencia = _preparar_evidencia(actividad, texto, archivo, usuario, clave, huella)
			archivo = _sin_metadatos_personales(archivo)
			campo = evidencia.archivo.field
			extension = archivo.name.rsplit(".", 1)[-1].lower()
			candidato = Path(campo.generate_filename(evidencia, f"{uuid4().hex}.{extension}")).as_posix()
			ruta_privada(candidato)
			archivo.seek(0)
			esperada = file_digest(archivo, "sha256").digest()
			archivo.seek(0)
			nombre = candidato
			nombre = almacenamiento.save(candidato, archivo, max_length=campo.max_length)
			with almacenamiento.open(nombre, "rb") as persistido:
				if file_digest(persistido, "sha256").digest() != esperada:
					raise OSError("Contenido de almacenamiento inconsistente.")
			evidencia.archivo = nombre
			evidencia.save()
			Auditoria.objects.create(
				usuario=usuario, accion="cargar_evidencia", entidad="Evidencia", identificador=str(evidencia.pk),
				valor_nuevo={"actividad": actividad.pk, "tarea": evidencia.texto_tarea, "estado": evidencia.estado},
			)
		return evidencia, True
	except BaseException:
		if nombre:
			try:
				almacenamiento.delete(nombre)
			except OSError:
				logging.getLogger(__name__).exception("No se pudo retirar una captura tras revertir su alta.")
		raise


def _preparar_evidencia(actividad, texto, archivo, usuario, clave, huella):
	if actividad.estado == "anulada":
		raise ValidationError("No se adjunta evidencia a una actividad anulada.")
	if actividad.estado == "validada":
		raise ValidationError("Un registro aprobado no se modifica.")
	tarea = TareaPreparatoria.objects.select_for_update().filter(actividad=actividad, descripcion__iexact=texto).first()
	evidencia = Evidencia(
		actividad=actividad, tarea=tarea, texto_tarea=tarea.descripcion if tarea else texto, archivo=archivo,
		autor=usuario, estado="pendiente", clave_carga=clave, huella_carga=huella,
	)
	evidencia.full_clean()
	return evidencia


@transaction.atomic
def revisar_evidencia(evidencia, decision, usuario, motivo=""):
	"""El delegado aprueba o rechaza la captura. El rechazo exige un motivo breve."""
	evidencia = _bloquear_evidencia(evidencia, usuario)
	if not permiso_operativo(usuario, "servicios.aprobar_evidencia"):
		raise PermissionDenied
	if evidencia.autor_id == usuario.pk or evidencia.actividad.funcionario.usuario_id == usuario.pk:
		raise ValidationError("La evidencia debe revisarla otra persona autorizada.")
	if evidencia.estado == "aprobada":
		raise ValidationError("Un registro aprobado no se modifica.")
	if evidencia.estado not in ("pendiente", "antecedentes"):
		raise ValidationError("Esta evidencia ya fue revisada.")
	motivo = (motivo or "").strip()
	estado_anterior = evidencia.estado
	if decision == "aprobar":
		evidencia.estado = "aprobada"
		evidencia.observacion = ""
	elif decision == "rechazar":
		if not motivo:
			raise ValidationError("Indica un motivo breve del rechazo.")
		if len(motivo) > MOTIVO_RECHAZO_MAX:
			raise ValidationError("El motivo del rechazo no puede superar los 280 caracteres.")
		evidencia.estado = "rechazada"
		evidencia.observacion = motivo
	elif decision == "solicitar":
		if not motivo:
			raise ValidationError("Indica qué antecedentes faltan.")
		if len(motivo) > MOTIVO_RECHAZO_MAX:
			raise ValidationError("El motivo no puede superar los 280 caracteres.")
		evidencia.estado = "antecedentes"
		evidencia.observacion = motivo
	else:
		raise ValidationError("Decisión no válida.")
	evidencia.save(update_fields=["estado", "observacion"])
	Validacion.objects.create(
		evidencia=evidencia,
		verificador=usuario,
		decision=evidencia.estado,
		observacion=motivo,
	)
	Auditoria.objects.create(
		usuario=usuario,
		accion=f"{decision}_evidencia",
		entidad="Evidencia",
		identificador=str(evidencia.pk),
		valor_anterior={"estado": estado_anterior},
		valor_nuevo={"estado": evidencia.estado, "motivo": motivo, "tarea": evidencia.texto_tarea},
	)
	return evidencia


@transaction.atomic
def reenviar_evidencia(evidencia, usuario):
	evidencia = _bloquear_evidencia(evidencia, usuario)
	if not puede_registrar_actividades(usuario) or not _puede_modificar_evidencia_propia(usuario, evidencia.actividad):
		raise PermissionDenied
	if evidencia.estado == "aprobada" or evidencia.actividad.estado == "validada":
		raise ValidationError("Un registro aprobado no se modifica.")
	if evidencia.estado != "antecedentes":
		return evidencia, False
	evidencia.estado = "pendiente"
	evidencia.save(update_fields=["estado"])
	Auditoria.objects.create(
		usuario=usuario, accion="reenviar_evidencia", entidad="Evidencia", identificador=str(evidencia.pk),
		valor_anterior={"estado": "antecedentes"}, valor_nuevo={"estado": evidencia.estado},
	)
	return evidencia, True


def tareas_desde_formset(formset):
	tareas = []
	for form in formset.forms:
		if not form.has_changed() or form.cleaned_data.get("DELETE"):
			continue
		tareas.append(TareaPreparatoria(tipo="otra", descripcion=form.cleaned_data.get("descripcion", "")))
	return tareas


def compromisos_ambito(usuario, solo_activos=True, *, bloquear=False):
	queryset = Compromiso.objects.all()
	if solo_activos:
		queryset = queryset.filter(activo=True)
	queryset = acotar_ambito(queryset, usuario, "delegacion")
	if bloquear:
		return queryset.select_for_update()
	return queryset.select_related("responsable", "delegacion", "territorio_catalogo")


def puede_publicar_tubo(usuario):
	return tiene_ambito_operativo(usuario) and (
		es_administrador(usuario) or (
			es_administrativo(usuario) and permiso_operativo(usuario, "servicios.add_compromiso")
		)
	)


def es_propio(usuario, funcionario_id):
	perfil = perfil_funcionario(usuario)
	return es_administrador(usuario) or (perfil is not None and funcionario_id == perfil.pk)


def puede_editar_tubo(usuario, compromiso):
	return permiso_operativo(usuario, "servicios.change_compromiso") and es_propio(usuario, compromiso.responsable_id)


def puede_modificar_tubo(usuario, compromiso):
	return compromiso.estado != "realizado" and puede_editar_tubo(usuario, compromiso)


@transaction.atomic
def publicar_compromiso(formulario, usuario):
	Delegacion.objects.select_for_update().get(pk=formulario.cleaned_data["delegacion"].pk)
	compromiso = formulario.save(commit=False)
	compromiso.estado = "ingresado"
	compromiso.activo = True
	compromiso.full_clean()
	compromiso.validar_solicitud_abierta_unica()
	compromiso.save()
	HistorialCompromiso.objects.create(
		compromiso=compromiso, estado_anterior="", estado_nuevo=compromiso.estado,
		autor=usuario, observacion="Compromiso publicado en el ámbito autorizado.",
	)
	Auditoria.objects.create(
		usuario=usuario, accion="publicar_compromiso", entidad="Compromiso", identificador=str(compromiso.pk),
		valor_nuevo={"estado": compromiso.estado, "delegacion": compromiso.delegacion_id, "responsable": compromiso.responsable_id},
	)
	return compromiso


@transaction.atomic
def actualizar_compromiso(formulario, usuario, anterior):
	"""Guarda una edición validada mientras el llamador mantiene bloqueado el compromiso."""
	estado_anterior, responsable_anterior, delegacion_anterior = anterior
	delegacion = formulario.cleaned_data["delegacion"]
	Delegacion.objects.select_for_update().get(pk=delegacion.pk)
	compromiso = formulario.save(commit=False)
	if delegacion_anterior != delegacion.pk and compromiso.actividades.exclude(funcionario__delegacion=delegacion).exists():
		raise ValidationError({"delegacion": "El traslado dejaría actividades vinculadas fuera de su delegación."})

	campos = formulario.changed_data
	nuevo_estado = formulario.cleaned_data["estado"]
	compromiso.estado = estado_anterior
	compromiso.full_clean()
	compromiso.validar_solicitud_abierta_unica()
	compromiso.save()
	if (responsable_anterior, delegacion_anterior) != (compromiso.responsable_id, compromiso.delegacion_id):
		Auditoria.objects.create(
			usuario=usuario, accion="editar_ambito_compromiso", entidad="Compromiso", identificador=str(compromiso.pk),
			valor_anterior={"responsable": responsable_anterior, "delegacion": delegacion_anterior},
			valor_nuevo={"responsable": compromiso.responsable_id, "delegacion": compromiso.delegacion_id},
		)
	if nuevo_estado != estado_anterior:
		compromiso.aplicar_estado(nuevo_estado, usuario, formulario.cleaned_data.get("observacion_cambio", ""))
	elif campos:
		HistorialCompromiso.objects.create(
			compromiso=compromiso, estado_anterior=estado_anterior, estado_nuevo=estado_anterior,
			autor=usuario, observacion="Datos del compromiso actualizados.",
		)
	if campos:
		Auditoria.objects.create(
			usuario=usuario, accion="editar_compromiso", entidad="Compromiso", identificador=str(compromiso.pk),
			valor_anterior={"estado": estado_anterior},
			valor_nuevo={"estado": compromiso.estado, "campos": campos},
		)
	return compromiso


@transaction.atomic
def reasignar_compromiso(compromiso_id, responsable_id, usuario, motivo, *, verificar=None):
	"""Un delegado transfiere un compromiso abierto dentro de su delegación."""
	perfil = perfil_delegado(usuario)
	if not perfil:
		raise ValidationError("La reasignación corresponde al cargo Delegado.")
	motivo = motivo.strip()
	if not motivo or len(motivo) > 280:
		raise ValidationError("Indica un motivo de hasta 280 caracteres.")
	responsable = Funcionario.objects.select_for_update().filter(
		pk=responsable_id, delegacion_id=perfil.delegacion_id, activo=True,
	).first()
	if responsable is None:
		raise ValidationError("Selecciona un funcionario activo de esta delegación.")
	compromiso = Compromiso.objects.select_for_update().filter(
		pk=compromiso_id, delegacion_id=perfil.delegacion_id,
	).first()
	if compromiso is None:
		raise ValidationError("El compromiso debe pertenecer a esta delegación.")
	if verificar is not None:
		verificar(compromiso)
	if not compromiso.abierto:
		raise ValidationError("El compromiso debe estar abierto.")
	anterior = compromiso.responsable
	if anterior.pk == responsable.pk:
		raise ValidationError("Selecciona un responsable diferente.")
	Delegacion.objects.select_for_update().get(pk=compromiso.delegacion_id)
	compromiso.responsable = responsable
	compromiso.validar_solicitud_abierta_unica()
	compromiso.save(update_fields=["responsable"])
	HistorialCompromiso.objects.create(
		compromiso=compromiso, autor=usuario, estado_anterior=compromiso.estado, estado_nuevo=compromiso.estado,
		observacion=f"Reasignación de {anterior.nombre_completo} a {responsable.nombre_completo}. Motivo: {motivo}",
	)
	Auditoria.objects.create(
		usuario=usuario, accion="reasignar_compromiso", entidad="Compromiso", identificador=str(compromiso.pk),
		valor_anterior={"responsable": anterior.pk}, valor_nuevo={"responsable": responsable.pk, "motivo": motivo},
	)
	return compromiso
