from datetime import date
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from institucional.models import Cargo, Delegacion, Funcionario, Territorio
from laserena.permisos import GRUPO_ADMINISTRADOR, GRUPO_ADMINISTRATIVO, asignar_grupo

from .forms import ActividadForm
from .management.commands.cargar_datos_demo import _tubo_demo
from .models import Actividad, Compromiso, ItemMedicion, Meta, Periodo

HOY = date(2026, 12, 7)
FECHA = date(2026, 12, 15)


@patch("django.utils.timezone.localdate", return_value=HOY)
class SelectorTuboTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.territorio = Territorio.desde_texto("Territorio Sintético")
        cls.centro = Delegacion.objects.create(nombre="Centro QA", slug="centro-qa", territorio=cls.territorio)
        cls.norte = Delegacion.objects.create(nombre="Norte QA", slug="norte-qa", territorio=cls.territorio)
        cls.cargo = Cargo.objects.create(nombre="Cargo sintético")
        cls.usuario = get_user_model().objects.create_user(username="funcionario-qa")
        asignar_grupo(cls.usuario, GRUPO_ADMINISTRATIVO)
        cls.funcionario = Funcionario.objects.create(usuario=cls.usuario, nombre_completo="Funcionario QA",
            identificador="QA", cargo=cls.cargo, delegacion=cls.centro)
        cls.colega = Funcionario.objects.create(nombre_completo="Colega QA", identificador="QA-2",
                                              cargo=cls.cargo, delegacion=cls.centro)
        cls.ajeno = Funcionario.objects.create(nombre_completo="Norte QA", identificador="QA-Norte",
                                              cargo=cls.cargo, delegacion=cls.norte)
        cls.periodo = Periodo.objects.create(nombre="Período QA", fecha_inicio=HOY, fecha_termino=date(2026, 12, 31))
        cls.item = ItemMedicion.objects.create(codigo="QA", nombre="Ítem QA")

    def compromiso(self, **cambios):
        campos = {"delegacion": self.centro, "responsable": self.funcionario, "territorio_catalogo": self.territorio,
                  "solicitante": "Junta sintética", "origen": "QA", "descripcion": "Luminaria sintética",
                  "fecha_solicitud": HOY, "fecha_comprometida": FECHA}
        return Compromiso.objects.create(**(campos | cambios))

    def opciones(self, respuesta):
        self.assertEqual(respuesta.status_code, 200)
        return dict(respuesta.context["form"].fields["compromiso"].choices)

    def test_selector_agrupa_por_solicitante_y_fecha_dentro_de_la_delegacion(self, _hoy):
        self.compromiso(estado="realizado")
        self.compromiso(activo=False)
        primero = self.compromiso()
        self.compromiso(solicitante="junta   SINTÉTICA", descripcion="Trabajo diferente")
        siguiente = self.compromiso(fecha_comprometida=date(2026, 12, 16))
        ajeno = self.compromiso(delegacion=self.norte, responsable=self.ajeno)
        self.compromiso(solicitante="Junta ya cerrada", estado="realizado")
        self.client.force_login(self.usuario)
        url = reverse("servicios:actividad_nueva")
        respuesta = self.client.get(url)
        self.assertEqual(set(self.opciones(respuesta)), {"", primero.pk, siguiente.pk})
        self.assertContains(respuesta, f">Junta sintética - {FECHA}</option>", count=1)
        self.assertNotContains(respuesta, "Junta ya cerrada")

        admin = get_user_model().objects.create_user(username="admin-qa")
        asignar_grupo(admin, GRUPO_ADMINISTRADOR)
        self.client.force_login(admin)
        opciones = self.opciones(self.client.get(url))
        self.assertEqual(set(opciones), {"", primero.pk, siguiente.pk, ajeno.pk})
        self.assertIn("Centro QA", opciones[primero.pk])
        self.assertIn("Norte QA", opciones[ajeno.pk])

    def test_selector_conserva_vinculo_historico_al_editar(self, _hoy):
        vigente = self.compromiso()
        cerrado = self.compromiso(estado="realizado")
        actividad = Actividad.objects.create(funcionario=self.funcionario, item=self.item, periodo=self.periodo,
                                            fecha=HOY, compromiso=cerrado)
        form = ActividadForm(instance=actividad, funcionario=self.funcionario)
        opciones = dict(form.fields["compromiso"].choices)
        self.assertIn("Vínculo actual", opciones[cerrado.pk])
        self.assertNotIn(vigente.pk, opciones)
        form.fields["compromiso"].clean(cerrado.pk)
        actividad.descripcion = "Actividad sintética"
        actividad.accion = "Acción sintética"
        actividad.full_clean()

    def test_impide_vincular_cerrados_o_inactivos_en_web_y_api(self, _hoy):
        cerrado = self.compromiso(estado="realizado")
        inactivo = self.compromiso(activo=False)
        form = ActividadForm(funcionario=self.funcionario)
        api = APIClient()
        api.force_authenticate(self.usuario)
        for compromiso in (cerrado, inactivo):
            with self.subTest(compromiso=compromiso.pk), self.assertRaises(ValidationError):
                form.fields["compromiso"].clean(compromiso.pk)
            respuesta = api.post(reverse("api:actividades_lista"), {
                "fecha": HOY.isoformat(), "periodo": self.periodo.pk, "item": self.item.pk,
                "descripcion": "Actividad sintética", "accion": "Prueba de alcance",
                "compromiso": compromiso.pk, "tareas": [{"descripcion": "Preparación QA"}],
            }, format="json")
            self.assertEqual(respuesta.status_code, 400)
            self.assertIn("compromiso", str(respuesta.data))
        self.assertFalse(Actividad.objects.exists())

    def test_valida_copia_exacta_sin_prohibir_trabajos_distintos(self, _hoy):
        primero = self.compromiso()
        url = reverse("servicios:compromiso_nuevo")
        self.client.force_login(self.usuario)
        datos = {
            "delegacion": self.centro.pk, "responsable": self.funcionario.pk, "territorio": self.territorio.nombre,
            "solicitante": primero.solicitante, "origen": primero.origen, "descripcion": primero.descripcion,
            "fecha_solicitud": HOY.isoformat(), "fecha_comprometida": FECHA.isoformat(),
        }
        repetido = self.client.post(url, datos)
        self.assertContains(repetido, "Ya existe un compromiso abierto")
        self.assertEqual(Compromiso.objects.count(), 1)
        distinto = self.client.post(url, datos | {"descripcion": "Poda sintética"})
        self.assertEqual(distinto.status_code, 302)
        colega = self.client.post(url, datos | {"responsable": self.colega.pk})
        self.assertEqual(colega.status_code, 302)
        self.assertEqual(Compromiso.objects.count(), 3)
        primero.validar_solicitud_abierta_unica()

    def test_demo_reproduce_filas_con_misma_etiqueta_para_distintos_responsables(self, _hoy):
        tubo = ItemMedicion.objects.create(codigo="TUB", nombre="Tubo", tipo_medicion="tasa_tubo")
        Meta.objects.create(periodo=self.periodo, item=tubo, cargo=self.cargo, objetivo=80, ponderador=20)
        for funcionario in (self.funcionario, self.colega):
            _tubo_demo(funcionario, self.periodo, HOY, 0)
        abiertos = Compromiso.objects.abiertos()
        self.assertEqual(abiertos.count(), 10)
        self.assertEqual(abiertos.values("responsable_id").distinct().order_by().count(), 2)
        self.assertEqual(len({str(compromiso) for compromiso in abiertos}), 5)
        self.client.force_login(self.usuario)
        self.assertEqual(len(self.opciones(self.client.get(reverse("servicios:actividad_nueva")))) - 1, 5)
