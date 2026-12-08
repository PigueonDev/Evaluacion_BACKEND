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

## Etapa 8A.3 · Evidencias privadas

Desde la raíz del proyecto, con almacenamiento y base de ensayo:

```bash
python -m pip check
DB_ENGINE=sqlite DEBUG=True python manage.py test api.tests_evidencias --noinput
DB_ENGINE=sqlite DEBUG=True python manage.py test --noinput
DB_ENGINE=sqlite DEBUG=True python manage.py check
DB_ENGINE=sqlite DEBUG=True python manage.py makemigrations --check --dry-run
DB_ENGINE=sqlite DEBUG=True python manage.py spectacular --validate --fail-on-warn
```

La suite crea sus imágenes sintéticas y usa directorios temporales. Cubre carga, listado, detalle, descarga JWT, aislamiento territorial, tokens, ruta no canónica, archivo ausente, enlaces, validación real de imágenes, límites, estado de actividad y tarea, reintentos, carga simultánea, revisión, antecedentes, reenvío, auditoría, limpieza tras rollback y corrupción, no puntuación de una foto por sí sola, descarga web, respuesta X-Accel de Django y OpenAPI, Swagger y ReDoc.

| Ejecución local del 8 de diciembre de 2026 | Resultado |
| --- | --- |
| Línea base SQLite en `9a11623d7add8bb3186a47e47b3894bbc2e52195` | 244 ejecutadas, 243 aprobadas, una omitida, sin fallos ni errores. |
| Pruebas nuevas SQLite | 17 ejecutadas y aprobadas con la configuración habitual. |
| Regresión completa SQLite | 261 ejecutadas, 260 aprobadas, una omitida, sin fallos ni errores. |
| Comprobaciones y migración | `pip check`, `check`, `makemigrations --check --dry-run` y `spectacular --validate --fail-on-warn` aprobaron. En una SQLite temporal se ejecutó `0016 → 0017 → 0016 → 0017`. |
| MariaDB descartable | El intento dirigido sobre `127.0.0.1:3306` falló antes de crear la base temporal con `OperationalError 2003 / WinError 10013`. |

La línea base y la regresión completa usaron un hash de contraseñas rápido solo en el proceso de pruebas. La regresión incluye el caso histórico que requiere `SELECT FOR UPDATE` y se omite en SQLite. Sigue pendiente verificar el bloqueo por fila y la migración en MariaDB. La prueba X-Accel comprueba encabezados en Django. Queda pendiente probar la entrega efectiva por Nginx, así como Gunicorn y `nginx -t`, en un entorno de ensayo. Si Windows no permite crear el enlace simbólico de prueba, la suite simula su resultado en la resolución canónica.

Una primera ejecución dirigida detectó que el nombre devuelto por Django antes de guardar llevaba separadores Windows. Se normalizó a formato POSIX antes de aplicar las comprobaciones de ruta. Las pruebas posteriores cubren esa carga y la descarga web.

## Etapa 8A.4 · Indicadores

```bash
python -m pip check
DB_ENGINE=sqlite DEBUG=True python manage.py test api.tests_indicadores --noinput
DB_ENGINE=sqlite DEBUG=True python manage.py test --noinput
DB_ENGINE=sqlite DEBUG=True python manage.py check
DB_ENGINE=sqlite DEBUG=True python manage.py makemigrations --check --dry-run
DB_ENGINE=sqlite DEBUG=True python manage.py spectacular --validate --fail-on-warn
```

| Verificación del 8 de diciembre de 2026 | Resultado |
| --- | --- |
| Línea base en `1005ba9367cbc116155c044c03c524bd242d544f` | 261 ejecutadas, 260 aprobadas y una omitida, sin fallos ni errores. |
| Pruebas nuevas | 14 ejecutadas y aprobadas con la configuración habitual. |
| Regresión SQLite | 275 ejecutadas, 274 aprobadas y una omitida, sin fallos ni errores. |
| Dependencias, Django y OpenAPI | `pip check`, `check`, `makemigrations --check --dry-run` y `spectacular --validate --fail-on-warn` aprobados. |
| MariaDB descartable | El intento dirigido en `127.0.0.1:3306` se bloqueó antes de crear una base temporal con `OperationalError 2003 / WinError 10013`. |

La línea base y la regresión completa usaron un hasher rápido solo en el proceso de pruebas. Las pruebas verifican metas históricas y efectivas, ausencias y feriados, puntuación y exclusiones, tope, Tubo, reconocimientos, ponderadores PYG, valores nulos, resultados de equipo, perfiles, aislamiento, avisos y contrato JWT en Swagger y ReDoc. La omisión histórica de SQLite corresponde a un caso que exige bloqueo de fila.

La medición de acceso a datos usó `CaptureQueriesContext` sobre peticiones autenticadas con datos sintéticos. Al pasar de 4 a 28 fichas, el indicador municipal mantuvo 10 consultas, el listado de delegaciones 12 y las notificaciones 18. La comparación mide consultas, no tiempos de respuesta. El filtro colectivo por semáforo calcula el ámbito filtrado antes de paginar porque el color se deriva del motor. El catálogo paginado sin semáforo calcula solo las delegaciones de la página.

## Etapa 8A.5 · Catálogos y aprobaciones

Ejecutar con datos sintéticos en una base descartable.

```bash
python -m pip check
DB_ENGINE=sqlite DEBUG=True python manage.py test api.tests_catalogos api.tests_aprobaciones --noinput
DB_ENGINE=sqlite DEBUG=True python manage.py test --noinput
DB_ENGINE=sqlite DEBUG=True python manage.py check
DB_ENGINE=sqlite DEBUG=True python manage.py makemigrations --check --dry-run
DB_ENGINE=sqlite DEBUG=True python manage.py spectacular --validate --fail-on-warn
```

| Verificación del 8 de diciembre de 2026 | Resultado |
| --- | --- |
| Base `7a214f25dd67db706fea8fa13f229ab10161f105` | SQLite: 275 ejecutadas, 274 aprobadas, una omitida, sin fallos ni errores. |
| Suites dirigidas | 12 ejecutadas y 12 aprobadas con la configuración habitual. |
| Regresión SQLite | 287 ejecutadas, 286 aprobadas, una omitida, sin fallos ni errores. |
| Comprobaciones | `pip check`, `check`, `makemigrations --check --dry-run` y `spectacular --validate --fail-on-warn` aprobados. |
| MariaDB descartable | El intento sobre `127.0.0.1:3306` se bloqueó antes de crear la base temporal con `OperationalError 2003 / WinError 10013`. |

La línea base y la regresión completa usaron un hasher rápido solo en el proceso de pruebas. La omisión corresponde al caso anterior que exige `SELECT FOR UPDATE`. Las pruebas dirigidas agrupan JWT, fichas inactivas, catálogos, datos mínimos, funciones por cargo, subtipos compartiendo código, organizaciones, filtros, paginación, permisos, bandejas, períodos cerrados, feriados, tareas incompletas, reenvío, paridad web, historial, OpenAPI, Swagger y ReDoc.

Con `CaptureQueriesContext`, funcionarios mantuvo **4 consultas** con 4 y 24 fichas, y la bandeja de actividades mantuvo **9 consultas** con 1 y 20 actividades. Son recuentos bajo SQLite, sin medición de latencia.

Se verificó que un traslado se atribuye a la delegación vigente al consultar un trimestre cerrado. Una ficha desactivada deja de sumar al colectivo, igual que el panel, y conserva el detalle histórico que usa el informe. Congelar el resultado por delegación de origen requiere una definición municipal y una fuente histórica de adscripción y altas. La etapa conserva las reglas vigentes.

## Etapas 8A.6 a 8A.8 · Verificación de la candidata

| Ejecución | Resultado observado |
| --- | --- |
| Línea base `86e69fa3d744593bbd1c102d6ff1713b94e75a3d` | SQLite: 287 ejecutadas, 286 aprobadas, 1 omitida por bloqueo de fila, 0 fallos o errores. |
| Candidata | SQLite: 290 ejecutadas, 289 aprobadas, 1 omitida por bloqueo de fila, 0 fallos o errores. |
| Pruebas nuevas | Tres aprobadas: flujo completo y aislamiento, contrato servido frente al YAML y acceso anónimo o token inválido, y avisos de clave JWT. |
| Comprobaciones | `pip check`, `check`, `makemigrations --check --dry-run` y `spectacular --validate --fail-on-warn` satisfactorios. |
| Migraciones | Base SQLite temporal migrada completa y reversión y reaplicación de `servicios.0017`. |
| MariaDB local | `DB_ENGINE=mysql DB_HOST=127.0.0.1 DB_PORT=3306 DB_NAME=sgr_rc_sintetica DB_USER=sgr_rc_sintetica python manage.py test api.tests_candidata --noinput` falló al conectar, antes de crear la base, con `OperationalError 2003 / WinError 10013`. |
| Linux y dependencias | WSL informa que Linux no está instalado. Docker, Podman, MariaDB y Nginx ausentes de las herramientas disponibles. `pip-audit` no instalado y `pip index versions pip-audit --timeout 3 --retries 0` no encontró distribución. |

Entorno Windows, Python 3.14, SQLite temporal, hasher rápido solo en el proceso de regresión. Medición de una pasada de `api.tests_candidata.CandidataMovilTest.test_flujo_completo_con_auditoria_y_ambito` con cuatro fichas, un período, una meta, un compromiso, una actividad, una tarea y una imagen diminuta. Se mide la latencia dentro del cliente de pruebas Django, incluida la lectura de la descarga. Se excluye la red y la latencia de proxy.

| Operación | SQL | ms | Bytes de respuesta |
| --- | ---: | ---: | ---: |
| Catálogo de ítems | 7 | 15.0 | 170 |
| Alta de compromiso | 32 | 26.3 | 389 |
| Carga multipart | 19 | 81.4 | 214 |
| Descarga privada | 6 | 13.5 | 78 |
| Bandeja | 9 | 14.7 | 337 |
| Indicador personal | 13 | 25.4 | 1186 |
| Indicador colectivo | 12 | 25.1 | 570 |
| Notificaciones | 16 | 25.4 | 252 |

Los tamaños de fotos reales y la latencia bajo carga requieren ensayos independientes. Para reproducir la suite dirigida: `python manage.py test api.tests_candidata --noinput` en SQLite u otro motor de ensayo. El esquema se regenera con `python manage.py spectacular --validate --fail-on-warn --file docs/openapi/sgr-api.yaml`.

GitHub Actions verificó `c5ab60f6dbfd0962d951ae2eb3a4870e9a83403e` en Ubuntu con MariaDB 11.4.14 descartable. MariaDB ejecutó las 290 pruebas con cero omisiones, fallos o errores, incluidas las pruebas de bloqueo de fila. Se comprobaron la migración inicial, la reversión a 0016 y la reaplicación de 0017. SQLite ejecutó 290 pruebas con 289 aprobadas y una omitida. La primera regresión MariaDB había marcado un fallo de descarga y 12 errores de transacción posteriores. La prueba de descarga pasó al consumir el flujo mediante el cliente Django, preservando la conexión de ensayo. [Resultado de CI](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/runs/48022729513)
