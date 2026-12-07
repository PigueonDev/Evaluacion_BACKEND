"""Auditoría reproducible sin acceso a datos operativos. Ejecutar como prueba Django."""
import hashlib
import inspect
import json
from collections import Counter
from datetime import date
from html.parser import HTMLParser
from io import BytesIO
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

from django import forms
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from PIL import Image

from institucional import formularios as formularios_inst
from institucional import forms as forms_inst
from institucional import importacion_metas
from institucional.models import Cargo, Delegacion, Funcionario
from oficina import forms as forms_oficina
from organizaciones import forms as forms_organizaciones
from organizaciones.models import Directiva, Integrante, Membresia
from qa import etapa2_interfaz
from servicios import forms as forms_servicios
from servicios import informes
from servicios.desempeno import resumen_funcionario
from servicios.models import Actividad, Caso, Evidencia, ItemMedicion, Meta, TareaPreparatoria, TipoAtencion

HOY = date(2026, 6, 17)


class OpcionesHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.selectores = []
        self.selector = self.opcion = None
        self.grupo = ""

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "select":
            self.selector = (attrs.get("name"), [])
        elif tag == "optgroup":
            self.grupo = attrs.get("label", "")
        elif tag == "option" and self.selector is not None:
            self.opcion = [attrs.get("value"), self.grupo, ""]

    def handle_data(self, data):
        if self.opcion is not None:
            self.opcion[2] += data

    def handle_endtag(self, tag):
        if tag == "option" and self.opcion is not None:
            self.selector[1].append(self.opcion)
            self.opcion = None
        elif tag == "optgroup":
            self.grupo = ""
        elif tag == "select" and self.selector is not None:
            self.selectores.append(self.selector)
            self.selector = None


class AuditoriaEtapaSieteTest(TestCase):
    clave = etapa2_interfaz.InterfazEtapaDosTest.clave

    def setUp(self):
        etapa2_interfaz.InterfazEtapaDosTest.setUp(self)
        obtener = get_user_model().objects.get
        self.admin = obtener(username="admin-qa")
        self.supervisor = obtener(username="supervisor-qa")
        self.operador = obtener(username="operador-qa")
        self.ficha = self.operador.perfil_sgr
        self.caso = Caso.objects.create(identificacion="CASO-QA7", delegacion=self.delegacion, nombre="Caso sintético")
        self.actividad = self.registro(self.ficha, self.item)
        self.meta = Meta.objects.create(periodo=self.periodo, item=self.item, cargo=self.ficha.cargo,
                                        objetivo=2, ponderador=100)

    def registro(self, funcionario, item, **cambios):
        campos = dict(funcionario=funcionario, periodo=self.periodo, item=item, estado="validada",
                      fecha=HOY, descripcion="Actividad QA7", solicitante="Solicitante sintético", telefono="000000000")
        return Actividad.objects.create(**(campos | cambios))

    def auditar_selectores(self, origen, html, total):
        auditoria = OpcionesHTML()
        auditoria.feed(html)
        for campo, opciones in auditoria.selectores:
            total["selectores"] += 1
            total["opciones"] += len(opciones)
            repetidos = Counter(v for v, _, _ in opciones if v not in (None, ""))
            self.assertFalse([v for v, n in repetidos.items() if n > 1], (origen, campo, "valor duplicado"))
            # Optgroups distinguen etiquetas iguales de categorías diferentes.
            etiquetas = Counter((grupo.casefold(), " ".join(texto.split()).casefold())
                                 for v, grupo, texto in opciones if v not in (None, ""))
            if any(n > 1 for n in etiquetas.values()):
                clave = f"etiqueta_duplicada:{origen}:{campo}"
                total[clave] += sum(n > 1 for n in etiquetas.values())

    @patch("django.utils.timezone.localdate", return_value=HOY)
    def test_auditar_formularios_y_selectores(self, _hoy):
        total = Counter()
        argumentos = {
            forms_inst.NuevaClaveForm: {"user": self.operador},
            forms_servicios.GestionForm: {"caso": self.caso},
            forms_servicios.ReasignacionCompromisoForm: {"compromiso": self.compromiso},
            informes.FiltrosInforme: {"funcionarios": Funcionario.objects.all()},
            formularios_inst.SubtipoAtencionForm: {"tipo": TipoAtencion.objects.first()},
        }
        modulos = (formularios_inst, forms_inst, forms_oficina, forms_organizaciones, forms_servicios,
                   importacion_metas, informes)
        for modulo in modulos:
            for nombre, clase in inspect.getmembers(modulo, inspect.isclass):
                if clase.__module__ != modulo.__name__ or nombre.startswith("_") or not issubclass(clase, forms.BaseForm):
                    continue
                formulario = clase(**argumentos.get(clase, {}))
                self.auditar_selectores(nombre, formulario.as_p(), total)
                total["clases_de_formulario"] += 1

        integrante = Integrante.objects.create(organizacion=self.organizacion, referencia="INTEGRANTE-QA7")
        Membresia.objects.create(integrante=integrante, fecha_inicio=date(2026, 1, 1))
        Directiva.objects.create(organizacion=self.organizacion, numero_registro=7007, fecha_inicio=date(2026, 1, 1),
                                fecha_termino=date(2026, 12, 31))
        rutas = [(nombre, ()) for nombre in (
            "institucional:usuarios", "oficina:cartas", "oficina:beneficios", "oficina:ausencias",
            "oficina:reconocimientos", "organizaciones:listado", "servicios:agenda", "servicios:consulta",
            "servicios:resumen_matriz", "servicios:informe", "servicios:actividad_nueva",
        )]
        rutas += [("organizaciones:gobernanza_nueva", (self.organizacion.pk, ficha))
                  for ficha in ("integrante", "membresia", "directiva", "nombramiento")]
        self.client.force_login(self.admin)
        for ruta, args in rutas:
            respuesta = self.client.get(reverse(ruta, args=args))
            self.assertEqual(respuesta.status_code, 200, ruta)
            origen = f"{ruta}:{args[-1]}" if args else ruta
            self.auditar_selectores(origen, respuesta.content.decode(), total)
            total["vistas_renderizadas"] += 1
        print("ETAPA7_SELECTORES", json.dumps(total, ensure_ascii=False, sort_keys=True))

    @patch("django.utils.timezone.localdate", return_value=HOY)
    def test_metas_actividades_excluidas_y_ambito_del_panel(self, _hoy):
        self.assertEqual(resumen_funcionario(self.ficha, self.periodo)["total"], 50)
        Meta.objects.create(periodo=self.periodo, item=self.item, funcionario=self.ficha, objetivo=4, ponderador=100)
        registros = [
            (self.registro(self.ficha, self.item, telefono=""), "Falta el teléfono"),
            (self.registro(self.ficha, self.item, solicitante=""), "Falta el nombre"),
            (self.registro(self.ficha, self.item), "Hay tareas preparatorias"),
        ]
        TareaPreparatoria.objects.create(actividad=registros[-1][0], tipo="otra", descripcion="Pendiente QA")
        for codigo, tipo, motivo in (("QA7-N", "conteo", "No hay una meta"), ("QA7-S", "sin_puntaje", "sin puntaje"),
                                   ("QA7-T", "tasa_tubo", "compromisos del Tubo")):
            item = ItemMedicion.objects.create(codigo=codigo, nombre=codigo, tipo_medicion=tipo)
            registros.append((self.registro(self.ficha, item), motivo))
        for actividad, motivo in registros:
            self.assertIn(motivo, " ".join(actividad.motivos_sin_puntaje))
        resumen = resumen_funcionario(self.ficha, self.periodo)
        self.assertEqual((resumen["aprobadas"], resumen["puntuables"], resumen["total"]), (7, 1, 25))
        selector = f'data-funcionario="{self.ficha.pk}"'
        for usuario, ruta in ((self.operador, "institucional:mi_panel"), (self.supervisor, "institucional:mi_panel"),
                              (self.admin, "institucional:panel"), (self.admin, "servicios:panel_municipal")):
            self.client.force_login(usuario)
            respuesta = self.client.get(reverse(ruta))
            self.assertContains(respuesta, "25,00 %")
            if usuario != self.operador:
                self.assertContains(respuesta, selector)
            self.assertIn("private", respuesta.headers.get("Cache-Control", ""))

    def test_integridad_entrega_evidencia_y_ficha_inactiva(self):
        imagen = BytesIO()
        Image.new("RGB", (8, 8), "#123456").save(imagen, format="PNG")
        contenido = imagen.getvalue()
        with TemporaryDirectory() as raiz, self.settings(MEDIA_ROOT=raiz, MEDIA_X_ACCEL=False):
            evidencia = Evidencia.objects.create(actividad=self.actividad, autor=self.operador,
                texto_tarea="Evidencia sintética", archivo=SimpleUploadedFile("qa7.png", contenido, content_type="image/png"))
            url = evidencia.archivo.url
            self.assertEqual(self.client.get(url).status_code, 302)
            self.client.force_login(self.supervisor)
            respuesta = self.client.get(url)
            self.assertEqual(respuesta.status_code, 200)
            recibida = b"".join(respuesta.streaming_content)
            self.assertEqual(hashlib.sha256(recibida).digest(), hashlib.sha256(contenido).digest())
            self.assertIn("no-store", respuesta.headers["Cache-Control"])
            self.supervisor.perfil_sgr.activo = False
            self.supervisor.perfil_sgr.save(update_fields=["activo"])
            self.assertEqual(self.client.get(url).status_code, 404)
            evidencia.archivo.storage.delete(evidencia.archivo.name)
            self.client.force_login(self.admin)
            self.assertEqual(self.client.get(url).status_code, 404)

    @patch("django.utils.timezone.localdate", return_value=HOY)
    def test_medir_paneles(self, _hoy):
        cargo = Cargo.objects.create(nombre="Personal de carga QA7")
        Meta.objects.create(periodo=self.periodo, item=self.item, cargo=cargo, objetivo=20, ponderador=100)
        rutas = ((self.operador, "institucional:mi_panel", ""), (self.supervisor, "institucional:mi_panel", ""),
                 (self.admin, "institucional:panel", ""), (self.admin, "institucional:panel", "?fragmento=equipo"),
                 (self.admin, "servicios:panel_municipal", ""))
        for objetivo in (5, 20):
            desde = 0 if objetivo == 5 else 5
            for indice in range(desde, objetivo):
                ficha = Funcionario.objects.create(identificador=f"CARGA-QA7-{indice}", nombre_completo=f"Ficha QA7 {indice}",
                                                   cargo=cargo, delegacion=self.delegacion)
                for _ in range(6):
                    self.registro(ficha, self.item)
            for usuario, ruta, sufijo in rutas:
                cliente = Client()
                cliente.force_login(usuario)
                url = reverse(ruta) + sufijo
                self.assertEqual(cliente.get(url).status_code, 200)
                tiempos, conteos = [], []
                for _ in range(3):
                    with CaptureQueriesContext(connection) as sql:
                        inicio = perf_counter()
                        respuesta = cliente.get(url)
                        tiempos.append((perf_counter() - inicio) * 1000)
                    self.assertEqual(respuesta.status_code, 200)
                    conteos.append(len(sql))
                print("ETAPA7_PANEL", json.dumps(dict(motor=connection.vendor, fichas_carga=objetivo,
                    perfil=usuario.username, ruta=ruta + sufijo, consultas=conteos, mediana_ms=round(median(tiempos), 2))))
        if connection.vendor == "mysql":
            consulta = Actividad.objects.filter(periodo=self.periodo, item=self.item, estado="validada").order_by()
            sentencia, parametros = consulta.query.sql_with_params()
            with connection.cursor() as cursor:
                cursor.execute("EXPLAIN " + sentencia, parametros)
                plan = dict(zip((columna[0] for columna in cursor.description), cursor.fetchone()))
            print("ETAPA7_EXPLAIN", json.dumps({campo: plan[campo] for campo in ("type", "possible_keys", "key", "rows")}))
