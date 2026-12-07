"""Regresión de permisos efectivos con usuarios y territorios sintéticos."""

from datetime import date, datetime, timezone
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from institucional.models import Cargo, Delegacion, Funcionario, Territorio
from laserena.permisos import GRUPO_ADMINISTRADOR, GRUPO_ADMINISTRATIVO, GRUPO_SUPERVISOR, asegurar_grupos, asignar_grupo
from oficina.models import Carta
from organizaciones.models import OrganizacionComunitaria
from servicios.matriz import CARGOS

from .models import Actividad, Auditoria, Caso, Compromiso, Evidencia, Gestion, ItemMedicion, Meta, Periodo


HOY = date(2026, 6, 17)
RELOJ = datetime(2026, 6, 17, 15, tzinfo=timezone.utc)


def crear_escenario(escenario, clave=None):
    asegurar_grupos()
    escenario.delegaciones = []
    for letra in ("A", "B"):
        territorio = Territorio.objects.create(codigo=f"ROLES-{letra}", nombre=f"Territorio sintético {letra}")
        escenario.delegaciones.append(Delegacion.objects.create(
            nombre=f"Delegación sintética {letra}", slug=f"roles-{letra.lower()}", territorio=territorio,
        ))
    delegacion, externa = escenario.delegaciones
    usuario = get_user_model()
    escenario.fichas = {}
    for nombre, sigla, grupo, _ in CARGOS:
        cargo, _ = Cargo.objects.get_or_create(nombre=nombre, defaults={"sigla": sigla, "perfil": grupo})
        cuenta = usuario.objects.create_user(f"rol-{sigla.lower()}", password=clave)
        asignar_grupo(cuenta, grupo)
        escenario.fichas[sigla] = Funcionario.objects.create(
            usuario=cuenta, identificador=f"ROL-{sigla}", nombre_completo=f"Cuenta sintética {sigla}",
            delegacion=delegacion, cargo=cargo,
        )
    escenario.ti = usuario.objects.create_superuser("rol-ti", password=clave)
    # Una membresía histórica no convierte una cuenta técnica en cuenta municipal.
    asignar_grupo(escenario.ti, GRUPO_ADMINISTRADOR)
    escenario.sin_perfil = usuario.objects.create_user("rol-sin-perfil", password=clave)
    escenario.periodo = Periodo.objects.create(nombre="Trimestre perfiles", fecha_inicio=date(2026, 6, 1), fecha_termino=date(2026, 6, 30))
    escenario.item = ItemMedicion.objects.create(codigo="RPL", nombre="Trabajo sintético de perfiles")
    escenario.organizaciones = [
        OrganizacionComunitaria.objects.create(nombre=f"Organización sintética {dep.slug}", territorio=dep.territorio)
        for dep in (delegacion, externa)
    ]
    escenario.compromiso = Compromiso.objects.create(
        delegacion=delegacion, responsable=escenario.fichas["APA"], solicitante="Solicitud sintética A", origen="Prueba",
        descripcion="Compromiso sintético A", territorio_catalogo=delegacion.territorio,
        fecha_solicitud=HOY, fecha_comprometida=HOY,
    )
    escenario.externo = Funcionario.objects.create(
        identificador="ROL-EXT", nombre_completo="Cuenta sintética externa", cargo=escenario.fichas["COS"].cargo,
        delegacion=externa,
    )
    escenario.actividad_externa = Actividad.objects.create(
        fecha=HOY, funcionario=escenario.externo, periodo=escenario.periodo, item=escenario.item,
        descripcion="Actividad sintética externa", accion="Visita sintética", solicitante="Entidad sintética",
    )
    escenario.carta_externa = Carta.objects.create(
        asunto="Carta sintética externa", remitente="Entidad sintética", delegacion=externa,
        registrada_por=escenario.fichas["CDD"].usuario,
    )


class PerfilesSGRTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        crear_escenario(cls)

    def ingresar(self, sigla):
        cuenta = self.fichas[sigla].usuario
        self.client.force_login(cuenta)
        api = APIClient()
        api.force_authenticate(cuenta)
        return api

    def datos_actividad(self, descripcion):
        return {
            "fecha": HOY.isoformat(), "periodo": self.periodo.pk, "item": self.item.pk, "descripcion": descripcion,
            "accion": "Acción sintética", "solicitante": "Organización sintética", "telefono": "000000000",
        }

    def test_diez_cargos_en_web_y_api_directa(self):
        for _, sigla, perfil, _ in CARGOS:
            with self.subTest(cargo=sigla):
                api = self.ingresar(sigla)
                coordinacion = perfil == GRUPO_ADMINISTRADOR
                supervisa = perfil == GRUPO_SUPERVISOR or coordinacion
                registra = perfil == GRUPO_ADMINISTRATIVO or sigla in ("PYG", "CDD")
                self.assertEqual(self.client.get(reverse("institucional:mi_panel")).status_code, 302 if coordinacion else 200)
                self.assertEqual(self.client.get(reverse("institucional:trimestres")).status_code, 200 if coordinacion else 403)
                self.assertEqual(self.client.get(reverse("servicios:aprobaciones")).status_code, 200 if supervisa else 403)
                self.assertEqual(self.client.get(reverse("servicios:actividad_nueva")).status_code, 200 if registra else 403)
                self.assertEqual(api.get(reverse("api:actividades_lista")).status_code, 200)
                self.assertEqual(api.get(reverse("api:actividad_detalle", args=[self.actividad_externa.pk])).status_code, 200 if coordinacion else 404)
                self.assertEqual(api.get(reverse("api:carta_detalle", args=[self.carta_externa.pk])).status_code, 200 if coordinacion else 404)
                self.assertEqual(self.client.get(reverse("organizaciones:detalle", args=[self.organizaciones[1].pk])).status_code, 200 if coordinacion else 404)

    def test_ti_y_cuenta_sin_perfil_carecen_de_permisos_municipales(self):
        for usuario, resultado_nginx in ((self.ti, 204), (self.sin_perfil, 401)):
            with self.subTest(resultado_nginx=resultado_nginx):
                self.client.force_login(usuario)
                api = APIClient()
                api.force_authenticate(usuario)
                self.assertEqual(self.client.get(reverse("institucional:verificar")).status_code, resultado_nginx)
                self.assertEqual(self.client.get(reverse("institucional:panel")).status_code, 302)
                self.assertEqual(api.get(reverse("api:usuarios_lista")).status_code, 403)
                self.assertEqual(api.get(reverse("api:actividades_lista")).status_code, 403)
        api = self.ingresar("CDD")
        self.assertEqual(self.client.get(reverse("institucional:verificar")).status_code, 401)
        self.assertEqual(self.client.get(reverse("institucional:usuario_editar", args=[self.ti.pk])).status_code, 404)
        self.assertEqual(api.delete(reverse("api:usuario_detalle", args=[self.ti.pk])).status_code, 404)
        self.assertTrue(get_user_model().objects.filter(pk=self.ti.pk).exists())

    @patch("django.utils.timezone.now", return_value=RELOJ)
    def test_pyg_registra_en_web_y_api_y_otra_persona_aprueba(self, _reloj):
        pyg = self.fichas["PYG"]
        meta = Meta.objects.create(periodo=self.periodo, funcionario=pyg, item=self.item, objetivo=2, ponderador=30)
        api = self.ingresar("PYG")
        url = reverse("servicios:actividad_nueva")
        datos = self.datos_actividad("Registrada en web")
        datos.update({"tareas-TOTAL_FORMS": 1, "tareas-INITIAL_FORMS": 0, "tareas-0-descripcion": "Tarea web sintética"})
        self.assertEqual(self.client.post(url, datos).status_code, 302)
        web = Actividad.objects.get(descripcion="Registrada en web", funcionario=pyg)
        entrada = {**self.datos_actividad("Registrada en API"), "funcionario": self.fichas["APA"].pk,
                   "tareas": [{"descripcion": "Tarea API sintética"}]}
        self.assertEqual(api.post(reverse("api:actividades_lista"), entrada, format="json").status_code, 201)
        por_api = Actividad.objects.get(descripcion="Registrada en API")
        self.assertEqual(por_api.funcionario, pyg)
        self.assertEqual(meta.avance_aprobado, 0)
        self.assertContains(self.client.get(reverse("institucional:mi_panel")), "2 / 7")
        self.assertEqual(self.client.get(reverse("servicios:caso_nuevo")).status_code, 403)
        self.assertEqual(self.client.get(reverse("servicios:compromiso_nuevo")).status_code, 403)
        tarea = web.tareas.get()
        self.assertEqual(api.put(reverse("api:tarea_marcar", args=[web.pk, tarea.pk]), {"realizada": True}, format="json").status_code, 200)
        api_revision = reverse("api:actividad_revision", args=[web.pk])
        web_revision = reverse("servicios:actividad_revisar", args=[web.pk])
        decision = {"decision": "aprobar"}
        self.assertEqual(api.post(api_revision, decision, format="json").status_code, 400)
        self.assertContains(self.client.post(web_revision, decision, follow=True), "debe revisarla otra persona")
        colega = Actividad.objects.create(fecha=HOY, funcionario=self.fichas["COS"], periodo=self.periodo, item=self.item,
                                         descripcion="Actividad de un colega", accion="Trabajo sintético")
        self.assertEqual(self.client.get(reverse("servicios:actividad_editar", args=[colega.pk])).status_code, 403)
        self.assertEqual(api.delete(reverse("api:actividad_detalle", args=[colega.pk])).status_code, 403)
        api = self.ingresar("DEL")
        self.assertEqual(api.post(api_revision, decision, format="json").status_code, 200)
        self.assertEqual(api.post(api_revision, decision, format="json").status_code, 400)
        self.assertEqual(meta.avance_aprobado, 1)
        self.assertEqual(meta.resultado_ponderado, 15)
        api = self.ingresar("CDD")
        self.assertEqual(api.delete(reverse("api:actividad_detalle", args=[web.pk])).status_code, 400)
        self.assertContains(self.client.get(reverse("servicios:actividad_editar", args=[web.pk]), follow=True), "Un registro aprobado")
        web.refresh_from_db()
        self.assertEqual(web.estado, "validada")

    @patch("django.utils.timezone.now", return_value=RELOJ)
    def test_pyg_no_autoriza_evidencia_que_presento(self, _reloj):
        pyg = self.fichas["PYG"]
        self.ingresar("PYG")
        actividad = Actividad.objects.create(fecha=HOY, funcionario=pyg, periodo=self.periodo, item=self.item,
                                            descripcion="Registro con evidencia", accion="Trabajo sintético")
        # El nombre de archivo sintético basta para verificar la transición de revisión.
        evidencia = Evidencia.objects.create(actividad=actividad, autor=pyg.usuario, texto_tarea="Tarea sintética",
                                             archivo="evidencias/roles-ficticia.png")
        url = reverse("servicios:evidencia_revisar", args=[evidencia.pk])
        self.assertContains(self.client.post(url, {"decision": "aprobar"}, follow=True), "debe revisarla otra persona")
        evidencia.refresh_from_db()
        self.assertEqual(evidencia.estado, "pendiente")
        self.ingresar("DEL")
        self.assertContains(self.client.post(url, {"decision": "aprobar"}, follow=True), "Evidencia aprobada")
        evidencia.refresh_from_db()
        actividad.refresh_from_db()
        self.assertEqual(evidencia.estado, "aprobada")
        self.assertEqual(actividad.estado, "pendiente")

    def test_delegado_reasigna_abierto_en_ambito_y_deja_auditoria(self):
        compromiso = self.compromiso
        url = reverse("servicios:compromiso_reasignar", args=[compromiso.pk])
        for cargo in ("PYG", "APA", "COS", "CDD"):
            self.ingresar(cargo)
            self.assertEqual(self.client.post(url, {"responsable": self.fichas["COS"].pk, "motivo": "Prueba"}).status_code, 403)
        self.ingresar("DEL")
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.post(url, {"responsable": self.externo.pk, "motivo": "Cambio externo"}).status_code, 200)
        compromiso.refresh_from_db()
        self.assertEqual(compromiso.responsable, self.fichas["APA"])
        respuesta = self.client.post(url, {"responsable": self.fichas["COS"].pk, "motivo": "Continuidad operativa"}, follow=True)
        self.assertContains(respuesta, "Continuidad operativa")
        compromiso.refresh_from_db()
        evento = Auditoria.objects.get(accion="reasignar_compromiso", identificador=str(compromiso.pk))
        self.assertEqual(evento.valor_anterior["responsable"], self.fichas["APA"].pk)
        self.assertEqual(evento.valor_nuevo["responsable"], self.fichas["COS"].pk)
        self.assertEqual(evento.usuario, self.fichas["DEL"].usuario)
        self.assertEqual(compromiso.responsable, self.fichas["COS"])
        self.assertEqual(compromiso.estado, "ingresado")
        Compromiso.objects.filter(pk=compromiso.pk).update(estado="realizado")
        self.assertEqual(self.client.post(url, {"responsable": self.fichas["APA"].pk, "motivo": "Cerrado"}).status_code, 403)
        externo = Compromiso.objects.create(
            responsable=self.externo, delegacion=self.delegaciones[1], territorio_catalogo=self.delegaciones[1].territorio,
            solicitante="Externo sintético", descripcion="Compromiso externo", origen="Prueba", fecha_comprometida=HOY,
        )
        self.assertEqual(self.client.get(reverse("servicios:compromiso_reasignar", args=[externo.pk])).status_code, 404)

    def test_organizaciones_y_oficina_impiden_referencia_a_otro_territorio(self):
        api = self.ingresar("DEL")
        local, externa = self.organizaciones
        self.assertContains(self.client.get(reverse("organizaciones:listado")), local.nombre)
        self.assertNotContains(self.client.get(reverse("organizaciones:listado")), externa.nombre)
        for accion in ("editar", "verificar", "gobernanza"):
            self.assertEqual(self.client.post(reverse(f"organizaciones:{accion}", args=[externa.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("oficina:carta_detalle", args=[self.carta_externa.pk])).status_code, 404)
        datos = {"remitente": "Remitente sintético", "asunto": "Oficina sintética", "organizacion": externa.pk}
        url = reverse("api:cartas_lista")
        respuesta = api.post(url, datos, format="json")
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn("organizacion", str(respuesta.data))
        datos["organizacion"] = local.pk
        self.assertEqual(api.post(url, datos, format="json").status_code, 201)
        self.ingresar("CDD")
        self.assertContains(self.client.get(reverse("organizaciones:listado")), externa.nombre)

    @patch("django.utils.timezone.now", return_value=RELOJ)
    def test_casos_y_gestiones_solo_se_modifican_por_su_titular_o_coordinacion(self, _reloj):
        datos = {
            "identificacion": "CASO-PERFILES", "nombre": "Caso sintético",
            "solicitante": "Organización sintética", "delegacion": self.delegaciones[0].pk,
            "fecha_ingreso": HOY.isoformat(), "devoluciones_informe": 0,
        }
        self.ingresar("SOC")
        respuesta = self.client.post(reverse("servicios:caso_nuevo"), datos)
        self.assertEqual(respuesta.status_code, 302, respuesta.context["form"].errors if respuesta.status_code == 200 else "")
        caso = Caso.objects.get(identificacion=datos["identificacion"])
        self.assertEqual(caso.titular, self.fichas["SOC"])
        url_nueva_gestion = reverse("servicios:gestion_nueva", args=[caso.pk])
        gestion = {"numero": 1, "fecha": HOY.isoformat(), "descripcion": "Gestión sintética"}
        self.assertEqual(self.client.post(url_nueva_gestion, gestion).status_code, 302)
        pk_gestion = Gestion.objects.get(caso=caso).pk
        url_editar = reverse("servicios:caso_editar", args=[caso.pk])
        url_editar_gestion = reverse("servicios:gestion_editar", args=[caso.pk, pk_gestion])
        self.assertEqual(self.client.get(url_editar).status_code, 200)
        self.assertEqual(self.client.get(url_editar_gestion).status_code, 200)

        self.ingresar("COS")
        self.assertEqual(self.client.get(reverse("servicios:caso_detalle", args=[caso.pk])).status_code, 200)
        for url in (url_editar, url_nueva_gestion, url_editar_gestion,
                    reverse("servicios:caso_desactivar", args=[caso.pk]),
                    reverse("servicios:gestion_desactivar", args=[caso.pk, pk_gestion])):
            self.assertEqual(self.client.post(url, datos).status_code, 403)
        Caso.objects.filter(pk=caso.pk).update(titular=None)
        self.ingresar("SOC")
        self.assertEqual(self.client.get(url_editar).status_code, 403)
        self.ingresar("CDD")
        self.assertEqual(self.client.get(url_editar).status_code, 200)
        self.assertEqual(self.client.get(url_editar_gestion).status_code, 200)

    def test_ponderador_y_objetivo_conservan_version_y_trimestre_cerrado_es_de_lectura(self):
        self.ingresar("CDD")
        url = reverse("institucional:trimestre_metas", args=[self.periodo.pk])
        datos = {"funcionario": self.fichas["PYG"].pk, "item": self.item.pk, "objetivo": "10", "ponderador": "15"}
        self.assertEqual(self.client.post(url, datos).status_code, 302)
        self.assertEqual(self.client.post(url, {**datos, "objetivo": "11", "ponderador": "30"}).status_code, 302)
        meta = Meta.objects.get(periodo=self.periodo, funcionario=self.fichas["PYG"])
        self.assertEqual(list(meta.versiones.values_list("version", "objetivo", "ponderador")), [
            (1, Decimal("10"), Decimal("15")), (2, Decimal("11"), Decimal("30")),
        ])
        self.periodo.estado = "cerrado"
        self.periodo.save(update_fields=["estado"])
        self.assertContains(self.client.post(url, datos), "Trimestre cerrado. Las metas están disponibles para consulta.")
        self.assertEqual(meta.versiones.count(), 2)
