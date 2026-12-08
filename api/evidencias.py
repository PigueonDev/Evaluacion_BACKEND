"""Carga, consulta, entrega privada y revisión de capturas desde clientes móviles."""

from pathlib import PurePosixPath
from uuid import UUID

from django.http import Http404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiExample, OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import serializers
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.response import Response
from rest_framework.reverse import reverse

from laserena.archivos import TIPOS_IMAGEN, entregar_archivo_privado
from laserena.permisos import APROBAR, permiso_modelo, puede_registrar_actividades
from servicios.forms import EvidenciaForm, RevisionEvidenciaForm
from servicios.models import Evidencia, TAMANO_MAXIMO_EVIDENCIA
from servicios.transacciones import (
    ConflictoCargaEvidencia, cargar_evidencia, es_propio, reenviar_evidencia, revisar_evidencia,
)
from servicios.views import _actividades_ambito, _evidencias_ambito

from .compromisos import EntradaEstricta, _controlar_contencion, _esquema_pagina, _validar_formulario
from .serializers import ErrorSerializer
from .views import ERRORES_DETALLE, ERRORES_ESCRITURA, PARAMETROS_PAGINA, _obtener, _paginar

PermisoEvidencia = permiso_modelo("servicios.evidencia")
PermisoRevisionEvidencia = permiso_modelo("servicios.evidencia", {"POST": APROBAR})


class PermisoReenvioEvidencia(BasePermission):
    def has_permission(self, request, view):
        return puede_registrar_actividades(request.user)


class EvidenciaSerializer(serializers.ModelSerializer):
    actividad = serializers.IntegerField(source="actividad_id")
    tarea = serializers.IntegerField(source="tarea_id", allow_null=True)
    archivo = serializers.SerializerMethodField()

    class Meta:
        model = Evidencia
        fields = ("id", "actividad", "tarea", "texto_tarea", "estado", "observacion", "cargada_en", "archivo")

    def get_archivo(self, evidencia) -> str:
        return reverse("api:evidencia_archivo", args=[evidencia.pk], request=self.context.get("request"))


class CargaEvidenciaEntrada(serializers.Serializer):
    texto_tarea = serializers.CharField(max_length=280, help_text="Texto de una tarea realizada o texto libre.")
    archivo = serializers.FileField(help_text=f"JPEG, PNG o WebP, hasta {TAMANO_MAXIMO_EVIDENCIA} bytes.")


class RevisionEvidenciaEntrada(EntradaEstricta):
    decision = serializers.ChoiceField(choices=RevisionEvidenciaForm.base_fields["decision"].choices)
    motivo = serializers.CharField(
        required=False, allow_blank=True, max_length=RevisionEvidenciaForm.base_fields["motivo"].max_length,
        help_text="Obligatorio al rechazar o solicitar antecedentes.",
    )


class ConflictoEvidencia(APIException):
    status_code = 409
    default_detail = "Hay una escritura concurrente. Consulta el recurso antes de reintentar."


CLAVE = OpenApiParameter(
    "Idempotency-Key", OpenApiTypes.UUID, OpenApiParameter.HEADER,
    description="UUID estable en reintentos de la misma carga. Una operación nueva usa otro UUID.",
)
CONFLICTO = OpenApiResponse(ErrorSerializer, description="Escritura concurrente o clave reutilizada con otro contenido.")
ERRORES_MUTACION = {**ERRORES_ESCRITURA, 409: CONFLICTO}
PAGINA = _esquema_pagina("PaginaEvidencias", EvidenciaSerializer(many=True))


def _respuesta(request, evidencia, codigo=200):
    return Response(EvidenciaSerializer(evidencia, context={"request": request}).data, status=codigo,
                    headers={"Cache-Control": "private, no-store"})


def _clave(request):
    valor = request.headers.get("Idempotency-Key")
    if valor is None:
        return None
    try:
        return UUID(valor)
    except ValueError as error:
        raise ValidationError({"Idempotency-Key": "Envía un UUID válido."}) from error


@extend_schema(methods=["GET"], operation_id="actividad_evidencias_list", tags=["Evidencias"],
               summary="Listar evidencias de una actividad", parameters=PARAMETROS_PAGINA,
               responses={200: PAGINA, **ERRORES_DETALLE})
@extend_schema(methods=["POST"], tags=["Evidencias"], summary="Cargar una fotografía privada",
               request={"multipart/form-data": CargaEvidenciaEntrada}, parameters=[CLAVE],
               responses={200: EvidenciaSerializer, 201: EvidenciaSerializer, **ERRORES_MUTACION,
                          415: OpenApiResponse(ErrorSerializer, description="La carga requiere multipart/form-data.")})
@api_view(["GET", "POST"])
@parser_classes([MultiPartParser])
@permission_classes([PermisoEvidencia])
def actividad_evidencias(request, pk):
    actividad = _obtener(_actividades_ambito(request.user), pk)
    if request.method in SAFE_METHODS:
        evidencias = _evidencias_ambito(request.user).filter(actividad=actividad).order_by("-cargada_en", "-pk")
        respuesta = _paginar(request, evidencias, EvidenciaSerializer)
        respuesta["Cache-Control"] = "private, no-store"
        return respuesta
    if not es_propio(request.user, actividad.funcionario_id):
        raise PermissionDenied()
    clave = _clave(request)
    formulario = EvidenciaForm(request.data, request.FILES)
    _validar_formulario(formulario)
    try:
        with _controlar_contencion(ConflictoEvidencia):
            evidencia, creada = cargar_evidencia(
                actividad, formulario.cleaned_data["texto_tarea"], formulario.cleaned_data["archivo"], request.user, clave=clave,
            )
    except ConflictoCargaEvidencia as error:
        raise ConflictoEvidencia(error.messages[0]) from error
    return _respuesta(request, evidencia, 201 if creada else 200)


@extend_schema(tags=["Evidencias"], summary="Consultar la evidencia", responses={200: EvidenciaSerializer, **ERRORES_DETALLE})
@api_view(["GET"])
@permission_classes([PermisoEvidencia])
def evidencia_detalle(request, pk):
    return _respuesta(request, _obtener(_evidencias_ambito(request.user), pk))


@extend_schema(tags=["Evidencias"], summary="Descargar la fotografía privada con JWT",
               responses={(200, tipo): OpenApiTypes.BINARY for tipo in TIPOS_IMAGEN.values()} | ERRORES_DETALLE)
@api_view(["GET"])
@permission_classes([PermisoEvidencia])
def evidencia_archivo(request, pk):
    evidencia = _obtener(_evidencias_ambito(request.user), pk)
    ruta = evidencia.archivo.name or ""
    if not ruta.startswith("evidencias/"):
        raise Http404
    extension = PurePosixPath(ruta).suffix.lower()
    nombre = f"evidencia-{evidencia.pk}{extension if extension in TIPOS_IMAGEN else ''}"
    return entregar_archivo_privado(ruta, nombre=nombre)


@extend_schema(tags=["Evidencias"], summary="Revisar una evidencia",
               request=RevisionEvidenciaEntrada,
               examples=[OpenApiExample("Antecedentes sintéticos", value={"decision": "solicitar", "motivo": "Aclarar la fecha."})],
               responses={200: EvidenciaSerializer, **ERRORES_MUTACION})
@api_view(["POST"])
@parser_classes([JSONParser])
@permission_classes([PermisoRevisionEvidencia])
def evidencia_revision(request, pk):
    evidencia = _obtener(_evidencias_ambito(request.user), pk)
    entrada = RevisionEvidenciaEntrada(data=request.data)
    entrada.is_valid(raise_exception=True)
    formulario = RevisionEvidenciaForm(entrada.validated_data)
    _validar_formulario(formulario)
    with _controlar_contencion(ConflictoEvidencia):
        evidencia = revisar_evidencia(evidencia, usuario=request.user, **formulario.cleaned_data)
    return _respuesta(request, evidencia)


@extend_schema(tags=["Evidencias"], summary="Devolver una evidencia con antecedentes a revisión",
               request=None, responses={200: EvidenciaSerializer, **ERRORES_MUTACION})
@api_view(["POST"])
@parser_classes([JSONParser])
@permission_classes([PermisoReenvioEvidencia])
def evidencia_reenvio(request, pk):
    evidencia = _obtener(_evidencias_ambito(request.user), pk)
    if request.data:
        raise ValidationError("El reenvío no recibe campos ni un archivo nuevo.")
    with _controlar_contencion(ConflictoEvidencia):
        evidencia, _ = reenviar_evidencia(evidencia, request.user)
    return _respuesta(request, evidencia)
