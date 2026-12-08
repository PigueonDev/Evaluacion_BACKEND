from concurrent.futures import ThreadPoolExecutor
from datetime import date
from threading import Barrier
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.db import connections
from django.test import TransactionTestCase
from rest_framework.test import APIClient

from institucional.models import Cargo, Delegacion, Funcionario, Territorio
from laserena.permisos import GRUPO_ADMINISTRADOR
from servicios.models import Actividad, Auditoria, Compromiso, HistorialCompromiso, ItemMedicion, Periodo

from .tests import BaseAPI, cuenta


RUTA = "/api/compromisos/"


class CompromisosAPITest(BaseAPI):
    def datos(self, **cambios):
        return {
            "delegacion": self.centro.pk,
            "responsable": self.funcionario.pk,
            "fecha_solicitud": "2026-06-01",
            "fecha_comprometida": "2026-06-02",
            "origen": "Solicitud sintética",
            "territorio": "Sector sintético",
            "solicitante": "Solicitante sintético",
            "descripcion": "Inspección sintética",
            "telefono": "12345678",
            **cambios,
        }

    def publicar(self, **cambios):
        self.autenticar(self.administrativo)
        respuesta = self.client.post(RUTA, self.datos(**cambios), format="json")
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        return f"{RUTA}{respuesta.data['id']}/", respuesta["ETag"]

    def test_publicar_registra_historial_y_auditoria_y_limita_datos(self):
        ruta, version = self.publicar()
        detalle = self.client.get(ruta)
        self.assertEqual(detalle["ETag"], version)
        self.assertEqual(detalle.data["estado"], "ingresado")
        self.assertNotIn("rut", detalle.data)
        self.assertNotIn("telefono", detalle.data)
        evento = self.client.get(f"{ruta}historial/").data["resultados"][0]
        self.assertEqual(evento["autor"], self.administrativo.pk)
        self.assertEqual(evento["estado_nuevo"], "ingresado")
        self.assertTrue(Auditoria.objects.filter(accion="publicar_compromiso").exists())

        self.autenticar(self.admin)
        self.assertEqual(self.client.get(ruta).data["telefono"], "12345678")

    def test_valida_payload_cruce_territorial_y_duplicados(self):
        ruta, _ = self.publicar()
        self.assertError(self.client.post(RUTA, self.datos(solicitante="  SOLICITANTE   sintético "), format="json"), 400)
        for cambios in (
            {"delegacion": self.norte.pk},
            {"responsable": self.supervisor_norte.perfil_sgr.pk},
            {"fecha_comprometida": "2026-05-31"},
            {"rut": "12.345.678-0"},
            {"estado": "pendiente"},
        ):
            with self.subTest(cambios=cambios):
                self.assertError(self.client.post(RUTA, self.datos(**cambios), format="json"), 400)
        self.assertEqual(Compromiso.objects.count(), 1)
        self.assertEqual(self.client.get(f"{ruta}historial/").data["total"], 1)

    def test_patch_parcial_transicion_y_version_desactualizada(self):
        ruta, version = self.publicar()
        self.assertError(self.client.patch(ruta, {"estado": "pendiente"}, format="json"), 400)
        self.assertError(self.client.patch(ruta, {"activo": False}, format="json", HTTP_IF_MATCH=version), 400)
        self.assertError(self.client.patch(ruta, {"estado": "realizado"}, format="json", HTTP_IF_MATCH=version), 400)
        respuesta = self.client.patch(
            ruta, {"estado": "pendiente", "observacion_cambio": "Revisión sintética"},
            format="json", HTTP_IF_MATCH=version,
        )
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        self.assertNotEqual(version, respuesta["ETag"])
        self.assertEqual(respuesta.data["descripcion"], self.datos()["descripcion"])
        self.assertError(self.client.patch(ruta, {"descripcion": "Obsoleta"}, format="json", HTTP_IF_MATCH=version), 409)
        cambio = self.client.patch(ruta, {"descripcion": "Actualizada"}, format="json", HTTP_IF_MATCH=respuesta["ETag"])
        self.assertEqual(cambio.status_code, 200, cambio.content)
        self.assertEqual(cambio.data["descripcion"], "Actualizada")
        eventos = self.client.get(f"{ruta}historial/", {"tamano": 1, "pagina": 2}).data
        self.assertEqual(eventos["total"], 3)
        self.assertEqual(eventos["resultados"][0]["observacion"], "Revisión sintética")

    def test_perfiles_y_aislamiento_en_todas_las_consultas(self):
        ruta, version = self.publicar()
        self.autenticar(self.supervisor_norte)
        self.assertEqual(self.client.get(RUTA).data["total"], 0)
        for sufijo in ("", "historial/", "actividades/"):
            self.assertError(self.client.get(f"{ruta}{sufijo}"), 404)
        self.assertError(self.client.post(f"{ruta}reasignar/", {}, format="json"), 404)

        self.autenticar(self.administrativo_2)
        self.assertEqual(self.client.get(ruta).status_code, 200)
        self.assertError(self.client.patch(ruta, {"descripcion": "Ajena"}, format="json", HTTP_IF_MATCH=version), 403)
        self.assertError(self.client.post(f"{ruta}reasignar/", {}, format="json"), 403)
        self.autenticar(self.supervisor)
        self.assertError(self.client.post(RUTA, self.datos(), format="json"), 403)
        self.assertError(self.client.patch(ruta, {"descripcion": "Ajena"}, format="json", HTTP_IF_MATCH=version), 403)
        self.funcionario.activo = False
        self.funcionario.save(update_fields=["activo"])
        self.autenticar(self.administrativo)
        self.assertError(self.client.get(RUTA), 403)
        self.client.credentials()
        self.assertError(self.client.get(ruta), 401)

    def test_delegado_reasigna_con_motivo_y_conserva_trazabilidad(self):
        ruta, _ = self.publicar()
        self.autenticar(self.supervisor)
        version = self.client.get(ruta)["ETag"]
        objetivo = f"{ruta}reasignar/"
        datos = {"responsable": self.funcionario_2.pk, "motivo": "Continuidad sintética"}
        for cambios in (
            {"motivo": " "},
            {"responsable": self.funcionario.pk},
            {"responsable": self.supervisor_norte.perfil_sgr.pk},
        ):
            self.assertError(self.client.post(objetivo, {**datos, **cambios}, format="json", HTTP_IF_MATCH=version), 400)
        self.assertError(self.client.post(objetivo, datos, format="json"), 400)
        respuesta = self.client.post(objetivo, datos, format="json", HTTP_IF_MATCH=version)
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        self.assertEqual(respuesta.data["responsable"], self.funcionario_2.pk)
        self.assertError(self.client.post(objetivo, datos, format="json", HTTP_IF_MATCH=version), 409)
        auditoria = Auditoria.objects.get(accion="reasignar_compromiso")
        self.assertEqual(auditoria.valor_anterior["responsable"], self.funcionario.pk)
        self.assertIn(datos["motivo"], self.client.get(f"{ruta}historial/").data["resultados"][-1]["observacion"])
        self.autenticar(self.admin)
        self.assertError(self.client.post(objetivo, datos, format="json"), 403)

    def test_listado_pagina_activos_y_detalle_conserva_inactivos(self):
        vieja, _ = self.publicar()
        actual, _ = self.publicar(solicitante="Otra solicitud", fecha_comprometida="2026-06-03")
        listado = self.client.get(RUTA, {"tamano": 1})
        self.assertEqual(listado.data["total"], 2)
        self.assertIsNotNone(listado.data["siguiente"])
        Compromiso.objects.filter(codigo=listado.data["resultados"][0]["codigo"]).update(activo=False)
        self.assertEqual(self.client.get(RUTA).data["total"], 1)
        detalle = self.client.get(vieja)
        self.assertFalse(detalle.data["activo"])
        self.assertError(self.client.patch(vieja, {"estado": "pendiente"}, format="json", HTTP_IF_MATCH=detalle["ETag"]), 400)
        self.assertEqual(self.client.get(f"{actual}actividades/").data["resultados"], [])

    def test_filtros_moviles_conservan_ambito_y_validan_fechas(self):
        self.publicar()
        self.publicar(solicitante="Segundo sintético", fecha_comprometida="2026-06-03")
        self.assertEqual(self.client.get(RUTA, {"q": "Segundo", "desde": "2026-06-03"}).data["total"], 1)
        self.assertError(self.client.get(RUTA, {"desde": "2026-07-01", "hasta": "2026-06-01"}), 400)
        self.assertError(self.client.get(RUTA, {"responsable": self.funcionario.pk}), 403)
        self.autenticar(self.supervisor_norte)
        self.assertEqual(self.client.get(RUTA, {"responsable": self.funcionario.pk}).data["total"], 0)

    def test_reversion_atomica_si_falla_el_historial(self):
        self.autenticar(self.administrativo)
        with patch.object(HistorialCompromiso.objects, "create", side_effect=ValidationError("Falla sintética")):
            self.assertError(self.client.post(RUTA, self.datos(), format="json"), 400)
        self.assertFalse(Compromiso.objects.exists())
        self.assertFalse(Auditoria.objects.filter(accion="publicar_compromiso").exists())

    def test_actividades_vinculadas_respetan_ambito_y_no_permiten_traslado(self):
        ruta, _ = self.publicar()
        compromiso = Compromiso.objects.get()
        periodo = Periodo.objects.create(nombre="Período sintético", fecha_inicio=date(2026, 1, 1), fecha_termino=date(2026, 12, 31))
        item = ItemMedicion.objects.create(codigo="TUBO-API", nombre="Ítem sintético")
        datos = {
            "periodo": periodo, "item": item, "compromiso": compromiso, "fecha": date(2026, 6, 1),
            "descripcion": "Actividad sintética", "accion": "Registro sintético", "solicitante": "Persona sintética",
        }
        propia = Actividad.objects.create(funcionario=self.funcionario, **datos)
        ajena = Actividad.objects.create(funcionario=self.supervisor_norte.perfil_sgr, **datos)
        actividades = self.client.get(f"{ruta}actividades/", {"tamano": 1}).data
        self.assertEqual(actividades["total"], 1)
        self.assertEqual(actividades["resultados"][0]["id"], propia.pk)
        self.assertNotIn("telefono", actividades["resultados"][0])

        self.autenticar(self.admin)
        version = self.client.get(ruta)["ETag"]
        traslado = {"delegacion": self.norte.pk, "responsable": self.supervisor_norte.perfil_sgr.pk}
        self.assertError(self.client.patch(ruta, traslado, format="json", HTTP_IF_MATCH=version), 400)
        respuesta = self.client.patch(ruta, {"solicitante": "Nombre sintético actualizado"}, format="json", HTTP_IF_MATCH=version)
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        ajena.refresh_from_db()
        propia.refresh_from_db()
        self.assertEqual(ajena.solicitante, datos["solicitante"])
        self.assertEqual(propia.solicitante, "Nombre sintético actualizado")

    def test_cierre_y_edicion_de_realizado(self):
        ruta, version = self.publicar()
        for estado in ("pendiente", "proceso", "realizado"):
            respuesta = self.client.patch(ruta, {"estado": estado}, format="json", HTTP_IF_MATCH=version)
            self.assertEqual(respuesta.status_code, 200, respuesta.content)
            version = respuesta["ETag"]
        self.assertError(self.client.patch(ruta, {"descripcion": "Texto"}, format="json", HTTP_IF_MATCH=version), 400)
        self.assertEqual(Compromiso.objects.get().estado, "realizado")

    def test_openapi_documenta_operaciones_paginacion_y_version(self):
        esquema = self.client.get("/api/esquema/", HTTP_ACCEPT="application/vnd.oai.openapi+json").json()
        rutas = esquema["paths"]
        self.assertEqual(set(rutas[RUTA]), {"get", "post"})
        detalle = rutas[f"{RUTA}{{id}}/"]
        self.assertEqual(set(detalle), {"get", "patch"})
        self.assertTrue(any(p["name"] == "If-Match" and p["required"] for p in detalle["patch"]["parameters"]))
        self.assertIn("409", detalle["patch"]["responses"])
        for sufijo, metodo in (("historial", "get"), ("actividades", "get"), ("reasignar", "post")):
            self.assertIn(metodo, rutas[f"{RUTA}{{id}}/{sufijo}/"])
        for ruta in (RUTA, f"{RUTA}{{id}}/historial/", f"{RUTA}{{id}}/actividades/"):
            ref = rutas[ruta]["get"]["responses"]["200"]["content"]["application/json"]["schema"]["$ref"]
            propiedades = esquema["components"]["schemas"][ref.rsplit("/", 1)[-1]]["properties"]
            self.assertEqual(set(propiedades), {"total", "siguiente", "anterior", "resultados"})
            self.assertEqual(propiedades["resultados"]["type"], "array")


class ConcurrenciaCompromisoTest(TransactionTestCase):
    def test_dos_publicaciones_simultaneas_no_crean_duplicados(self):
        usuario = cuenta("coord-concurrencia", GRUPO_ADMINISTRADOR)
        territorio = Territorio.desde_texto("Concurrencia sintética")
        delegacion = Delegacion.objects.create(nombre="Delegación sintética", slug="concurrencia", territorio=territorio)
        cargo = Cargo.objects.create(nombre="Cargo sintético", perfil="Administrativo")
        responsable = Funcionario.objects.create(
            identificador="CC-1", nombre_completo="Responsable sintético", delegacion=delegacion, cargo=cargo,
        )
        datos = {
            "delegacion": delegacion.pk, "responsable": responsable.pk, "fecha_solicitud": "2026-06-01",
            "fecha_comprometida": "2026-06-02", "territorio": territorio.nombre, "origen": "Solicitud",
            "solicitante": "Solicitante sintético", "descripcion": "Prueba de concurrencia",
        }
        barrera = Barrier(2)

        def publicar():
            cliente = APIClient()
            cliente.force_authenticate(user=usuario)
            try:
                barrera.wait(timeout=10)
                return cliente.post(RUTA, datos, format="json").status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as ejecutor:
            peticiones = [ejecutor.submit(publicar) for _ in range(2)]
            codigos = [peticion.result(timeout=60) for peticion in peticiones]
        self.assertTrue(set(codigos) <= {201, 400, 409}, codigos)
        self.assertLessEqual(codigos.count(201), 1, codigos)
        cliente = APIClient()
        cliente.force_authenticate(user=usuario)
        esperado = 400 if 201 in codigos else 201
        self.assertEqual(cliente.post(RUTA, datos, format="json").status_code, esperado)
        self.assertEqual(Compromiso.objects.count(), 1)
        self.assertEqual(HistorialCompromiso.objects.count(), 1)
