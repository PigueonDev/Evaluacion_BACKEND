"""Verifica la integración HTTP del laboratorio con clientes REST y web, sin simular iOS."""
import hashlib
import io
import json
import os
import re
import ssl
from datetime import datetime
from decimal import Decimal
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPSHandler, HTTPCookieProcessor, Request, build_opener
from uuid import uuid4
from zoneinfo import ZoneInfo

from PIL import Image


class Laboratorio:
    origen = "https://localhost:18443"
    clave = "ios-qa-sintetica-local"

    def __init__(self, work):
        self.contexto = ssl.create_default_context(cafile=str(work / "root.crt"))
        self.web = build_opener(HTTPSHandler(context=self.contexto), HTTPCookieProcessor(CookieJar()))
        self.rest = build_opener(HTTPSHandler(context=self.contexto))

    def enviar(self, ruta, *, cliente=None, metodo=None, token=None, datos=None, binario=None, cab=None, codigo=200):
        assert ruta.startswith("/") and not ruta.startswith("//")
        cliente = cliente or self.rest
        headers = dict(cab or {})
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if datos is not None:
            headers["Content-Type"] = "application/json"
            binario = json.dumps(datos).encode()
        solicitud = Request(self.origen + ruta, data=binario, headers=headers, method=metodo)
        try:
            respuesta = cliente.open(solicitud, timeout=30)
        except HTTPError as error:
            respuesta = error
        with respuesta:
            cuerpo = respuesta.read()
            assert respuesta.code == codigo, (ruta, respuesta.code, codigo, cuerpo[:400])
            return cuerpo, respuesta.headers

    def json(self, ruta, **opciones):
        cuerpo, _ = self.enviar(ruta, **opciones)
        return json.loads(cuerpo)

    def token(self, cargo):
        return self.json("/api/token/", datos={"username": "ios-qa-" + cargo, "password": self.clave})["access"]

    def enviar_web(self, ruta, origen, valores):
        html, _ = self.enviar(origen, cliente=self.web)
        csrf = re.search(rb'name="csrfmiddlewaretoken" value="([^"]+)"', html)
        assert csrf, origen
        valores = {**valores, "csrfmiddlewaretoken": csrf.group(1).decode()}
        return self.enviar(ruta, cliente=self.web, binario=urlencode(valores).encode(), cab={
            "Content-Type": "application/x-www-form-urlencoded", "Referer": self.origen + origen,
        })

    def iniciar_web(self, cargo):
        self.enviar_web("/acceso/", "/acceso/", {"username": "ios-qa-" + cargo, "password": self.clave})


def recorrer(lab):
    operador, delegado, externo, coord = (lab.token(rol) for rol in ("funcionario", "delegado", "externo", "coordinacion"))
    perfil = lab.json("/api/yo/", token=operador)
    periodo = lab.json("/api/periodos/?vigente=true", token=operador)["resultados"][0]["id"]
    item = lab.json("/api/catalogos/items/?q=IOSQA", token=operador)["resultados"][0]["id"]
    hoy = datetime.now(ZoneInfo("America/Santiago")).date().isoformat()
    compromiso = lab.json("/api/compromisos/", token=operador, datos={
        "delegacion": perfil["delegacion_id"], "responsable": perfil["funcionario_id"],
        "origen": "Recepción sintética", "solicitante": "Organización sintética Linux", "territorio": "Sector sintético iOS",
        "descripcion": "Compromiso HTTPS sintético", "fecha_comprometida": hoy,
    }, codigo=201)["id"]
    lab.iniciar_web("delegado")
    pagina, _ = lab.enviar(f"/servicios/agenda/{compromiso}/", cliente=lab.web)
    assert b"Compromiso HTTPS sint" in pagina
    assert lab.json(f"/api/compromisos/{compromiso}/historial/", token=operador)["total"] == 1

    trabajo = lab.json("/api/actividades/", token=operador, datos={
        "fecha": hoy, "item": item, "periodo": periodo, "compromiso": compromiso,
        "descripcion": "Actividad HTTPS sintética", "accion": "Visita", "telefono": "000000000",
        "tareas": [{"descripcion": "Registro sintético"}],
    }, codigo=201)
    tarea = trabajo["tareas"][0]["id"]
    ruta = f"/api/actividades/{trabajo['id']}/"
    lab.json(f"{ruta}tareas/{tarea}/", token=operador, metodo="PUT", datos={"realizada": True})
    fotos = ruta + "evidencias/"
    imagen = io.BytesIO()
    Image.new("RGB", (80, 60), "#1070ab").save(imagen, format="JPEG")
    parts = [
        b'--SGRQA\r\nContent-Disposition: form-data; name="texto_tarea"\r\n\r\n',
        "Registro sintético\r\n".encode(),
        b'--SGRQA\r\nContent-Disposition: form-data; name="archivo"; filename="synthetic.jpg"\r\nContent-Type: image/jpeg\r\n\r\n',
        imagen.getvalue(), b"\r\n--SGRQA--\r\n",
    ]
    cabeceras = {"Content-Type": "multipart/form-data; boundary=SGRQA", "Idempotency-Key": str(uuid4())}
    evidencia = lab.json(fotos, token=operador, binario=b"".join(parts), cab=cabeceras, codigo=201)["id"]
    assert lab.json(fotos, token=operador, binario=b"".join(parts), cab=cabeceras)["id"] == evidencia
    assert lab.json(fotos, token=operador)["total"] == 1
    sobrelimite = b"x" * (6 * 1024 * 1024 + 1)
    _, encabezados = lab.enviar(fotos, token=operador, binario=sobrelimite, cab=cabeceras, codigo=413)
    assert encabezados.get_content_type() == "text/html"

    archivo = f"/api/evidencias/{evidencia}/archivo/"
    lab.enviar(archivo, token=externo, codigo=404)
    lab.enviar(archivo, codigo=401)
    http, encabezados = lab.enviar(archivo, token=delegado)
    assert encabezados.get_content_type() == "image/jpeg" and "no-store" in encabezados["Cache-Control"]
    pagina, _ = lab.enviar("/servicios/evidencias/", cliente=lab.web)
    enlace = re.search(rb"/media/evidencias/[^\s\"'<>]+", pagina)
    assert enlace
    foto_web, _ = lab.enviar(enlace.group(0).decode(), cliente=lab.web)
    assert hashlib.sha256(http).digest() == hashlib.sha256(foto_web).digest()
    lab.enviar_web(f"/servicios/evidencias/{evidencia}/revisar/", "/servicios/evidencias/", {"decision": "aprobar"})
    assert lab.json(f"/api/evidencias/{evidencia}/", token=operador)["estado"] == "aprobada"
    assert Decimal(lab.json("/api/indicadores/personales/", token=operador)["total"]) == 0
    lab.enviar_web(f"/servicios/actividades/{trabajo['id']}/revisar/", "/servicios/aprobaciones/", {"decision": "aprobar"})
    assert lab.json(ruta, token=operador)["estado"] == "validada"
    indicador = f"/api/indicadores/funcionarios/{perfil['funcionario_id']}/"
    assert Decimal(lab.json("/api/indicadores/personales/", token=operador)["total"]) == 100
    assert all(Decimal(lab.json(indicador, token=token)["total"]) == 100 for token in (delegado, coord))
    lab.json(ruta + "revision/", token=delegado, datos={"decision": "aprobar"}, codigo=400)
    assert Decimal(lab.json("/api/indicadores/personales/", token=operador)["total"]) == 100
    fila = rf'<tr data-funcionario="{perfil["funcionario_id"]}">(.*?)</tr>'
    for cuenta, ruta_panel in (("delegado", "/panel/"), ("coordinacion", "/administracion/")):
        lab.web = build_opener(HTTPSHandler(context=lab.contexto), HTTPCookieProcessor(CookieJar()))
        lab.iniciar_web(cuenta)
        panel, _ = lab.enviar(ruta_panel, cliente=lab.web)
        registro = re.search(fila, panel.decode(), re.DOTALL)
        assert registro and re.search(r"100[,.]00\s*%", registro.group(1)), (cuenta, ruta_panel)
    print("Integración REST y web HTTPS aprobada: alta, historial, tarea, carga idempotente, 413, foto privada con hashes iguales, 401/404, aprobación web, avance 0 → 100 coincidente en paneles web y REST, y rechazo de doble aprobación.")


if __name__ == "__main__":
    recorrer(Laboratorio(Path(os.environ["SGR_IOS_LAB_DIR"])))
