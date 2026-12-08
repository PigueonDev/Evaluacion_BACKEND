"""Catálogos de selección para los formularios móviles."""

from django.db.models import Q
from django.http import Http404
from django.urls import reverse
from drf_spectacular.utils import OpenApiExample, extend_schema
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import BasePermission
from rest_framework.response import Response

from institucional.models import Cargo, Delegacion, Funcionario, Territorio, UnidadMunicipal
from laserena.permisos import acotar_ambito, acotar_territorio, es_administrador, perfil_funcionario, permiso_operativo, tiene_ambito_operativo
from organizaciones.models import OrganizacionComunitaria
from organizaciones.selectores import organizaciones_seleccionables
from servicios.catalogos import items_registrables, servicios_activos, subtipos_activos, tipos_activos, unidades_activas
from servicios.models import ItemMedicion, Servicio, SubtipoAtencion, TipoAtencion

from .compromisos import _esquema_pagina
from .views import ERROR_400, ERRORES_DETALLE, ERRORES_LECTURA, PARAMETROS_PAGINA, _obtener, _paginar


class AccesoCatalogos(BasePermission):
    def has_permission(self, request, view):
        return tiene_ambito_operativo(request.user)


class FiltrosCatalogo(serializers.Serializer):
    q = serializers.CharField(required=False, max_length=100)
    activo = serializers.BooleanField(required=False, default=True)


class FiltrosTerritorio(FiltrosCatalogo):
    territorio = serializers.IntegerField(required=False, min_value=1)


class FiltrosFuncionarios(FiltrosCatalogo):
    delegacion = serializers.IntegerField(required=False, min_value=1)
    cargo = serializers.IntegerField(required=False, min_value=1)


class FiltrosItems(FiltrosCatalogo):
    cargo = serializers.IntegerField(required=False, min_value=1)
    funcionario = serializers.IntegerField(required=False, min_value=1)


class FiltrosOrganizaciones(FiltrosTerritorio):
    delegacion = serializers.IntegerField(required=False, min_value=1)


class FiltrosSubtipos(FiltrosCatalogo):
    tipo = serializers.IntegerField(required=False, min_value=1)


class EntradaIndice(serializers.Serializer):
    clave = serializers.CharField()
    url = serializers.CharField()


class IndiceCatalogos(serializers.Serializer):
    catalogos = EntradaIndice(many=True)


def _privada(respuesta):
    respuesta["Cache-Control"] = "private, no-store"
    return respuesta


def _delegaciones(usuario):
    return acotar_ambito(Delegacion.objects.all(), usuario, "pk")


def _funcionarios(usuario):
    return acotar_ambito(Funcionario.objects.all(), usuario, "delegacion_id")


def _territorios(usuario):
    return acotar_territorio(Territorio.objects.all(), usuario, "pk")


def _puede_organizaciones(usuario):
    return any(permiso_operativo(usuario, permiso) for permiso in (
        "organizaciones.view_organizacioncomunitaria", "oficina.add_carta", "oficina.change_carta",
    ))


def _delegaciones_catalogo(usuario, filtros):
    consulta = _delegaciones(usuario).filter(activa=filtros["activo"])
    if "territorio" in filtros:
        territorio = _obtener(_territorios(usuario), filtros["territorio"])
        consulta = consulta.filter(territorio=territorio)
    return consulta


def _funcionarios_catalogo(usuario, filtros):
    if not filtros["activo"] and not permiso_operativo(usuario, "institucional.view_funcionario"):
        raise PermissionDenied()
    consulta = _funcionarios(usuario).filter(activo=filtros["activo"])
    if "delegacion" in filtros:
        delegacion = _obtener(_delegaciones(usuario), filtros["delegacion"])
        consulta = consulta.filter(delegacion=delegacion)
    if "cargo" in filtros:
        consulta = consulta.filter(cargo_id=filtros["cargo"])
    return consulta


def _items(usuario, filtros):
    coordinacion = es_administrador(usuario)
    cargo_id = filtros.get("cargo")
    if "funcionario" in filtros:
        titular = _obtener(_funcionarios(usuario).filter(activo=True), filtros["funcionario"])
        if not coordinacion and perfil_funcionario(usuario).pk != titular.pk:
            raise Http404
        if cargo_id is not None and cargo_id != titular.cargo_id:
            raise Http404
        cargo_id = titular.cargo_id
    if not coordinacion:
        propio = perfil_funcionario(usuario).cargo_id
        if cargo_id is not None and cargo_id != propio:
            raise Http404
        cargo_id = propio
    if cargo_id is not None:
        _obtener(Cargo.objects.all(), cargo_id)
    return items_registrables(cargo_id, activo=filtros["activo"])


def _organizaciones(usuario, filtros):
    if not _puede_organizaciones(usuario):
        raise PermissionDenied()
    consulta = acotar_territorio(OrganizacionComunitaria.objects.all(), usuario, "territorio_id")
    if filtros["activo"]:
        consulta = organizaciones_seleccionables(usuario)
    elif permiso_operativo(usuario, "organizaciones.view_organizacioncomunitaria"):
        consulta = consulta.filter(estado="inactiva")
    else:
        raise PermissionDenied()
    if "delegacion" in filtros:
        delegacion = _obtener(_delegaciones(usuario), filtros["delegacion"])
        consulta = consulta.filter(territorio_id=delegacion.territorio_id)
    if "territorio" in filtros:
        territorio = _obtener(_territorios(usuario), filtros["territorio"])
        consulta = consulta.filter(territorio=territorio)
    return consulta


def _subtipos(usuario, filtros):
    consulta = subtipos_activos() if filtros["activo"] else SubtipoAtencion.objects.filter(activo=False, tipo__activo=True)
    if "tipo" in filtros:
        tipo = _obtener(tipos_activos(), filtros["tipo"])
        consulta = consulta.filter(tipo=tipo)
    return consulta


def _serializer(clase, modelo, campos, **aliases):
    return type(clase, (serializers.ModelSerializer,), {
        "__module__": __name__,
        "Meta": type("Meta", (), {"model": modelo, "fields": ("id", *campos, *aliases)}),
        **{alias: serializers.CharField(source=origen) for alias, origen in aliases.items()},
    })


def _endpoint(clave, titulo, serializer, selector, filtro=FiltrosCatalogo, *, nombre="nombre", busqueda=()):
    @extend_schema(
        tags=["Catálogos"], summary=titulo, operation_id=f"catalogo_{clave.replace('-', '_')}",
        parameters=[filtro, *PARAMETROS_PAGINA],
        responses={200: _esquema_pagina(f"Pagina{serializer.__name__}", serializer(many=True)), 400: ERROR_400, **ERRORES_DETALLE},
    )
    @api_view(["GET"])
    @permission_classes([AccesoCatalogos])
    def lista(request):
        entrada = filtro(data=request.query_params.dict())
        desconocidos = set(entrada.initial_data) - set(entrada.fields) - {"pagina", "tamano", "format"}
        if desconocidos:
            raise ValidationError({campo: "Este filtro no aplica al catálogo." for campo in sorted(desconocidos)})
        entrada.is_valid(raise_exception=True)
        filtros = entrada.validated_data
        consulta = selector(request.user, filtros)
        if filtros.get("q"):
            condicion = Q()
            for campo in (nombre, *busqueda):
                condicion |= Q(**{f"{campo}__icontains": filtros["q"]})
            consulta = consulta.filter(condicion)
        return _privada(_paginar(request, consulta.order_by(nombre, "pk"), serializer))
    return lista


CATALOGOS = {
    "delegaciones": _endpoint("delegaciones", "Delegaciones autorizadas",
        _serializer("DelegacionCatalogo", Delegacion, ("nombre", "slug", "activa", "territorio")), _delegaciones_catalogo, FiltrosTerritorio),
    "cargos": _endpoint("cargos", "Cargos y siglas oficiales",
        _serializer("CargoCatalogo", Cargo, ("nombre", "sigla", "activo")),
        lambda u, f: Cargo.objects.filter(activo=f["activo"]), busqueda=("sigla",)),
    "funcionarios": _endpoint("funcionarios", "Funcionarios seleccionables por delegación",
        _serializer("FuncionarioCatalogo", Funcionario, ("cargo", "delegacion", "activo"), nombre="nombre_completo"),
        _funcionarios_catalogo, FiltrosFuncionarios, nombre="nombre_completo"),
    "servicios": _endpoint("servicios", "Servicios de atención",
        _serializer("ServicioCatalogo", Servicio, ("nombre", "slug", "categoria", "descripcion", "activo")),
        lambda u, f: servicios_activos() if f["activo"] else Servicio.objects.filter(activo=False), busqueda=("slug",)),
    "items": _endpoint("items", "Ítems registrables por cargo",
        _serializer("ItemCatalogoMovil", ItemMedicion, ("nombre", "codigo", "descripcion", "unidad", "activo")),
        _items, FiltrosItems, busqueda=("codigo",)),
    "territorios": _endpoint("territorios", "Territorios autorizados",
        _serializer("TerritorioCatalogo", Territorio, ("nombre", "codigo", "activo")),
        lambda u, f: _territorios(u).filter(activo=f["activo"]), busqueda=("codigo",)),
    "unidades-municipales": _endpoint("unidades-municipales", "Unidades municipales y derivaciones",
        _serializer("UnidadCatalogo", UnidadMunicipal, ("nombre", "sigla", "activa")),
        lambda u, f: unidades_activas() if f["activo"] else UnidadMunicipal.objects.filter(activa=False), busqueda=("sigla",)),
    "organizaciones": _endpoint("organizaciones", "Organizaciones del ámbito territorial",
        _serializer("OrganizacionCatalogo", OrganizacionComunitaria, ("nombre", "territorio", "estado")),
        _organizaciones, FiltrosOrganizaciones),
    "tipos-atencion": _endpoint("tipos-atencion", "Tipos de atención",
        _serializer("TipoAtencionCatalogo", TipoAtencion, ("nombre", "codigo", "activo")),
        lambda u, f: tipos_activos() if f["activo"] else TipoAtencion.objects.filter(activo=False), busqueda=("codigo",)),
    "subtipos-atencion": _endpoint("subtipos-atencion", "Subtipos por tipo de atención activo",
        _serializer("SubtipoAtencionCatalogo", SubtipoAtencion, ("nombre", "codigo", "tipo", "forma", "activo")),
        _subtipos, FiltrosSubtipos, busqueda=("codigo",)),
}


@extend_schema(tags=["Catálogos"], summary="Descubrir catálogos autorizados",
               examples=[OpenApiExample("Índice sintético", value={"catalogos": [{"clave": "servicios", "url": "/api/catalogos/servicios/"}]}, response_only=True)],
               responses={200: IndiceCatalogos, **ERRORES_LECTURA})
@api_view(["GET"])
@permission_classes([AccesoCatalogos])
def indice(request):
    return _privada(Response({"catalogos": [
        {"clave": clave, "url": reverse(f"api:catalogo_{clave.replace('-', '_')}")}
        for clave in CATALOGOS if clave != "organizaciones" or _puede_organizaciones(request.user)
    ]}))
