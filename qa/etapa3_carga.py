"""Medición local del resumen de equipo en una base descartable de Django."""
import json
from datetime import date
from statistics import median
from time import perf_counter

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from institucional.models import Cargo, Delegacion, Funcionario, Territorio
from servicios.desempeno import resumen_equipo
from servicios.management.commands.cargar_matriz import cargar_matriz
from servicios.models import Actividad, ItemMedicion, Periodo


class CargaEquipoTest(TestCase):
    def test_equipo(self):
        hoy = date(2026, 11, 16)
        cargar_matriz(hoy)
        periodo = Periodo.objects.get()
        delegacion = Delegacion.objects.create(nombre="QA", slug="qa", territorio=Territorio.desde_texto("Centro"))
        cargo = Cargo.objects.get(nombre="Apoyo Administrativo")
        item = ItemMedicion.objects.get(codigo="LLP")
        equipo = []
        for numero in range(20):
            persona = Funcionario.objects.create(nombre_completo=f"QA {numero}", identificador=f"QA{numero}",
                                                 cargo=cargo, delegacion=delegacion)
            equipo.append(persona)
            for dia in (2, 3, 4, 5, 6):
                for _ in range(6):
                    Actividad.objects.create(funcionario=persona, periodo=periodo, item=item,
                                             solicitante="QA", telefono="000000000", fecha=date(2026, 11, dia), estado="validada")
        with CaptureQueriesContext(connection) as consultas:
            resultado = resumen_equipo(equipo, periodo, hoy)
        self.assertEqual(resultado["ingresos"], 600)
        self.assertAlmostEqual(resultado["promedio"], 10)
        muestras = []
        for _ in range(7):
            inicio = perf_counter()
            resumen_equipo(equipo, periodo, hoy)
            muestras.append(round((perf_counter() - inicio) * 1000, 2))
        print(json.dumps(dict(motor=connection.vendor, personas=20, actividades=600,
                              consultas=len(consultas), ms=muestras, mediana_ms=median(muestras))))
