"""API móvil del Tubo. Las escrituras se validan con los formularios del portal."""

from contextlib import contextmanager
from hashlib import sha256

from django.core.exceptions import ValidationError as ErrorFormulario
from django.core.serializers.json import DjangoJSONEncoder
from django.db import OperationalError, connection, transaction
from django.db.models import Q
from django.utils import timezone
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.response import Response

from laserena.permisos import PermisoActividad, es_administrador, es_supervisor, perfil_delegado, permiso_modelo
from servicios.forms import CompromisoForm
from servicios.models import Compromiso, HistorialCompromiso
from servicios.transacciones import (
    actualizar_compromiso, compromisos_ambito, publicar_compromiso,
    puede_editar_tubo, puede_publicar_tubo, reasignar_compromiso,
)
from servicios.views import _actividades_ambito, _delegacion_usuario

from .serializers import ActividadAdminSerializer, ActividadUsuarioSerializer, ErrorSerializer
from .views import (
    ERRORES_DETALLE, ERRORES_ESCRITURA, PARAMETROS_PAGINA, _obtener,
    _paginar, _segun_perfil, _serializer_actividad,
)


PermisoModeloCompromiso = permiso_modelo("servicios.compromiso")


class PermisoCompromiso(PermisoModeloCompromiso):
    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return request.method != "POST" or puede_publicar_tubo(request.user)


class PermisoReasignar(BasePermission):
    def has_permission(self, request, view):
        return bool(perfil_delegado(request.user))


class CompromisoSerializer(serializers.ModelSerializer):
    delegacion = serializers.IntegerField(source="delegacion_id")
    responsable = serializers.IntegerField(source="responsable_id")
    area_apoyo = serializers.IntegerField(source="area_apoyo_id", allow_null=True)
    territorio = serializers.CharField()

    class Meta:
        model = Compromiso
        fields = (
            "id", "codigo", "delegacion", "responsable", "fecha_solicitud", "ambito", "origen",
            "solicitante", "territorio", "area_apoyo", "descripcion", "fecha_comprometida", "estado",
            "observacion", "activo", "creado_en",
        )


class CompromisoAdminSerializer(CompromisoSerializer):
    class Meta(CompromisoSerializer.Meta):
        fields = (*CompromisoSerializer.Meta.fields, "rut", "telefono")


class HistorialSerializer(serializers.ModelSerializer):
    autor = serializers.IntegerField(source="autor_id")

    class Meta:
        model = HistorialCompromiso
        fields = ("id", "estado_anterior", "estado_nuevo", "autor", "observacion", "fecha")


class EntradaEstricta(serializers.Serializer):
    def to_internal_value(self, data):
        if isinstance(data, dict):
            desconocidos = data.keys() - self.fields.keys()
            if desconocidos:
                raise ValidationError({campo: "Este campo no se admite." for campo in sorted(desconocidos)})
        return super().to_internal_value(data)


class PublicarEntrada(EntradaEstricta):
    delegacion = serializers.IntegerField(min_value=1)
    responsable = serializers.IntegerField(min_value=1)
    fecha_solicitud = serializers.DateField(required=False)
    ambito = serializers.ChoiceField(choices=Compromiso.AMBITOS, required=False)
    origen = serializers.CharField(max_length=160)
    solicitante = serializers.CharField(max_length=160)
    rut = serializers.CharField(required=False, allow_blank=True)
    telefono = serializers.CharField(required=False, allow_blank=True)
    territorio = serializers.CharField(max_length=160)
    area_apoyo = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    descripcion = serializers.CharField()
    fecha_comprometida = serializers.DateField()
    observacion = serializers.CharField(required=False, allow_blank=True)


class EditarEntrada(PublicarEntrada):
    estado = serializers.ChoiceField(choices=Compromiso.ESTADOS, required=False)
    observacion_cambio = serializers.CharField(required=False, allow_blank=True)


class ReasignarEntrada(EntradaEstricta):
    responsable = serializers.IntegerField(min_value=1)
    motivo = serializers.CharField(max_length=280)


class ConflictoCompromiso(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "El compromiso cambió o hay una escritura concurrente. Consulta su estado antes de reintentar."


def _version(request, compromiso):
    valores = [campo.value_from_object(compromiso) for campo in Compromiso._meta.concrete_fields]
    revision = compromiso.historial.order_by("-pk").values_list("pk", flat=True).first()
    huella = DjangoJSONEncoder().encode([valores, revision, compromiso.territorio, es_administrador(request.user)])
    return '"' + sha256(huella.encode()).hexdigest() + '"'


def _verificar_version(request, compromiso):
    version = request.headers.get("If-Match")
    if not version:
        raise ValidationError({"If-Match": "Envía el ETag de la última consulta de detalle."})
    if version != _version(request, compromiso):
        raise ConflictoCompromiso()


@contextmanager
def _controlar_contencion(conflicto=ConflictoCompromiso):
    try:
        yield
    except OperationalError as error:
        sqlite = getattr(error.__cause__, "sqlite_errorcode", 0) & 0xff
        mysql = error.args[0] if error.args else None
        if (connection.vendor == "sqlite" and sqlite in (5, 6)) or (
            connection.vendor == "mysql" and mysql in (1205, 1213)
        ):
            raise conflicto() from error
        raise


def _validar_formulario(formulario):
    if not formulario.is_valid():
        raise ErrorFormulario({campo: errores for campo, errores in formulario.errors.as_data().items()})


def _salida(request):
    return CompromisoAdminSerializer if es_administrador(request.user) else CompromisoSerializer


def _respuesta(request, compromiso, codigo=status.HTTP_200_OK):
    return Response(
        _salida(request)(compromiso).data, status=codigo,
        headers={"ETag": _version(request, compromiso), "Cache-Control": "private, no-store"},
    )


SALIDA = _segun_perfil("CompromisoSegunPerfil", CompromisoAdminSerializer, CompromisoSerializer)
LISTADO = _segun_perfil("CompromisoSegunPerfil", CompromisoAdminSerializer, CompromisoSerializer, True)
IF_MATCH = OpenApiParameter("If-Match", str, OpenApiParameter.HEADER, required=True, description="ETag exacto del detalle.")
ETAG = OpenApiParameter("ETag", str, OpenApiParameter.HEADER, response=[200, 201], description="Versión del compromiso.")
CONFLICTO = OpenApiResponse(ErrorSerializer, description="Versión desactualizada o contención de escritura.")


def _esquema_pagina(nombre, resultados):
    return inline_serializer(nombre, fields={
        "total": serializers.IntegerField(),
        "siguiente": serializers.URLField(allow_null=True),
        "anterior": serializers.URLField(allow_null=True),
        "resultados": resultados,
    })


class FiltrosCompromisos(serializers.Serializer):
    q = serializers.CharField(max_length=160, required=False)
    estado = serializers.ChoiceField(choices=Compromiso.ESTADOS, required=False)
    desde = serializers.DateField(required=False)
    hasta = serializers.DateField(required=False)
    responsable = serializers.IntegerField(min_value=1, required=False)
    vencidos = serializers.BooleanField(required=False)

    def validate(self, attrs):
        if "desde" in attrs and "hasta" in attrs and attrs["hasta"] < attrs["desde"]:
            raise ValidationError({"hasta": "La fecha final debe ser igual o posterior a la inicial."})
        return attrs


def _filtrar_compromisos(request, queryset):
    entrada = FiltrosCompromisos(data=request.query_params.dict())
    entrada.is_valid(raise_exception=True)
    filtros = entrada.validated_data
    if "q" in filtros:
        texto = filtros["q"]
        queryset = queryset.filter(
            Q(codigo__icontains=texto) | Q(solicitante__icontains=texto) |
            Q(descripcion__icontains=texto) | Q(responsable__nombre_completo__icontains=texto)
        )
    if "responsable" in filtros:
        if not (es_administrador(request.user) or es_supervisor(request.user)):
            raise PermissionDenied()
        queryset = queryset.filter(responsable_id=filtros["responsable"])
    if "estado" in filtros:
        queryset = queryset.filter(estado=filtros["estado"])
    if "desde" in filtros:
        queryset = queryset.filter(fecha_comprometida__gte=filtros["desde"])
    if "hasta" in filtros:
        queryset = queryset.filter(fecha_comprometida__lte=filtros["hasta"])
    if filtros.get("vencidos"):
        queryset = queryset.filter(estado__in=Compromiso.ESTADOS_ABIERTOS, fecha_comprometida__lt=timezone.localdate())
    return queryset


@extend_schema(methods=["GET"], operation_id="compromisos_list", tags=["Compromisos"], summary="Listar compromisos activos",
               parameters=[FiltrosCompromisos, *PARAMETROS_PAGINA],
               responses={200: _esquema_pagina("PaginaCompromisos", LISTADO), **ERRORES_ESCRITURA})
@extend_schema(methods=["POST"], tags=["Compromisos"], summary="Publicar un compromiso",
               request=PublicarEntrada, parameters=[ETAG],
               responses={201: SALIDA, **ERRORES_ESCRITURA, 409: CONFLICTO})
@api_view(["GET", "POST"])
@parser_classes([JSONParser])
@permission_classes([PermisoCompromiso])
def compromisos_lista(request):
    if request.method in SAFE_METHODS:
        queryset = _filtrar_compromisos(request, compromisos_ambito(request.user))
        respuesta = _paginar(request, queryset.order_by("fecha_comprometida", "creado_en", "pk"), _salida(request))
        respuesta["Cache-Control"] = "private, no-store"
        return respuesta

    entrada = PublicarEntrada(data=request.data)
    entrada.is_valid(raise_exception=True)
    formulario = CompromisoForm(entrada.validated_data, delegacion=_delegacion_usuario(request.user))
    _validar_formulario(formulario)
    with _controlar_contencion():
        compromiso = publicar_compromiso(formulario, request.user)
    return _respuesta(request, compromiso, status.HTTP_201_CREATED)


@extend_schema(methods=["GET"], tags=["Compromisos"], summary="Consultar el detalle de un compromiso",
               parameters=[ETAG], responses={200: SALIDA, **ERRORES_DETALLE})
@extend_schema(methods=["PATCH"], tags=["Compromisos"], summary="Actualizar parcialmente un compromiso",
               description="El Administrativo puede editar los compromisos propios. Coordinación puede editar en todo el municipio.",
               request=EditarEntrada, parameters=[IF_MATCH, ETAG],
               responses={200: SALIDA, **ERRORES_ESCRITURA, 409: CONFLICTO})
@api_view(["GET", "PATCH"])
@parser_classes([JSONParser])
@permission_classes([PermisoCompromiso])
def compromiso_detalle(request, pk):
    if request.method in SAFE_METHODS:
        compromiso = _obtener(compromisos_ambito(request.user, solo_activos=False), pk)
        return _respuesta(request, compromiso)

    with _controlar_contencion(), transaction.atomic():
        queryset = compromisos_ambito(request.user, solo_activos=False, bloquear=True)
        compromiso = get_object_or_404(queryset, pk=pk)
        if not puede_editar_tubo(request.user, compromiso):
            raise PermissionDenied("Solo puedes modificar compromisos bajo tu responsabilidad.")
        _verificar_version(request, compromiso)
        if not compromiso.abierto:
            raise ValidationError({"estado": "Solo se editan compromisos abiertos y activos."})
        entrada = EditarEntrada(data=request.data, partial=True)
        entrada.is_valid(raise_exception=True)
        datos = entrada.validated_data
        if not datos:
            raise ValidationError("Indica al menos un campo para actualizar.")
        opciones = {
            "instance": compromiso, "delegacion": _delegacion_usuario(request.user), "edicion": True,
            "mantener_responsable": not es_administrador(request.user),
        }
        inicial = CompromisoForm(**opciones).initial
        if opciones["mantener_responsable"] and "responsable" in datos and datos["responsable"] != compromiso.responsable_id:
            raise PermissionDenied("La transferencia de responsabilidad requiere una reasignación autorizada.")
        anterior = (compromiso.estado, compromiso.responsable_id, compromiso.delegacion_id)
        formulario = CompromisoForm({**inicial, **datos}, **opciones)
        _validar_formulario(formulario)
        compromiso = actualizar_compromiso(formulario, request.user, anterior)
        return _respuesta(request, compromiso)


@extend_schema(tags=["Compromisos"], summary="Consultar el historial de un compromiso",
               parameters=PARAMETROS_PAGINA,
               responses={200: _esquema_pagina("PaginaHistorialCompromiso", HistorialSerializer(many=True)),
                          **ERRORES_DETALLE})
@api_view(["GET"])
@permission_classes([PermisoCompromiso])
def compromiso_historial(request, pk):
    queryset = compromisos_ambito(request.user, solo_activos=False)
    _obtener(queryset, pk)
    historial = HistorialCompromiso.objects.filter(compromiso__in=queryset.filter(pk=pk)).order_by("fecha", "pk")
    return _paginar(request, historial, HistorialSerializer)


@extend_schema(tags=["Compromisos"], summary="Consultar las actividades vinculadas",
               parameters=PARAMETROS_PAGINA,
               responses={
                   200: _esquema_pagina("PaginaActividadesCompromiso", _segun_perfil(
                       "ActividadSegunPerfil", ActividadAdminSerializer, ActividadUsuarioSerializer, True,
                   )),
                   **ERRORES_DETALLE,
               })
@api_view(["GET"])
@permission_classes([PermisoCompromiso, PermisoActividad])
def compromiso_actividades(request, pk):
    compromiso = _obtener(compromisos_ambito(request.user, solo_activos=False), pk)
    actividades = _actividades_ambito(request.user).filter(compromiso=compromiso).select_related(
        "derivado_a", "revisada_por",
    ).prefetch_related("tareas").order_by("-fecha", "-pk")
    return _paginar(request, actividades, _serializer_actividad(request))


@extend_schema(tags=["Compromisos"], summary="Reasignar un compromiso abierto",
               description="Solo el Delegado activo puede transferir a otro funcionario activo de su delegación.",
               request=ReasignarEntrada, parameters=[IF_MATCH, ETAG],
               responses={200: SALIDA, **ERRORES_ESCRITURA, 409: CONFLICTO})
@api_view(["POST"])
@parser_classes([JSONParser])
@permission_classes([PermisoReasignar])
def compromiso_reasignar(request, pk):
    _obtener(compromisos_ambito(request.user, solo_activos=False), pk)
    entrada = ReasignarEntrada(data=request.data)
    entrada.is_valid(raise_exception=True)
    with _controlar_contencion():
        compromiso = reasignar_compromiso(
            pk, entrada.validated_data["responsable"], request.user, entrada.validated_data["motivo"],
            verificar=lambda actual: _verificar_version(request, actual),
        )
    return _respuesta(request, compromiso)
