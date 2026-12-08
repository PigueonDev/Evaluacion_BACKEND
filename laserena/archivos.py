import os
from urllib.parse import quote
from pathlib import Path

from django.conf import settings
from django.core.exceptions import SuspiciousFileOperation
from django.utils.cache import patch_cache_control
from django.http import FileResponse, Http404, HttpResponse
from django.utils._os import safe_join

from .permisos import GRUPO_ADMINISTRATIVO, es_administrador, grupo_usuario, perfil_funcionario, solo_personal

TIPOS_IMAGEN = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}


def _disposicion(ruta):
    """Las capturas se muestran en el navegador. El resto se descarga."""
    extension = os.path.splitext(ruta)[1].lower()
    tipo = TIPOS_IMAGEN.get(extension)
    if tipo:
        return "inline", tipo
    return "attachment", None


def _puede_descargar(usuario, ruta):
    from oficina.models import Reconocimiento
    from servicios.models import Evidencia

    if es_administrador(usuario):
        return True
    perfil = perfil_funcionario(usuario)
    if perfil is None or not perfil.activo:
        return False
    if ruta.startswith("evidencias/") and usuario.has_perm("servicios.view_evidencia"):
        return Evidencia.objects.filter(
            archivo=ruta, actividad__funcionario__delegacion_id=perfil.delegacion_id,
        ).exists()
    if ruta.startswith("reconocimientos/") and usuario.has_perm("oficina.view_reconocimiento"):
        reconocimientos = Reconocimiento.objects.filter(
            respaldo=ruta, funcionario__delegacion_id=perfil.delegacion_id,
        )
        if grupo_usuario(usuario) == GRUPO_ADMINISTRATIVO:
            reconocimientos = reconocimientos.filter(funcionario=perfil)
        return reconocimientos.exists()
    return False


def ruta_privada(ruta):
    """Resuelve un nombre de almacenamiento sin aceptar alias ni enlaces."""
    if not ruta or any(c in ruta for c in ("\\", ":", "\x00")):
        raise Http404
    try:
        raiz = os.path.realpath(settings.MEDIA_ROOT)
        ruta_absoluta = safe_join(raiz, ruta)
        if Path(os.path.relpath(ruta_absoluta, raiz)).as_posix() != ruta or os.path.realpath(ruta_absoluta) != ruta_absoluta:
            raise Http404
    except SuspiciousFileOperation:
        raise Http404
    return ruta_absoluta


def entregar_archivo_privado(ruta, nombre=None):
    """Entrega un archivo de MEDIA_ROOT después de autorizar el recurso."""
    ruta_absoluta = ruta_privada(ruta)
    if not os.path.isfile(ruta_absoluta):
        raise Http404

    disposicion, tipo = _disposicion(ruta)
    if settings.MEDIA_X_ACCEL:
        respuesta = HttpResponse()
        del respuesta["Content-Type"]
        respuesta["X-Accel-Redirect"] = f"/media-protegida/{quote(ruta)}"
    else:
        opciones = {"content_type": tipo} if tipo else {}
        try:
            archivo = open(ruta_absoluta, "rb")
        except (FileNotFoundError, PermissionError, IsADirectoryError) as error:
            raise Http404 from error
        respuesta = FileResponse(archivo, **opciones)
    respuesta["Content-Disposition"] = f"{disposicion}; filename*=UTF-8''{quote(nombre or os.path.basename(ruta), safe='')}"
    respuesta["X-Content-Type-Options"] = "nosniff"
    patch_cache_control(respuesta, private=True, no_store=True)
    return respuesta


@solo_personal
def archivo_protegido(request, ruta):
    """Autoriza la ruta legada mediante la sesión web."""
    if not _puede_descargar(request.user, ruta):
        raise Http404
    return entregar_archivo_privado(ruta)
