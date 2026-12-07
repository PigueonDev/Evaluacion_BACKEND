import io
from datetime import date
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from openpyxl import load_workbook

from institucional.models import Cargo, Delegacion, Funcionario, Territorio
from laserena.permisos import GRUPO_ADMINISTRADOR, GRUPO_ADMINISTRATIVO, GRUPO_SUPERVISOR, asignar_grupo
from servicios.models import Actividad, Auditoria, ItemMedicion, Meta, Periodo

HOY = date(2026, 6, 17)


class ConsolidacionTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cargo = Cargo.objects.create(nombre="Cargo sintético")
        territorio = Territorio.objects.create(codigo="TQA", nombre="Territorio sintético")
        cls.norte = Delegacion.objects.create(nombre="Norte sintética", slug="norte-qa", territorio=territorio)
        cls.sur = Delegacion.objects.create(nombre="Sur sintética", slug="sur-qa", territorio=territorio)
        usuarios = {}
        for nombre, grupo, delegacion in [
            ("coordinacion", GRUPO_ADMINISTRADOR, None), ("delegado", GRUPO_SUPERVISOR, cls.norte),
            ("operador", GRUPO_ADMINISTRATIVO, cls.norte), ("operador-sur", GRUPO_ADMINISTRATIVO, cls.sur),
        ]:
            usuario = get_user_model().objects.create_user(username=nombre)
            asignar_grupo(usuario, grupo)
            usuarios[nombre] = usuario
            if delegacion:
                Funcionario.objects.create(usuario=usuario, identificador=nombre, nombre_completo=f"Persona QA {nombre}",
                                           cargo=cls.cargo, delegacion=delegacion)
        cls.admin, cls.supervisor, cls.operador, cls.otro = (usuarios[x] for x in usuarios)
        cls.ficha = cls.operador.perfil_sgr
        cls.item = ItemMedicion.objects.create(codigo="QA", nombre="Visitas QA")
        cls.extra = ItemMedicion.objects.create(codigo="QA2", nombre="Informe QA")
        cls.periodo = Periodo.objects.create(nombre="Trimestre vigente QA", fecha_inicio=date(2026, 6, 1), fecha_termino=date(2026, 6, 30))
        cls.cerrado = Periodo.objects.create(nombre="Trimestre cerrado QA", fecha_inicio=date(2026, 3, 1), fecha_termino=date(2026, 3, 31), estado="cerrado")
        for periodo in (cls.periodo, cls.cerrado):
            Meta.objects.create(periodo=periodo, item=cls.item, cargo=cls.cargo, objetivo=4, ponderador=100)
        for fecha, periodo, estado in [(HOY, cls.periodo, "pendiente"), (HOY, cls.periodo, "validada"),
                                      (date(2026, 3, 24), cls.cerrado, "validada")]:
            Actividad.objects.create(funcionario=cls.ficha, item=cls.item, periodo=periodo, fecha=fecha, estado=estado,
                                     solicitante="Solicitante ficticio", telefono="000000000", descripcion="Actividad ficticia")
        Actividad.objects.create(funcionario=cls.otro.perfil_sgr, periodo=cls.periodo, item=cls.item, fecha=HOY)

    @patch("django.utils.timezone.localdate", return_value=HOY)
    def test_informe_filtra_compara_y_exporta_sin_contactos(self, _hoy):
        self.client.force_login(self.supervisor)
        datos = {"periodo": self.periodo.pk, "comparar": self.cerrado.pk, "delegacion": self.norte.pk,
                 "cargo": self.cargo.pk, "funcionario": self.ficha.pk}
        url = reverse("servicios:informe")
        respuesta = self.client.get(url, datos)
        fila, = respuesta.context["filas"]
        self.assertEqual((fila["total_informe"], fila["total_anterior"], fila["diferencia"]), (25, 25, 0))
        self.assertNotContains(respuesta, self.otro.perfil_sgr.nombre_completo)
        self.assertNotContains(respuesta, "000000000")
        descargas = lambda formato: reverse("servicios:informe_exportar", args=[formato])
        xlsx = self.client.get(descargas("excel"), datos)
        celdas = list(load_workbook(io.BytesIO(xlsx.content)).active.values)
        indice = next(i for i, fila in enumerate(celdas) if fila[0] == "Trimestre")
        self.assertEqual(celdas[indice + 1][9], 25)
        self.assertEqual(celdas[indice + 1][-1], 0)
        self.assertNotIn("Solicitante ficticio", str(celdas))
        self.assertTrue(self.client.get(descargas("pdf"), datos).content.startswith(b"%PDF"))
        self.assertEqual(self.client.get(descargas("excel"), datos | {"delegacion": self.sur.pk}).status_code, 400)
        self.assertEqual(self.client.get(descargas("excel"), datos | {"funcionario": self.otro.perfil_sgr.pk}).status_code, 400)
        self.client.force_login(self.operador)
        self.assertEqual(self.client.get(url, {"periodo": self.periodo.pk}).context["pagina"].paginator.count, 1)

    @patch("django.utils.timezone.localdate", return_value=HOY)
    def test_exportacion_cierre_y_notificaciones_por_ambito(self, _hoy):
        self.client.force_login(self.supervisor)
        url = reverse("servicios:informe_cierre_exportar", args=["pdf"])
        self.assertTrue(self.client.get(url, {"periodo": self.cerrado.pk}).content.startswith(b"%PDF"))
        self.assertEqual(self.client.get(url, {"periodo": self.periodo.pk}).status_code, 400)
        centro = reverse("servicios:notificaciones")
        respuesta = self.client.get(centro)
        self.assertEqual(respuesta.context["pendientes"], 1)
        self.assertContains(respuesta, "Rojo")
        self.assertNotContains(respuesta, self.otro.perfil_sgr.nombre_completo)
        self.client.force_login(self.operador)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.get(centro).context["pendientes"], 1)

    def cargar(self, texto):
        return self.client.post(reverse("institucional:importar_metas"), {"periodo": self.periodo.pk,
            "archivo": SimpleUploadedFile("metas.csv", ("funcionario,item,objetivo,ponderador\n" + texto).encode())})

    def test_importacion_previsualiza_revalida_audita_y_no_duplica(self):
        self.client.force_login(self.admin)
        url = reverse("institucional:importar_metas")
        respuesta = self.cargar("operador,QA2,2,15\n")
        token = respuesta.context["lote"]
        self.assertFalse(Meta.objects.filter(funcionario=self.ficha).exists())
        datos = {"accion": "confirmar", "lote": token}
        self.assertEqual(self.client.post(url, datos | {"lote": "inválido"}).status_code, 400)
        self.assertEqual(self.client.post(url, datos).status_code, 302)
        self.assertEqual(self.client.post(url, datos).status_code, 400)
        self.assertEqual(Meta.objects.get(funcionario=self.ficha).objetivo, 2)
        self.assertEqual(Auditoria.objects.filter(accion="importar_metas_personales").count(), 1)
        errores = self.cargar("operador,QA2,2,15\noperador,QA2,0,150\n")
        self.assertContains(errores, "Duplicado en el archivo")
        self.assertContains(errores, "La meta ya existe")
        self.assertIsNone(errores.context["lote"])
        cambios = self.cargar("operador,QA,2,20\n")
        datos["lote"] = cambios.context["lote"]
        self.periodo.estado = "cerrado"
        self.periodo.save()
        self.assertContains(self.client.post(url, datos), "El trimestre ya no está abierto", status_code=400)
        self.assertEqual(Meta.objects.filter(funcionario=self.ficha).count(), 1)
        self.client.force_login(self.supervisor)
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_salud_solo_coordinacion_y_no_expone_ruta(self):
        url = reverse("institucional:salud")
        self.client.force_login(self.supervisor)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.admin)
        with TemporaryDirectory() as directorio, self.settings(MEDIA_ROOT=directorio):
            respuesta = self.client.get(url)
            self.assertContains(respuesta, "Disponible", count=2)
            self.assertNotContains(respuesta, directorio)
            self.assertIn("no-store", respuesta.headers["Cache-Control"])
        with self.settings(MEDIA_ROOT="/ruta-sintetica-inexistente"):
            self.assertContains(self.client.get(url), "Requiere revisión", status_code=503)
