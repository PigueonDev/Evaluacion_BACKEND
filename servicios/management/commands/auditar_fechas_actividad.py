from collections import Counter
from json import dumps

from django.core.management.base import BaseCommand
from django.utils import timezone

from servicios.models import Actividad
from servicios.reglas import inicio_semana


class Command(BaseCommand):
    help = "Informa conteos de trazabilidad temporal de actividades sin exponer registros individuales."

    def handle(self, *args, **options):
        conteos = Counter({
            "total": 0, "ejecucion_posterior_al_ingreso": 0, "ingreso_tardio_misma_semana": 0,
            "ingreso_en_semana_posterior": 0, "ingreso_tardio_sin_justificacion": 0,
            "aprobadas_sin_sello": 0, "revision_anterior_al_ingreso": 0,
        })
        datos = Actividad.objects.order_by().values_list(
            "fecha", "creada_en", "revisada_en", "estado", "motivo_ingreso_tardio",
        )
        for fecha, creada, revisada, estado, motivo in datos.iterator(chunk_size=1000):
            conteos["total"] += 1
            ingreso = timezone.localtime(creada).date()
            if fecha > ingreso:
                conteos["ejecucion_posterior_al_ingreso"] += 1
            if fecha < ingreso:
                clave = "ingreso_tardio_misma_semana" if inicio_semana(fecha) == inicio_semana(ingreso) else "ingreso_en_semana_posterior"
                conteos[clave] += 1
                if not motivo.strip():
                    conteos["ingreso_tardio_sin_justificacion"] += 1
            if estado == "validada" and not revisada:
                conteos["aprobadas_sin_sello"] += 1
            if revisada and revisada < creada:
                conteos["revision_anterior_al_ingreso"] += 1
        self.stdout.write(dumps(conteos, ensure_ascii=False, sort_keys=True))
