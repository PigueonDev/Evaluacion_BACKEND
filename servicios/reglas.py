"""Reglas de ingreso de actividades acordadas con el cliente (matriz SGR, octubre 2026)."""

from datetime import timedelta

from django.core.exceptions import ValidationError
from django.utils import timezone

MAXIMO_ACTIVIDADES_POR_DIA = 7
DIAS_HABILES = 5


def contar_dias_laborales(desde, hasta, dias_no_computables=()):
	"""Cuenta lunes a viernes en el intervalo inclusivo."""
	if hasta < desde:
		return 0
	semanas, restantes = divmod((hasta - desde).days + 1, 7)
	base = semanas * DIAS_HABILES + sum(
		(desde.weekday() + dia) % 7 < DIAS_HABILES for dia in range(restantes)
	)
	return base - sum(desde <= fecha <= hasta and es_dia_laboral(fecha) for fecha in dias_no_computables)


def es_dia_laboral(fecha, dias_no_computables=()):
	return fecha.weekday() < DIAS_HABILES and fecha not in dias_no_computables


def inicio_semana(fecha):
	return fecha - timedelta(days=fecha.weekday())


def fin_semana_laboral(fecha):
	return inicio_semana(fecha) + timedelta(days=DIAS_HABILES - 1)


def semana_abierta(fecha, hoy=None, dias_no_computables=()):
	"""La semana de `fecha` admite cambios solo de lunes a viernes de esa misma semana."""
	hoy = hoy or timezone.localdate()
	return (
		fecha <= hoy
		and es_dia_laboral(fecha, dias_no_computables)
		and es_dia_laboral(hoy, dias_no_computables)
		and inicio_semana(fecha) == inicio_semana(hoy)
	)


def validar_fecha_ingreso(fecha, hoy=None, dias_no_computables=()):
	hoy = hoy or timezone.localdate()
	if fecha is None:
		raise ValidationError({"fecha": "Indica la fecha de la actividad."})
	if fecha > hoy:
		raise ValidationError({"fecha": "No se registran actividades con fecha futura."})
	if fecha.weekday() >= DIAS_HABILES:
		raise ValidationError({"fecha": "Solo se registran actividades de lunes a viernes."})
	if fecha in dias_no_computables:
		raise ValidationError({"fecha": "La fecha de ejecución es un día no computable."})
	if hoy in dias_no_computables:
		raise ValidationError({"fecha": "El ingreso se realiza en un día laboral. Hoy es un día no computable."})
	if not semana_abierta(fecha, hoy, dias_no_computables):
		raise ValidationError({"fecha": (
			f"La semana laboral del {inicio_semana(fecha):%d/%m} al {fin_semana_laboral(fecha):%d/%m} ya cerró. "
			"Las actividades se ingresan dentro de su semana y no se traspasan a la siguiente."
		)})


def validar_cupo_diario(funcionario, fecha, excluir_pk=None):
	from .models import Actividad

	registradas = Actividad.objects.filter(funcionario=funcionario, fecha=fecha).exclude(estado="anulada")
	if excluir_pk:
		registradas = registradas.exclude(pk=excluir_pk)
	if registradas.order_by()[MAXIMO_ACTIVIDADES_POR_DIA - 1:].exists():
		raise ValidationError({"fecha": f"Ya registraste {MAXIMO_ACTIVIDADES_POR_DIA} actividades el {fecha:%d/%m/%Y}. Es el máximo diario."})


def validar_semana_editable(actividad, hoy=None):
	if actividad.periodo.estado != "abierto":
		raise ValidationError("El período está cerrado: la actividad se puede consultar, no modificar.")
	if not semana_abierta(actividad.fecha, hoy, actividad.periodo.fechas_no_computables):
		raise ValidationError("La semana laboral de esta actividad ya cerró: queda bloqueada.")
