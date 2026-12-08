# Pruebas de API móvil · Etapa 8A.2

La batería `api.tests_compromisos` crea usuarios, delegaciones, compromisos y actividades sintéticos en la base de pruebas de Django. Cubre altas, validación y normalización, prevención de duplicados simultáneos, edición parcial, versiones vencidas, cierre, reasignación, paginación, historial, auditoría, rollback transaccional, permisos, aislamiento de actividades, campos por perfil y contrato OpenAPI.

## Comandos

Desde el directorio del proyecto, con las dependencias de `requirements.txt` y un entorno de pruebas:

```bash
python -m pip check
DB_ENGINE=sqlite DEBUG=True python manage.py test api.tests_compromisos --noinput
DB_ENGINE=sqlite DEBUG=True python manage.py test --noinput
DB_ENGINE=sqlite DEBUG=True python manage.py check
DB_ENGINE=sqlite DEBUG=True python manage.py makemigrations --check --dry-run
DB_ENGINE=sqlite DEBUG=True python manage.py spectacular --validate --fail-on-warn
```

En un servidor MariaDB de laboratorio, configura una cuenta de pruebas con permisos para crear y eliminar la base temporal de Django. Define `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST` y `DB_PORT` mediante el entorno de esa sesión. Verifica que el destino sea descartable antes de ejecutar la suite.

```bash
DB_ENGINE=mysql DEBUG=True python manage.py test api.tests_compromisos --noinput
DB_ENGINE=mysql DEBUG=True python manage.py test --noinput
```

Si ejecutas las suites a la vez en Windows, fija un `CACHE_DIR` temporal exclusivo para cada proceso. La caché predeterminada usa archivos y dos procesos que la comparten pueden provocar `WinError 32` en `cache.clear()`.

## Registro local del 8 de diciembre de 2026

El entorno usó Windows, Python 3.14.7, Django 5.2.20 y DRF 3.18.3. El intento de instalar desde el índice no pudo resolver las dependencias con el acceso disponible. El entorno virtual preexistente cumplió `requirements.txt` y pasó `pip check`.

| Ejecución | Resultado |
| --- | --- |
| Línea base SQLite en `982da4dc24967b0ee65574d9e5a5047e16b9db32` | 233 ejecutadas, 232 aprobadas, 1 omitida y 0 fallos o errores. |
| Suite nueva en SQLite | 11 ejecutadas y aprobadas, 0 omitidas, fallos o errores. |
| Regresión completa en SQLite | 244 ejecutadas, 243 aprobadas, 1 omitida y 0 fallos o errores con la configuración habitual. La ejecución auxiliar con hash rápido de contraseñas tuvo el mismo resultado. |
| OpenAPI | `spectacular --validate --fail-on-warn` terminó con código 0. |
| Django | `check` sin incidencias y `makemigrations --check --dry-run` sin cambios. |
| MariaDB | El intento dirigido se detuvo al abrir la conexión a `127.0.0.1:3306` con `OperationalError 2003 / WinError 10013`. No se creó base de pruebas. Quedan pendientes la batería dirigida y la regresión completa en ese motor. |

SQLite no implementa bloqueo de filas con `SELECT FOR UPDATE`. La prueba simultánea comprueba que la contención y el reintento no creen duplicados. Queda pendiente verificar en MariaDB el bloqueo efectivo por fila, incluidos los escenarios de contención y el caso histórico omitido en SQLite. Las verificaciones de EC2 corresponden a la aceptación operativa.

Las primeras ejecuciones en paralelo compartieron la caché de archivos y fallaron con `WinError 32`. El primer intento de separarlas también falló al resolver una ruta relativa fuera del espacio de trabajo. Se repitieron con rutas absolutas distintas dentro del espacio de trabajo.
