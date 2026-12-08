from datetime import timedelta

from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework_simplejwt.tokens import AccessToken

from institucional.models import Funcionario, UnidadMunicipal
from organizaciones.models import OrganizacionComunitaria
from servicios.forms import ActividadForm
from servicios.models import Caso, ItemMedicion, Servicio, SubtipoAtencion, TipoAtencion

from .tests import BaseAPI

RUTA = "/api/catalogos/"


class CatalogosTest(BaseAPI):
    def setUp(self):
        super().setUp()
        self.autenticar(self.administrativo)

    def lista(self, recurso, **filtros):
        respuesta = self.client.get(f"{RUTA}{recurso}/", filtros)
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        self.assertIn("no-store", respuesta["Cache-Control"])
        return respuesta.data

    def test_indice_autenticado_y_tokens_invalidos(self):
        self.assertEqual(len(self.client.get(RUTA).data["catalogos"]), 10)
        self.client.credentials()
        self.assertError(self.client.get(RUTA), 401)
        token = AccessToken.for_user(self.administrativo)
        token.set_exp(lifetime=-timedelta(minutes=2))
        for credencial in ("invalido", str(token)):
            self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {credencial}")
            self.assertError(self.client.get(RUTA), 401)
        self.autenticar(self.administrativo)
        self.administrativo.is_active = False
        self.administrativo.save(update_fields=["is_active"])
        self.assertError(self.client.get(RUTA), 401)

    def test_alcance_funcionarios_territorio_y_datos_minimos(self):
        self.assertEqual([fila["id"] for fila in self.lista("delegaciones")["resultados"]], [self.centro.pk])
        self.assertEqual([fila["id"] for fila in self.lista("territorios")["resultados"]], [self.centro.territorio_id])
        self.funcionario_2.activo = False
        self.funcionario_2.save(update_fields=["activo"])
        fila = self.lista("funcionarios", delegacion=self.centro.pk, cargo=self.cargo.pk)["resultados"]
        self.assertEqual([f["id"] for f in fila], [self.funcionario.pk])
        self.assertEqual(set(fila[0]), {"id", "nombre", "cargo", "delegacion", "activo"})
        for sufijo in (f"funcionarios/?delegacion={self.norte.pk}", f"delegaciones/?territorio={self.norte.territorio_id}"):
            self.assertError(self.client.get(f"{RUTA}{sufijo}"), 404)
        self.autenticar(self.admin)
        self.assertEqual(self.lista("delegaciones")["total"], 2)

    def test_selectores_comparten_funciones_y_validan_filtros(self):
        item = ItemMedicion.objects.create(codigo="QA85-FUN", nombre="Función sintética")
        tubo = ItemMedicion.objects.create(codigo="QA85-TUB", nombre="Tubo sintético", tipo_medicion="tasa_tubo")
        self.cargo.funciones.add(item, tubo)
        unidad = UnidadMunicipal.objects.create(nombre="Área sintética", sigla="QA85")
        servicio = Servicio.objects.create(nombre="Atención sintética", slug="qa85-atencion")
        self.assertEqual(self.lista("cargos", q=self.cargo.nombre)["resultados"][0]["id"], self.cargo.pk)
        self.assertEqual(self.lista("servicios", q=servicio.slug)["resultados"][0]["id"], servicio.pk)
        self.assertEqual(self.lista("unidades-municipales", q="QA85")["resultados"][0]["id"], unidad.pk)
        esperados = ActividadForm(funcionario=self.funcionario).fields["item"].queryset.values_list("pk", flat=True)
        self.assertEqual([f["id"] for f in self.lista("items")["resultados"]], list(esperados))
        self.assertError(self.client.get(f"{RUTA}items/", {"cargo": self.cargo_delegado.pk}), 404)
        self.assertError(self.client.get(f"{RUTA}items/", {"servicio": servicio.pk}), 400)

    def test_subtipo_valido_con_codigo_repetido_en_otro_tipo(self):
        uno = TipoAtencion.objects.create(nombre="Atención Uno QA", codigo="qa85-uno")
        dos = TipoAtencion.objects.create(nombre="Atención Dos QA", codigo="qa85-dos")
        SubtipoAtencion.objects.create(tipo=uno, codigo="qa85-sub", nombre="Subtipo Uno")
        valido = SubtipoAtencion.objects.create(tipo=dos, codigo="qa85-sub", nombre="Subtipo Dos", forma="Entrega")
        self.assertEqual([f["id"] for f in self.lista("subtipos-atencion", tipo=dos.pk)["resultados"]], [valido.pk])
        caso = Caso(tipo_atencion=dos.codigo, sub_atencion=valido.codigo)
        caso.clean()
        self.assertEqual(caso.get_sub_atencion_display(), valido.nombre)
        self.assertEqual(caso.forma, valido.forma)

    def test_organizaciones_por_territorio_sin_domicilio(self):
        propia = OrganizacionComunitaria.objects.create(nombre="Organización sintética", territorio=self.centro.territorio)
        OrganizacionComunitaria.objects.create(nombre="Organización ajena", territorio=self.norte.territorio)
        OrganizacionComunitaria.objects.create(nombre="Organización inactiva", territorio=self.centro.territorio, estado="inactiva")
        resultados = self.lista("organizaciones", delegacion=self.centro.pk, q="Organización")["resultados"]
        self.assertEqual([f["id"] for f in resultados], [propia.pk])
        self.assertEqual(set(resultados[0]), {"id", "nombre", "territorio", "estado"})
        self.assertError(self.client.get(f"{RUTA}organizaciones/", {"territorio": self.norte.territorio_id}), 404)
        self.assertEqual(
            [f["estado"] for f in self.lista("organizaciones", activo="false")["resultados"]],
            ["inactiva"],
        )

    def test_paginacion_y_consultas_constantes(self):
        self.autenticar(self.admin)
        with CaptureQueriesContext(connection) as inicial:
            pagina = self.lista("funcionarios", tamano=1)
        self.assertIsNotNone(pagina["siguiente"])
        Funcionario.objects.bulk_create([
            Funcionario(nombre_completo=f"Ficha sintética {i}", identificador=f"CAT85-{i}", delegacion=self.centro, cargo=self.cargo)
            for i in range(20)
        ])
        with CaptureQueriesContext(connection) as ampliada:
            pagina = self.lista("funcionarios", tamano=20)
        self.assertEqual(len(inicial), len(ampliada))
        self.assertEqual(len(pagina["resultados"]), 20)
        print(f"Catálogo funcionarios, consultas con 4 y 24 filas: {len(inicial)} / {len(ampliada)}")
