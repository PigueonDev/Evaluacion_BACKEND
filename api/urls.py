from django.urls import path, re_path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerSplitView

from . import aprobaciones, catalogos, compromisos, evidencias, indicadores, views

app_name = "api"

# Rutas anteriores (en inglés) que siguen respondiendo para no romper clientes; no aparecen en Swagger.
RUTAS_ANTERIORES = {
    "token/refresh/": "token/renovar/",
    "token/verify/": "token/verificar/",
    "token/blacklist/": "token/revocar/",
    "schema/": "esquema/",
}

urlpatterns = [
    # Autenticación JWT
    path("token/", views.ObtenerTokenView.as_view(), name="token_obtener"),
    path("token/renovar/", views.RenovarTokenView.as_view(), name="token_renovar"),
    path("token/verificar/", views.VerificarTokenView.as_view(), name="token_verificar"),
    path("token/revocar/", views.RevocarTokenView.as_view(), name="token_revocar"),
    path("yo/", views.perfil_actual, name="perfil_actual"),
    # Mantenedor 1: usuarios
    path("usuarios/", views.usuarios_lista, name="usuarios_lista"),
    path("usuarios/<int:pk>/", views.usuario_detalle, name="usuario_detalle"),
    # Mantenedor 2: cartas de Oficina de Partes
    path("cartas/", views.cartas_lista, name="cartas_lista"),
    re_path(r"^cartas/exportar/(?P<formato>excel|pdf)/$", views.cartas_exportar, name="cartas_exportar"),
    path("cartas/<int:pk>/", views.carta_detalle, name="carta_detalle"),
    # Transacción: registrar actividad
    path("actividades/", views.actividades_lista, name="actividades_lista"),
    re_path(r"^actividades/exportar/(?P<formato>excel|pdf)/$", views.actividades_exportar, name="actividades_exportar"),
    path("actividades/<int:pk>/", views.actividad_detalle, name="actividad_detalle"),
    path("actividades/<int:pk>/evidencias/", evidencias.actividad_evidencias, name="actividad_evidencias"),
    path("evidencias/<int:pk>/", evidencias.evidencia_detalle, name="evidencia_detalle"),
    path("evidencias/<int:pk>/archivo/", evidencias.evidencia_archivo, name="evidencia_archivo"),
    path("evidencias/<int:pk>/revision/", evidencias.evidencia_revision, name="evidencia_revision"),
    path("evidencias/<int:pk>/reenviar/", evidencias.evidencia_reenvio, name="evidencia_reenvio"),
    path("actividades/<int:pk>/revision/", views.actividad_revision, name="actividad_revision"),
    path("actividades/<int:pk>/tareas/<int:tarea_pk>/", views.tarea_marcar, name="tarea_marcar"),
    # API móvil del Tubo
    path("compromisos/", compromisos.compromisos_lista, name="compromisos_lista"),
    path("compromisos/<int:pk>/", compromisos.compromiso_detalle, name="compromiso_detalle"),
    path("compromisos/<int:pk>/historial/", compromisos.compromiso_historial, name="compromiso_historial"),
    path("compromisos/<int:pk>/actividades/", compromisos.compromiso_actividades, name="compromiso_actividades"),
    path("compromisos/<int:pk>/reasignar/", compromisos.compromiso_reasignar, name="compromiso_reasignar"),
    path("periodos/", indicadores.periodos_lista, name="periodos_lista"),
    path("periodos/<int:pk>/", indicadores.periodo_detalle, name="periodo_detalle"),
    path("metas/", indicadores.metas_lista, name="metas_lista"),
    path("metas/<int:pk>/", indicadores.meta_detalle, name="meta_detalle"),
    path("indicadores/", indicadores.indicadores, name="indicadores"),
    path("indicadores/personales/", indicadores.indicadores_personales, name="indicadores_personales"),
    path("indicadores/funcionarios/<int:pk>/", indicadores.indicador_funcionario, name="indicador_funcionario"),
    path("indicadores/delegaciones/", indicadores.indicadores_delegaciones, name="indicadores_delegaciones"),
    path("indicadores/delegaciones/<int:pk>/", indicadores.indicador_delegacion, name="indicador_delegacion"),
    path("notificaciones/", indicadores.notificaciones, name="notificaciones"),
    path("catalogos/", catalogos.indice, name="catalogos"),
    *[
        path(f"catalogos/{clave}/", vista, name=f"catalogo_{clave.replace('-', '_')}")
        for clave, vista in catalogos.CATALOGOS.items()
    ],
    path("aprobaciones/", aprobaciones.indice, name="aprobaciones"),
    path("aprobaciones/actividades/", aprobaciones.actividades, name="aprobaciones_actividades"),
    path("aprobaciones/evidencias/", aprobaciones.evidencias, name="aprobaciones_evidencias"),
    # Documentación OpenAPI
    path("esquema/", SpectacularAPIView.as_view(), name="esquema"),
    path("swagger/", SpectacularSwaggerSplitView.as_view(url_name="api:esquema"), name="swagger"),
    path("redoc/", SpectacularRedocView.as_view(url_name="api:esquema"), name="redoc"),
    # Compatibilidad con las rutas anteriores
    path("token/refresh/", views.RenovarTokenView.as_view(), name="token_renovar_anterior"),
    path("token/verify/", views.VerificarTokenView.as_view(), name="token_verificar_anterior"),
    path("token/blacklist/", views.RevocarTokenView.as_view(), name="token_revocar_anterior"),
    path("schema/", SpectacularAPIView.as_view(), name="esquema_anterior"),
    re_path(r"^(?P<ruta>.*)$", views.ruta_no_encontrada, name="no_encontrada"),
]
