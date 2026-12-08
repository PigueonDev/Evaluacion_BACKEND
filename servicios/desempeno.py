"""Motor oficial de cumplimiento personal y colectivo del SGR."""

from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Max, Q
from django.utils import timezone

from .matriz import METAS_POR_CARGO
from .models import Actividad, Meta, Periodo


def periodo_del_panel(hoy):
	periodos = Periodo.objects.filter(estado="abierto")
	return periodos.filter(fecha_inicio__lte=hoy, fecha_termino__gte=hoy).first() or periodos.first()


def metas_vigentes(funcionario, periodo, *, datos=None):
	"""Metas personales más las del cargo para los ítems sin meta personal."""
	if datos is None:
		datos = DatosDesempeno([funcionario], periodo, solo_metas=True)
	personales = datos.metas_personales[funcionario.pk]
	cubiertos = {meta.item_id for meta in personales}
	del_cargo = (
		_meta_personal(meta, funcionario) for meta in datos.metas_cargo[funcionario.cargo_id]
		if meta.item_id not in cubiertos
	)
	return sorted([*personales, *del_cargo], key=lambda meta: (-meta.ponderador, meta.item.nombre))


def _meta_personal(meta_cargo, funcionario):
	"""Copia en memoria de la meta del cargo, medida solo sobre el funcionario."""
	return Meta(
		pk=meta_cargo.pk, periodo=meta_cargo.periodo, item=meta_cargo.item, funcionario=funcionario,
		objetivo=meta_cargo.objetivo, ponderador=meta_cargo.ponderador, version=meta_cargo.version,
		objetivo_base_ausencia=meta_cargo.objetivo_base_ausencia,
	)


class DatosDesempeno:
	"""Obtiene los insumos del motor en lotes para todos los miembros del ámbito."""
	def __init__(self, funcionarios, periodo, *, solo_metas=False):
		ids = [funcionario.pk for funcionario in funcionarios]
		cargos = {funcionario.cargo_id for funcionario in funcionarios}
		self.metas_personales = defaultdict(list)
		self.metas_cargo = defaultdict(list)
		self.avances = defaultdict(dict)
		self.tasas = {}
		self.ingresos = {}
		self.reconocimientos = {}
		self.anterior = None
		if not ids:
			return
		metas = Meta.objects.filter(periodo=periodo).filter(
			Q(funcionario_id__in=ids) | Q(cargo_id__in=cargos, funcionario__isnull=True),
		).select_related("item")
		hay_tubo = False
		items_contables = set()
		for meta in metas:
			meta.periodo = periodo
			if meta.funcionario_id is not None:
				self.metas_personales[meta.funcionario_id].append(meta)
			else:
				self.metas_cargo[meta.cargo_id].append(meta)
			if meta.item.tipo_medicion == "tasa_tubo":
				hay_tubo = True
			if meta.item.tipo_medicion in ("conteo", "emergencia"):
				items_contables.add(meta.item_id)
		if solo_metas:
			return

		actividades = Actividad.objects.filter(funcionario_id__in=ids, periodo=periodo).order_by()
		for funcionario, item, total in actividades.puntuables().filter(item_id__in=items_contables).values_list(
			"funcionario_id", "item_id",
		).annotate(total=Count("pk")):
			self.avances[funcionario][item] = total
		if hay_tubo:
			conteos = Meta.compromisos_computables(periodo).filter(responsable_id__in=ids).order_by().values_list(
				"responsable_id",
			).annotate(total=Count("pk"), realizados=Count("pk", filter=Q(estado="realizado")))
			self.tasas = {funcionario: Meta.tasa_tubo(total, realizados) for funcionario, total, realizados in conteos}
		self.ingresos = {
			fila["funcionario_id"]: fila for fila in actividades.exclude(estado="anulada").values("funcionario_id").annotate(
				ultima_ejecucion=Max("fecha"), ultimo_ingreso=Max("creada_en"), cantidad=Count("pk"),
				pendientes=Count("pk", filter=Q(estado__in=("pendiente", "antecedentes"))),
				aprobadas=Count("pk", filter=Q(estado="validada")), rechazadas=Count("pk", filter=Q(estado="rechazada")),
			)
		}
		self.anterior = periodo.anterior()
		periodos = [periodo.pk]
		if self.anterior:
			periodos.append(self.anterior.pk)
		from oficina.models import Reconocimiento
		conteos = Reconocimiento.objects.filter(
			funcionario_id__in=ids, periodo_id__in=periodos, estado="vigente",
		).order_by().values_list("funcionario_id", "periodo_id").annotate(
			felicitaciones=Count("pk", filter=Q(tipo="felicitacion") & ~Q(respaldo="")),
			reclamos=Count("pk", filter=Q(tipo="reclamo")),
		)
		self.reconocimientos = {(funcionario, periodo): (felicitaciones, reclamos) for funcionario, periodo, felicitaciones, reclamos in conteos}


def alerta_rrhh(funcionario, periodo, *, datos=None):
	"""Reclamos vigentes en este período y el anterior."""
	if datos is None:
		datos = DatosDesempeno([funcionario], periodo)
	if datos.anterior is None:
		return False
	actual = datos.reconocimientos.get((funcionario.pk, periodo.pk), (0, 0))
	anterior = datos.reconocimientos.get((funcionario.pk, datos.anterior.pk), (0, 0))
	return bool(actual[1] and anterior[1])


def resumen_funcionario(funcionario, periodo, hoy=None, *, datos=None):
	hoy = hoy or timezone.localdate()
	if datos is None:
		datos = DatosDesempeno([funcionario], periodo)
	metas = metas_vigentes(funcionario, periodo, datos=datos)
	avances = datos.avances[funcionario.pk]
	filas = []
	for meta in metas:
		avance = datos.tasas.get(funcionario.pk, Decimal(0)) if meta.item.tipo_medicion == "tasa_tubo" else avances.get(meta.item_id, 0)
		cumplimiento = meta.cumplimiento_decimal(avance)
		filas.append({
			"meta": meta,
			"avance": avance,
			"cumplimiento": cumplimiento,
			"ponderado": meta.ponderador * cumplimiento / 100,
			"semaforo": periodo.semaforo(cumplimiento, hoy),
		})
	gestion = sum((fila["ponderado"] for fila in filas), Decimal(0))
	suma_ponderadores = sum((meta.ponderador for meta in metas), Decimal(0))
	configurado = {codigo for codigo, _, _ in METAS_POR_CARGO.get(funcionario.cargo.nombre, ())}
	faltantes = sorted(configurado - {meta.item.codigo for meta in metas})
	felicitaciones, reclamos = datos.reconocimientos.get((funcionario.pk, periodo.pk), (0, 0))
	bono = min(felicitaciones, periodo.maximo_felicitaciones) * periodo.bono_felicitacion
	descuento = reclamos * periodo.descuento_reclamo
	total = max(Decimal(0), min(gestion + bono - descuento, periodo.tope_cumplimiento))
	conteos = datos.ingresos.get(funcionario.pk, {})
	ultimo_ingreso = conteos.get("ultimo_ingreso")
	ultimo = timezone.localtime(ultimo_ingreso).date() if ultimo_ingreso else None
	cantidad = conteos.get("cantidad", 0)
	transcurridos = periodo.dias_transcurridos(hoy)
	return {
		"funcionario": funcionario,
		"filas": filas,
		"suma_ponderadores": suma_ponderadores,
		"items_faltantes": faltantes,
		"gestion": gestion,
		"felicitaciones": felicitaciones,
		"reclamos": reclamos,
		"bono": bono,
		"descuento": descuento,
		"total": total,
		"esperado": periodo.avance_esperado_decimal(hoy),
		"semaforo": periodo.semaforo(total, hoy) if filas else "sin_metas",
		"cumple_minimo": bool(filas) and total >= periodo.umbral_colectivo,
		"ultima_ejecucion": conteos.get("ultima_ejecucion"),
		"ultimo_ingreso": ultimo,
		"dias_sin_ingreso": periodo.contar_dias_laborales(ultimo + timedelta(days=1), hoy) if ultimo else None,
		"ingresos": cantidad,
		"pendientes": conteos.get("pendientes", 0),
		"aprobadas": conteos.get("aprobadas", 0),
		"rechazadas": conteos.get("rechazadas", 0),
		"puntuables": sum(avances.get(meta.item_id, 0) for meta in metas if meta.item.tipo_medicion in ("conteo", "emergencia")),
		"ingresos_diarios": cantidad / transcurridos if transcurridos else 0,
		"alerta_rrhh": alerta_rrhh(funcionario, periodo, datos=datos),
	}


def resumen_equipo(funcionarios, periodo, hoy=None, *, datos=None):
	"""Filas del RESUMEN ordenadas por cumplimiento, con ranking y promedio del equipo."""
	funcionarios = list(funcionarios)
	if datos is None:
		datos = DatosDesempeno(funcionarios, periodo)
	filas = [resumen_funcionario(funcionario, periodo, hoy, datos=datos) for funcionario in funcionarios]
	filas.sort(key=lambda fila: (not fila["filas"], -fila["total"], fila["funcionario"].nombre_completo))
	con_metas = [fila for fila in filas if fila["filas"]]
	for posicion, fila in enumerate(filas, start=1):
		fila["ranking"] = posicion if fila["filas"] else None
	promedio = sum(fila["total"] for fila in con_metas) / len(con_metas) if con_metas else 0
	return {
		"filas": filas,
		"promedio": promedio,
		"semaforo_promedio": periodo.semaforo(promedio, hoy) if con_metas else "sin_metas",
		"cumple_colectivo": bool(con_metas) and promedio >= periodo.umbral_colectivo,
		"ingresos": sum(fila["ingresos"] for fila in filas),
	}
