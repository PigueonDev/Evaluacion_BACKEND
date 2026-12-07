from django import forms
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from laserena.permisos import acotar_territorio, con_permiso
from servicios.models import Auditoria

from .models import Directiva, Integrante, Membresia, NombramientoDirectivo, OrganizacionComunitaria


FICHAS = {
	"integrante": (Integrante, "Integrante", ("referencia",), "organizacion"),
	"membresia": (Membresia, "Membresía", ("integrante", "fecha_inicio", "fecha_termino"), "integrante__organizacion"),
	"directiva": (Directiva, "Directiva", ("numero_registro", "fecha_inicio", "fecha_termino"), "organizacion"),
	"nombramiento": (
		NombramientoDirectivo, "Nombramiento directivo",
		("directiva", "membresia", "cargo", "fecha_inicio", "fecha_termino"), "directiva__organizacion",
	),
}


@con_permiso("organizaciones.view_organizacioncomunitaria")
def historial(request, pk):
	organizacion = get_object_or_404(acotar_territorio(OrganizacionComunitaria.objects.all(), request.user, "territorio_id"), pk=pk)
	return render(request, "organizaciones/gobernanza.html", {
		"organizacion": organizacion,
		"integrantes": organizacion.integrantes.all(),
		"membresias": Membresia.objects.filter(integrante__organizacion=organizacion).select_related("integrante"),
		"directivas": organizacion.directivas.all(),
		"nombramientos": NombramientoDirectivo.objects.filter(directiva__organizacion=organizacion).select_related(
			"directiva", "membresia__integrante", "cargo",
		),
		"hoy": timezone.localdate(),
		"pagina_activa": "organizaciones",
	})


@con_permiso("organizaciones.change_organizacioncomunitaria")
@transaction.atomic
def ficha(request, pk, tipo, registro=None):
	if tipo not in FICHAS:
		raise Http404
	modelo, titulo, campos, campo_ambito = FICHAS[tipo]
	organizaciones = OrganizacionComunitaria.objects.select_for_update() if request.method == "POST" else OrganizacionComunitaria.objects.all()
	organizacion = get_object_or_404(acotar_territorio(organizaciones, request.user, "territorio_id"), pk=pk)
	if registro is None:
		instancia = modelo(organizacion=organizacion) if campo_ambito == "organizacion" else modelo()
	else:
		instancia = get_object_or_404(modelo, pk=registro, **{campo_ambito: organizacion})
	widgets = {
		campo: forms.DateInput(attrs={"type": "date", "class": "form-control"}, format="%Y-%m-%d")
		for campo in campos if campo.startswith("fecha_")
	}
	anterior = {
		campo: getattr(instancia, campo).isoformat() if getattr(instancia, campo) else None
		for campo in campos if campo.startswith("fecha_")
	} if registro else None
	formulario = forms.modelform_factory(modelo, fields=campos, widgets=widgets)
	form = formulario(request.POST or None, instance=instancia)
	if "integrante" in form.fields:
		form.fields["integrante"].queryset = organizacion.integrantes.all()
	if "directiva" in form.fields:
		form.fields["directiva"].queryset = organizacion.directivas.filter(fecha_inicio__isnull=False)
		form.fields["membresia"].queryset = Membresia.objects.filter(integrante__organizacion=organizacion).select_related("integrante")
	if "referencia" in form.fields:
		form.fields["referencia"].help_text = "Usa el identificador interno autorizado de la organización."
	for campo, control in form.fields.items():
		control.widget.attrs.setdefault("class", "form-select" if isinstance(control.widget, forms.Select) else "form-control")
		if registro is not None and not campo.startswith("fecha_"):
			control.disabled = True
	if request.method == "POST" and form.is_valid():
		fila = form.save(commit=False)
		try:
			fila.full_clean()
		except ValidationError as error:
			for campo, errores in getattr(error, "message_dict", {"__all__": error.messages}).items():
				form.add_error(campo if campo in form.fields else None, errores)
		else:
			fila.save()
			Auditoria.objects.create(
				usuario=request.user, entidad=modelo.__name__, identificador=str(fila.pk),
				accion="editar_vigencia_organizacion" if registro else "crear_registro_organizacion",
				valor_anterior=anterior,
				valor_nuevo={
					"organizacion": organizacion.pk,
					**{campo: form.cleaned_data[campo].isoformat() if form.cleaned_data[campo] else None
					   for campo in campos if campo.startswith("fecha_")},
				},
			)
			messages.success(request, "Registro guardado.")
			return redirect("organizaciones:gobernanza", pk=pk)
	return render(request, "organizaciones/ficha_gobernanza.html", {
		"organizacion": organizacion, "titulo": titulo, "form": form, "pagina_activa": "organizaciones",
	})
