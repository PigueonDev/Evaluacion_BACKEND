from datetime import date
from decimal import Decimal
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch
from uuid import uuid4

import yaml
from django.conf import settings
from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient
from rest_framework.views import APIView

from servicios.models import Auditoria, Evidencia, ItemMedicion, Meta, Periodo, Validacion
from servicios.tests import HOY_PRUEBAS, fijar_hoy, imagen_prueba

from .comprobaciones import firma_jwt
from .tests import BaseAPI, CLAVE


class CandidataMovilTest(BaseAPI):
    def verificar(self, respuesta, codigo=200):
        self.assertEqual(respuesta.status_code, codigo, getattr(respuesta, "data", None))
        return respuesta

    def medir(self, nombre, operacion, codigo=200):
        inicio = perf_counter()
        with CaptureQueriesContext(connection) as consultas:
            respuesta = self.verificar(operacion(), codigo)
            cuerpo = b"".join(respuesta.streaming_content) if respuesta.streaming else respuesta.content
        ms = (perf_counter() - inicio) * 1000
        print(f"E2E {nombre}: {len(consultas)} SQL, {ms:.1f} ms, {len(cuerpo)} bytes")
        return respuesta

    def ingresar(self, cliente, usuario):
        respuesta = self.verificar(cliente.post("/api/token/", {
            "username": usuario.username, "password": CLAVE,
        }, format="json"))
        self.assertIn("no-store", respuesta["Cache-Control"])
        cliente.credentials(HTTP_AUTHORIZATION=f"Bearer {respuesta.data['access']}")
        return respuesta.data["refresh"]

    def test_flujo_completo_con_auditoria_y_ambito(self):
        fijar_hoy(self)
        fotos = self.enterContext(TemporaryDirectory())
        self.enterContext(self.settings(MEDIA_ROOT=fotos, MEDIA_X_ACCEL=False))
        periodo = Periodo.objects.create(nombre="Período QA", fecha_inicio=date(2026, 1, 1), fecha_termino=date(2026, 12, 31))
        item = ItemMedicion.objects.create(codigo="RC-MOVIL-QA", nombre="Ítem sintético")
        Meta.objects.create(periodo=periodo, item=item, funcionario=self.funcionario, objetivo=1, ponderador=100)
        operador, delegado, ajeno, coordinacion = (APIClient() for _ in range(4))
        refresh = self.ingresar(operador, self.administrativo)
        self.ingresar(delegado, self.supervisor)
        self.ingresar(ajeno, self.supervisor_norte)
        self.ingresar(coordinacion, self.admin)
        self.assertEqual(self.verificar(operador.get("/api/yo/")).data["usuario"], self.administrativo.username)
        self.medir("catálogo", lambda: operador.get("/api/catalogos/items/"))
        compromiso = self.medir("compromiso", lambda: operador.post("/api/compromisos/", {
            "delegacion": self.centro.pk, "responsable": self.funcionario.pk, "origen": "Registro QA",
            "solicitante": "Solicitante QA", "territorio": "Sector sintético", "descripcion": "Compromiso sintético",
            "fecha_solicitud": HOY_PRUEBAS.isoformat(), "fecha_comprometida": HOY_PRUEBAS.isoformat(),
        }, format="json"), 201).data["id"]
        actividad = self.verificar(operador.post("/api/actividades/", {
            "fecha": HOY_PRUEBAS.isoformat(), "periodo": periodo.pk, "item": item.pk, "compromiso": compromiso,
            "descripcion": "Registro sintético", "accion": "Atender", "solicitante": "Solicitante QA",
            "telefono": "12345678", "tareas": [{"descripcion": "Preparación sintética"}],
        }, format="json"), 201).data
        ruta = f"/api/actividades/{actividad['id']}/"
        tarea = actividad["tareas"][0]["id"]
        self.verificar(operador.put(f"{ruta}tareas/{tarea}/", {"realizada": True}, format="json"))
        clave = str(uuid4())

        def adjuntar():
            return operador.post(ruta + "evidencias/", {
                "archivo": imagen_prueba(), "texto_tarea": "Preparación sintética",
            }, format="multipart", HTTP_IDEMPOTENCY_KEY=clave)

        evidencia = self.medir("carga multipart", adjuntar, 201).data["id"]
        self.assertEqual(self.verificar(adjuntar()).data["id"], evidencia)
        self.assertEqual(Evidencia.objects.count(), 1)
        archivo = f"/api/evidencias/{evidencia}/archivo/"
        self.medir("descarga privada", lambda: operador.get(archivo))
        self.verificar(ajeno.get(archivo), 404)
        self.verificar(ajeno.post(ruta + "revision/", {"decision": "aprobar"}, format="json"), 404)
        self.verificar(operador.post(ruta + "revision/", {"decision": "aprobar"}, format="json"), 403)
        self.medir("bandeja", lambda: delegado.get("/api/aprobaciones/actividades/"))
        paneles = (
            (operador, "/api/indicadores/", "total"),
            (operador, "/api/indicadores/personales/", "total"),
            (delegado, "/api/indicadores/", "promedio"),
            (coordinacion, "/api/indicadores/", "promedio"),
            (delegado, f"/api/indicadores/funcionarios/{self.funcionario.pk}/", "total"),
        )

        def verificar_paneles(esperado):
            for cliente, ruta_panel, campo in paneles:
                respuesta = self.verificar(cliente.get(ruta_panel, {"periodo": periodo.pk}))
                self.assertIn("no-store", respuesta["Cache-Control"])
                self.assertEqual(Decimal(respuesta.data[campo]), esperado, ruta_panel)

        verificar_paneles(0)
        self.verificar(delegado.post(f"/api/evidencias/{evidencia}/revision/", {"decision": "aprobar"}, format="json"))
        verificar_paneles(0)
        self.verificar(delegado.post(ruta + "revision/", {"decision": "aprobar"}, format="json"))
        verificar_paneles(100)
        self.verificar(delegado.post(ruta + "revision/", {"decision": "aprobar"}, format="json"), 400)
        verificar_paneles(100)
        self.medir("notificaciones", lambda: operador.get("/api/notificaciones/"))
        self.assertEqual(self.verificar(operador.get(f"/api/compromisos/{compromiso}/historial/")).data["total"], 1)
        self.assertTrue(Validacion.objects.filter(evidencia_id=evidencia, decision="aprobada").exists())
        self.assertTrue(Auditoria.objects.filter(accion="aprobar_actividad").exists())

        operador.credentials()
        confirmacion = self.verificar(operador.post("/api/token/revocar/", {"refresh": refresh}, format="json"))
        self.assertIn("no-store", confirmacion["Cache-Control"])
        self.verificar(operador.post("/api/token/renovar/", {"refresh": refresh}, format="json"), 401)

    def test_capacidades_y_peticion_de_antecedentes(self):
        fijar_hoy(self)
        periodo = Periodo.objects.create(nombre="Período sintético QA", fecha_inicio=date(2026, 1, 1), fecha_termino=date(2026, 12, 31))
        item = ItemMedicion.objects.create(codigo="IOS-QA-FILTRO", nombre="Ítem sintético")
        operador, delegado = APIClient(), APIClient()
        self.ingresar(operador, self.administrativo)
        self.ingresar(delegado, self.supervisor)
        perfil = self.verificar(operador.get("/api/yo/")).data
        self.assertEqual(perfil["funcionario_id"], self.funcionario.pk)
        self.assertTrue(perfil["capacidades"]["publicar_tubo"])
        self.assertFalse(perfil["capacidades"]["revisar"])
        self.assertTrue(self.verificar(delegado.get("/api/yo/")).data["capacidades"]["revisar"])
        trabajo = self.verificar(operador.post("/api/actividades/", {
            "fecha": HOY_PRUEBAS.isoformat(), "periodo": periodo.pk, "item": item.pk,
            "descripcion": "Registro sintético", "accion": "Atender", "solicitante": "Solicitante QA",
            "tareas": [{"descripcion": "Preparación sintética"}],
        }, format="json"), 201).data
        ruta = f"/api/actividades/{trabajo['id']}/"
        self.assertEqual(self.verificar(operador.get("/api/actividades/", {"propias": "true"})).data["total"], 1)
        self.assertTrue(self.verificar(operador.get(ruta)).data["motivos_sin_puntaje"])
        respuesta = self.verificar(delegado.post(ruta + "revision/", {
            "decision": "solicitar", "observacion": "Completar la tarea sintética",
        }, format="json"))
        self.assertEqual(respuesta.data["estado"], "antecedentes")

    def test_catalogo_de_operaciones_y_esquema_publicado(self):
        esquema = self.verificar(self.client.get("/api/esquema/", HTTP_ACCEPT="application/vnd.oai.openapi+json")).json()
        publicado = yaml.safe_load((settings.BASE_DIR / "docs/openapi/sgr-api.yaml").read_text(encoding="utf-8"))
        self.assertEqual(esquema, publicado)
        operaciones = [op for ruta in esquema["paths"].values() for op in ruta.values() if isinstance(op, dict) and "operationId" in op]
        self.assertEqual(len(operaciones), len({x["operationId"] for x in operaciones}))
        for ruta in ("/api/swagger/", "/api/redoc/", "/api/schema/"):
            self.verificar(self.client.get(ruta))
        protegidas = [
            (metodo.upper(), ruta.replace("{id}", "1").replace("{tarea_pk}", "1").replace("{formato}", "excel"))
            for ruta, operaciones in esquema["paths"].items()
            for metodo, op in operaciones.items()
            if isinstance(op, dict) and {"BearerAuth": []} in op.get("security", [])
        ]
        self.assertGreaterEqual(len(protegidas), 37)
        with patch.object(APIView, "get_throttles", return_value=[]):
            for token in (None, "token-sintetico-invalido"):
                cliente = APIClient()
                if token:
                    cliente.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
                for metodo, ruta in protegidas:
                    with self.subTest(metodo=metodo, ruta=ruta, token=token):
                        self.verificar(cliente.generic(metodo, ruta), 401)

    @override_settings(SECRET_KEY="sintetica", SIMPLE_JWT={"ALGORITHM": "HS256", "SIGNING_KEY": "sintetica"})
    def test_comprobacion_de_firma_jwt(self):
        self.assertEqual({aviso.id for aviso in firma_jwt(None)}, {"api.W001", "api.W002"})
