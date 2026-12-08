"""Lectura móvil sobre el motor oficial de desempeño."""

from collections import defaultdict

from django.db.models import Q
from django.http import Http404
from django.urls import reverse
from django.utils import timezone
from drf_spectacular.utils import OpenApiExample, PolymorphicProxySerializer, extend_schema
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import BasePermission
from rest_framework.response import Response

from institucional.models import Delegacion
from laserena.permisos import (
    es_administrador, es_supervisor, perfil_funcionario, permiso_operativo, tiene_ambito_operativo,
)
from oficina.models import AjusteMeta
from oficina.transacciones import dias_ausente
from servicios.desempeno import DatosDesempeno, metas_vigentes, periodo_del_panel, resumen_equipo, resumen_funcionario
from servicios.informes import colaboradores_con_historial, colaboradores_visibles, datos_notificaciones
from servicios.models import Meta, Periodo
from servicios.transacciones import compromisos_ambito
from servicios.views import plazos_compromisos

from .compromisos import _esquema_pagina
from .paginacion import Paginacion
from .serializers_indicadores import (
    IndicadorColectivoSerializer, IndicadorPersonalSerializer, MetaDetalleSerializer, MetaSerializer,
    NotificacionSerializer, PeriodoSerializer, SEMAFOROS, TIPOS_NOTIFICACION,
)
from .views import ERROR_400, ERRORES_DETALLE, PARAMETROS_PAGINA, _obtener, _paginar


class AccesoIndicadores(BasePermission):
    def has_permission(self, request, view):
        return tiene_ambito_operativo(request.user)


class AccesoColectivo(AccesoIndicadores):
    def has_permission(self, request, view):
        return super().has_permission(request, view) and _supervisa(request.user)


class FiltroPeriodos(serializers.Serializer):
    estado = serializers.ChoiceField(choices=Periodo.ESTADOS, required=False)
    vigente = serializers.BooleanField(required=False, help_text="Selecciona el período utilizado por el panel.")


class FiltroPeriodo(serializers.Serializer):
    periodo = serializers.IntegerField(required=False, min_value=1, help_text="Trimestre. Por defecto, el del panel.")


class FiltroCargo(FiltroPeriodo):
    cargo = serializers.IntegerField(required=False, min_value=1)


class FiltroEquipo(FiltroCargo):
    delegacion = serializers.IntegerField(required=False, min_value=1)


class FiltroMetas(FiltroEquipo):
    funcionario = serializers.IntegerField(required=False, min_value=1)


class FiltroDelegaciones(FiltroEquipo):
    semaforo = serializers.ChoiceField(choices=SEMAFOROS, required=False)


class FiltroNotificaciones(serializers.Serializer):
    tipo = serializers.ChoiceField(choices=TIPOS_NOTIFICACION, required=False)


ERRORES_FILTRO = {400: ERROR_400, **ERRORES_DETALLE}
TAG = ["Metas e indicadores"]
RESPUESTA_GENERAL = PolymorphicProxySerializer(
    component_name="IndicadorPorPerfil",
    serializers=[IndicadorPersonalSerializer, IndicadorColectivoSerializer], resource_type_field_name=None,
)


def _supervisa(usuario):
    return es_administrador(usuario) or es_supervisor(usuario)


def _filtros(request, clase):
    serializer = clase(data=request.query_params.dict())
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


def _privada(respuesta):
    respuesta["Cache-Control"] = "private, no-store"
    return respuesta


def _json(serializer, datos):
    return _privada(Response(serializer(datos).data))


def _periodo(filtros, hoy, *, requerido=True):
    if "periodo" in filtros:
        return _obtener(Periodo.objects.prefetch_related("dias_no_computables"), filtros["periodo"])
    periodo = periodo_del_panel(hoy) or Periodo.objects.first()
    if requerido and periodo is None:
        raise Http404
    return periodo


def _delegaciones(usuario):
    consulta = Delegacion.objects.all()
    if not es_administrador(usuario):
        consulta = consulta.filter(pk=perfil_funcionario(usuario).delegacion_id)
    return consulta.order_by("nombre", "pk")


def _filtrar_colaboradores(usuario, filtros):
    visibles = colaboradores_visibles(usuario)
    if "delegacion" in filtros:
        delegacion = _obtener(_delegaciones(usuario), filtros["delegacion"])
        visibles = visibles.filter(delegacion=delegacion)
    if "cargo" in filtros:
        visibles = visibles.filter(cargo_id=filtros["cargo"])
        if not visibles.exists():
            raise Http404
    return visibles


def _contexto(periodo, instante):
    corte = min(timezone.localtime(instante).date(), periodo.fecha_termino)
    return {
        "periodo": periodo, "consultado_en": instante, "fecha_corte": corte,
        "esperado": periodo.avance_esperado_decimal(corte), "dias_transcurridos": periodo.dias_transcurridos(corte),
    }


def _configuracion(fila):
    if not fila["filas"]:
        return "sin_metas"
    return "incompleta" if fila["items_faltantes"] or fila["suma_ponderadores"] != 100 else "completa"


def _personal(funcionario, contexto):
    periodo = contexto["periodo"]
    fila = resumen_funcionario(funcionario, periodo, contexto["fecha_corte"])
    configuracion = _configuracion(fila)
    if configuracion == "sin_metas":
        fila.update(total=None, gestion=None, suma_ponderadores=None, cumple_minimo=None)
    ajustes = AjusteMeta.objects.filter(
        ausencia__funcionario=funcionario, ausencia__periodo=periodo, ausencia__estado="vigente",
    ).order_by("meta_id", "pk")
    return _json(IndicadorPersonalSerializer, {
        **contexto, **fila, "configuracion": configuracion, "ajustes_autorizados": ajustes,
        "ausencias_computables": dias_ausente(funcionario, periodo),
    })


def _colectivo(funcionarios, contexto, delegacion=None, *, datos=None):
    equipo = resumen_equipo(funcionarios, contexto["periodo"], contexto["fecha_corte"], datos=datos)
    con_metas = sum(bool(fila["filas"]) for fila in equipo["filas"])
    return {
        **contexto, "ambito": "delegacion" if delegacion else "municipal", "delegacion": delegacion,
        "promedio": equipo["promedio"] if con_metas else None, "semaforo": equipo["semaforo_promedio"],
        "cumple_colectivo": equipo["cumple_colectivo"] if con_metas else None,
        "colaboradores": len(equipo["filas"]), "colaboradores_con_metas": con_metas, "ingresos": equipo["ingresos"],
    }


def _metas_visibles(visibles):
    return Meta.objects.filter(
        Q(funcionario_id__in=visibles.order_by().values("pk")) |
        Q(funcionario__isnull=True, cargo_id__in=visibles.order_by().values("cargo_id")),
    ).select_related("item")


def _metas_efectivas(funcionario, periodo):
    return {meta.pk for meta in metas_vigentes(funcionario, periodo)}


@extend_schema(tags=TAG, operation_id="periodos_list", summary="Listar trimestres disponibles",
               parameters=[FiltroPeriodos, *PARAMETROS_PAGINA],
               responses={200: _esquema_pagina("PaginaPeriodos", PeriodoSerializer(many=True)), **ERRORES_FILTRO})
@api_view(["GET"])
@permission_classes([AccesoIndicadores])
def periodos_lista(request):
    filtros = _filtros(request, FiltroPeriodos)
    periodos = Periodo.objects.prefetch_related("dias_no_computables").order_by("-fecha_inicio", "-pk")
    if "estado" in filtros:
        periodos = periodos.filter(estado=filtros["estado"])
    if "vigente" in filtros:
        vigente = periodo_del_panel(timezone.localdate())
        criterio = Q(pk=vigente.pk if vigente else None)
        periodos = periodos.filter(criterio if filtros["vigente"] else ~criterio)
    return _privada(_paginar(request, periodos, PeriodoSerializer))


@extend_schema(tags=TAG, summary="Consultar trimestre y calendario laboral",
               examples=[OpenApiExample("Trimestre sintético", value={
                   "id": 12, "nombre": "Trimestre sintético", "fecha_inicio": "2026-04-01", "fecha_termino": "2026-06-30",
                   "estado": "cerrado", "dias_laborales": 63, "tope_item": "120.00", "tope_cumplimiento": "150.00",
                   "umbral_colectivo": "80.00", "umbral_ambar": "60.00",
               }, response_only=True)],
               responses={200: PeriodoSerializer, **ERRORES_DETALLE})
@api_view(["GET"])
@permission_classes([AccesoIndicadores])
def periodo_detalle(request, pk):
    return _json(PeriodoSerializer, _obtener(Periodo.objects.prefetch_related("dias_no_computables"), pk))


@extend_schema(tags=TAG, operation_id="metas_list", summary="Listar metas autorizadas",
               description="Para un funcionario muestra la meta personal o la de su cargo cuando no hay personal.",
               parameters=[FiltroMetas, *PARAMETROS_PAGINA],
               responses={200: _esquema_pagina("PaginaMetas", MetaSerializer(many=True)), **ERRORES_FILTRO})
@api_view(["GET"])
@permission_classes([AccesoIndicadores])
def metas_lista(request):
    filtros = _filtros(request, FiltroMetas)
    periodo = _periodo(filtros, timezone.localdate(), requerido=False)
    visibles = _filtrar_colaboradores(request.user, filtros)
    metas = _metas_visibles(visibles).filter(periodo=periodo).order_by("item__nombre", "pk")
    funcionario = None
    if "funcionario" in filtros:
        funcionario = _obtener(visibles, filtros["funcionario"])
    elif not _supervisa(request.user):
        funcionario = _obtener(visibles, perfil_funcionario(request.user).pk)
    if funcionario and periodo:
        metas = metas.filter(pk__in=_metas_efectivas(funcionario, periodo))
    return _privada(_paginar(request, metas, MetaSerializer))


@extend_schema(tags=TAG, summary="Consultar meta y versiones de su configuración",
               responses={200: MetaDetalleSerializer, **ERRORES_DETALLE})
@api_view(["GET"])
@permission_classes([AccesoIndicadores])
def meta_detalle(request, pk):
    meta = _obtener(_metas_visibles(colaboradores_visibles(request.user)).select_related("periodo").prefetch_related("versiones"), pk)
    if not _supervisa(request.user) and pk not in _metas_efectivas(perfil_funcionario(request.user), meta.periodo):
        raise Http404
    return _json(MetaDetalleSerializer, meta)


@extend_schema(tags=TAG, summary="Consultar el indicador del ámbito predeterminado",
               description="Coordinación recibe el municipal, un Supervisor el de su delegación y un Administrativo el propio.",
               parameters=[FiltroEquipo], responses={200: RESPUESTA_GENERAL, **ERRORES_FILTRO})
@api_view(["GET"])
@permission_classes([AccesoIndicadores])
def indicadores(request):
    filtros = _filtros(request, FiltroEquipo)
    ahora = timezone.now()
    contexto = _contexto(_periodo(filtros, timezone.localtime(ahora).date()), ahora)
    visibles = _filtrar_colaboradores(request.user, filtros).filter(activo=True)
    if not _supervisa(request.user):
        return _personal(_obtener(visibles, perfil_funcionario(request.user).pk), contexto)
    delegacion_id = filtros.get("delegacion")
    if not es_administrador(request.user):
        delegacion_id = perfil_funcionario(request.user).delegacion_id
    delegacion = _obtener(_delegaciones(request.user), delegacion_id) if delegacion_id else None
    return _json(IndicadorColectivoSerializer, _colectivo(visibles, contexto, delegacion))


@extend_schema(tags=TAG, summary="Consultar cumplimiento personal", parameters=[FiltroPeriodo],
               responses={200: IndicadorPersonalSerializer, **ERRORES_FILTRO})
@api_view(["GET"])
@permission_classes([AccesoIndicadores])
def indicadores_personales(request):
    perfil = perfil_funcionario(request.user)
    if perfil is None or not perfil.activo:
        raise Http404
    return _indicador_funcionario(request, perfil.pk)


@extend_schema(tags=TAG, summary="Consultar cumplimiento de un colaborador autorizado", parameters=[FiltroPeriodo],
               responses={200: IndicadorPersonalSerializer, **ERRORES_FILTRO})
@api_view(["GET"])
@permission_classes([AccesoIndicadores])
def indicador_funcionario(request, pk):
    return _indicador_funcionario(request, pk)


def _indicador_funcionario(request, pk):
    ahora = timezone.now()
    periodo = _periodo(_filtros(request, FiltroPeriodo), timezone.localtime(ahora).date())
    visibles = colaboradores_visibles(request.user)
    if periodo.estado == "cerrado":
        visibles = colaboradores_con_historial(visibles, [periodo.pk])
    else:
        visibles = visibles.filter(activo=True)
    return _personal(_obtener(visibles, pk), _contexto(periodo, ahora))


def _por_delegacion(delegaciones, visibles, contexto):
    grupos = defaultdict(list)
    funcionarios = list(visibles.filter(activo=True, delegacion_id__in=[d.pk for d in delegaciones]))
    for funcionario in funcionarios:
        grupos[funcionario.delegacion_id].append(funcionario)
    datos = DatosDesempeno(funcionarios, contexto["periodo"])
    return [_colectivo(grupos[d.pk], contexto, d, datos=datos) for d in delegaciones]


@extend_schema(tags=TAG, operation_id="indicadores_delegaciones_list", summary="Listar cumplimiento colectivo",
               parameters=[FiltroDelegaciones, *PARAMETROS_PAGINA],
               responses={200: _esquema_pagina("PaginaIndicadoresDelegaciones", IndicadorColectivoSerializer(many=True)),
                          **ERRORES_FILTRO})
@api_view(["GET"])
@permission_classes([AccesoColectivo])
def indicadores_delegaciones(request):
    filtros = _filtros(request, FiltroDelegaciones)
    ahora = timezone.now()
    contexto = _contexto(_periodo(filtros, timezone.localtime(ahora).date()), ahora)
    delegaciones = _delegaciones(request.user)
    if "delegacion" in filtros:
        _obtener(delegaciones, filtros["delegacion"])
        delegaciones = delegaciones.filter(pk=filtros["delegacion"])
    visibles = _filtrar_colaboradores(request.user, filtros)
    if "cargo" in filtros:
        delegaciones = delegaciones.filter(pk__in=visibles.order_by().values("delegacion_id"))
    paginador = Paginacion()
    if "semaforo" in filtros:
        filas = _por_delegacion(list(delegaciones), visibles, contexto)
        pagina = paginador.paginate_queryset([f for f in filas if f["semaforo"] == filtros["semaforo"]], request)
    else:
        seleccion = paginador.paginate_queryset(delegaciones, request)
        pagina = _por_delegacion(seleccion, visibles, contexto)
    return _privada(paginador.get_paginated_response(IndicadorColectivoSerializer(pagina, many=True).data))


@extend_schema(tags=TAG, summary="Consultar cumplimiento colectivo de una delegación", parameters=[FiltroCargo],
               responses={200: IndicadorColectivoSerializer, **ERRORES_FILTRO})
@api_view(["GET"])
@permission_classes([AccesoColectivo])
def indicador_delegacion(request, pk):
    delegacion = _obtener(_delegaciones(request.user), pk)
    filtros = _filtros(request, FiltroCargo)
    filtros["delegacion"] = pk
    ahora = timezone.now()
    contexto = _contexto(_periodo(filtros, timezone.localtime(ahora).date()), ahora)
    visibles = _filtrar_colaboradores(request.user, filtros).filter(activo=True)
    return _json(IndicadorColectivoSerializer, _colectivo(visibles, contexto, delegacion))


def _notificacion(tipo, recurso, pk, titulo, fecha, *, periodo=None, estado=None, semaforo=None):
    nombres = {
        "actividad": "api:actividad_detalle", "compromiso": "api:compromiso_detalle",
        "indicador_funcionario": "api:indicador_funcionario",
    }
    url = reverse(nombres[recurso], args=[pk])
    if recurso == "indicador_funcionario":
        url = f"{url}?periodo={periodo}"
    return {
        "tipo": tipo, "recurso": recurso, "recurso_id": pk, "url": url, "titulo": titulo, "fecha": fecha,
        "periodo": periodo, "estado": estado, "semaforo": semaforo,
    }


def _notificaciones(usuario, hoy):
    periodo, _, pendientes, filas = datos_notificaciones(usuario, hoy)
    if permiso_operativo(usuario, "servicios.view_actividad"):
        for actividad in pendientes.select_related("item").order_by("-fecha", "-pk"):
            antecedentes = actividad.estado == "antecedentes"
            yield _notificacion(
                "actividad_antecedentes" if antecedentes else "actividad_pendiente", "actividad", actividad.pk,
                actividad.item.nombre, actividad.fecha, periodo=actividad.periodo_id, estado=actividad.estado,
            )
    for fila in filas:
        pk = fila["funcionario"].pk
        opciones = {"periodo": periodo.pk, "semaforo": fila["semaforo"]}
        if fila["semaforo"] in ("rojo", "ambar"):
            yield _notificacion("cumplimiento_bajo", "indicador_funcionario", pk, "Alerta de cumplimiento", hoy, **opciones)
        if not fila["filas"] or fila["items_faltantes"]:
            yield _notificacion("metas_faltantes", "indicador_funcionario", pk, "Metas faltantes", hoy, **opciones)
        if fila["filas"] and fila["suma_ponderadores"] != 100:
            yield _notificacion("ponderadores_incompletos", "indicador_funcionario", pk, "Ponderadores incompletos", hoy, **opciones)
    if permiso_operativo(usuario, "servicios.view_compromiso"):
        base = compromisos_ambito(usuario)
        if not _supervisa(usuario):
            base = base.filter(responsable_id=perfil_funcionario(usuario).pk)
        _, proximos, vencidos = plazos_compromisos(base, hoy)
        for tipo, consulta in (("compromiso_vencido", vencidos), ("compromiso_proximo", proximos)):
            for pk, codigo, fecha, estado in consulta.order_by("fecha_comprometida", "pk").values_list(
                "pk", "codigo", "fecha_comprometida", "estado",
            ):
                yield _notificacion(tipo, "compromiso", pk, codigo or "Compromiso del Tubo", fecha, estado=estado)


@extend_schema(tags=["Notificaciones"], operation_id="notificaciones_list", summary="Consultar notificaciones dinámicas",
               description="Reutiliza el centro web, el semáforo oficial y los plazos vigentes del Tubo.",
               parameters=[FiltroNotificaciones, *PARAMETROS_PAGINA],
               responses={200: _esquema_pagina("PaginaNotificaciones", NotificacionSerializer(many=True)), **ERRORES_FILTRO})
@api_view(["GET"])
@permission_classes([AccesoIndicadores])
def notificaciones(request):
    tipo = _filtros(request, FiltroNotificaciones).get("tipo")
    filas = [fila for fila in _notificaciones(request.user, timezone.localdate()) if not tipo or fila["tipo"] == tipo]
    return _privada(_paginar(request, filas, NotificacionSerializer))
