"""Comprobaciones de despliegue para la firma JWT de la API."""

from django.conf import settings
from django.core.checks import Tags, Warning, register


@register(Tags.security, deploy=True)
def firma_jwt(app_configs, **kwargs):
    configuracion = settings.SIMPLE_JWT
    clave = configuracion["SIGNING_KEY"]
    avisos = []
    if configuracion["ALGORITHM"] == "HS256" and len(clave.encode("utf-8")) < 32:
        avisos.append(Warning(
            "HS256 requiere una clave de al menos 32 bytes.",
            hint="Configura JWT_SIGNING_KEY con material aleatorio suficiente.",
            id="api.W001",
        ))
    if clave == settings.SECRET_KEY:
        avisos.append(Warning(
            "JWT y Django comparten la clave de firma.",
            hint="Configura un secreto JWT independiente y planifica la renovación de sesiones.",
            id="api.W002",
        ))
    return avisos
