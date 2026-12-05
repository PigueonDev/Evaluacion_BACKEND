from django.db import migrations, models
import django.db.models.deletion

import organizaciones.models


def vincular_territorios(apps, schema_editor):
    alias = schema_editor.connection.alias
    organizaciones = apps.get_model("organizaciones", "OrganizacionComunitaria").objects.using(alias)
    territorios = apps.get_model("institucional", "Territorio").objects.using(alias)
    codigos = organizaciones.order_by().values_list("territorio", flat=True).distinct()
    for original in list(codigos):
        codigo = original or "SIN TERRITORIO"
        territorio = territorios.filter(codigo=codigo).first()
        if territorio is None:
            nombre = f"Territorio histórico ({codigo})"
            while territorios.filter(nombre=nombre).exists():
                nombre += "*"
            territorio = territorios.create(codigo=codigo, nombre=nombre, activo=False)
        organizaciones.filter(territorio=original).update(territorio_catalogo_id=territorio.pk)


def recuperar_codigos(apps, schema_editor):
    alias = schema_editor.connection.alias
    organizaciones = apps.get_model("organizaciones", "OrganizacionComunitaria").objects.using(alias)
    territorios = apps.get_model("institucional", "Territorio").objects.using(alias)
    for pk, codigo in territorios.values_list("pk", "codigo").iterator():
        organizaciones.filter(territorio_catalogo_id=pk).update(territorio=codigo)


class Migration(migrations.Migration):
    dependencies = [
        ("institucional", "0012_semilla_territorios"),
        ("organizaciones", "0002_alcance_actividad_1"),
    ]

    operations = [
        migrations.AddField(
            model_name="organizacioncomunitaria",
            name="territorio_catalogo",
            field=models.ForeignKey(
                null=True, on_delete=django.db.models.deletion.PROTECT,
                to="institucional.territorio",
            ),
        ),
        migrations.RunPython(vincular_territorios, recuperar_codigos),
        migrations.RemoveField(model_name="organizacioncomunitaria", name="territorio"),
        migrations.RenameField(
            model_name="organizacioncomunitaria", old_name="territorio_catalogo", new_name="territorio",
        ),
        migrations.AlterField(
            model_name="organizacioncomunitaria", name="territorio",
            field=models.ForeignKey(
                default=organizaciones.models.territorio_por_defecto,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="organizaciones", to="institucional.territorio",
                verbose_name="territorio o delegación",
            ),
        ),
    ]
