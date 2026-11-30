"""Punto de entrada de rutas: enlaza las URLs de cada aplicación. Sin Django Admin."""

from django.urls import include, path, re_path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerSplitView
from rest_framework.permissions import AllowAny

from .archivos import archivo_protegido

# Documentación sin token. Van antes de include("api.urls"): ese módulo tiene un
# catch-all y, si estas rutas quedan después, /api/schema/swagger/ y
# /api/schema/redoc/ responden 404. authentication_classes vacío hace que un
# Bearer ausente o inválido no devuelva 401 antes de mostrar los serializers.
_DOCUMENTACION = {"authentication_classes": [], "permission_classes": [AllowAny]}

urlpatterns = [
    re_path(r"^media/(?P<ruta>.+)$", archivo_protegido, name="archivo_protegido"),
    path("api/schema/", SpectacularAPIView.as_view(**_DOCUMENTACION), name="schema"),
    # Split: el script va en otra petición. El de una sola página trae un <script> embebido
    # y la política de contenido del SGR (script-src 'self') lo bloquea: la pantalla queda en blanco.
    path("api/schema/swagger/", SpectacularSwaggerSplitView.as_view(url_name="schema", **_DOCUMENTACION), name="swagger-ui"),
    path("api/schema/redoc/", SpectacularRedocView.as_view(url_name="schema", **_DOCUMENTACION), name="redoc"),
    path("", include("institucional.urls")),
    path("servicios/", include("servicios.urls")),
    path("organizaciones/", include("organizaciones.urls")),
    path("oficina/", include("oficina.urls")),
    path("api/", include("api.urls")),
]

handler403 = "institucional.views.acceso_denegado"
