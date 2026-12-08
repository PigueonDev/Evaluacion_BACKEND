from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connections
from django.test import TransactionTestCase
from django.urls import reverse
from PIL import Image
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from institucional.models import Cargo, Delegacion, Funcionario, Territorio
from laserena.permisos import GRUPO_ADMINISTRADOR
from servicios.models import (
    Actividad, Auditoria, Evidencia, ItemMedicion, Periodo, TAMANO_MAXIMO_EVIDENCIA, Validacion,
)
from servicios.tests import imagen_prueba

from .tests import BaseAPI, cuenta


def actividad_sintetica(funcionario):
    periodo = Periodo.objects.create(nombre="Período sintético", fecha_inicio=date(2026, 1, 1), fecha_termino=date(2026, 12, 31))
    item = ItemMedicion.objects.create(codigo="EVIDENCIA-QA", nombre="Ítem sintético")
    actividad = Actividad.objects.create(
        funcionario=funcionario, periodo=periodo, item=item, fecha=date(2026, 6, 1),
        descripcion="Actividad sintética", accion="Registrar",
    )
    actividad.tareas.create(descripcion="Tarea sintética", tipo="otra", realizada=True)
    return actividad


class EvidenciasAPITest(BaseAPI):
    def setUp(self):
        super().setUp()
        directorio = TemporaryDirectory()
        self.addCleanup(directorio.cleanup)
        self.media = Path(directorio.name)
        self.enterContext(self.settings(MEDIA_ROOT=self.media, MEDIA_X_ACCEL=False))
        self.actividad = actividad_sintetica(self.funcionario)
        self.lista = f"/api/actividades/{self.actividad.pk}/evidencias/"
        self.autenticar(self.administrativo)

    def enviar(self, archivo=None, texto="Tarea sintética", **cabeceras):
        datos = {"texto_tarea": texto, "archivo": archivo if archivo is not None else imagen_prueba()}
        return self.client.post(self.lista, datos, format="multipart", **cabeceras)

    def alta(self, **cabeceras):
        respuesta = self.enviar(**cabeceras)
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        return f"/api/evidencias/{respuesta.data['id']}/"

    def test_carga_listado_detalle_y_descarga_jwt_sin_sesion(self):
        archivo = imagen_prueba("nombre-sintetico-privado.png")
        esperado = archivo.read()
        archivo.seek(0)
        ruta = self.alta(archivo=archivo)
        evidencia = self.client.get(ruta).data
        self.assertEqual(evidencia["estado"], "pendiente")
        self.assertTrue(evidencia["archivo"].endswith(f"{ruta}archivo/"))
        self.assertEqual(self.client.get(self.lista, {"tamano": 1}).data["resultados"], [evidencia])
        respuesta = self.client.get(f"{ruta}archivo/", HTTP_ACCEPT="image/png")
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(b"".join(respuesta.streaming_content), esperado)
        self.assertEqual(respuesta["Content-Type"], "image/png")
        self.assertIn("evidencia-", respuesta["Content-Disposition"])
        self.assertNotIn("nombre-sintetico-privado", respuesta["Content-Disposition"])
        self.assertNotIn("nombre-sintetico-privado", Evidencia.objects.get().archivo.name)
        self.assertIn("private", respuesta["Cache-Control"])
        self.assertIn("no-store", respuesta["Cache-Control"])
        self.assertEqual(respuesta["X-Content-Type-Options"], "nosniff")
        self.assertTrue(Auditoria.objects.filter(accion="cargar_evidencia").exists())

    def test_descarga_anonima_entre_delegaciones_y_token_invalido_o_vencido(self):
        ruta = self.alta()
        archivo = f"{ruta}archivo/"
        self.client.credentials()
        self.assertError(self.client.get(archivo), 401)
        self.autenticar(self.supervisor_norte)
        for url in (self.lista, ruta, archivo):
            self.assertError(self.client.get(url), 404)
        vencido = AccessToken.for_user(self.administrativo)
        vencido.set_exp(lifetime=-timedelta(minutes=2))
        for token in ("invalido", str(vencido)):
            self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
            self.assertError(self.client.get(archivo), 401)

    def test_archivo_inexistente_y_ruta_no_canonica_responden_404(self):
        ruta = self.alta()
        evidencia = Evidencia.objects.get()
        Path(evidencia.archivo.path).unlink()
        self.assertError(self.client.get(f"{ruta}archivo/"), 404)
        for nombre in ("evidencias/../ausente.png", "evidencias/simbolico.png", "reconocimientos/prueba.png"):
            Evidencia.objects.filter(pk=evidencia.pk).update(archivo=nombre)
            self.assertError(self.client.get(f"{ruta}archivo/"), 404)

    def test_enlace_simbolico_no_autorizado(self):
        ruta = self.alta()
        evidencia = Evidencia.objects.get()
        enlace = Path(evidencia.archivo.path)
        enlace.unlink()
        with TemporaryDirectory() as externo:
            destino = Path(externo) / "sintetico.png"
            destino.write_bytes(b"sintetico")
            try:
                enlace.symlink_to(destino)
            except OSError:
                # Simula la resolución de un enlace cuando Windows no permite crearlo.
                from os.path import realpath
                with patch("laserena.archivos.os.path.realpath", side_effect=lambda p: str(destino) if Path(p) == enlace else realpath(p)):
                    self.assertError(self.client.get(f"{ruta}archivo/"), 404)
            else:
                self.assertError(self.client.get(f"{ruta}archivo/"), 404)

    def test_foto_invalida_extension_manipulada_y_tamano_excesivo(self):
        for archivo in (
            SimpleUploadedFile("falsa.png", b"falsa", content_type="image/png"),
            imagen_prueba("no-coincide.jpg", "PNG"),
            imagen_prueba("sintetica.gif", "GIF"),
            SimpleUploadedFile("grande.png", b"x" * (TAMANO_MAXIMO_EVIDENCIA + 1)),
        ):
            with self.subTest(archivo=archivo.name):
                self.assertError(self.enviar(archivo), 400)
        self.assertFalse(Evidencia.objects.exists())
        self.assertFalse(any(self.media.rglob("*.*")))
        self.assertError(self.client.post(self.lista, {"texto_tarea": "Sintético"}, format="json"), 415)

    def test_elimina_metadatos_exif_del_archivo_nuevo(self):
        exif = Image.Exif()
        exif[315] = "Persona sintética"
        contenido = BytesIO()
        Image.new("RGB", (32, 24)).save(contenido, "JPEG", exif=exif)
        ruta = self.alta(archivo=SimpleUploadedFile("foto.jpg", contenido.getvalue(), content_type="image/jpeg"))
        respuesta = self.client.get(f"{ruta}archivo/")
        with Image.open(BytesIO(b"".join(respuesta.streaming_content))) as imagen:
            self.assertFalse(imagen.getexif())

    def test_rechaza_actividades_anuladas_o_aprobadas_y_tareas_incompletas(self):
        for estado in ("anulada", "validada"):
            Actividad.objects.filter(pk=self.actividad.pk).update(estado=estado)
            self.assertError(self.enviar(), 400)
        Actividad.objects.filter(pk=self.actividad.pk).update(estado="pendiente")
        self.actividad.tareas.update(realizada=False)
        self.assertError(self.enviar(), 400)
        self.autenticar(self.administrativo_2)
        self.assertError(self.enviar(), 403)
        self.autenticar(self.supervisor_norte)
        self.assertError(self.enviar(), 403)

    def test_duplicado_y_reintento_con_la_misma_clave(self):
        cabecera = {"HTTP_IDEMPOTENCY_KEY": str(uuid4())}
        ruta = self.alta(**cabecera)
        self.assertError(self.enviar(), 400)
        repetida = self.enviar(**cabecera)
        self.assertEqual(repetida.status_code, 200, repetida.content)
        self.assertTrue(repetida.data["archivo"].endswith(f"{ruta}archivo/"))
        self.assertError(self.enviar(texto="Otra tarea sintética", **cabecera), 409)
        self.assertEqual(Evidencia.objects.count(), 1)
        self.assertEqual(Auditoria.objects.filter(accion="cargar_evidencia").count(), 1)

    def test_revision_aprueba_solo_evidencia_y_conserva_auditoria(self):
        ruta = self.alta()
        self.autenticar(self.supervisor)
        revision = f"{ruta}revision/"
        respuesta = self.client.post(revision, {"decision": "aprobar"}, format="json")
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        self.assertEqual(respuesta.data["estado"], "aprobada")
        self.assertEqual(Validacion.objects.get().decision, "aprobada")
        self.assertEqual(Auditoria.objects.get(accion="aprobar_evidencia").valor_anterior["estado"], "pendiente")
        self.actividad.refresh_from_db()
        self.assertEqual(self.actividad.estado, "pendiente")
        self.assertFalse(Actividad.objects.puntuables().filter(pk=self.actividad.pk).exists())
        self.assertError(self.client.post(revision, {"decision": "aprobar"}, format="json"), 400)
        self.autenticar(self.administrativo)
        self.assertError(self.client.post(f"{ruta}reenviar/"), 400)

    def test_revision_no_autorizada_y_autoaprobacion(self):
        ruta = self.alta()
        self.assertError(self.client.post(f"{ruta}revision/", {"decision": "aprobar"}, format="json"), 403)
        self.autenticar(self.admin)
        Evidencia.objects.update(autor=self.admin)
        self.assertError(self.client.post(f"{ruta}revision/", {"decision": "aprobar"}, format="json"), 400)
        self.assertFalse(Validacion.objects.exists())

    def test_motivo_antecedentes_y_reenvio_conservan_archivo(self):
        ruta = self.alta()
        archivo = Evidencia.objects.get().archivo.name
        self.autenticar(self.supervisor)
        for decision in ("rechazar", "solicitar"):
            self.assertError(self.client.post(f"{ruta}revision/", {"decision": decision}, format="json"), 400)
        respuesta = self.client.post(f"{ruta}revision/", {"decision": "solicitar", "motivo": "Aclarar la fecha."}, format="json")
        self.assertEqual(respuesta.data["estado"], "antecedentes")
        self.autenticar(self.administrativo_2)
        self.assertError(self.client.post(f"{ruta}reenviar/"), 403)
        self.autenticar(self.administrativo)
        for _ in range(2):
            respuesta = self.client.post(f"{ruta}reenviar/")
            self.assertEqual(respuesta.status_code, 200, respuesta.content)
            self.assertEqual(respuesta.data["estado"], "pendiente")
            self.assertEqual(respuesta.data["observacion"], "Aclarar la fecha.")
        self.assertEqual(Evidencia.objects.get().archivo.name, archivo)
        self.assertEqual(Validacion.objects.count(), 1)
        self.assertEqual(Auditoria.objects.filter(accion="reenviar_evidencia").count(), 1)

    def test_fallo_posterior_al_archivo_revierte_datos_y_limpia_storage(self):
        with patch.object(Auditoria.objects, "create", side_effect=ValidationError("Fallo sintético")):
            self.assertError(self.enviar(), 400)
        self.assertFalse(Evidencia.objects.exists())
        self.assertFalse(any(p.is_file() for p in self.media.rglob("*")))

    def test_storage_con_contenido_alterado_revierte_y_limpia_archivo(self):
        storage = Evidencia._meta.get_field("archivo").storage
        guardar = storage.save

        def guardar_alterado(*args, **kwargs):
            nombre = guardar(*args, **kwargs)
            ruta = Path(storage.path(nombre))
            ruta.write_bytes(b"\0" * ruta.stat().st_size)
            return nombre

        with patch.object(storage, "save", side_effect=guardar_alterado):
            self.assertError(self.enviar(), 500)
        self.assertFalse(Evidencia.objects.exists())
        self.assertFalse(any(p.is_file() for p in self.media.rglob("*")))

    def test_revision_vuelve_a_verificar_delegacion_bajo_bloqueo(self):
        from servicios.transacciones import revisar_evidencia

        ruta = self.alta()
        self.autenticar(self.supervisor)

        def mover_antes_de_revisar(*args, **kwargs):
            Funcionario.objects.filter(pk=self.ficha_delegada.pk).update(delegacion=self.norte)
            return revisar_evidencia(*args, **kwargs)

        with patch("api.evidencias.revisar_evidencia", side_effect=mover_antes_de_revisar):
            self.assertError(self.client.post(f"{ruta}revision/", {"decision": "aprobar"}, format="json"), 404)
        self.assertEqual(Evidencia.objects.get().estado, "pendiente")
        self.assertFalse(Validacion.objects.exists())

    def test_descarga_web_y_x_accel(self):
        ruta = self.alta()
        evidencia = Evidencia.objects.get()
        cliente_web = self.client_class()
        cliente_web.force_login(self.administrativo)
        respuesta = cliente_web.get(evidencia.archivo.url)
        self.assertEqual(respuesta.status_code, 200)
        # Al agotar el stream, el cliente de Django aísla request_finished
        # de la conexión transaccional que usa TestCase.
        self.assertTrue(b"".join(respuesta.streaming_content))
        with self.settings(MEDIA_X_ACCEL=True):
            respuesta = self.client.get(f"{ruta}archivo/")
            self.assertEqual(respuesta.status_code, 200)
            self.assertEqual(respuesta["X-Accel-Redirect"], f"/media-protegida/{evidencia.archivo.name}")
            self.assertEqual(respuesta.content, b"")
            self.assertIn("no-store", respuesta["Cache-Control"])

    def test_esquema_openapi_multipart_binario_jwt_y_vistas(self):
        respuesta = self.client.get(reverse("api:esquema"), HTTP_ACCEPT="application/vnd.oai.openapi+json")
        esquema = respuesta.json()
        rutas = esquema["paths"]
        carga = rutas["/api/actividades/{id}/evidencias/"]["post"]
        self.assertIn("multipart/form-data", carga["requestBody"]["content"])
        self.assertIn({"BearerAuth": []}, carga["security"])
        binario = rutas["/api/evidencias/{id}/archivo/"]["get"]["responses"]["200"]["content"]
        self.assertEqual(binario["image/png"]["schema"]["format"], "binary")
        for sufijo in ("", "revision/", "reenviar/"):
            self.assertIn(f"/api/evidencias/{{id}}/{sufijo}", rutas)
        for pagina in ("swagger", "redoc"):
            self.assertEqual(self.client.get(reverse(f"api:{pagina}")).status_code, 200)


class EvidenciasConcurrenciaTest(TransactionTestCase):
    def test_dos_cargas_simultaneas_con_igual_clave_conservan_un_archivo(self):
        usuario = cuenta("coord-evidencias-qa", GRUPO_ADMINISTRADOR)
        territorio = Territorio.desde_texto("Territorio sintético")
        delegacion = Delegacion.objects.create(nombre="Delegación sintética", slug="evidencias-qa", territorio=territorio)
        cargo = Cargo.objects.create(nombre="Cargo sintético", perfil="Administrativo")
        funcionario = Funcionario.objects.create(
            identificador="E-1", nombre_completo="Ficha sintética", delegacion=delegacion, cargo=cargo,
        )
        actividad = actividad_sintetica(funcionario)
        url = f"/api/actividades/{actividad.pk}/evidencias/"
        clave = str(uuid4())
        barrera = Barrier(2)

        def cargar(simultanea):
            cliente = APIClient()
            cliente.force_authenticate(user=usuario)
            try:
                if simultanea:
                    barrera.wait(timeout=10)
                return cliente.post(url, {"texto_tarea": "Tarea sintética", "archivo": imagen_prueba()},
                                    format="multipart", HTTP_IDEMPOTENCY_KEY=clave).status_code
            finally:
                connections.close_all()

        with TemporaryDirectory() as media, self.settings(MEDIA_ROOT=media):
            with ThreadPoolExecutor(max_workers=2) as ejecutor:
                peticiones = [ejecutor.submit(cargar, True) for _ in range(2)]
                codigos = [peticion.result(timeout=60) for peticion in peticiones]
            self.assertTrue(set(codigos) <= {200, 201, 409}, codigos)
            self.assertLessEqual(codigos.count(201), 1, codigos)
            self.assertEqual(cargar(False), 200 if 201 in codigos else 201)
            self.assertEqual(Evidencia.objects.count(), 1)
            self.assertEqual(sum(p.is_file() for p in Path(media).rglob("*")), 1)
