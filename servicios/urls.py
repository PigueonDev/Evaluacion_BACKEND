from django.urls import path, re_path
from django.views.generic import RedirectView

from api.web import exportar_actividades

from . import informes, views

app_name = "servicios"

urlpatterns = [
    path("informes/", informes.informe, name="informe"),
    re_path(r"^informes/(?P<formato>excel|pdf)/$", informes.informe, name="informe_exportar"),
    path("informes/cierre/", informes.informe, {"cierre": True}, name="informe_cierre"),
    re_path(r"^informes/cierre/(?P<formato>excel|pdf)/$", informes.informe, {"cierre": True}, name="informe_cierre_exportar"),
    path("notificaciones/", informes.notificaciones, name="notificaciones"),
    path("panel-municipal/", views.panel_municipal, name="panel_municipal"),
    path("dashboard/", RedirectView.as_view(pattern_name="servicios:panel_municipal")),
    path("actividades/", views.actividades, name="actividades"),
    re_path(r"^actividades/exportar/(?P<formato>excel|pdf)/$", exportar_actividades, name="actividades_exportar"),
    path("actividades/nueva/", views.actividad_nueva, name="actividad_nueva"),
    path("actividades/codigo/", views.actividad_por_codigo, name="actividad_codigo"),
    path("actividades/<int:pk>/", views.actividad_detalle, name="actividad_detalle"),
    path("actividades/<int:pk>/editar/", views.actividad_editar, name="actividad_editar"),
    path("actividades/<int:pk>/anular/", views.actividad_anular, name="actividad_anular"),
    path("actividades/<int:pk>/tareas/<int:tarea_pk>/", views.tarea_marcar, name="tarea_marcar"),
    path("actividades/<int:pk>/revisar/", views.actividad_revisar, name="actividad_revisar"),
    path("evidencias/", views.evidencias, name="evidencias"),
    path("evidencias/<int:pk>/revisar/", views.evidencia_revisar, name="evidencia_revisar"),
    path("aprobaciones/", views.aprobaciones, name="aprobaciones"),
    path("casos/", views.casos, name="casos"),
    path("casos/nuevo/", views.caso_nuevo, name="caso_nuevo"),
    path("casos/<int:pk>/", views.caso_detalle, name="caso_detalle"),
    path("casos/<int:pk>/editar/", views.caso_editar, name="caso_editar"),
    path("casos/<int:pk>/desactivar/", views.caso_desactivar, name="caso_desactivar"),
    path("casos/<int:pk>/gestiones/nueva/", views.gestion_nueva, name="gestion_nueva"),
    path("casos/<int:caso_pk>/gestiones/<int:pk>/editar/", views.gestion_editar, name="gestion_editar"),
    path("casos/<int:caso_pk>/gestiones/<int:pk>/desactivar/", views.gestion_desactivar, name="gestion_desactivar"),
    path("personas/", views.autocompletar_persona, name="autocompletar_persona"),
    path("evidencias/<int:pk>/reenviar/", views.evidencia_reenviar, name="evidencia_reenviar"),
    path("agenda/", views.agenda, name="agenda"),
    path("agenda/nueva/", views.compromiso_nuevo, name="compromiso_nuevo"),
    path("agenda/resumen/", views.resumen_agenda, name="resumen_agenda"),
    path("matriz/resumen/", views.resumen_matriz, name="resumen_matriz"),
    path("agenda/<int:pk>/", views.compromiso_detalle, name="compromiso_detalle"),
    path("agenda/<int:pk>/reasignar/", views.compromiso_reasignar, name="compromiso_reasignar"),
    path("agenda/<int:pk>/editar/", views.compromiso_editar, name="compromiso_editar"),
    path("agenda/<int:pk>/desactivar/", views.compromiso_desactivar, name="compromiso_desactivar"),
    path("consulta/", views.consulta, name="consulta"),
    path("consulta/actividades/<int:pk>/", views.consulta_actividad, name="consulta_actividad"),
    path("", views.catalogo, name="catalogo"),
    path("<slug:slug>/", views.detalle, name="detalle"),
]
