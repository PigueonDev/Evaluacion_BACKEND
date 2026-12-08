"""Selectores usados por los formularios operativos y los clientes móviles."""

from institucional.models import UnidadMunicipal

from .models import ItemMedicion, Servicio, SubtipoAtencion, TipoAtencion


def items_registrables(cargo_id=None, *, activo=True):
    items = ItemMedicion.objects.filter(activo=activo).exclude(tipo_medicion="tasa_tubo")
    if cargo_id is not None:
        funciones = ItemMedicion.objects.filter(cargos__pk=cargo_id)
        if funciones.exists():
            items = items.filter(pk__in=funciones.order_by().values("pk"))
    return items


def servicios_activos():
    return Servicio.objects.filter(activo=True)


def unidades_activas():
    return UnidadMunicipal.objects.filter(activa=True)


def tipos_activos():
    return TipoAtencion.objects.filter(activo=True)


def subtipos_activos():
    return SubtipoAtencion.objects.filter(activo=True, tipo__activo=True)
