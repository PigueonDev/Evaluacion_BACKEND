from hashlib import sha256

from django.core.exceptions import ValidationError
from django.db import migrations, models
import django.db.models.deletion


def vincular_texto(apps, schema_editor, app, modelo):
    alias = schema_editor.connection.alias
    registros = apps.get_model(app, modelo).objects.using(alias)
    territorios = apps.get_model("institucional", "Territorio").objects.using(alias)
    for valor in list(registros.order_by().values_list("territorio", flat=True).distinct()):
        nombre = " ".join(valor.split()) or "Sin territorio"
        territorio = territorios.filter(nombre__iexact=nombre).order_by("pk").first()
        if territorio is None:
            territorio = territorios.filter(codigo__iexact=nombre).order_by("pk").first()
        if territorio is None:
            codigo = "SECTOR-" + sha256(nombre.casefold().encode()).hexdigest()[:30].upper()
            territorio, _ = territorios.get_or_create(codigo=codigo, defaults={"nombre": nombre, "activo": False})
        registros.filter(territorio=valor).update(territorio_catalogo_id=territorio.pk)


def recuperar_texto(apps, schema_editor, app, modelo):
    alias = schema_editor.connection.alias
    registros = apps.get_model(app, modelo).objects.using(alias)
    territorios = apps.get_model("institucional", "Territorio").objects.using(alias)
    largo = registros.model._meta.get_field("territorio").max_length
    for pk, nombre in territorios.values_list("pk", "nombre").iterator():
        registros.filter(territorio_catalogo_id=pk).update(territorio=nombre[:largo])


def vincular_delegaciones(apps, schema_editor):
    vincular_texto(apps, schema_editor, "institucional", "Delegacion")


def recuperar_delegaciones(apps, schema_editor):
    recuperar_texto(apps, schema_editor, "institucional", "Delegacion")


def valores_rut(apps, schema_editor):
    from laserena.rut import normalizar_rut

    vecinos = apps.get_model("institucional", "Vecino").objects.using(schema_editor.connection.alias)
    for pk, delegacion, rut in vecinos.values_list("pk", "delegacion_id", "rut").iterator():
        if not (rut or "").strip():
            yield pk, delegacion, rut, None, False
            continue
        try:
            canonico = normalizar_rut(rut)
        except ValidationError:
            yield pk, delegacion, rut, rut, True
        else:
            yield pk, delegacion, rut, canonico, False


def validar_rut(apps, schema_editor):
    vistos, duplicados = set(), set()
    invalidos = 0
    for _, delegacion, _, canonico, invalido in valores_rut(apps, schema_editor):
        invalidos += invalido
        if canonico is not None:
            clave = (delegacion, canonico.casefold())
            if clave in vistos:
                duplicados.add(clave)
            vistos.add(clave)
    if invalidos or duplicados:
        raise RuntimeError(
            f"Conciliar RUT antes de migrar: {invalidos} valores inválidos y {len(duplicados)} grupos duplicados por delegación."
        )


def normalizar_vecinos(apps, schema_editor):
    vecinos = apps.get_model("institucional", "Vecino").objects.using(schema_editor.connection.alias)
    for pk, _, original, canonico, _ in valores_rut(apps, schema_editor):
        if original != canonico:
            vecinos.filter(pk=pk).update(rut=canonico)


def recuperar_vacios(apps, schema_editor):
    apps.get_model("institucional", "Vecino").objects.using(schema_editor.connection.alias).filter(rut__isnull=True).update(rut="")


class Migration(migrations.Migration):
    dependencies = [("institucional", "0012_semilla_territorios")]

    operations = [
        migrations.RunPython(validar_rut, migrations.RunPython.noop),
        migrations.AddField(
            model_name="delegacion", name="territorio_catalogo",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, to="institucional.territorio"),
        ),
        # Al revertir, vuelve primero como nullable para reconstruir los valores.
        migrations.AlterField(
            model_name="delegacion", name="territorio", field=models.CharField(max_length=180, null=True),
        ),
        migrations.RunPython(vincular_delegaciones, recuperar_delegaciones),
        migrations.RemoveField(model_name="delegacion", name="territorio"),
        migrations.RenameField(model_name="delegacion", old_name="territorio_catalogo", new_name="territorio"),
        migrations.AlterField(
            model_name="delegacion", name="territorio",
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="delegaciones", to="institucional.territorio"),
        ),
        migrations.RemoveConstraint(model_name="vecino", name="vecino_rut_unico_por_delegacion"),
        migrations.AlterField(
            model_name="vecino", name="rut",
            field=models.CharField("RUT", max_length=12, blank=True, null=True),
        ),
        migrations.RunPython(normalizar_vecinos, recuperar_vacios),
        migrations.AddConstraint(
            model_name="vecino",
            constraint=models.UniqueConstraint(fields=["delegacion", "rut"], name="vecino_rut_unico_por_delegacion"),
        ),
        migrations.AddConstraint(
            model_name="vecino", constraint=models.CheckConstraint(condition=~models.Q(rut=""), name="vecino_rut_nulo_o_informado"),
        ),
    ]
