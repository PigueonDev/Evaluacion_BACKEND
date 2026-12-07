# Preparación de limpieza de datos de demostración

La vista previa es de solo lectura. Una coincidencia sugiere una revisión por el responsable municipal. El sistema puede compartir períodos, catálogos, territorios y servicios entre datos demo y reales. El cargador ha creado actividades, compromisos, ausencias, reconocimientos, cartas, beneficios y un caso; también actualiza algunos catálogos. Los nombres y prefijos por sí solos no prueban procedencia.

## 1. Respaldar y preparar una copia aislada

1. Registrar el SHA, nombre de base, fecha y responsables. Acordar una ventana que pause todos los escritores para respaldar MariaDB, evidencias y configuración en un punto común.
2. Usar el respaldo cifrado y verificar sus integridades. Restaurarlo en una instancia de revisión independiente, con una base vacía de destino, otra carpeta de adjuntos y salidas externas o correo deshabilitados. Confirmar que el entorno de revisión no apunte a la base en uso. [Respaldo y recuperación](OPERACION_SGR.md#respaldo-cifrado-de-etapa-4)
3. Conservar conteos previos, versiones de metas, cierres, estados de evidencias y totales por período. Guardar los resultados de la revisión en almacenamiento municipal restringido.

## 2. Vista previa en solo lectura

Ejecutar desde una copia aislada. El resultado muestra únicamente conteos. Las cuentas candidatas requieren coincidencia entre el usuario y el identificador de ficha definidos por el cargador. Se contabilizan también relaciones sin marca fiable y usuarios con uno solo de los criterios para revisión manual.

```bash
.venv/bin/python manage.py shell <<'PY'
from django.contrib.auth import get_user_model
from django.db.models import Q
from institucional.models import Funcionario
from oficina.models import Ausencia, BeneficioNino, Carta, Reconocimiento
from servicios.management.commands.cargar_datos_demo import ACCION_DEMO, CUENTAS_DEMO, ORIGEN_TUBO_DEMO
from servicios.models import Actividad, Caso, Compromiso, Evidencia, Gestion, Meta

pares = {(fila[0], fila[3]) for fila in CUENTAS_DEMO}
usuarios = {usuario for usuario, _ in pares}
identificadores = {codigo for _, codigo in pares}
filtro = Q(pk__in=[])
for usuario, codigo in pares:
    filtro |= Q(usuario__username=usuario, identificador=codigo)
fichas = Funcionario.objects.filter(filtro)
actividades = Actividad.objects.filter(funcionario__in=fichas, accion=ACCION_DEMO)
candidatos_tubo = Compromiso.objects.filter(responsable__in=fichas, origen=ORIGEN_TUBO_DEMO)
resumen = {
    "cuentas con nombre demo conocido": get_user_model().objects.filter(username__in=usuarios).count(),
    "fichas con usuario y código concordantes": fichas.count(),
    "fichas con código conocido sin doble coincidencia": Funcionario.objects.filter(
        identificador__in=identificadores
    ).exclude(pk__in=fichas).count(),
    "actividades con doble marca": actividades.count(),
    "actividades de candidatos sin marca explícita": Actividad.objects.filter(funcionario__in=fichas).exclude(accion=ACCION_DEMO).count(),
    "compromisos con doble marca": candidatos_tubo.count(),
    "otros compromisos de candidatos": Compromiso.objects.filter(responsable__in=fichas).exclude(origen=ORIGEN_TUBO_DEMO).count(),
    "evidencias vinculadas a candidatas": Evidencia.objects.filter(actividad__in=actividades).count(),
    "gestiones vinculadas a candidatas": Gestion.objects.filter(actividad__in=actividades).count(),
    "metas personales relacionadas": Meta.objects.filter(funcionario__in=fichas).count(),
    "ausencias relacionadas": Ausencia.objects.filter(funcionario__in=fichas).count(),
    "reconocimientos relacionados": Reconocimiento.objects.filter(funcionario__in=fichas).count(),
    "cartas con folio externo demo candidato": Carta.objects.filter(numero_oficina_partes__startswith="DEMO-").count(),
    "beneficios registrados por candidatos": BeneficioNino.objects.filter(registrado_por__perfil_sgr__in=fichas).count(),
    "casos con código demo conocido": Caso.objects.filter(identificacion="CASO-DEMO-001").count(),
}
for tipo, cantidad in resumen.items():
    print(tipo, cantidad)
PY
```

## 3. Revisar y aprobar el alcance

- Revisar cada candidato con su historial, autor, fecha, delegación, adjuntos, tareas y dependencias. Si una cuenta demo registró datos reales, conservar sus registros y su autoría. Documentar también las actividades pendientes generadas por el cargador que no llevan la marca de acción demo.
- Clasificar como **demo confirmada**, **real**, **mixta** o **indeterminada**. Solo incluir registros de procedencia confirmada y sin dependencias que afecten operaciones reales. No usar como criterio único el dominio de correo, la presencia de la palabra «demo», el trimestre o la delegación.
- Antes de cualquier acción, el responsable funcional y el custodio de datos revisan la lista por identificador, las relaciones y la comparación de paneles, informes y cierres. Mantener identificadores y evidencias de revisión fuera del repositorio.
- Preferir la desactivación de las cuentas demo confirmadas y el cierre o desactivación de sus fichas según la política municipal. Preservar auditoría y documentos. Una cuenta desactivada pierde acceso, pero sus registros históricos y metas continúan en informes donde corresponda.
- Si se requiere separar físicamente datos demo, el DBA debe preparar y ensayar una intervención específica por identificadores en la copia restaurada. Este procedimiento no proporciona borrados automáticos. No eliminar por prefijos, cascadas generales o rangos de fechas.

## 4. Verificar y recuperar

Repetir conteos, probar dos perfiles de distintas delegaciones, comparar los resultados de tres paneles y verificar una muestra de evidencias con el manifiesto de respaldo. Si cambia un dato real o un total incompatible con el alcance aprobado, detener la ventana y restituir el estado previo en un entorno separado. Coordinar la conciliación de escrituras posteriores antes de cualquier cambio de servicio. [Despliegue y rollback](DESPLIEGUE_EC2.md)
