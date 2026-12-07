"""Diagnóstico básico visible únicamente para Coordinación."""
import os

from django.conf import settings
from django.db import DatabaseError, connection
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from laserena.permisos import solo_administrador


@solo_administrador
@never_cache
@require_safe
def estado(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            base = cursor.fetchone() == (1,)
    except DatabaseError:
        base = False
    ruta = settings.MEDIA_ROOT
    archivos = os.path.isdir(ruta) and os.access(ruta, os.R_OK | os.W_OK | os.X_OK)
    return render(request, "institucional/salud.html", {
        "base_ok": base, "archivos_ok": archivos,
    }, status=200 if base and archivos else 503)
