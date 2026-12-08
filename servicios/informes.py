"""Informes operativos sobre el mismo motor que alimenta los paneles."""
from django import forms
from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef, Q
from django.http import HttpResponseBadRequest, HttpResponseForbidden
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from api.exportar import exportar, MAXIMO_FILAS
from institucional.models import Cargo, Delegacion, Funcionario
from laserena.permisos import es_administrador, es_supervisor, perfil_funcionario, solo_personal

from .desempeno import DatosDesempeno, periodo_del_panel, resumen_funcionario
from .models import Actividad, Meta, Periodo
from .reglas import inicio_semana, semana_abierta


def colaboradores_visibles(usuario):
    funcionarios = Funcionario.objects.select_related("cargo", "delegacion")
    if es_administrador(usuario):
        return funcionarios
    perfil = perfil_funcionario(usuario)
    if perfil is None or not perfil.activo:
        return funcionarios.none()
    if es_supervisor(usuario):
        return funcionarios.filter(delegacion_id=perfil.delegacion_id)
    return funcionarios.filter(pk=perfil.pk)


def colaboradores_con_historial(funcionarios, periodos):
    historial = {"funcionario_id": OuterRef("pk"), "periodo_id__in": periodos}
    return funcionarios.filter(
        Q(activo=True) | Exists(Actividad.objects.filter(**historial)) | Exists(Meta.objects.filter(**historial))
    )


class FiltrosInforme(forms.Form):
    periodo = forms.ModelChoiceField(label="Trimestre", queryset=Periodo.objects.all())
    comparar = forms.ModelChoiceField(label="Comparar con trimestre anterior", required=False, queryset=Periodo.objects.all())
    delegacion = forms.ModelChoiceField(label="Delegación", required=False, queryset=Delegacion.objects.none())
    cargo = forms.ModelChoiceField(label="Cargo", required=False, queryset=Cargo.objects.none())
    funcionario = forms.ModelChoiceField(label="Funcionario", required=False, queryset=Funcionario.objects.none())

    def __init__(self, *args, funcionarios, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["funcionario"].queryset = funcionarios.order_by("nombre_completo", "pk")
        self.fields["delegacion"].queryset = Delegacion.objects.filter(pk__in=funcionarios.order_by().values("delegacion_id"))
        self.fields["cargo"].queryset = Cargo.objects.filter(pk__in=funcionarios.order_by().values("cargo_id"))
        for campo in self.fields.values():
            campo.widget.attrs["class"] = "form-select"

    def clean(self):
        datos = super().clean()
        periodo, previo = datos.get("periodo"), datos.get("comparar")
        if previo and periodo and previo.fecha_termino >= periodo.fecha_inicio:
            self.add_error("comparar", "Selecciona un trimestre que termine antes del trimestre principal.")
        return datos


def filas_informe(funcionarios, periodo, anterior, hoy):
    corte = min(hoy, periodo.fecha_termino)
    for funcionario in funcionarios:
        fila = resumen_funcionario(funcionario, periodo, corte)
        previo = resumen_funcionario(funcionario, anterior, anterior.fecha_termino) if anterior else None
        fila.update(periodo=periodo.nombre, total_informe=fila["total"] if fila["filas"] else None,
                    anterior=anterior.nombre if anterior else "",
                    total_anterior=previo["total"] if previo and previo["filas"] else None)
        actual, previo = fila["total_informe"], fila["total_anterior"]
        fila["diferencia"] = actual - previo if actual is not None and previo is not None else None
        yield fila


@solo_personal
@never_cache
@require_safe
def informe(request, formato=None, cierre=False):
    if cierre and (not (es_administrador(request.user) or es_supervisor(request.user))):
        return HttpResponseForbidden()
    hoy = timezone.localdate()
    visibles = colaboradores_visibles(request.user)
    if not es_administrador(request.user) and not visibles.exists():
        return HttpResponseForbidden()
    periodo = Periodo.objects.filter(estado="cerrado", fecha_termino__lt=hoy).first() if cierre else (
        periodo_del_panel(hoy) or Periodo.objects.first()
    )
    datos = request.GET or ({"periodo": periodo.pk} if periodo else None)
    form = FiltrosInforme(datos, funcionarios=visibles)
    if cierre:
        form.fields["periodo"].queryset = Periodo.objects.filter(estado="cerrado", fecha_termino__lt=hoy)
    contexto = {"form": form, "cierre": cierre}
    if form.is_valid():
        filtros = form.cleaned_data
        periodo = filtros["periodo"]
        anterior = filtros["comparar"]
        # Incluir fichas inactivas con datos del trimestre para conservar su visibilidad histórica.
        periodos_informe = [p.pk for p in (periodo, anterior) if p]
        visibles = colaboradores_con_historial(visibles, periodos_informe).order_by("nombre_completo", "pk")
        for campo in ("delegacion", "cargo", "funcionario"):
            if filtros[campo]:
                visibles = visibles.filter(**{"pk" if campo == "funcionario" else campo: filtros[campo].pk})
        if formato:
            if visibles.count() > MAXIMO_FILAS:
                return HttpResponseBadRequest("El informe excede el límite. Filtra por delegación o cargo.")
            filas = list(filas_informe(visibles.iterator(chunk_size=100), periodo, anterior, hoy))
            recurso = "cierre_trimestral" if cierre else "desempeno"
            return exportar(recurso, formato, filas, request.user, completo=True, detalle=(
                f"{periodo.nombre} · {periodo.get_estado_display()} · Corte {min(hoy, periodo.fecha_termino):%d/%m/%Y}"
            ))
        pagina = Paginator(visibles, 25).get_page(request.GET.get("pagina"))
        parametros = request.GET.copy()
        parametros.pop("pagina", None)
        parametros["periodo"] = periodo.pk
        contexto.update(periodo=periodo, anterior=anterior, pagina=pagina,
                        filas=list(filas_informe(pagina.object_list, periodo, anterior, hoy)), parametros=parametros.urlencode())
    elif formato:
        return HttpResponseBadRequest("Selecciona un trimestre y filtros válidos para tu perfil.")
    return render(request, "servicios/informe.html", contexto)


def datos_notificaciones(usuario, hoy):
    visibles = colaboradores_visibles(usuario)
    periodo = periodo_del_panel(hoy)
    revisa = es_administrador(usuario) or es_supervisor(usuario)
    pendientes = Actividad.objects.filter(funcionario__in=visibles, estado__in=("pendiente", "antecedentes"))
    if revisa:
        pendientes = pendientes.filter(periodo__estado="abierto", fecha__range=(inicio_semana(hoy), hoy))
        revisables = [p.pk for p in Periodo.objects.filter(estado="abierto", fecha_inicio__lte=hoy, fecha_termino__gte=hoy).prefetch_related("dias_no_computables")
                      if semana_abierta(hoy, hoy, p.fechas_no_computables)]
        pendientes = pendientes.filter(periodo_id__in=revisables)
        perfil = perfil_funcionario(usuario)
        if perfil:
            pendientes = pendientes.exclude(funcionario=perfil)
    elif periodo:
        pendientes = pendientes.filter(periodo=periodo)
    else:
        pendientes = pendientes.none()
    filas = []
    if periodo and periodo.fecha_inicio <= hoy <= periodo.fecha_termino:
        funcionarios = list(visibles.filter(activo=True).order_by("nombre_completo", "pk"))
        datos = DatosDesempeno(funcionarios, periodo)
        filas = [resumen_funcionario(funcionario, periodo, hoy, datos=datos) for funcionario in funcionarios]
    return periodo, revisa, pendientes, filas


@solo_personal
@never_cache
@require_safe
def notificaciones(request):
    periodo, revisa, pendientes, filas = datos_notificaciones(request.user, timezone.localdate())
    alertas = [fila for fila in filas if fila["semaforo"] in ("rojo", "ambar")]
    pagina = Paginator(alertas, 25).get_page(request.GET.get("pagina"))
    return render(request, "servicios/notificaciones.html", {
        "periodo": periodo, "pendientes": pendientes.count(), "revisa": revisa, "alertas": pagina,
        "listado": pendientes.select_related("funcionario", "item")[:10],
    })
