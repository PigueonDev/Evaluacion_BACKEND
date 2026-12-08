"""Semilla exclusiva del laboratorio desechable para la prueba de integración iOS."""
import os
from datetime import timedelta

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "laserena.settings")
django.setup()

from django.contrib.auth import get_user_model
from django.db import connection, transaction
from django.utils import timezone

from institucional.models import Cargo, Delegacion, Funcionario, Territorio
from laserena.permisos import asignar_grupo
from servicios.models import ItemMedicion, Meta, Periodo


@transaction.atomic
def cargar():
    base = connection.settings_dict
    if base["NAME"] != "sgr_ios_ci" or base["HOST"] != "127.0.0.1" or os.environ.get("SGR_IOS_LAB") != "1":
        raise RuntimeError("Se requiere la base local descartable sgr_ios_ci.")
    hoy = timezone.localdate()
    if hoy.weekday() >= 5:
        raise RuntimeError("El recorrido requiere un día hábil según el calendario institucional.")
    terreno = Territorio.objects.create(codigo="IOSQA", nombre="Sector sintético iOS")
    externo = Territorio.objects.create(codigo="IOSQAN", nombre="Sector sintético externo")
    centro = Delegacion.objects.create(nombre="Centro sintético iOS", slug="ios-qa-centro", territorio=terreno)
    norte = Delegacion.objects.create(nombre="Norte sintético iOS", slug="ios-qa-norte", territorio=externo)
    territorial = Cargo.objects.create(nombre="Territorial sintético iOS", perfil="Administrativo")
    delegado = Cargo.objects.create(nombre="Delegado", perfil="Supervisor", sigla="DEL")
    coordinacion = Cargo.objects.create(nombre="Coordinación sintética iOS", perfil="Administrador", sigla="CDD")
    cuentas = [
        ("ios-qa-funcionario", "Administrativo", territorial, centro),
        ("ios-qa-delegado", "Supervisor", delegado, centro),
        ("ios-qa-externo", "Supervisor", delegado, norte),
        ("ios-qa-coordinacion", "Administrador", coordinacion, centro),
    ]
    fichas = {}
    for nombre, grupo, cargo, delegacion in cuentas:
        usuario = get_user_model().objects.create_user(username=nombre, password="ios-qa-sintetica-local")
        asignar_grupo(usuario, grupo)
        fichas[nombre] = Funcionario.objects.create(usuario=usuario, identificador=nombre,
            nombre_completo=nombre, cargo=cargo, delegacion=delegacion)
    periodo = Periodo.objects.create(nombre="Período sintético iOS", fecha_inicio=hoy - timedelta(days=10),
        fecha_termino=hoy + timedelta(days=20), estado="abierto")
    item = ItemMedicion.objects.create(codigo="IOSQA", nombre="Ítem de integración")
    Meta.objects.create(periodo=periodo, item=item, funcionario=fichas["ios-qa-funcionario"], objetivo=1, ponderador=100)
    print(f"Laboratorio sintético habilitado para {hoy.isoformat()}")


if __name__ == "__main__":
    cargar()
