#!/usr/bin/env python3
"""Respaldo cifrado y verificación local del SGR. Requiere Python 3.11 y GnuPG."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tarfile
from tempfile import TemporaryDirectory

COMPONENTES = ("mariadb.sql", "media.tar.gz", "configuracion.env", "version.txt")


def sha256(ruta):
    with ruta.open("rb") as archivo:
        return hashlib.file_digest(archivo, "sha256").hexdigest()


def inspeccionar_media(archivo):
    with tarfile.open(archivo, "r:gz") as tar:
        for miembro in tar:
            ruta = PurePosixPath(miembro.name)
            if ruta.is_absolute() or not ruta.parts or ruta.parts[0] != "media" or ".." in ruta.parts:
                raise ValueError("El paquete de evidencias contiene una ruta inválida.")
            if not (miembro.isfile() or miembro.isdir()):
                raise ValueError("El paquete de evidencias contiene enlaces o archivos especiales.")
    # Consumir hasta el final de gzip para comprobar su CRC.
    with gzip.open(archivo, "rb") as entrada:
        while entrada.read(1024 * 1024):
            pass


def crear(args):
    raiz = args.proyecto.resolve(strict=True)
    destino = args.destino.resolve(strict=True)
    if destino.is_relative_to(raiz) or destino.stat().st_mode & 0o077:
        raise ValueError("El destino debe ser un directorio privado (0700) fuera del proyecto.")
    if not re.fullmatch(r"[a-zA-Z0-9_]+", args.base):
        raise ValueError("Nombre de base inválido.")
    if not re.fullmatch(r"[A-Fa-f0-9]{40,64}", args.destinatario):
        raise ValueError("Usa la huella completa de una clave GPG verificada.")
    if not re.fullmatch(r"[A-Fa-f0-9]{40,64}", args.revision):
        raise ValueError("Usa el SHA completo de la revisión de código.")
    if args.opciones.is_symlink() or not args.opciones.is_file() or args.opciones.stat().st_mode & 0o077:
        raise ValueError("Usa un archivo privado de opciones de MariaDB con modo 0600.")
    configuracion = raiz / ".env"
    media = raiz / "media"
    if configuracion.is_symlink() or not configuracion.is_file() or not media.is_dir() or media.is_symlink():
        raise ValueError("Se requiere un .env regular y un directorio media sin enlace simbólico.")
    salida = destino / f"sgr-{args.nombre}.tar.gpg"
    comprobacion = salida.with_suffix(".gpg.sha256")
    with TemporaryDirectory(prefix=".sgr-", dir=destino) as temporal:
        etapa = Path(temporal)
        with (etapa / "mariadb.sql").open("wb") as dump:
            subprocess.run(["mariadb-dump", f"--defaults-extra-file={args.opciones.resolve()}",
                            "--single-transaction", "--quick", "--routines", "--events", "--triggers",
                            args.base], stdout=dump, check=True)
        if not (etapa / "mariadb.sql").stat().st_size:
            raise ValueError("MariaDB produjo un respaldo vacío.")
        with tarfile.open(etapa / "media.tar.gz", "w:gz") as tar:
            tar.add(media, arcname="media")
        inspeccionar_media(etapa / "media.tar.gz")
        shutil.copyfile(configuracion, etapa / "configuracion.env")
        (etapa / "version.txt").write_text(f"revision={args.revision}\n", encoding="utf-8")
        (etapa / "integridad.json").write_text(json.dumps(
            {componente: sha256(etapa / componente) for componente in COMPONENTES}
        ), encoding="utf-8")
        paquete, cifrado = etapa / "respaldo.tar", etapa / "respaldo.gpg"
        with tarfile.open(paquete, "w") as tar:
            for nombre in (*COMPONENTES, "integridad.json"):
                tar.add(etapa / nombre, arcname=nombre)
        subprocess.run(["gpg", "--batch", "--trust-model", "always", "--recipient", args.destinatario,
                        "--output", str(cifrado), "--encrypt", str(paquete)], check=True)
        sello = etapa / "sha256"
        sello.write_text(sha256(cifrado) + "\n", encoding="ascii")
        os.link(cifrado, salida)
        try:
            os.link(sello, comprobacion)
        except OSError:
            salida.unlink()
            raise
    print(salida)


def verificar(args):
    archivo = args.archivo.resolve(strict=True)
    sello = archivo.with_suffix(".gpg.sha256").read_text(encoding="ascii").strip()
    if sha256(archivo) != sello:
        raise ValueError("La suma del archivo cifrado no coincide.")
    destino = args.recuperar
    padre = destino.parent.resolve(strict=True) if destino else None
    if padre is not None and padre.stat().st_mode & 0o077:
        raise ValueError("El directorio padre de recuperación debe ser privado (0700).")
    with TemporaryDirectory(prefix=".sgr-verificar-", dir=padre) as tmp:
        etapa = Path(tmp)
        paquete = etapa / "respaldo.tar"
        subprocess.run(["gpg", "--batch", "--output", str(paquete), "--decrypt", str(archivo)], check=True)
        contenido = etapa / "contenido"
        contenido.mkdir()
        with tarfile.open(paquete, "r:") as tar:
            miembros = tar.getmembers()
            if sorted(m.name for m in miembros) != sorted((*COMPONENTES, "integridad.json")):
                raise ValueError("El paquete no contiene los componentes esperados.")
            for miembro in miembros:
                if not miembro.isfile():
                    raise ValueError("El paquete contiene una entrada no regular.")
                with tar.extractfile(miembro) as origen, (contenido / miembro.name).open("xb") as salida:
                    shutil.copyfileobj(origen, salida)
        esperado = json.loads((contenido / "integridad.json").read_text(encoding="utf-8"))
        if esperado != {nombre: sha256(contenido / nombre) for nombre in COMPONENTES}:
            raise ValueError("La integridad interna no coincide.")
        inspeccionar_media(contenido / "media.tar.gz")
        if destino:
            destino.mkdir(mode=0o700)
            for nombre in (*COMPONENTES, "integridad.json"):
                (contenido / nombre).rename(destino / nombre)
    print("Verificado: MariaDB, evidencias, configuración y revisión de código.")


def main():
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    comandos = cli.add_subparsers(required=True)
    copia = comandos.add_parser("crear")
    for opcion in ("proyecto", "destino", "opciones"):
        copia.add_argument(f"--{opcion}", type=Path, required=True)
    for opcion in ("nombre", "base", "destinatario", "revision"):
        copia.add_argument(f"--{opcion}", required=True)
    copia.set_defaults(func=crear)
    revision = comandos.add_parser("verificar")
    revision.add_argument("archivo", type=Path)
    revision.add_argument("--recuperar", type=Path)
    revision.set_defaults(func=verificar)
    args = cli.parse_args()
    try:
        if args.func is crear and not re.fullmatch(r"[a-zA-Z0-9_-]+", args.nombre):
            raise ValueError("Nombre de respaldo inválido.")
        args.func(args)
    except (OSError, ValueError, subprocess.SubprocessError, tarfile.TarError) as error:
        cli.exit(1, f"Respaldo/recuperación falló: {error}\n")


if __name__ == "__main__":
    main()
