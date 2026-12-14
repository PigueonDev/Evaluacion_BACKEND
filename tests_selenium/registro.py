"""Registro estructurado de unittest y capturas en el punto del fallo."""

import re
import time
from pathlib import Path
from unittest import TextTestResult, TextTestRunner

from django.test.runner import DiscoverRunner


datos = {}
destino: Path


def navegador(capacidades):
    datos["entorno"]["navegador"] = f'{capacidades["browserName"]} {capacidades["browserVersion"]}'
    datos["entorno"]["controlador"] = capacidades["chrome"]["chromedriverVersion"]


class Resultado(TextTestResult):
    def startTest(self, test):
        super().startTest(test)
        codigo = re.search(r"SEL_(\d\d)", test.id()).group(1)
        self.caso = dict(id="SEL-" + codigo, prueba=test.id())
        datos["casos"].append(self.caso)
        self.inicio = time.perf_counter()

    def stopTest(self, test):
        self.caso["segundos"] = round(time.perf_counter() - self.inicio, 3)
        super().stopTest(test)

    def addSuccess(self, test):
        self.caso["estado"] = "aprobada"
        super().addSuccess(test)

    def addSkip(self, test, reason):
        self.caso.update(estado="omitida", motivo=reason)
        super().addSkip(test, reason)

    def incidencia(self, test, err, estado):
        caso = datos["casos"][-1] if datos["casos"] and datos["casos"][-1]["prueba"] == test.id() else None
        raiz = caso["id"] if caso else f'infraestructura-{len(datos["incidencias"]) + 1}'
        archivo = destino / "incidencias" / f"{raiz}-{estado}.txt"
        archivo.write_text(self._exc_info_to_string(err, test), encoding="utf-8")
        registro = dict(estado=estado, traceback=str(archivo.relative_to(destino)))
        if driver := getattr(test, "browser", None):
            captura = archivo.with_suffix(".png")
            try:
                if driver.save_screenshot(str(captura)):
                    registro["captura"] = str(captura.relative_to(destino))
            except Exception as error:
                registro["estado_captura"] = type(error).__name__
        if caso is not None:
            caso.update(registro)
        datos["incidencias"].append(registro)

    def addFailure(self, test, err):
        self.incidencia(test, err, "fallida")
        super().addFailure(test, err)

    def addError(self, test, err):
        self.incidencia(test, err, "error")
        super().addError(test, err)


class Consola(TextTestRunner):
    resultclass = Resultado

    def run(self, test):
        resultado = super().run(test)
        datos["totales"] = dict(
            ejecutadas=resultado.testsRun,
            aprobadas=sum(caso.get("estado") == "aprobada" for caso in datos["casos"]),
            fallidas=len(resultado.failures), errores=len(resultado.errors),
            omitidas=len(resultado.skipped),
        )
        return resultado


class Runner(DiscoverRunner):
    test_runner = Consola
