# Corrección del selector Ingreso al tubo

Rama `mejoras/auditoria-sgr`. Aplicable después de la candidata de etapa 6 y del ajuste de navegación. La corrección se limita a la selección y a la validación de nuevos vínculos y solicitudes.

## Causa y regla

El formulario de actividad listaba los compromisos activos. La etiqueta solo imprimía el solicitante y la fecha comprometida. Dos filas distintas de la agenda podían producir exactamente el mismo texto. En una prueba aislada, `_tubo_demo` creó diez filas activas para dos responsables de una delegación. Había cinco etiquetas distintas y la corrección mostró cinco opciones. Esta reproducción establece que puede haber filas diferentes con apariencia duplicada. No se consultó la base de EC2.

El Tubo registra el solicitante como texto. El selector agrupa por delegación, nombre de solicitante sin distinción de mayúsculas ni espacios consecutivos y fecha comprometida. Se muestra el primer compromiso elegible por identificador. Los registros realizados o desactivados salen de las opciones nuevas. Si un vínculo histórico ya existe en la actividad, se conserva y aparece identificado en edición. Coordinación distingue delegaciones mediante la etiqueta del selector.

Los compromisos de la agenda, sus historiales y el cálculo de cumplimiento continúan trabajando con sus filas originales. El alta del Tubo rechaza una copia abierta con los mismos datos de solicitud, responsable, territorio, fechas y descripción. La edición o reactivación que generen una copia también se validan. Trabajos con datos distintos pueden coexistir aunque compartan solicitante y fecha. La API conserva la selección por identificador dentro del ámbito autorizado y aplica el filtro de estado a nuevos vínculos.

## Inventario de solo lectura en EC2

Después de instalar la corrección, ejecutar desde el proyecto si se quiere cuantificar el alcance. Este bloque devuelve únicamente conteos. Los grupos de etiqueta repetida pueden tener solicitudes legítimamente distintas.

```bash
cd /var/www/negocio
.venv/bin/python manage.py shell <<'PY'
from collections import Counter
from servicios.models import Compromiso, normalizar_solicitante_tubo

etiquetas = Counter()
solicitudes = Counter()
for compromiso in Compromiso.objects.abiertos().order_by().iterator(chunk_size=500):
    etiquetas[(compromiso.delegacion_id, normalizar_solicitante_tubo(compromiso.solicitante),
               compromiso.fecha_comprometida)] += 1
    solicitudes[compromiso._datos_de_solicitud()] += 1
print("Filas abiertas:", sum(etiquetas.values()))
print("Grupos de etiquetas repetidas:", sum(n > 1 for n in etiquetas.values()))
print("Grupos de solicitudes con datos idénticos:", sum(n > 1 for n in solicitudes.values()))
PY
```

## Archivos y migraciones

| Archivo | Cambio |
| --- | --- |
| `servicios/forms.py` | Opciones agrupadas, filtro por delegación y conservación del vínculo histórico. |
| `servicios/models.py` | Estados abiertos, comparación de solicitudes idénticas y validación de nuevos vínculos. |
| `servicios/transacciones.py` | Relectura del compromiso bajo bloqueo al crear un vínculo nuevo. |
| `servicios/views.py` | Validación de alta, edición y reactivación del Tubo. |
| `api/serializers.py` | Selección de compromisos abiertos y compatibilidad con el vínculo existente. |
| `servicios/tests_selector_tubo.py` | Regresiones de formulario, vistas, API y reproducción del cargador demo. |
| `AUDITORIA_SGR.md` y este procedimiento | Trazabilidad, pruebas y actualización en EC2. |

No hay migraciones ni cambios de dependencias o estáticos. Las filas existentes quedan disponibles en la agenda.

## Actualización desde la EC2 existente

La guía general sigue vigente para el respaldo, el mantenimiento y las comprobaciones previas. Guardar el SHA anterior y revisar el estado local. Conservar `.env`, `media/` y el entorno virtual. [Guía de EC2](DESPLIEGUE_EC2.md)

```bash
cd /var/www/negocio
git status --short
SGR_ANTERIOR=$(git rev-parse HEAD)
printf 'SHA anterior: %s\n' "$SGR_ANTERIOR"
```

Con la corrección publicada, si el checkout local usa la rama `mejoras/auditoria-sgr`, actualizar con avance rápido:

```bash
git switch mejoras/auditoria-sgr
git pull --ff-only origin mejoras/auditoria-sgr
git rev-parse HEAD
```

Si la instalación está en HEAD separado, como tras instalar la candidata, usar el SHA exacto confirmado en el PR en lugar de ejecutar `git pull` sobre el HEAD separado:

```bash
git fetch origin mejoras/auditoria-sgr
git switch --detach SHA_PUBLICADO_DE_LA_CORRECCION
git rev-parse HEAD
```

Después de confirmar el SHA:

```bash
.venv/bin/python manage.py check
.venv/bin/python manage.py migrate --plan
.venv/bin/python manage.py migrate --check
```

El plan debe quedar vacío si se parte de etapa 6. Si aparecen migraciones de otra actualización, seguir la guía general y aplicar el plan aprobado con `manage.py migrate --noinput` antes de arrancar. Para este cambio, recopilar estáticos es opcional. Nginx solo requiere recarga si su configuración cambió.

```bash
.venv/bin/python manage.py collectstatic --noinput
sudo nginx -t
sudo systemctl restart laserena
sudo systemctl is-active laserena nginx
# Si se modificó la configuración de Nginx:
# sudo systemctl reload nginx
```

Abrir **Registrar actividad** y comprobar una sola opción por solicitante y fecha, ausencia de realizados o desactivados entre las opciones nuevas y delegación correcta. Editar una actividad de prueba previamente vinculada y confirmar que conserva su vínculo. Probar en la agenda que los compromisos distintos siguen accesibles y correr el inventario de solo lectura si se requiere.

## Rollback

Usar el SHA previo guardado al inicio. El cambio carece de migraciones y el rollback consiste en recuperar código y reiniciar el servicio. Si se ejecutaron otras migraciones en la misma ventana, aplicar el procedimiento general de recuperación.

```bash
cd /var/www/negocio
git switch --detach "$SGR_ANTERIOR"
sudo nginx -t
sudo systemctl restart laserena
sudo systemctl is-active laserena nginx
git rev-parse HEAD
```
