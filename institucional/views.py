from datetime import timedelta
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.contrib.auth import views as auth_views
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db.models import Count, Exists, OuterRef, ProtectedError, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone

from laserena.filtros import parametro_permitido, texto_busqueda
from laserena.permisos import (
    DESCRIPCION_PERFILES,
    GRUPO_ADMINISTRADOR,
    GRUPO_SUPERVISOR,
    GRUPOS_SGR,
    acotar_ambito,
    acotar_territorio,
    es_administrador,
    es_ti,
    es_pyg_operativo,
    grupo_usuario,
    matriz_permisos,
    perfil_funcionario,
    solo_administrador,
    solo_personal,
)
from laserena.seguridad import ip_cliente
from oficina.models import Ausencia, BeneficioNino, Carta, Reconocimiento
from organizaciones.models import OrganizacionComunitaria
from servicios.models import Actividad, Auditoria, Caso, Compromiso, Evidencia, ItemMedicion, Meta, Periodo, Servicio
from servicios.desempeno import periodo_del_panel, resumen_equipo, resumen_funcionario
from servicios.reglas import MAXIMO_ACTIVIDADES_POR_DIA, fin_semana_laboral, inicio_semana

from .claves import clave_temporal_pendiente, marcar_clave_temporal
from .forms import AccesoForm, CargoForm, GrupoForm, NuevaClaveForm, RecuperarClaveForm, UnidadMunicipalForm, UsuarioForm
from .models import Autoridad, Cargo, Delegacion, EstadoClave, Funcionario, Municipio, UnidadMunicipal

User = get_user_model()
USUARIOS_POR_PAGINA = 20

MAXIMO_INTENTOS_LOGIN = 5
BLOQUEO_LOGIN_SEGUNDOS = 15 * 60


def inicio(request):
    municipio = Municipio.objects.first()
    delegaciones = Delegacion.objects.filter(activa=True)
    contexto = {
        "municipio": municipio,
        "delegaciones": delegaciones,
        "antiguedad": 2026 - municipio.fundacion if municipio else 0,
        "servicios_destacados": Servicio.objects.filter(activo=True)[:6],
        "total_servicios": Servicio.objects.filter(activo=True).count(),
        "total_funcionarios": Funcionario.objects.filter(activo=True).count(),
        "pagina_activa": "inicio",
    }
    return render(request, "institucional/inicio.html", contexto)


def autoridades(request):
    contexto = {
        "municipio": Municipio.objects.first(),
        "alcaldia": Autoridad.objects.filter(cargo__icontains="alcald").first(),
        "concejo": Autoridad.objects.exclude(cargo__icontains="alcald"),
        "total_autoridades": Autoridad.objects.filter(activa=True).count(),
        "delegaciones": Delegacion.objects.filter(activa=True),
        "pagina_activa": "autoridades",
    }
    return render(request, "institucional/autoridades.html", contexto)


def _clave_intentos(request):
    usuario = request.POST.get("username", "")[:150].lower()
    return f"login-fallido:{ip_cliente(request)}:{usuario}"


class AccesoView(auth_views.LoginView):
    template_name = "institucional/acceso.html"
    authentication_form = AccesoForm
    redirect_authenticated_user = True

    def post(self, request, *args, **kwargs):
        if cache.get(_clave_intentos(request), 0) >= MAXIMO_INTENTOS_LOGIN:
            contexto = self.get_context_data(form=self.get_form_class()(request), bloqueado=True)
            return self.render_to_response(contexto, status=429)
        return super().post(request, *args, **kwargs)

    def form_invalid(self, form):
        clave = _clave_intentos(self.request)
        cache.set(clave, cache.get(clave, 0) + 1, BLOQUEO_LOGIN_SEGUNDOS)
        return super().form_invalid(form)

    def get_redirect_url(self):
        destino = super().get_redirect_url()
        ruta_tecnica = urlsplit(settings.PHPMYADMIN_URL).path.rstrip("/")
        ruta_destino = urlsplit(destino).path.rstrip("/")
        if ruta_tecnica and (ruta_destino == ruta_tecnica or ruta_destino.startswith(ruta_tecnica + "/")):
            if not es_ti(self.request.user):
                return ""
        return destino

    def get_default_redirect_url(self):
        if es_ti(self.request.user):
            return settings.PHPMYADMIN_URL
        return super().get_default_redirect_url()

    def form_valid(self, form):
        cache.delete(_clave_intentos(self.request))
        return super().form_valid(form)


class RecuperarClaveView(auth_views.PasswordResetView):
    template_name = "institucional/recuperar/solicitar.html"
    email_template_name = "institucional/recuperar/correo.txt"
    html_email_template_name = "institucional/recuperar/correo.html"
    subject_template_name = "institucional/recuperar/asunto.txt"
    form_class = RecuperarClaveForm
    success_url = reverse_lazy("institucional:recuperar_enviado")


class RecuperarClaveEnviadoView(auth_views.PasswordResetDoneView):
    template_name = "institucional/recuperar/enviado.html"


class RecuperarClaveConfirmarView(auth_views.PasswordResetConfirmView):
    template_name = "institucional/recuperar/nueva_clave.html"
    form_class = NuevaClaveForm
    success_url = reverse_lazy("institucional:recuperar_listo")

    def form_valid(self, form):
        respuesta = super().form_valid(form)
        marcar_clave_temporal(form.user, False)
        return respuesta


def cambiar_clave(request):
    """Cambio obligatorio de la contraseña temporal en el primer ingreso."""
    if not request.user.is_authenticated:
        from django.contrib.auth.views import redirect_to_login

        return redirect_to_login(request.get_full_path(), login_url=settings.LOGIN_URL)
    if not clave_temporal_pendiente(request.user):
        return redirect("institucional:mi_panel")
    form = NuevaClaveForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        marcar_clave_temporal(request.user, False)
        update_session_auth_hash(request, request.user)
        messages.success(request, "Contraseña actualizada. Ya puedes usar el sistema.")
        return redirect("institucional:mi_panel")
    return render(request, "institucional/cambiar_clave.html", {"form": form})


class RecuperarClaveListoView(auth_views.PasswordResetCompleteView):
    template_name = "institucional/recuperar/listo.html"


@solo_personal
def mi_panel(request):
    """Panel según el perfil del usuario autenticado."""
    grupo = grupo_usuario(request.user)
    if grupo == GRUPO_ADMINISTRADOR:
        return redirect("institucional:panel")
    perfil = perfil_funcionario(request.user)
    hoy = timezone.localdate()
    semana = inicio_semana(hoy)
    periodo = periodo_del_panel(hoy)
    contexto = {"perfil": perfil, "periodo": periodo, "semana_inicio": semana, "semana_fin": fin_semana_laboral(hoy), "pagina_activa": "mi_panel"}
    if grupo == GRUPO_SUPERVISOR:
        if perfil is None or not perfil.activo:
            return render(request, "institucional/denegado.html", status=403)
        actividades = Actividad.objects.select_related("funcionario", "item").prefetch_related("tareas")
        compromisos = Compromiso.objects.filter(activo=True)
        equipo = Funcionario.objects.filter(activo=True).select_related("cargo", "delegacion")
        if perfil is not None:
            actividades = actividades.filter(funcionario__delegacion=perfil.delegacion)
            compromisos = compromisos.filter(delegacion=perfil.delegacion)
            equipo = equipo.filter(delegacion=perfil.delegacion)
        pendientes = actividades.filter(estado__in=("pendiente", "antecedentes"), fecha__gte=semana).exclude(funcionario=perfil)
        contexto.update({
            "pendientes": pendientes[:8],
            "total_pendientes": pendientes.count(),
            "listas_para_aprobar": sum(1 for actividad in pendientes if actividad.tareas_completas),
            "aprobadas_semana": actividades.filter(estado="validada", fecha__gte=semana).count(),
            "compromisos_vencidos": compromisos.exclude(estado="realizado").filter(fecha_comprometida__lt=hoy).count(),
            "organizaciones_por_verificar": acotar_territorio(OrganizacionComunitaria.objects.filter(estado="sin_verificar"), request.user, "territorio_id").count(),
            "cartas_abiertas": acotar_ambito(Carta.objects.exclude(estado__in=("respondida", "archivada")), request.user, "delegacion").count(),
            "beneficios_por_entregar": acotar_ambito(BeneficioNino.objects.filter(estado="registrado"), request.user, "delegacion").count(),
            "ausencias_vigentes": acotar_ambito(Ausencia.objects.filter(estado="vigente", fecha_termino__gte=hoy), request.user, "funcionario__delegacion").select_related("funcionario")[:5],
            "evidencias_pendientes": acotar_ambito(Evidencia.objects.filter(estado="pendiente"), request.user, "actividad__funcionario__delegacion").exclude(autor=request.user).exclude(actividad__funcionario=perfil).count(),
            "equipo": resumen_equipo(equipo, periodo, hoy) if periodo else None,
            "reclamos_periodo": Reconocimiento.objects.filter(periodo=periodo, tipo="reclamo", estado="vigente", funcionario__in=equipo).count() if periodo else 0,
        })
        if es_pyg_operativo(request.user):
            desempeno = resumen_funcionario(perfil, periodo, hoy) if periodo else None
            propias = actividades.filter(funcionario=perfil, fecha=hoy).exclude(estado="anulada")
            contexto["registro_pyg"] = {
                "registradas": propias.count(),
                "cupo": MAXIMO_ACTIVIDADES_POR_DIA,
                "cumplimiento": desempeno["total"] if desempeno else 0,
            }
        return render(request, "institucional/panel_supervisor.html", contexto)
    actividades = Actividad.objects.none()
    desempeno = None
    if perfil is not None and perfil.activo:
        actividades = Actividad.objects.filter(funcionario=perfil).select_related("item", "funcionario__cargo").prefetch_related("tareas")
        if periodo:
            desempeno = resumen_funcionario(perfil, periodo, hoy)
    contexto.update({
        "hoy_registradas": actividades.filter(fecha=hoy).exclude(estado="anulada").count(),
        "maximo_diario": MAXIMO_ACTIVIDADES_POR_DIA,
        "semana": actividades.filter(fecha__gte=semana).exclude(estado="anulada"),
        "pendientes_aprobacion": actividades.filter(estado="pendiente", fecha__gte=semana).count(),
        "desempeno": desempeno,
        "metas": desempeno["filas"] if desempeno else [],
        "cumplimiento_total": desempeno["total"] if desempeno else 0,
        "cartas_derivadas": Carta.objects.filter(derivada_a=perfil).exclude(estado__in=("respondida", "archivada")).order_by("plazo_respuesta")[:5] if perfil else [],
        "mis_ausencias": Ausencia.objects.filter(funcionario=perfil, estado="vigente").order_by("-fecha_inicio")[:3] if perfil else [],
    })
    return render(request, "institucional/panel_administrativo.html", contexto)


@solo_administrador
def panel(request):
    """Dashboard del Administrador: vista global, mantenedores y transacciones."""
    hoy = timezone.localdate()
    periodo = periodo_del_panel(hoy)
    funcionarios = Funcionario.objects.filter(activo=True).select_related("cargo", "delegacion")
    indicadores = {"periodo": periodo, "equipo": resumen_equipo(funcionarios, periodo, hoy) if periodo else None}
    if request.GET.get("fragmento") == "equipo":
        return render(request, "servicios/includes/equipo_indicadores.html", indicadores)
    semana = inicio_semana(hoy)
    usuarios_por_grupo = dict(Group.objects.filter(name__in=GRUPOS_SGR).annotate(total=Count("user", filter=Q(user__is_staff=False, user__is_superuser=False))).values_list("name", "total"))
    organizaciones = dict(OrganizacionComunitaria.objects.values_list("estado").annotate(total=Count("id")))
    cartas = dict(Carta.objects.values_list("estado").annotate(total=Count("id")))
    beneficios = dict(BeneficioNino.objects.values_list("estado").annotate(total=Count("id")))
    actividades = dict(Actividad.objects.filter(fecha__gte=semana).values_list("estado").annotate(total=Count("id")))
    contexto = {
        **indicadores,
        "usuarios_por_grupo": [(nombre, usuarios_por_grupo.get(nombre, 0)) for nombre in GRUPOS_SGR],
        "total_usuarios": User.objects.filter(is_active=True).count(),
        "organizaciones": [(etiqueta, organizaciones.get(codigo, 0)) for codigo, etiqueta in OrganizacionComunitaria.ESTADOS],
        "total_organizaciones": sum(organizaciones.values()),
        "cartas": [(etiqueta, cartas.get(codigo, 0)) for codigo, etiqueta in Carta.ESTADOS],
        "total_cartas": sum(cartas.values()),
        "beneficios": [(etiqueta, beneficios.get(codigo, 0)) for codigo, etiqueta in BeneficioNino.ESTADOS],
        "total_beneficios": sum(beneficios.values()),
        "ausencias_vigentes": Ausencia.objects.filter(estado="vigente").count(),
        "actividades_semana": [(etiqueta, actividades.get(codigo, 0)) for codigo, etiqueta in Actividad.ESTADOS],
        "semana_inicio": semana,
        "semana_fin": fin_semana_laboral(hoy),
        "auditoria": Auditoria.objects.select_related("usuario")[:8],
        "delegaciones": Delegacion.objects.filter(activa=True).annotate(total_funcionarios=Count("funcionarios", filter=Q(funcionarios__activo=True))),
        "pagina_activa": "panel",
    }
    return render(request, "institucional/panel.html", contexto)


@solo_administrador
def cuentas(request):
    return redirect("institucional:usuarios")


@solo_administrador
def usuarios(request):
    queryset = User.objects.filter(is_staff=False, is_superuser=False).prefetch_related("groups").select_related("perfil_sgr", "perfil_sgr__delegacion").annotate(
        clave_temporal=Exists(EstadoClave.objects.filter(usuario=OuterRef("pk"), debe_cambiar_clave=True)),
    ).order_by("username")
    busqueda = texto_busqueda(request)
    grupos = list(Group.objects.order_by("name").values_list("name", flat=True))
    grupo = parametro_permitido(request, "grupo", grupos)
    if busqueda:
        queryset = queryset.filter(Q(username__icontains=busqueda) | Q(first_name__icontains=busqueda) | Q(last_name__icontains=busqueda) | Q(email__icontains=busqueda))
    if grupo:
        queryset = queryset.filter(groups__name=grupo)
    pagina = Paginator(queryset, USUARIOS_POR_PAGINA).get_page(request.GET.get("pagina"))
    parametros = request.GET.copy()
    parametros.pop("pagina", None)
    return render(request, "institucional/usuarios/listado.html", {
        "pagina": pagina, "busqueda": busqueda, "grupos": grupos, "grupo_activo": grupo,
        "parametros": parametros.urlencode(), "pagina_activa": "usuarios",
    })


@solo_administrador
def usuario_crear(request):
    form = UsuarioForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        usuario = form.save()
        messages.success(request, f"Cuenta {usuario.username} creada en el grupo {form.cleaned_data['grupo'].name}.")
        return redirect("institucional:usuarios")
    return render(request, "institucional/usuarios/formulario.html", {
        "form": form, "titulo": "Crear usuario", "hay_parametros": Delegacion.objects.exists() and Cargo.objects.exists(), "pagina_activa": "usuarios",
    })


@solo_administrador
def usuario_editar(request, pk):
    usuario = get_object_or_404(User, pk=pk, is_staff=False, is_superuser=False)
    form = UsuarioForm(request.POST or None, usuario=usuario)
    form.solicitante = request.user
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Cuenta {usuario.username} actualizada.")
        return redirect("institucional:usuarios")
    return render(request, "institucional/usuarios/formulario.html", {
        "form": form, "cuenta": usuario, "titulo": f"Editar usuario {usuario.username}", "hay_parametros": True, "pagina_activa": "usuarios",
    })


@solo_administrador
def usuario_eliminar(request, pk):
    usuario = get_object_or_404(User, pk=pk, is_staff=False, is_superuser=False)
    if usuario == request.user:
        messages.warning(request, "No puedes eliminar tu propia cuenta.")
        return redirect("institucional:usuarios")
    if request.method == "POST":
        try:
            usuario.delete()
        except ProtectedError:
            usuario.is_active = False
            usuario.save(update_fields=["is_active"])
            messages.warning(request, f"{usuario.username} tiene registros asociados (auditoría, evidencias): se desactivó en lugar de eliminarse.")
        else:
            messages.success(request, f"Cuenta {usuario.username} eliminada.")
        return redirect("institucional:usuarios")
    return render(request, "institucional/usuarios/eliminar.html", {"cuenta": usuario, "pagina_activa": "usuarios"})


@solo_administrador
def grupos(request):
    busqueda = texto_busqueda(request)
    queryset = Group.objects.annotate(total_usuarios=Count("user", distinct=True), total_permisos=Count("permissions", distinct=True)).order_by("name")
    if busqueda:
        queryset = queryset.filter(name__icontains=busqueda)
    perfiles, matriz = matriz_permisos()
    return render(request, "institucional/grupos/listado.html", {
        "grupos": queryset, "busqueda": busqueda, "base": GRUPOS_SGR, "pagina_activa": "grupos",
        "perfiles": [(nombre, DESCRIPCION_PERFILES.get(nombre, "")) for nombre in perfiles], "matriz": matriz,
    })


@solo_administrador
def grupo_crear(request):
    form = GrupoForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        grupo = form.save()
        messages.success(request, f"Grupo {grupo.name} creado.")
        return redirect("institucional:grupos")
    return render(request, "institucional/grupos/formulario.html", {"form": form, "titulo": "Crear grupo", "pagina_activa": "grupos"})


@solo_administrador
def grupo_editar(request, pk):
    grupo = get_object_or_404(Group, pk=pk)
    form = GrupoForm(request.POST or None, instance=grupo)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Grupo {grupo.name} actualizado.")
        return redirect("institucional:grupos")
    return render(request, "institucional/grupos/formulario.html", {
        "form": form, "grupo": grupo, "titulo": f"Editar grupo {grupo.name}",
        "miembros": grupo.user_set.order_by("username"), "pagina_activa": "grupos",
    })


@solo_administrador
def grupo_eliminar(request, pk):
    grupo = get_object_or_404(Group, pk=pk)
    if grupo.name in GRUPOS_SGR:
        messages.warning(request, f"{grupo.name} es uno de los tres perfiles base del SGR y no se elimina.")
        return redirect("institucional:grupos")
    if request.method == "POST":
        nombre = grupo.name
        grupo.delete()
        messages.success(request, f"Grupo {nombre} eliminado.")
        return redirect("institucional:grupos")
    return render(request, "institucional/grupos/eliminar.html", {"grupo": grupo, "pagina_activa": "grupos"})


@solo_administrador
def cargos(request):
    """Cargos de la matriz: perfil que les corresponde, sigla del código y metas del trimestre vigente."""
    periodo = Periodo.objects.filter(estado="abierto").order_by("-fecha_inicio").first()
    metas = Meta.objects.filter(periodo=periodo, funcionario__isnull=True).select_related("item") if periodo else Meta.objects.none()
    por_cargo = {}
    for meta in metas:
        por_cargo.setdefault(meta.cargo_id, []).append(meta)
    filas = []
    for cargo in Cargo.objects.annotate(total_funcionarios=Count("funcionarios", filter=Q(funcionarios__activo=True))).order_by("-activo", "nombre"):
        metas_cargo = sorted(por_cargo.get(cargo.pk, []), key=lambda m: (-m.ponderador, m.item.codigo))
        filas.append({"cargo": cargo, "metas": metas_cargo, "suma": sum((m.ponderador for m in metas_cargo), 0)})
    return render(request, "institucional/cargos/listado.html", {"filas": filas, "periodo": periodo, "pagina_activa": "cargos"})


@solo_administrador
def cargo_editar(request, pk):
    cargo = get_object_or_404(Cargo, pk=pk)
    form = CargoForm(request.POST or None, instance=cargo)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Cargo {cargo.nombre} actualizado.")
        return redirect("institucional:cargos")
    return render(request, "oficina/formulario.html", {
        "form": form, "titulo": f"Editar cargo {cargo.nombre}", "seccion": "Cargos", "url_listado": "institucional:cargos", "pagina_activa": "cargos",
    })


@solo_administrador
def unidades(request):
    busqueda = texto_busqueda(request)
    queryset = UnidadMunicipal.objects.all()
    if busqueda:
        queryset = queryset.filter(Q(nombre__icontains=busqueda) | Q(sigla__icontains=busqueda))
    return render(request, "institucional/unidades/listado.html", {"unidades": queryset, "busqueda": busqueda, "pagina_activa": "unidades"})


@solo_administrador
def unidad_crear(request):
    return _unidad_formulario(request, UnidadMunicipal(), "Crear unidad municipal")


@solo_administrador
def unidad_editar(request, pk):
    unidad = get_object_or_404(UnidadMunicipal, pk=pk)
    return _unidad_formulario(request, unidad, f"Editar {unidad.nombre}")


def _unidad_formulario(request, unidad, titulo):
    form = UnidadMunicipalForm(request.POST or None, instance=unidad)
    if request.method == "POST" and form.is_valid():
        unidad = form.save()
        messages.success(request, f"Unidad {unidad.nombre} guardada.")
        return redirect("institucional:unidades")
    return render(request, "oficina/formulario.html", {
        "form": form, "titulo": titulo, "seccion": "Unidades municipales", "url_listado": "institucional:unidades", "pagina_activa": "unidades",
    })


def verificar_acceso(request):
    """Subconsulta de Nginx (auth_request) que protege la ruta de phpMyAdmin."""
    return HttpResponse(status=204 if request.user.is_authenticated and es_ti(request.user) else 401)


def acceso_denegado(request, exception=None):
    return render(request, "institucional/denegado.html", status=403)
