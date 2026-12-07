from importlib import import_module

from django.db import migrations, models
import django.db.models.deletion


territorios = import_module("institucional.migrations.0013_territorios_y_rut")


def vincular(apps, schema_editor):
    territorios.vincular_texto(apps, schema_editor, "servicios", "Compromiso")


def recuperar(apps, schema_editor):
    territorios.recuperar_texto(apps, schema_editor, "servicios", "Compromiso")


class Migration(migrations.Migration):
    dependencies = [
        ("institucional", "0013_territorios_y_rut"),
        ("servicios", "0012_meta_objetivo_base_ausencia_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="compromiso", name="territorio_catalogo",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, to="institucional.territorio"),
        ),
        # Al revertir, vuelve primero como nullable para reconstruir los valores.
        migrations.AlterField(
            model_name="compromiso", name="territorio", field=models.CharField(max_length=160, null=True),
        ),
        migrations.RunPython(vincular, recuperar),
        migrations.RemoveField(model_name="compromiso", name="territorio"),
        migrations.AlterField(
            model_name="compromiso", name="territorio_catalogo",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT, related_name="compromisos", to="institucional.territorio", verbose_name="territorio",
            ),
        ),
    ]
