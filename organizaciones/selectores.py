from laserena.permisos import acotar_territorio

from .models import OrganizacionComunitaria


def organizaciones_seleccionables(usuario=None):
    consulta = OrganizacionComunitaria.objects.exclude(estado="inactiva")
    return acotar_territorio(consulta, usuario, "territorio_id") if usuario is not None else consulta
