"""Bandejas de consulta. Las transacciones siguen en las rutas de revisión existentes."""

from django.db.models import Count, Q
from django.urls import reverse
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import BasePermission
from rest_framework.response import Response

from laserena.permisos import permiso_operativo
from servicios.bandejas import ESTADOS_EN_REVISION, actividades_para_revision, evidencias_para_revision, puede_revisar
from servicios.models import Actividad, Evidencia
from servicios.views import _actividades_ambito, _evidencias_ambito

from .compromisos import _esquema_pagina
from .views import ERROR_400, ERRORES_DETALLE, ERRORES_LECTURA, PARAMETROS_PAGINA, _paginar


SITUACIONES = ("revisable", "bloqueada", "revisada")


class AccesoAprobaciones(BasePermission):
    def has_permission(self, request, view):
        return puede_revisar(request.user, "actividad") or puede_revisar(request.user, "evidencia")


class AccesoBandejaActividades(BasePermission):
    def has_permission(self, request, view):
        return puede_revisar(request.user, "actividad")


class AccesoBandejaEvidencias(BasePermission):
    def has_permission(self, request, view):
        return puede_revisar(request.user, "evidencia")


class FiltroBandeja(serializers.Serializer):
    situacion = serializers.ChoiceField(choices=SITUACIONES, required=False)
    periodo = serializers.IntegerField(min_value=1, required=False)


class FiltroBandejaActividades(FiltroBandeja):
    estado = serializers.ChoiceField(choices=Actividad.ESTADOS, required=False)


class FiltroBandejaEvidencias(FiltroBandeja):
    estado = serializers.ChoiceField(choices=Evidencia.ESTADOS, required=False)


class RegistroBandeja(serializers.Serializer):
    id = serializers.IntegerField()
    periodo = serializers.IntegerField()
    funcionario = serializers.IntegerField()
    delegacion = serializers.IntegerField()
    estado = serializers.CharField()
    situacion = serializers.ChoiceField(choices=SITUACIONES)
    puede_aprobar = serializers.BooleanField()
    decisiones = serializers.SerializerMethodField()
    url_detalle = serializers.SerializerMethodField()
    url_revision = serializers.SerializerMethodField()

    def get_decisiones(self, registro) -> list[str]:
        if registro.situacion != "revisable":
            return []
        return (["aprobar"] if registro.puede_aprobar else []) + ["rechazar", "solicitar"]

    def get_url_detalle(self, registro) -> str | None:
        if permiso_operativo(self.context["request"].user, self.permiso_detalle):
            return reverse(self.ruta_detalle, args=[registro.pk])
        return None

    def get_url_revision(self, registro) -> str | None:
        return reverse(self.ruta_revision, args=[registro.pk]) if registro.situacion == "revisable" else None


class ActividadBandeja(RegistroBandeja):
    ruta_detalle = "api:actividad_detalle"
    ruta_revision = "api:actividad_revision"
    permiso_detalle = "servicios.view_actividad"

    periodo = serializers.IntegerField(source="periodo_id")
    funcionario = serializers.IntegerField(source="funcionario_id")
    delegacion = serializers.IntegerField(source="funcionario.delegacion_id")
    item = serializers.IntegerField(source="item_id")
    fecha = serializers.DateField()


class EvidenciaBandeja(RegistroBandeja):
    ruta_detalle = "api:evidencia_detalle"
    ruta_revision = "api:evidencia_revision"
    permiso_detalle = "servicios.view_evidencia"

    periodo = serializers.IntegerField(source="actividad.periodo_id")
    actividad = serializers.IntegerField(source="actividad_id")
    funcionario = serializers.IntegerField(source="actividad.funcionario_id")
    delegacion = serializers.IntegerField(source="actividad.funcionario.delegacion_id")
    cargada_en = serializers.DateTimeField()


class ContadoresBandeja(serializers.Serializer):
    url = serializers.CharField()
    pendientes = serializers.IntegerField()
    revisables = serializers.IntegerField()
    aprobables = serializers.IntegerField()
    bloqueadas = serializers.IntegerField()
    revisadas = serializers.IntegerField()


class IndiceAprobaciones(serializers.Serializer):
    actividades = ContadoresBandeja(allow_null=True)
    evidencias = ContadoresBandeja(allow_null=True)


def _actividades(usuario):
    return actividades_para_revision(_actividades_ambito(usuario), usuario, timezone.localdate()).exclude(estado="anulada")


def _evidencias(usuario):
    consulta = _evidencias_ambito(usuario).select_related("actividad__periodo")
    return evidencias_para_revision(consulta, usuario)


def _privada(respuesta):
    respuesta["Cache-Control"] = "private, no-store"
    return respuesta


def _contadores(consulta, ruta):
    return {
        "url": reverse(ruta),
        **consulta.order_by().aggregate(
            pendientes=Count("pk", filter=Q(estado__in=ESTADOS_EN_REVISION)),
            revisables=Count("pk", filter=Q(situacion="revisable")),
            aprobables=Count("pk", filter=Q(puede_aprobar=True)),
            bloqueadas=Count("pk", filter=Q(situacion="bloqueada")),
            revisadas=Count("pk", filter=Q(situacion="revisada")),
        ),
    }


def _bandeja(request, consulta, clase_filtro, clase_salida, campo_periodo, orden):
    entrada = clase_filtro(data=request.query_params.dict())
    entrada.is_valid(raise_exception=True)
    filtros = entrada.validated_data
    if "estado" in filtros:
        consulta = consulta.filter(estado=filtros["estado"])
    elif "situacion" not in filtros:
        consulta = consulta.filter(estado__in=ESTADOS_EN_REVISION)
    if "situacion" in filtros:
        consulta = consulta.filter(situacion=filtros["situacion"])
    if "periodo" in filtros:
        consulta = consulta.filter(**{campo_periodo: filtros["periodo"]})
    return _privada(_paginar(request, consulta.order_by(orden, "-pk"), clase_salida))


@extend_schema(tags=["Aprobaciones"], summary="Consultar contadores de revisión autorizados",
               responses={200: IndiceAprobaciones, **ERRORES_LECTURA})
@api_view(["GET"])
@permission_classes([AccesoAprobaciones])
def indice(request):
    usuario = request.user
    return _privada(Response({
        "actividades": _contadores(_actividades(usuario), "api:aprobaciones_actividades") if puede_revisar(usuario, "actividad") else None,
        "evidencias": _contadores(_evidencias(usuario), "api:aprobaciones_evidencias") if puede_revisar(usuario, "evidencia") else None,
    }))


@extend_schema(tags=["Aprobaciones"], operation_id="aprobaciones_actividades_list",
               summary="Bandeja de actividades de otros titulares autorizados",
               description="Sin filtros incluye pendientes y antecedentes, también los bloqueados. Las tareas incompletas impiden aprobar.",
               parameters=[FiltroBandejaActividades, *PARAMETROS_PAGINA],
               responses={200: _esquema_pagina("PaginaActividadesBandeja", ActividadBandeja(many=True)), 400: ERROR_400, **ERRORES_DETALLE})
@api_view(["GET"])
@permission_classes([AccesoBandejaActividades])
def actividades(request):
    return _bandeja(request, _actividades(request.user), FiltroBandejaActividades, ActividadBandeja, "periodo_id", "-fecha")


@extend_schema(tags=["Aprobaciones"], operation_id="aprobaciones_evidencias_list", summary="Bandeja de evidencias de terceros",
               description="La evidencia se revisa por su propio estado. Se conserva el archivo y el acceso protegido.",
               parameters=[FiltroBandejaEvidencias, *PARAMETROS_PAGINA],
               responses={200: _esquema_pagina("PaginaEvidenciasBandeja", EvidenciaBandeja(many=True)), 400: ERROR_400, **ERRORES_DETALLE})
@api_view(["GET"])
@permission_classes([AccesoBandejaEvidencias])
def evidencias(request):
    return _bandeja(request, _evidencias(request.user), FiltroBandejaEvidencias, EvidenciaBandeja, "actividad__periodo_id", "-cargada_en")
