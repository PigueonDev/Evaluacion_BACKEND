"""Ensayo de migración de etapa 2 sin utilizar la base configurada para la aplicación."""

from datetime import date

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase

from laserena.rut import digito_verificador


class MigracionesEtapaDosTest(TransactionTestCase):
    def test_prevalidacion_vinculos_y_reversion(self):
        executor = MigrationExecutor(connection)
        nuevas = executor.loader.graph.leaf_nodes()
        anteriores = [
            (app, nombre) for app, nombre in nuevas if app not in {"institucional", "organizaciones", "servicios"}
        ] + [
            ("institucional", "0012_semilla_territorios"),
            ("organizaciones", "0003_territorio_catalogo"),
            ("servicios", "0012_meta_objetivo_base_ausencia_and_more"),
        ]
        self.addCleanup(lambda: MigrationExecutor(connection).migrate(nuevas))
        executor.migrate(anteriores)
        apps = executor.loader.project_state(anteriores).apps
        zona = apps.get_model("institucional", "Territorio").objects.get(codigo="CENTRO")
        delegacion = apps.get_model("institucional", "Delegacion").objects.create(
            nombre="QA", slug="qa-historica", territorio="Centro",
        )
        cargo = apps.get_model("institucional", "Cargo").objects.create(nombre="Cargo histórico QA")
        funcionario = apps.get_model("institucional", "Funcionario").objects.create(
            identificador="QA-F", nombre_completo="Ficha sintética QA", cargo=cargo, delegacion=delegacion,
        )
        compromiso = apps.get_model("servicios", "Compromiso").objects.create(
            territorio="Sector histórico QA", delegacion=delegacion, responsable=funcionario,
            solicitante="Caso QA", origen="Fixture", descripcion="QA", fecha_comprometida=date(2026, 6, 19),
        )
        organizacion = apps.get_model("organizaciones", "OrganizacionComunitaria").objects.create(
            nombre="Club histórico sintético", territorio=zona, socios_activos=7, registro_directiva=25,
        )
        vecinos = apps.get_model("institucional", "Vecino").objects
        cuerpo = "99999999"
        digito = digito_verificador(cuerpo)
        principal = vecinos.create(delegacion=delegacion, nombre="Ficha A QA", rut=f"99.999.999-{digito}")
        duplicado = vecinos.create(delegacion=delegacion, nombre="Ficha B QA", rut=f"{cuerpo}-{digito}")
        vecinos.create(delegacion=delegacion, nombre="Sin dato QA", rut="")
        with self.assertRaisesMessage(RuntimeError, "1 grupos duplicados por delegación"):
            MigrationExecutor(connection).migrate(nuevas)
        self.assertTrue(vecinos.filter(pk=duplicado.pk).exists())
        duplicado.delete()
        apps = MigrationExecutor(connection).migrate(nuevas).apps
        self.assertEqual(apps.get_model("institucional", "Vecino").objects.get(pk=principal.pk).rut, f"{cuerpo}-{digito}")
        self.assertEqual(apps.get_model("institucional", "Vecino").objects.filter(rut__isnull=True).count(), 1)
        self.assertEqual(apps.get_model("institucional", "Delegacion").objects.get(pk=delegacion.pk).territorio_id, zona.pk)
        migrado = apps.get_model("servicios", "Compromiso").objects.get(pk=compromiso.pk)
        self.assertEqual(migrado.territorio_catalogo.nombre, "Sector histórico QA")
        directiva = apps.get_model("organizaciones", "Directiva").objects.get(organizacion_id=organizacion.pk)
        self.assertEqual((directiva.numero_registro, directiva.fecha_inicio, directiva.fecha_termino), (25, None, None))
        self.assertFalse(apps.get_model("organizaciones", "Integrante").objects.exists())

        executor = MigrationExecutor(connection)
        executor.migrate(anteriores)
        apps = executor.loader.project_state(anteriores).apps
        self.assertEqual(apps.get_model("servicios", "Compromiso").objects.get(pk=compromiso.pk).territorio, "Sector histórico QA")
        ficha = apps.get_model("organizaciones", "OrganizacionComunitaria").objects.get(pk=organizacion.pk)
        self.assertEqual((ficha.socios_activos, ficha.registro_directiva), (7, 25))
        self.assertEqual(apps.get_model("institucional", "Vecino").objects.filter(rut="").count(), 1)
        MigrationExecutor(connection).migrate(nuevas)
