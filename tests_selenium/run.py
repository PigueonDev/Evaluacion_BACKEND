"""Ejecuta la suite y conserva los datos incluso si falla la preparación."""

import argparse
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from importlib.metadata import PackageNotFoundError, version
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import traceback
import warnings
from zoneinfo import ZoneInfo

from .informe import escribir_informe


class ConsolaYArchivo:
    def __init__(self, consola, archivo):
        self.consola = consola
        self.archivo = archivo

    def write(self, texto):
        self.archivo.write(texto)
        self.consola.write(texto)
        return len(texto)

    def flush(self):
        self.archivo.flush()
        self.consola.flush()


def git(*args):
    return subprocess.check_output(["git", *args], text=True, encoding="utf-8").strip()


def versiones():
    entorno = {"Python": platform.python_version(), "sistema": platform.platform()}
    for paquete in ("Django", "selenium"):
        try:
            entorno[paquete] = version(paquete)
        except PackageNotFoundError:
            entorno[paquete] = "No instalado"
    return entorno


def verificar_revision(referencia):
    sha = git("rev-parse", "HEAD")
    base = git("rev-parse", referencia or "HEAD")
    cambios = git("diff", "--name-only", base).splitlines()
    permitidos = ("tests_selenium/", "requirements-testing.txt", ".github/workflows/sgr-selenium-academico.yml")
    cambios.extend(linea[3:] for linea in git("status", "--porcelain", "--untracked-files=normal").splitlines())
    intrusos = [ruta for ruta in cambios if not ruta.startswith(permitidos)]
    if intrusos:
        raise RuntimeError("El árbol tiene cambios ajenos a la suite de QA")
    return sha, base


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="Directorio nuevo para la evidencia")
    parser.add_argument("--revision", help="SHA del código SGR, si HEAD incluye cambios de QA")
    args = parser.parse_args()
    destino = args.output.resolve()
    destino.mkdir(parents=True)
    for carpeta in ("capturas", "incidencias"):
        (destino / carpeta).mkdir()
    paquetes = versiones()
    datos = dict(
        inicio=datetime.now(ZoneInfo("America/Santiago")).isoformat(),
        comando=subprocess.list2cmdline(["python", "-m", "tests_selenium.run", *sys.argv[1:]]),
        entorno=paquetes, casos=[], incidencias=[], advertencias=[],
        totales=dict(ejecutadas=0, aprobadas=0, fallidas=0, errores=0, omitidas=0),
    )
    inicio = time.perf_counter()
    with (destino / "ejecucion_selenium.log").open("w", encoding="utf-8") as log:
        salida = ConsolaYArchivo(sys.stdout, log)
        with redirect_stdout(salida), redirect_stderr(salida), warnings.catch_warnings(record=True) as avisos:
            warnings.simplefilter("always")
            print(f'Inicio: {datos["inicio"]}\nComando: {datos["comando"]}')
            try:
                datos["commit_checkout"], datos["commit_evaluado"] = verificar_revision(args.revision)
                print(f'Código SGR: {datos["commit_evaluado"]}\nHEAD de ejecución: {datos["commit_checkout"]}')
                with TemporaryDirectory(prefix="sgr-selenium-media-") as media:
                    os.environ.update(
                        DJANGO_SETTINGS_MODULE="tests_selenium.settings", SGR_SELENIUM_MEDIA=media,
                        SGR_SELENIUM_OUTPUT=str(destino),
                    )
                    import django
                    from . import registro

                    django.setup()
                    registro.datos = datos
                    registro.destino = destino
                    codigo = bool(registro.Runner(verbosity=2, pattern="casos_*.py").run_tests(["tests_selenium"]))
            except Exception:
                archivo = destino / "incidencias" / "preparacion.txt"
                detalle = traceback.format_exc()
                archivo.write_text(detalle, encoding="utf-8")
                datos["incidencias"].append({"estado": "bloqueo", "traceback": "incidencias/preparacion.txt"})
                print(detalle, end="")
                codigo = True
            datos["advertencias"] = sorted({f"{a.category.__name__}: {a.message}" for a in avisos})
            for aviso in datos["advertencias"]:
                print("Advertencia:", aviso)
            datos["duracion_segundos"] = round(time.perf_counter() - inicio, 3)
            datos["fin"] = datetime.now(ZoneInfo("America/Santiago")).isoformat()
            datos["codigo_salida"] = int(codigo)
            datos["capturas"] = sorted(archivo.name for archivo in (destino / "capturas").glob("*.png"))
            print(f'Fin: {datos["fin"]}; duración: {datos["duracion_segundos"]} s; {datos["totales"]}')
    (destino / "entorno_selenium.txt").write_text(
        "\n".join(f"{k}: {v}" for k, v in paquetes.items()) + "\n", encoding="utf-8",
    )
    (destino / "resultados_selenium.json").write_text(
        json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
    )
    shutil.copy2("requirements-testing.txt", destino)
    shutil.copytree(Path(__file__).parent, destino / "codigo_pruebas" / "tests_selenium", ignore=shutil.ignore_patterns("__pycache__"))
    workflow = Path(".github/workflows/sgr-selenium-academico.yml")
    if workflow.is_file():
        shutil.copy2(workflow, destino / "codigo_pruebas" / workflow.name)
    if not datos["incidencias"]:
        (destino / "incidencias" / "README.md").write_text(
            "El registro de esta ejecución no contiene fallos ni errores de prueba.\n", encoding="utf-8",
        )
    escribir_informe(destino, datos)
    shutil.make_archive(str(destino), "zip", root_dir=destino.parent, base_dir=destino.name)
    return int(codigo)


if __name__ == "__main__":
    sys.exit(main())
