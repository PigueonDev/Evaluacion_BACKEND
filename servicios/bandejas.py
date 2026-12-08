"""Selección de revisiones autorizadas para el portal y la API."""

from datetime import timedelta

from django.db.models import BooleanField, Case, CharField, Exists, OuterRef, Q, Value, When

from laserena.permisos import perfil_funcionario, permiso_operativo, tiene_ambito_operativo

from .models import Periodo, TareaPreparatoria
from .reglas import inicio_semana, semana_abierta

ESTADOS_EN_REVISION = ("pendiente", "antecedentes")


def puede_revisar(usuario, recurso):
    return tiene_ambito_operativo(usuario) and permiso_operativo(usuario, f"servicios.aprobar_{recurso}")


def actividades_para_revision(base, usuario, hoy):
    if not puede_revisar(usuario, "actividad"):
        return base.none()
    perfil = perfil_funcionario(usuario)
    if perfil:
        base = base.exclude(funcionario=perfil)
    editable = Q(pk__isnull=True)
    inicio = inicio_semana(hoy)
    if semana_abierta(hoy, hoy):
        fechas = [inicio + timedelta(days=n) for n in range((hoy - inicio).days + 1)]
        periodos = Periodo.objects.filter(estado="abierto").prefetch_related("dias_no_computables")
        for periodo in periodos:
            computables = [fecha for fecha in fechas if semana_abierta(fecha, hoy, periodo.fechas_no_computables)]
            if computables:
                editable |= Q(periodo=periodo, fecha__in=computables)
    pendiente = Q(estado__in=ESTADOS_EN_REVISION)
    incompletas = TareaPreparatoria.objects.filter(actividad_id=OuterRef("pk"), realizada=False)
    return base.annotate(
        situacion=Case(
            When(pendiente & editable, then=Value("revisable")),
            When(pendiente, then=Value("bloqueada")),
            default=Value("revisada"), output_field=CharField(),
        ),
        puede_aprobar=Case(
            When(pendiente & editable & ~Exists(incompletas), then=Value(True)),
            default=Value(False), output_field=BooleanField(),
        ),
    )


def evidencias_para_revision(base, usuario):
    if not puede_revisar(usuario, "evidencia"):
        return base.none()
    base = base.exclude(autor=usuario)
    perfil = perfil_funcionario(usuario)
    if perfil:
        base = base.exclude(actividad__funcionario=perfil)
    pendiente = Q(estado__in=ESTADOS_EN_REVISION)
    return base.annotate(
        situacion=Case(When(pendiente, then=Value("revisable")), default=Value("revisada"), output_field=CharField()),
        puede_aprobar=Case(When(pendiente, then=Value(True)), default=Value(False), output_field=BooleanField()),
    )
