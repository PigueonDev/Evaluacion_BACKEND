"""Cumplimiento por colaborador, como las hojas por cargo, SEMAFORO y RESUMEN de la matriz SGR.

Cumplimiento total = Σ (ponderador × cumplimiento del ítem)
                     + felicitaciones (hasta el máximo del período) − reclamos,
acotado entre 0 % y el tope del colaborador (150 %).
"""

from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Max, Q
from django.utils import timezone

from .matriz import METAS_POR_CARGO
from .models import Actividad, Meta, Periodo


def periodo_del_panel(hoy):
	periodos = Periodo.objects.filter(estado="abierto")
	return periodos.filter(fecha_inicio__lte=hoy, fecha_termino__gte=hoy).first() or periodos.first()


def metas_vigentes(funcionario, periodo):
	"""Metas personales del período más las del cargo para los ítems sin meta personal."""
	personales = list(Meta.objects.filter(periodo=periodo, funcionario=funcionario).select_related("item", "periodo"))
	cubiertos = {meta.item_id for meta in personales}
	del_cargo = Meta.objects.filter(periodo=periodo, cargo=funcionario.cargo_id, funcionario__isnull=True).exclude(item_id__in=cubiertos).select_related("item", "periodo")
	metas = personales + [_meta_personal(meta, funcionario) for meta in del_cargo]
	return sorted(metas, key=lambda meta: (-float(meta.ponderador), meta.item.nombre))


def _meta_personal(meta_cargo, funcionario):
	"""Copia en memoria de la meta del cargo, medida solo sobre el funcionario."""
	return Meta(
		pk=meta_cargo.pk, periodo=meta_cargo.periodo, item=meta_cargo.item, funcionario=funcionario,
		objetivo=meta_cargo.objetivo, ponderador=meta_cargo.ponderador, version=meta_cargo.version,
	)


def _contar_reconocimientos(funcionario, periodo):
	from oficina.models import Reconocimiento

	vigentes = Reconocimiento.objects.filter(funcionario=funcionario, periodo=periodo, estado="vigente")
	# Sin el archivo del delegado la felicitación no entra al bono.
	felicitaciones = vigentes.filter(tipo="felicitacion").exclude(respaldo="").count()
	return felicitaciones, vigentes.filter(tipo="reclamo").count()


def alerta_rrhh(funcionario, periodo):
	"""Reclamos en este período y en el anterior: la matriz pide informar a RRHH."""
	from oficina.models import Reconocimiento

	anterior = periodo.anterior()
	if anterior is None:
		return False
	reclamos = Reconocimiento.objects.filter(funcionario=funcionario, tipo="reclamo", estado="vigente")
	return reclamos.filter(periodo=periodo).exists() and reclamos.filter(periodo=anterior).exists()


def resumen_funcionario(funcionario, periodo, hoy=None):
	hoy = hoy or timezone.localdate()
	metas = metas_vigentes(funcionario, periodo)
	actividades = Actividad.objects.filter(funcionario=funcionario, periodo=periodo)
	items_contables = [meta.item_id for meta in metas if meta.item.tipo_medicion in ("conteo", "emergencia")]
	avances = dict(actividades.puntuables().filter(item_id__in=items_contables).order_by().values_list("item_id").annotate(total=Count("pk")))
	filas = []
	for meta in metas:
		avance = meta.avance_aprobado if meta.item.tipo_medicion == "tasa_tubo" else avances.get(meta.item_id, 0)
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
	felicitaciones, reclamos = _contar_reconocimientos(funcionario, periodo)
	bono = min(felicitaciones, periodo.maximo_felicitaciones) * periodo.bono_felicitacion
	descuento = reclamos * periodo.descuento_reclamo
	total = max(Decimal(0), min(gestion + bono - descuento, periodo.tope_cumplimiento))
	ingresos = actividades.exclude(estado="anulada")
	conteos = ingresos.aggregate(
		ultima_ejecucion=Max("fecha"), ultimo_ingreso=Max("creada_en"), cantidad=Count("pk"),
		pendientes=Count("pk", filter=Q(estado__in=("pendiente", "antecedentes"))),
		aprobadas=Count("pk", filter=Q(estado="validada")), rechazadas=Count("pk", filter=Q(estado="rechazada")),
	)
	ultimo = timezone.localtime(conteos["ultimo_ingreso"]).date() if conteos["ultimo_ingreso"] else None
	cantidad = conteos["cantidad"]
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
		"ultima_ejecucion": conteos["ultima_ejecucion"],
		"ultimo_ingreso": ultimo,
		"dias_sin_ingreso": periodo.contar_dias_laborales(ultimo + timedelta(days=1), hoy) if ultimo else None,
		"ingresos": cantidad,
		"pendientes": conteos["pendientes"],
		"aprobadas": conteos["aprobadas"],
		"rechazadas": conteos["rechazadas"],
		"puntuables": sum(avances.values()),
		"ingresos_diarios": cantidad / transcurridos if transcurridos else 0,
		"alerta_rrhh": alerta_rrhh(funcionario, periodo),
	}


def resumen_equipo(funcionarios, periodo, hoy=None):
	"""Filas del RESUMEN ordenadas por cumplimiento, con ranking y promedio del equipo."""
	filas = [resumen_funcionario(funcionario, periodo, hoy) for funcionario in funcionarios]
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
