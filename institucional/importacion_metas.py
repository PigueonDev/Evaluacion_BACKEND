"""Alta masiva y atómica de metas personales con revisión previa."""
import csv
import io
from secrets import token_urlsafe

from django import forms
from django.contrib import messages
from django.core import signing
from django.db import IntegrityError, OperationalError, transaction
from django.http import HttpResponseBadRequest
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from laserena.permisos import solo_administrador
from oficina.models import Ausencia
from servicios.models import Auditoria, ItemMedicion, Meta, Periodo

from .models import Funcionario

COLUMNAS = ("funcionario", "item", "objetivo", "ponderador")
MAX_FILAS = 100
MAX_BYTES = 16 * 1024
SELLO = "sgr.importar-metas.v1"


class CargaForm(forms.Form):
    periodo = forms.ModelChoiceField(label="Trimestre abierto", queryset=Periodo.objects.filter(estado="abierto"),
                                     widget=forms.Select(attrs={"class": "form-select"}))
    archivo = forms.FileField(label="Archivo CSV UTF-8", widget=forms.FileInput(attrs={"class": "form-control", "accept": ".csv"}))

    def clean_archivo(self):
        archivo = self.cleaned_data["archivo"]
        if archivo.size > MAX_BYTES:
            raise forms.ValidationError("El archivo supera 16 KiB.")
        try:
            texto = archivo.read().decode("utf-8-sig")
            lector = csv.DictReader(io.StringIO(texto, newline=""), strict=True)
            if not lector.fieldnames or tuple(lector.fieldnames) != COLUMNAS:
                raise forms.ValidationError("Las columnas deben ser funcionario,item,objetivo,ponderador.")
            filas = []
            for fila in lector:
                if None in fila or any(valor is None for valor in fila.values()):
                    raise forms.ValidationError(f"Línea {lector.line_num}: número de columnas incorrecto.")
                if len(filas) >= MAX_FILAS:
                    raise forms.ValidationError("Se permiten hasta 100 filas por lote.")
                filas.append([lector.line_num, *(fila[c].strip() for c in COLUMNAS)])
        except (UnicodeError, csv.Error) as error:
            raise forms.ValidationError("El archivo debe ser un CSV UTF-8 bien formado.") from error
        if not filas:
            raise forms.ValidationError("El archivo no contiene filas.")
        return filas


class FilaForm(forms.Form):
    funcionario = forms.CharField(max_length=30)
    item = forms.CharField(max_length=30)
    objetivo = forms.DecimalField(min_value=0.01, max_digits=10, decimal_places=2)
    ponderador = forms.DecimalField(min_value=0, max_value=100, max_digits=5, decimal_places=2)


def validar_lote(filas, periodo, bloquear=False):
    funcionarios = Funcionario.objects.filter(activo=True, identificador__in={f[1] for f in filas}).select_related("cargo")
    if bloquear:
        # El ajuste de ausencias registra primero el bloqueo del funcionario.
        funcionarios = funcionarios.order_by("pk").select_for_update()
    fichas = {f.identificador: f for f in funcionarios}
    if bloquear:
        periodo = Periodo.objects.select_for_update().get(pk=periodo.pk)
    items = ItemMedicion.objects.filter(activo=True, codigo__in={f[2] for f in filas})
    catalogo = {item.codigo: item for item in items}
    ids = [f.pk for f in fichas.values()]
    existentes = set(Meta.objects.filter(periodo=periodo, funcionario_id__in=ids).values_list("funcionario_id", "item_id"))
    ausentes = set(Ausencia.objects.filter(periodo=periodo, funcionario_id__in=ids, estado="vigente").values_list("funcionario_id", flat=True))
    revisadas, metas, vistas = [], [], set()
    for linea, identificador, codigo, objetivo, peso in filas:
        form = FilaForm(dict(funcionario=identificador, item=codigo, objetivo=objetivo, ponderador=peso))
        form.is_valid()
        errores = [f"{campo}: {mensaje}" for campo, mensajes_campo in form.errors.items() for mensaje in mensajes_campo]
        funcionario, item = fichas.get(identificador), catalogo.get(codigo)
        if not funcionario:
            errores.append("Funcionario activo desconocido.")
        elif funcionario.cargo.nombre.casefold() == "delegado":
            errores.append("El cargo Delegado no recibe metas personales puntuables.")
        elif funcionario.pk in ausentes:
            errores.append("El funcionario tiene una ausencia vigente. Revisa el objetivo ajustado en el mantenedor.")
        if not item or item.tipo_medicion == "sin_puntaje":
            errores.append("Ítem desconocido, inactivo o sin puntaje.")
        clave = (identificador, codigo)
        if clave in vistas:
            errores.append("Duplicado en el archivo.")
        vistas.add(clave)
        if funcionario and item and (funcionario.pk, item.pk) in existentes:
            errores.append("La meta ya existe en el trimestre.")
        if periodo.estado != "abierto":
            errores.append("El trimestre ya no está abierto.")
        revisadas.append(dict(linea=linea, funcionario=identificador, item=codigo, objetivo=objetivo, peso=peso, errores=errores))
        if not errores:
            metas.append(Meta(periodo=periodo, funcionario=funcionario, item=item,
                              objetivo=form.cleaned_data["objetivo"], ponderador=form.cleaned_data["ponderador"]))
    return revisadas, metas


@solo_administrador
@never_cache
@require_http_methods(["GET", "POST"])
def importar(request):
    form = CargaForm()
    if request.method == "GET":
        return render(request, "institucional/importar_metas.html", {"form": form})
    if request.POST.get("accion") == "confirmar":
        # La sesión guarda el lote en el servidor. Solo la referencia firmada viaja al navegador.
        try:
            sello = signing.loads(request.POST.get("lote", ""), salt=SELLO, max_age=1800)
        except signing.BadSignature:
            return HttpResponseBadRequest("La vista previa expiró. Carga el archivo nuevamente.")
        lote = request.session.get(SELLO)
        if not lote or lote["sello"] != sello or sello["usuario"] != request.user.pk:
            return HttpResponseBadRequest("La vista previa ya no está disponible para esta sesión.")
        periodo = Periodo.objects.filter(pk=lote["periodo"]).first()
        if periodo is None:
            return HttpResponseBadRequest("El trimestre ya no está disponible.")
        try:
            with transaction.atomic():
                revisadas, metas = validar_lote(lote["filas"], periodo, bloquear=True)
                if len(revisadas) == len(metas):
                    for meta in metas:
                        meta.save()
                    Auditoria.objects.create(usuario=request.user, accion="importar_metas_personales",
                                             entidad="Periodo", identificador=str(periodo.pk),
                                             valor_nuevo={"cantidad": len(metas)})
                    request.session.pop(SELLO, None)
                    messages.success(request, f"Se incorporaron {len(metas)} metas personales.")
                    return redirect("institucional:trimestre_metas", pk=periodo.pk)
        except (IntegrityError, OperationalError):
            return HttpResponseBadRequest("El lote no se guardó. Repite la vista previa para comprobar los datos actuales.")
        return render(request, "institucional/importar_metas.html",
                      {"form": form, "periodo": periodo, "filas": revisadas}, status=400)
    form = CargaForm(request.POST, request.FILES)
    if not form.is_valid():
        return render(request, "institucional/importar_metas.html", {"form": form}, status=400)
    periodo, filas = form.cleaned_data["periodo"], form.cleaned_data["archivo"]
    revisadas, metas = validar_lote(filas, periodo)
    token = None
    if len(revisadas) == len(metas):
        sello = {"usuario": request.user.pk, "nonce": token_urlsafe(24)}
        token = signing.dumps(sello, salt=SELLO)
        request.session[SELLO] = {"sello": sello, "periodo": periodo.pk, "filas": filas}
    else:
        request.session.pop(SELLO, None)
    return render(request, "institucional/importar_metas.html",
                  {"form": form, "periodo": periodo, "filas": revisadas, "lote": token})
