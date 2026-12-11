# Auditoría técnica del SGR de la Municipalidad de La Serena

Fecha de auditoría: 4 de diciembre de 2026  
Base: `cursor/eva4-integra-swagger-ra-179f` en `92774373e52668dbf6e64a65787ed486af085bb4`  
Rama de trabajo: `mejoras/auditoria-sgr`

La revisión cubrió las reglas y transacciones de actividades y ausencias, el cálculo de la matriz, los mantenedores de metas y territorios, el importador de organizaciones, la autorización de adjuntos y las dependencias Python. Las pruebas usaron bases descartables y registros sintéticos. El Excel municipal del repositorio quedó fuera de la auditoría de datos. La rama se entrega para revisión técnica sin cambios de infraestructura ni despliegue.

## Hallazgos y correcciones

| Área | Defecto observado | Corrección y criterio |
| --- | --- | --- |
| Calendario de la matriz | El avance esperado y los promedios diarios usaban días corridos. | El cálculo usa lunes a viernes y cuenta ambos extremos. El primer día hábil cuenta, el fin de semana mantiene el avance del viernes y el período completo llega al 100 %. Se conserva el porcentaje por objetivo y la ponderación de la matriz. Los feriados quedan fuera de esta regla de calendario. |
| Ejecución, ingreso y cierre | La semana editable comparaba semanas sin validar que la propia fecha fuera hábil y ya hubiera ocurrido. La edición, revisión, tareas y anulación tenían verificaciones distintas para períodos cerrados. | Se conserva la fecha de ejecución informada y el sello de ingreso del sistema. El ingreso acepta una fecha hábil hasta el día local actual dentro de la semana laboral en curso y del período abierto. Las transacciones comprueban el cierre del registro persistido. Web y API comparten la anulación transaccional con auditoría. |
| Siete actividades diarias | El alta bloqueaba al funcionario al verificar el cupo. La edición bloqueaba solo la actividad y podía competir por la última plaza al moverla. | Alta y edición toman el mismo bloqueo del funcionario antes de contar. El máximo se mide por funcionario y fecha de ejecución, excluye anuladas y omite la propia fila al editar. La regresión concurrente usa dos conexiones en MariaDB. |
| Ausencias autorizadas | Se descontaban sábados y domingos. Los redondeos de objetivos sucesivos podían acumularse al revertirlos. El alta y la anulación usaban bloqueos distintos. | Una ausencia vigente reduce el objetivo ajustable según los días laborales disponibles. Se rechazan intervalos sin días hábiles, traslapes y ausencias que consumirían todo el período. Se guarda una base de cálculo para redondear el resultado a dos decimales y restaurarlo al anular. Registro y anulación se serializan por funcionario. |
| Tope por ítem | Una configuración superior a 120 podía elevar el máximo. | Se aplica el menor entre el límite configurado y 120 %. Se conserva la regla de emergencia con su máximo de 100 %, y el tope total del colaborador mantiene su configuración independiente. |
| Metas | Faltaban restricciones persistentes para responsables, duplicados y rangos. | La BD exige un cargo o un funcionario, una meta por responsable, ítem y período, un objetivo positivo y ponderadores entre 0 y 100. Se mantiene la precedencia de una meta personal sobre la del cargo. La migración informa conteos de conflictos y se detiene ante datos ambiguos. |
| Territorios | Las organizaciones guardaban un código de texto y cada fila consultaba el catálogo para mostrar el nombre. | Relación protegida con el catálogo institucional. La migración vincula códigos existentes y conserva los desconocidos como entradas históricas inactivas. Formularios y filtros conservan códigos en la interfaz. Renombrar un territorio conserva el vínculo. |
| Socios activos y directivas | El importador truncaba valores fraccionarios, admitía cronologías incoherentes y podía sobrescribir una organización ya verificada. | Se validan enteros en rango para socios, personalidad jurídica y directiva. Los valores inválidos se registran como ausentes y se contabilizan los defectos de socios y directivas. Se omiten y contabilizan filas con inscripción anterior a la constitución. Se preservan organizaciones verificadas o inactivas durante la reimportación. |
| Adjuntos | La descarga directa comprobaba el grupo del usuario sin verificar el ámbito del archivo. | Los accesos operativos exigen ficha activa, permiso y delegación. El perfil administrativo operativo solo puede descargar sus propios respaldos de reconocimiento. Se bloquean rutas no canónicas y enlaces simbólicos, y se emite `Cache-Control: private, no-store`. |
| Dependencias | La consulta a PyPI con `pip-audit` devolvió 126 avisos en 6 paquetes del entorno inicial, incluido `pip`. El resultado incluye entradas repetidas del catálogo. | La aplicación pasa a Django 5.2 LTS y actualiza Pillow, DRF, SimpleJWT y PyJWT. La comprobación posterior de las dependencias instaladas de la aplicación devolvió cero avisos conocidos en el catálogo consultado. La instalación requiere Python 3.11 o superior. Se verificó con Python 3.12.14. |
| Rendimiento | El resumen repetía el cómputo de avances y la lista de organizaciones consultaba su territorio por fila. | Reutilización del avance por ítem, agregaciones conjuntas e índices de actividad por funcionario y fecha, y por período, ítem y estado. El cupo comprueba la existencia de una séptima fila. |

## Verificación

- Línea base con Django 4.2.30 y SQLite mediante `python manage.py test`. Las **189 pruebas pasaron** en 50,492 s.
- La primera ejecución tras el cambio de calendario encontró dos expectativas que dependían de días corridos. Las pruebas ahora verifican 31 días laborables y una meta de 64,33 para el caso anual sintético. El primer intento simultáneo en dos motores compartió la caché de archivos y produjo interferencia en las pruebas de límites de acceso. Las ejecuciones finales usan directorios de caché independientes.
- Suite final en SQLite: **198 aprobadas y 1 omitida** en 84,994 s. La omitida requiere `SELECT FOR UPDATE`.
- Suite final en MariaDB 11.4.14: **199 aprobadas** en 93,813 s. En la prueba de dos conexiones, un alta y un traslado compitieron por el séptimo cupo. Solo una operación se confirmó.
- En ambos motores se ensayó la migración desde un esquema anterior con registros sintéticos. La prevalidación rechazó un duplicado sin borrarlo. Al retirar el duplicado de prueba se conservó la meta válida, el vínculo territorial, el total de socios y el registro de directiva. Se comprobó la restitución de los códigos de texto al revertir.
- `python manage.py makemigrations --check --dry-run` sin diferencias. `pip check` confirmó que no hay dependencias incompatibles.
- `python manage.py check --deploy` con configuración HTTPS y clave sintéticas avisó sobre HSTS en subdominios y la lista de precarga. Ambas decisiones dependen del dominio municipal y de la cobertura HTTPS de sus subdominios.
- MariaDB 11.4.14 advirtió que la restricción condicional existente de unicidad de RUT por delegación en `Vecino` carece de respaldo en ese motor. Las nuevas restricciones de metas usan comprobaciones y unicidad ordinaria.

### Medición de consultas SQL

SQLite en memoria, fixture sintético, `CaptureQueriesContext`. Las cifras son conteos de consultas, sin extrapolar latencias ni capacidad de producción.

| Operación | Base | Rama de auditoría |
| --- | ---: | ---: |
| Resumen de un funcionario con tres metas (conteo, tubo y emergencia) | 16 | 9 |
| Render de territorios para 25 organizaciones, incluida la consulta del listado | 26 | 1 |

## Revisión previa a una promoción

- Conciliar los objetivos de períodos abiertos con ausencias ya registradas bajo días corridos. La migración conserva los importes y la bitácora histórica. El primer recálculo establece la base a partir del objetivo vigente y la disponibilidad laboral. Por eso una anulación histórica puede diferir de la restitución original por días corridos. Si una meta se edita manualmente, el importe ingresado se toma como el nuevo objetivo efectivo.
- La organización solo tiene un total de socios activos y un número de registro de directiva. Esos campos permiten validar importes y preservar verificaciones. Un padrón individual, cargos, mandatos y vigencias requieren una fuente autorizada y reglas de negocio confirmadas. `Delegacion.territorio` conserva su texto histórico y queda pendiente de una conciliación independiente con el catálogo.
- Los bloqueos de fila se prueban sobre MariaDB. SQLite sirve para el desarrollo y las regresiones funcionales. Las importaciones internas y escrituras directas por ORM deben usar la transacción de actividades para aplicar el límite diario. Queda pendiente revisar las rutas web que usan el ámbito genérico cuando la cuenta carece de ficha y el acceso a herramientas administrativas externas.
- Antes de una migración real, comprobar Python y las versiones instaladas, resolver los conflictos que informe la prevalidación de metas y ensayar copias de respaldo y reversión del entorno. El alcance de la auditoría es el repositorio y sus servicios locales de prueba.

## Etapa 2 · Trazabilidad, calendario y normalización

Base de esta etapa: `f3662538e809394cb559935113a0694c95e3ef49` en `mejoras/auditoria-sgr` (PR #15). Las pruebas y capturas usaron bases descartables y datos ficticios. La revisión de compatibilidad AWS usó la distribución y versiones descritas en el repositorio, sin conectarse a una instancia EC2.

### Fechas de actividad

| Campo | Significado y control |
| --- | --- |
| `fecha` | Día declarado de ejecución. Se valida contra el período abierto, los días computables y la semana local en curso. Queda fijo junto con el período desde que se registra la actividad. |
| `creada_en` | Sello de ingreso generado por el servidor al guardar. El resumen usa este sello para el último ingreso y conserva la fecha de última ejecución por separado. |
| `revisada_en` y `aprobada_en` | La revisión genera un sello en servidor. La API y el detalle muestran la fecha de aprobación cuando la decisión fue aprobar. Una actividad histórica aprobada que carece de sello aparece sin fecha informada. |

El **ingreso tardío** documenta trabajo que ya ocurrió otro día hábil de la misma semana, con una justificación obligatoria. Se conservan la fecha de ejecución, el sello de ingreso real, el revisor, el sello de revisión y el identificador original. El **trabajo retroactivo** consiste en atribuir a una fecha pasada una actividad que no se ejecutó entonces o en alterar la fecha de una actividad ya registrada. Se rechazan ingresos de semanas cerradas, fechas futuras, cambios de ejecución o período y sellos enviados por el cliente. La justificación queda a disposición del supervisor y por sí sola no acredita que se hizo el trabajo. Un error de fecha en un registro pendiente se corrige mediante anulación y un nuevo ingreso válido dentro de la ventana. Los registros aprobados se conservan sin esas ediciones.

La etapa anterior permitía mover actividades pendientes entre días de la misma semana y el resumen rotulaba la última ejecución como último ingreso. Ahora los flujos web y REST comparten la validación, la auditoría incorpora los tres hitos y la prueba de concurrencia enfrenta dos altas por el séptimo cupo. Los cambios posteriores de solicitante en casos y compromisos ya no reescriben actividades aprobadas o anuladas. El comando de solo lectura `python manage.py auditar_fechas_actividad` devuelve conteos de anomalías temporales e ingresos tardíos, sin mostrar datos individuales. Los sellos anteriores se preservan sin inferir fechas faltantes.

### Calendario, organizaciones y datos

- **Calendario.** Administración → Trimestres → Calendario laboral permite registrar por período feriados y jornadas no computables. Se excluyen tanto del avance esperado y las ausencias como de los días admitidos para ejecutar, ingresar o revisar actividades. La base sigue siendo lunes a viernes. No se siembran feriados oficiales sin un calendario confirmado. La configuración se fija al registrar la primera actividad o ausencia o al cerrar el período, para conservar denominadores, historial y objetivos ya aplicados. Las altas y bajas de excepciones se auditan.
- **Organizaciones.** El registro de cada organización separa referencias internas de integrantes, rangos de membresía, directivas, catálogo de cargos y nombramientos. Los nombramientos deben pertenecer a la misma organización y quedar dentro de la vigencia de la directiva y de la membresía. La interfaz bloquea superposiciones de membresías, directivas y ocupaciones del mismo cargo. El número declarado de una directiva histórica se conserva en su propia fila con vigencia desconocida. El total de socios declarado sigue visible como dato de la ficha. La migración no crea integrantes, nombres, cargos ocupados ni períodos a partir de ese total.
- **Territorios.** Delegaciones y compromisos usan claves foráneas protegidas contra eliminación. Los sectores escritos en el flujo de compromisos se vinculan al catálogo y se conservan como entradas pendientes de activación si son nuevos. Se conservó la entrada de texto y sus sugerencias. Un cambio de nombre del catálogo se refleja en sus referencias sin actualizaciones masivas de texto.
- **RUT.** MariaDB no aplicaba la unicidad condicional de `Vecino`. Los RUT informados se guardan en formato canónico y los ausentes como `NULL`, con una restricción única ordinaria por delegación y RUT. El mismo valor puede estar en delegaciones distintas. La migración se detiene ante valores inválidos o grupos duplicados después de normalizar y devuelve solo conteos para conciliación. No borra ni combina fichas.

### Migraciones y reversión

El ensayo parte del esquema de la etapa anterior con un territorio reconocido, un sector histórico, un número de directiva, un RUT sin dato y una colisión entre dos formatos del mismo RUT. Verifica que la prevalidación preserve ambos registros y detenga el cambio. Después de retirar solo el duplicado sintético, prueba el avance y la reversión en ambos motores. La primera reversión en SQLite reveló que el texto territorial antiguo se recreaba como obligatorio antes de repoblarlo. Se ajustó el orden para reconstruir el texto antes de volver a exigirlo.

La reversión recupera los nombres de los territorios desde el catálogo y vuelve a representar los RUT ausentes como cadenas vacías. Los RUT válidos conservan su formato canónico. Los retrocesos que eliminarían calendarios, justificaciones o gobernanza documentada se bloquean para conservar esos datos.

### Compatibilidad AWS y evidencias

La imagen local de Amazon Linux 2023 para x86_64 reportó Python de sistema **3.9.25**, Python de aplicación **3.11.18** y MariaDB **10.5.29**. Instalé las dependencias publicadas de la rama con el Python de aplicación. Con Django **5.2.20** y Gunicorn **23.0.0** se aplicaron las migraciones sobre MariaDB 10.5, pasaron `manage.py check` y `gunicorn --check-config`, y la portada respondió **HTTP 200**. El README de EC2 indicaba crear el virtualenv con `python3`, que seleccionaba 3.9. La guía ahora usa `python3.11`. La versión del virtualenv, la configuración de Nginx, HTTPS y el despliegue de la instancia existente siguen sin inspección directa.

Las capturas de Chromium se generaron automáticamente en una base ficticia. El flujo cubre calendario, rechazo de un feriado, justificación de ingreso tardío, fecha de ejecución bloqueada, aprobación con sellos de días distintos, vigencias y nombramientos y actualización del texto territorial a través de la relación. También se comprobó que Swagger renderiza su esquema con los recursos locales. [Evidencias de interfaz](evidencias/etapa2)

Comandos reproducibles sobre bases de prueba:

```bash
python manage.py test
python manage.py test qa.etapa2_migraciones
SGR_EVIDENCIAS_DIR=/tmp/sgr-capturas python manage.py test qa.etapa2_interfaz
python manage.py makemigrations --check --dry-run
```

La prueba de interfaz requiere Playwright 1.65.3 con Chromium. Puede seleccionarse el ejecutable mediante `SGR_CHROMIUM`. Para MariaDB se usa `DB_ENGINE=mysql` y una instancia local descartable. Las pruebas paralelas deben usar nombres de base y directorios de caché distintos.

### Resultados de etapa 2

| Ejecución | Resultado |
| --- | --- |
| Suite de aplicación en SQLite | 205 aprobadas y 1 omitida por requerir `SELECT FOR UPDATE`. |
| Suite de aplicación en MariaDB 11.4.14 | 206 aprobadas. Incluye el cupo concurrente y la unicidad de RUT al escribir directamente en la base. |
| Ensayo de migración y reversión | 1 aprobado en SQLite y 1 en MariaDB. Incluye la detección de colisiones canónicas de RUT antes de modificar datos. |
| Prueba de interfaz en Chromium | 1 flujo aprobado en SQLite y 1 en MariaDB. Siete capturas generadas en SQLite. |
| Compatibilidad con la pila documentada de EC2 | MariaDB 10.5.29, Python 3.11.18, Django 5.2.20 y Gunicorn 23.0.0 verificados en Amazon Linux 2023. |
| Coherencia de modelos y migraciones | `makemigrations --check --dry-run` sin diferencias. |

## Etapa 3 · Candidata para revisión municipal

Fecha de cierre técnico: 5 de diciembre de 2026. Base de esta etapa: `529a803`. Todas las pruebas de esta etapa se ejecutaron con datos sintéticos y bases descartables.

### Cambios y hallazgos

| Área | Hallazgo | Corrección o decisión |
| --- | --- | --- |
| Swagger en EC2 | El servidor devolvía 403 al bundle de Swagger. El archivo recolectado tenía modo 0640 y Nginx registraba un error de lectura. | El almacenamiento de estáticos usa archivos 0644 y directorios 0755. Un `collectstatic` en destino limpio dejó el bundle en 0644 y un adjunto de prueba en 0640. La comprobación de la candidata se hizo en laboratorio. |
| Tablas en móvil | axe detectó cuatro regiones desplazables sin acceso por teclado, en grupos, cartas, casos y ausencias. | Las cuatro pantallas tienen regiones desplazables con foco y nombre accesible. La repetición dejó cero detecciones automáticas en la muestra de 22 pantallas. |
| Gráficos | La localización de números podía insertar coma decimal en atributos SVG. El nombre del gráfico solo identificaba la serie. | Los atributos geométricos usan formato SVG y las series incluyen una lista textual para tecnologías de asistencia. Se verificaron coordenadas y valores con la configuración es-cl. |
| Permisos territoriales | Las pruebas cubren los tres perfiles, anónimos, cuentas sin perfil y operaciones acotadas por delegación. El catálogo de organizaciones y su historial de gobernanza aplican permisos por recurso, con alcance municipal. | Registrar el alcance existente del catálogo para revisión municipal. Las políticas sobre organizaciones, compromisos y actividades deben evaluarse según el recurso y la acción. |
| Desempeño | El resumen de 20 personas con 600 actividades consumió 221 consultas por invocación en ambos motores. | Se registra la línea base reproducible. Falta medir la latencia del servicio en la infraestructura destinataria con su concurrencia y volumen previstos. |

### Resultados de ejecución

| Ejecución | Resultado |
| --- | --- |
| Suite SQLite | 205 aprobadas y 1 omitida por requerir bloqueo de fila. 160,610 s. |
| Suite MariaDB 11.4.14 | 206 aprobadas. 209,822 s. |
| Chromium y datos sintéticos | 22 de 22 casos propuestos aprobados en ambos motores. En SQLite se generaron 22 capturas, una por caso. También se aprobó el flujo transaccional de etapa 2 en ambos motores y se conservaron siete capturas adicionales. |
| Accesibilidad y responsividad | 22 páginas en Chromium, con anchos alternados de 390 y 1366 px. Todas declararon idioma español y el documento no desbordó horizontalmente en la muestra. axe-core 4.10.3 pasó de cuatro detecciones de foco a cero en las reglas WCAG A/AA ejecutadas. Pendiente la revisión con lector de pantalla y zoom. |
| Vectores matemáticos y gráfico | Tres pruebas aprobadas sin acceso a BD, con nueve vectores de cálculo, cuatro puntos de frontera del semáforo y una regresión de SVG en español. Las suites de ambos motores incluyen además las pruebas de metas, ausencias, reclamos, felicitaciones, emergencias y Tubo. |
| Carga sintética | Siete tiempos por motor para el resumen de equipo. Mediana SQLite 178,91 ms y MariaDB 170,19 ms. Había otras pruebas en el entorno, por lo que las cifras describen las ejecuciones y no establecen una comparación de motores ni un objetivo de servicio. |
| Concurrencia | Cinco repeticiones aprobadas en MariaDB de dos altas simultáneas para el último cupo. Cada ejecución comprobó una confirmación, un rechazo y siete filas finales. |
| Migraciones y recuperación | Un ensayo de migración y reversión aprobado por motor. Sin diferencias de modelos y migraciones. En MariaDB, el dump y la restauración a una base vacía recuperaron 37 de 37 metas y 62 registros de migración. `migrate --check` aprobó en el destino restaurado. |

### Pendientes de aceptación

- Obtener la matriz municipal original anonimizada, con las fórmulas intactas, y cotejar sus resultados. Los ejemplos de esta entrega prueban el comportamiento del motor y el catálogo transcrito. La ponderación de Planificación y Gestión suma 85 %. Falta confirmar ese valor y el ajuste proporcional de emergencia y Tubo con la fuente municipal.
- Ratificar el ingreso tardío justificado. La implementación exige una ejecución real declarada dentro de la semana laboral abierta y conserva su fecha, el ingreso sellado por el servidor y la revisión. Una exigencia municipal de ingreso el mismo día sin excepción sería incompatible con ese comportamiento.
- Validar los 22 casos propuestos con el docente. Los casos originales se reportaron como observados y su detalle no está disponible. La propuesta incluye acceso, filtros, permisos y estados de pantalla. El flujo transaccional complementario aporta evidencia de cambios persistentes.
- Validar en una instancia de ensayo el alcance de organizaciones y gobernanza, la experiencia con tecnologías de asistencia, el rendimiento al volumen previsto y la recuperación conjunta de la aplicación, la BD y los adjuntos.

[Casos y capturas](evidencias/etapa3/README.md) · [Matriz de trazabilidad](docs/TRAZABILIDAD_ETAPA3.md) · [Instalación, migración, respaldo, recuperación y comprobaciones previas](docs/OPERACION_SGR.md) · [Registro de ejecuciones](evidencias/etapa3/ejecuciones.txt)

## Corrección operativa · 5 de diciembre de 2026

### SCRUM-68 · Evidencias privadas y 403

Con Nginx 1.31.10 y Gunicorn 23.0.0 se reprodujo el 403 con dos fotos sintéticas en modo 0640. Django autorizó al delegado y devolvió `X-Accel-Redirect`. El trabajador Nginx abrió la ruta interna con su propio usuario y registró `Permission denied`. El ensayo no inspeccionó la instancia AWS municipal, por lo que allí quedan por confirmar la variable efectiva, los propietarios y las etiquetas SELinux.

La configuración predeterminada deja que el usuario de Gunicorn abra el archivo tras validar la sesión y la delegación. La transmisión conservó 0640 y `Cache-Control: private, no-store`. Las dos imágenes pasaron de 403 a 200 tanto en solicitudes HTTP como en su renderizado en Chromium. Coordinación recibió 200, una delegación ajena recibió 404, la sesión anónima fue redirigida al acceso y una solicitud directa a la ruta interna recibió 404. `MEDIA_X_ACCEL=true` sigue disponible para instalaciones que concedan lectura privada a Nginx. [Guía de AWS](docs/OPERACION_SGR.md#evidencias-privadas-en-aws) · [Evidencia del proxy](evidencias/operativa/nginx-gunicorn.txt)

### SCRUM-69 · Aprobación y cumplimiento

| Causa o regla | Resultado y corrección |
| --- | --- |
| El contador diario mide ingresos y el cálculo mide actividades elegibles. | Antes, el commit `ced8532` mostraba «Sí» en la ficha con el teléfono vacío, aunque el motor devolvía 0 %. Informar el teléfono en ese ejemplo sintético daba 50 %. Ahora la ficha y los paneles distinguen estados, actividades puntuables y motivos de exclusión. |
| Aprobar una foto y aprobar la actividad son operaciones independientes. | Se comprobó que la aprobación de la foto mantiene la actividad pendiente y el cumplimiento en 0 %. La aprobación de la actividad completa produjo 50 % con una meta de 2 y peso 100 %. El servidor conservó su sello y un único evento de auditoría al reenviar la aprobación. |
| Coordinación tenía una vista agregada por definición de meta. Los paneles abiertos conservaban el resultado inicial. | Los indicadores por persona de los tres perfiles usan el mismo resumen de metas, ausencias, ponderadores y reconocimientos. El tablero municipal conserva además la vista de definiciones. Los paneles visibles consultan cada 60 s y al volver a la pestaña, con solicitudes sin caché y sin superposición. Coordinación solicita solo el fragmento de equipo. Las consultas de actividades puntuables se agrupan por ítem. |
| El período abierto más nuevo podía ser futuro. | Los paneles prefieren un período abierto que contenga el día actual. El caso Chromium mantuvo un trimestre futuro abierto y comprobó que los tres paneles usaron el trimestre de la actividad. Si no hay uno en curso, se conserva la visualización del abierto más reciente y el resumen permite seleccionar el período explícitamente. |
| Metas personales y metas de cargo | Se usa la meta personal del mismo ítem y período cuando existe, y se completa con la meta del cargo. `cargar_matriz` provisiona los valores de la matriz transcrita. Crear el trimestre desde el mantenedor por sí solo no carga el catálogo de metas. La ficha avisa si una actividad carece de meta aplicable y el tablero muestra «Sin metas». Las metas se revisan en Coordinación antes de calificar ese trimestre. |
| Delegado y solicitante | El cargo Delegado sigue excluido por la regla vigente, incluso si el registro identifica al solicitante. Nombre y teléfono siguen siendo criterios independientes para los demás cargos. La regla espera ratificación con el requerimiento municipal original. El archivo fuente de fórmulas sigue pendiente; el contraste matemático se limita al catálogo transcrito y a los resultados sintéticos. |
| Límites y excepciones | Se preservaron días laborales, máximo siete actividades diarias y 120 % por ítem. La prueba excluyó una actividad rechazada, una aprobada sin teléfono y una histórica aprobada con tarea incompleta. Solo una actividad aportó avance. La tasa del Tubo conserva como fuente los compromisos. |

[Flujo y capturas](evidencias/operativa/README.md)

### Resultados verificados

| Entorno | Resultado |
| --- | --- |
| Suite completa, SQLite | 205 aprobadas y una omitida por requerir bloqueo de fila. 85,550 s. |
| Suite completa, MariaDB 11.4.14 | 206 aprobadas. 104,023 s. |
| Chromium con SQLite y MariaDB | Un flujo integral aprobado por motor. Se verificó el contador diario, la foto de la propia delegación, las dos transacciones de revisión, el incremento oficial, el refresco en los tres perfiles, la persistencia, el reenvío y el aislamiento. |
| Nginx y Gunicorn | Dos imágenes en 0640 pasaron de 403 a 200 con el cambio de modo de entrega. Se comprobó acceso autorizado y denegaciones en ambos adjuntos. |
| Consultas del resumen de equipo | Con los mismos 20 funcionarios y 600 actividades del ensayo de etapa 3, SQLite pasó de 221 a 141 consultas. Mediana local de siete mediciones después del cambio de 94,25 ms. |
| Esquema | `manage.py check` aprobó y `makemigrations --check --dry-run` no detectó diferencias. |

## Etapa 4 · Consolidación funcional · 7 de diciembre de 2026

Base de trabajo `a5d2818`. Se identificaron las exportaciones existentes de cartas y actividades, el semáforo del motor, la bandeja de aprobaciones, el importador JJVV por comando y la guía de operación. Las extensiones reutilizan los renderizadores Excel/PDF, el cálculo de desempeño y el diseño institucional.

| Entrega | Comportamiento y alcance | Verificación |
| --- | --- | --- |
| Informe de desempeño y comparación | Filtros combinables por persona, delegación, cargo y trimestre. Comparación por persona con un trimestre anterior y diferencias en puntos porcentuales. Tablas paginadas y descargas con el mismo alcance. El histórico se reconstruye con datos disponibles y la ficha vigente. | SQLite, MariaDB y Chromium. La prueba abre el Excel y verifica montos numéricos, ausencia de contactos y filtros cruzados rechazados. |
| Informe de cierre | Excel y PDF de trimestres cerrados y terminados. El objetivo del semáforo toma la fecha de término. El archivo representa el cálculo al generarse. Se conserva la copia administrativa aprobada para registrar el cierre documental. | Exportación PDF de un trimestre cerrado y rechazo de uno abierto. |
| Notificaciones y alertas | Pendientes en el ámbito autorizado. La bandeja distingue registros revisables durante la semana laboral y pendientes propios. Alertas rojo y naranjo con los umbrales del período. La lista se actualiza en la pestaña visible. | Contadores y ausencia de datos de otra delegación. Vista móvil a 390 px. |
| Importación por lotes | Alta de metas personales a través de CSV UTF-8. Vista previa con validación por línea, duplicados dentro del archivo y contra la BD, confirmación ligada a sesión, revalidación transaccional y auditoría. El importador JJVV por comando sigue disponible. | Pruebas en ambos motores de vista previa sin escritura, confirmación, reintento, cambio de estado del trimestre y permisos. |
| Paneles, manuales y salud | Accesos a informes, notificaciones, importación y salud según perfil. Salud administrativa indica disponibilidad de BD y accesibilidad del directorio de evidencias sin mostrar rutas ni configuración. Los manuales describen las tareas por perfil. | Prohibición al delegado, estado degradado en almacenamiento inaccesible y comprobación visual con Coordinación. |
| Respaldo y recuperación | Paquete GnuPG con dump MariaDB, adjuntos, configuración y SHA del código. Verificación de sumas internas y externas, comprobación del archivo de adjuntos y recuperación a destino privado nuevo. | Ensayo sintético real con MariaDB 11.4.14. Se restauró una fila en una base vacía y se compararon adjunto y configuración byte por byte. El verificador rechazó un paquete alterado. |

### Discrepancia de Planificación y Gestión

La transcripción para **Profesional de Planificación y Gestión (PYG)** registra 35 % para TUB, 30 % para SPU, 15 % para RSE y 5 % para EME. El total es **85 %**. El cálculo mantiene los pesos registrados y la suma se muestra en las exportaciones. Queda pendiente cotejar los 15 puntos con la matriz municipal original para distinguir entre una ponderación deliberada y una fila omitida. Esta etapa no modificó esos valores.

### Regresión

- Línea base SQLite en `a5d2818`: 205 pruebas aprobadas y una omitida.
- SQLite final: **209 aprobadas y una omitida** por requerir bloqueo de fila.
- MariaDB 11.4.14 final: **210 aprobadas**. Incluye la regresión de las etapas previas.
- Chromium aprobó el flujo de etapa 4 y la regresión de SCRUM-68 y SCRUM-69 en ambos motores. Las pruebas de aceptación municipal y en EC2 quedan pendientes.

[Evidencias de etapa 4](evidencias/etapa4/README.md) · [Manual del funcionario](docs/manuales/FUNCIONARIO.md) · [Manual del delegado](docs/manuales/DELEGADO.md) · [Manual del coordinador](docs/manuales/COORDINADOR.md) · [Respaldo y recuperación](docs/OPERACION_SGR.md#respaldo-cifrado-de-etapa-4)

## SCRUM-70 · Validación matemática y estabilización · 7 de diciembre de 2026

Se contrastaron las seis observaciones comunicadas de la planilla original con el motor y con resultados sintéticos calculados por separado. El libro no se incluyó en el repositorio.

- Se conservó el **85 %** de Planificación y Gestión y el descuento de reclamos configurable con 20 puntos predeterminados. El valor de −30 % queda sujeto a ratificación municipal. El 125 % bruto del Tubo se limita a 120 % antes de ponderar.
- Las operaciones de cálculo y comparación del semáforo usan decimales. Paneles, informes y exportaciones muestran el mismo resultado oficial. El caso sintético obtiene 92,00 % en Planificación, 77,00 % en Apoyo incluyendo emergencia y 84,50 % de promedio. DISERCO separa 38 puntos de gestión de 18 de cumplimiento tras un reclamo.
- Coordinación recibe avisos de ítems esperados ausentes, ausencia de metas y sumas de ponderadores diferentes de 100 %. Se comprobó que la alerta de 85 % no modifica el cálculo y que una ficha sin metas no aporta al promedio.
- Se corrigió el alcance territorial para fichas de operación ausentes o inactivas. Las regresiones verifican filtros de informes y Excel, acceso cruzado, altas protegidas, CSRF y el flujo privado de evidencias.
- Suite SQLite con 219 casos: **218 aprobados y 1 omitido** por bloqueo de fila. MariaDB 11.4.14: **219 aprobados**. La ejecución dirigida posterior aprobó **11 pruebas en cada motor** y verificó además empates en el redondeo de Tubo y ausencias.
- Chromium ejecutó **cinco flujos de regresión por motor**, incluidos los 22 casos del protocolo propuesto, las evidencias de SCRUM-68/69 y el flujo de etapa 4. El caso nuevo comprobó el valor en tres perfiles, leyó el Excel y extrajo del PDF 92,00 % y 85,00 %.
- `manage.py check` aprobó y `makemigrations --check --dry-run` no detectó diferencias. Queda pendiente aceptación en EC2 y cotejo del alcance del descuento y el ajuste de emergencia con la fuente municipal.

[Conciliación matemática](docs/CONCILIACION_MATEMATICA_SCRUM_70.md) · [Capturas y ejecuciones](evidencias/scrum-70/README.md)

## Etapa 6 · Candidata de entrega · 7 de diciembre de 2026

Base `141cf31`. La candidata queda identificada por la etiqueta anotada `sgr-rc-etapa6`. El PR #15 registra su SHA completo. La aceptación municipal queda pendiente. Esta etapa no cambia las reglas de puntuación, los pesos ni el esquema de base.

- Se sustituyó el README académico por una guía profesional. Se consolidaron las seis etapas, la matriz de trazabilidad, los manuales por perfil, el protocolo de aceptación, el guion y cuatro diagramas que se renderizaron en Chromium.
- Se retiró el padrón JJVV del árbol candidato. El importador sigue disponible para archivos autorizados por ruta. Se reemplazó la semilla de autoridades por fichas sintéticas. El padrón histórico sigue presente en objetos de Git y queda pendiente una decisión municipal sobre su historial.
- Se eliminó la contraseña fija demo del cargador y de Swagger. El comando requiere DEBUG habilitado y una clave definida por el operador. No imprime la clave. Antes de habilitar un servicio existente, revisar las cuentas demo creadas con versiones anteriores.
- La revisión de archivos de texto y del historial alcanzable no detectó coincidencias de claves privadas PEM, identificadores AWS, tokens GitHub o Slack ni URLs de BD con credenciales en los patrones inspeccionados. La revisión no abarcó la instancia ni todos los binarios. Las decisiones sobre datos y exposición histórica se registran por separado.
- Se documentó la actualización manual de `/var/www/negocio`, la conservación de `MEDIA_X_ACCEL=false`, el respaldo cifrado, el temporizador de respaldos y el rollback de código o recuperación en una base separada. Los bloques Bash pasaron validación sintáctica. La operación en EC2 queda pendiente.

| Ejecución final | Resultado |
| --- | --- |
| SQLite | 219 aprobadas y una omitida por requerir bloqueo de fila. |
| MariaDB 11.4.14 | 220 aprobadas. |
| Chromium 156 | Cinco pruebas de interfaz aprobadas por motor, incluidos los 22 subcasos de etapa 3 y las regresiones SCRUM-68, SCRUM-69 y SCRUM-70. |
| Migraciones históricas | Un ensayo explícito de migración y reversión aprobado por motor. |
| Comprobaciones Django | `manage.py check` aprobado. `makemigrations --check --dry-run` sin diferencias. |

**Pendientes de aceptación:** ratificar 85 % en Planificación y Gestión, el descuento de 20 frente a 30 puntos, las reglas de ingreso tardío y los ajustes de emergencia y Tubo. Validar el comportamiento de descarga observado en EC2, la accesibilidad manual y la recuperación integral bajo las condiciones de la municipalidad. Los informes históricos siguen usando la ficha vigente.

[Entrega técnica](docs/ENTREGA_TECNICA.md) · [Aceptación municipal](docs/ACEPTACION_MUNICIPAL.md) · [Revisión de exposición](docs/REVISION_REPOSITORIO.md) · [Resultados finales](evidencias/etapa6/README.md)

### Corrección posterior a etapa 6 · Selector Ingreso al tubo

Base `eed293e`. El selector de actividad renderizaba todas las filas marcadas activas con una etiqueta de solicitante y fecha. El cargador demo reprodujo diez filas válidas para dos responsables y cinco etiquetas distintas en una delegación. La base EC2 queda pendiente de revisión. La guía incluye una consulta de conteos que distingue etiquetas repetidas de copias con los mismos datos.

Se conserva una opción por delegación, solicitante normalizado y fecha comprometida. Las altas excluyen realizados y desactivados, la edición conserva el vínculo existente y la agenda mantiene todas sus filas e historial. Las altas, ediciones y reactivaciones de compromisos validan copias abiertas idénticas después de resolver su territorio; grupos con trabajos distintos conservan sus registros. La API y la transacción rechazan nuevos vínculos no elegibles.

[Corrección, inventario y despliegue en EC2](docs/CORRECCION_SELECTOR_TUBO.md)

Regresión de la corrección: SQLite, **224 aprobadas y una omitida** por requerir bloqueo de fila. MariaDB, **225 aprobadas**. La suite incorpora cinco casos del selector, incluida la reproducción del demo y la validación de solicitudes en el formulario web. `manage.py check` aprobó y `makemigrations --check --dry-run` no detectó cambios.

## Etapa 7 · Preparación para producción · 7 de diciembre de 2026

Base `ad80420`. Se incorporaron documentación, controles de laboratorio y procedimientos de solo lectura. La aplicación y el esquema son los mismos de la base. La candidata `sgr-rc-etapa7` queda pendiente de aceptación en la instancia municipal.

| Área | Resultado de laboratorio y decisión |
| --- | --- |
| Formularios y selectores | Se renderizaron 33 clases y 15 vistas, incluidas las variantes de gobernanza. En 99 selectores y 288 opciones del conjunto sintético no se detectaron valores o etiquetas duplicadas dentro del mismo grupo. La corrección del Tubo y sus cinco pruebas permanecen en la suite. |
| Datos demo | El procedimiento clasifica por procedencia comprobable y separa las coincidencias ambiguas. La vista previa de conteos se ejecutó en MariaDB sintética y solo emitió consultas SELECT. Queda pendiente inventariar los registros reales. No se ejecutó limpieza ni eliminación. |
| Metas y puntaje | Una actividad produjo 50 % con la meta del cargo y 25 % con una meta personal del mismo período. De siete aprobadas, una fue puntuable. Se verificaron seis motivos en las otras seis y la concordancia de resultado en cuatro vistas de panel. |
| Permisos, privacidad y evidencia | Una descarga autorizada coincidió byte a byte mediante SHA-256 con la imagen subida. La ficha inactiva y la ausencia del archivo devolvieron 404. Se revisaron cookies, JWT, permisos y respuesta privada. El inventario de archivos y el ensayo TLS quedan pendientes en la instancia objetivo. |
| MariaDB y paneles | En carga de 5 a 20 fichas, el panel delegado pasó de 71 a 176 consultas y el de Coordinación de 67 a 172. El personal hizo 25 en ambos escenarios. En MariaDB, la mediana con 20 fichas fue 141,12 ms para el delegado y 142,39 ms para Coordinación. La consulta de muestra examinó unas 121 filas mediante lectura de tabla; el índice compuesto figuró entre los candidatos. La capacidad de EC2 sigue pendiente. |
| Git | El escaneo de los archivos de texto y el historial alcanzable no encontró coincidencias en los patrones de claves privadas, identificadores AWS, tokens GitHub o Slack y URLs de BD con credenciales. Se mantiene el hallazgo del padrón histórico y de la contraseña demo anterior en objetos de Git. Se preservó el historial y no se analizaron secretos de la instancia. |

**Regresión final:** SQLite, **224 aprobadas y una omitida** por bloqueo de fila. MariaDB, **225 aprobadas**. Chromium, **cinco flujos por motor**, incluidos los 22 subcasos de interfaz. Auditoría dirigida, **cuatro pruebas aprobadas por motor**. Además pasó una comprobación temporal de los procedimientos de solo lectura en MariaDB y no se detectaron cambios de migración.

**Aceptación pendiente:** población y carga representativas, expedientes demo en la copia municipal, integridad de los adjuntos operativos, TLS, descarga Excel en EC2 y decisiones funcionales de SCRUM-70. El protocolo registra los casos finales y los defectos abiertos. No se desplegó la etapa.

[Diagnóstico operativo](docs/ETAPA7_DIAGNOSTICO_OPERATIVO.md) · [Vista previa demo](docs/ETAPA7_LIMPIEZA_DEMO.md) · [Protocolo y defectos](docs/ACEPTACION_MUNICIPAL.md#cierre-de-etapa-7-y-registro-de-defectos) · [Despliegue EC2](docs/DESPLIEGUE_EC2.md#8-actualizar-a-la-candidata-de-etapa-7) · [Evidencias](evidencias/etapa7/README.md)

## Roles y responsabilidades · 7 de diciembre de 2026

- PYG mantiene el perfil Supervisor y puede registrar sus propias actividades desde la web o la API. La revisión exige otra persona habilitada. El panel conserva el contador diario y actualiza el cumplimiento oficial con el mismo motor del equipo. CDD conserva el ámbito municipal y las cuentas TI quedan fuera de la administración operativa.
- DEL puede reasignar compromisos abiertos a una ficha activa de su delegación, con motivo obligatorio, historial visible y auditoría. Se verificaron el rechazo entre delegaciones, la prohibición al perfil COS y la conservación de código y estado. El catálogo de organizaciones y sus referencias desde Oficina quedan acotados al territorio.
- Los nuevos casos conservan la ficha titular con `servicios.0016_caso_titular`. Sus gestiones y cambios quedan a cargo del titular o Coordinación. Los casos históricos conservan la consulta territorial y Coordinación gestiona sus cambios.
- La migración `servicios.0015_version_meta` conserva objetivos y ponderadores vigentes y futuros, y se ensayó su avance y reversión en SQLite y MariaDB. Se conservan cuentas y membresías. El trimestre cerrado admite consulta. Los valores históricos anteriores a la instalación dependen de los registros preexistentes.
- La línea base SQLite registró 224 aprobadas y una omitida entre 225 casos. La regresión nueva registró 232 aprobadas y una omitida entre 233 casos en SQLite, y 233 aprobadas en MariaDB. Se aprobaron seis pruebas Chromium en cada motor, con el recorrido de perfiles y los 22 subcasos del protocolo propuesto. Se publican cuatro capturas sintéticas y el registro del recorrido.
- El reparto de tareas de Verificador y Usuario de Consulta queda pendiente de cotejo con la guía municipal original. El 85 % de PYG conserva sus ponderadores transcritos. Quedan pendientes las pruebas de aceptación sobre la instalación receptora y el cierre municipal.

[Matriz, hallazgos y decisiones](docs/AUDITORIA_PERFILES_SGR.md) · [Evidencias](evidencias/perfiles/README.md) · [Instalación y rollback en EC2](docs/DESPLIEGUE_EC2.md#9-actualización-de-roles-y-responsabilidades)

## Etapa 8A.2 · API móvil de compromisos e historial · 8 de diciembre de 2026

Base verificada `982da4dc24967b0ee65574d9e5a5047e16b9db32` en `mejoras/etapa8a-api-movil`. La etapa agrega publicación, listado, detalle, edición parcial, historial, actividades y reasignación. Las rutas usan los permisos del SGR, JWT y paginación. El portal y la API comparten el formulario de compromisos y las transacciones de alta y edición. La reasignación conserva la transacción del Delegado y comprueba la versión dentro del bloqueo. Las escrituras registran historial y auditoría.

| Hallazgo | Corrección |
| --- | --- |
| La publicación y edición residían en la vista web y el bloqueo de edición se obtenía mediante una segunda consulta sin filtro territorial. | Extraer transacciones comunes y aplicar el filtro territorial en la consulta bloqueante. |
| Editar un compromiso con actividades vinculadas podía trasladarlo a una delegación incompatible y propagar el solicitante a vínculos históricos de otro ámbito. | Validar el destino de todas las actividades y acotar la propagación al ámbito del compromiso. |
| Las primeras respuestas OpenAPI mostraban un arreglo para los listados paginados. El enum de estado y el ID de operación del listado también generaban avisos. | Documentar el objeto paginado, nombrar el enum del Tubo y asignar un ID único al listado. |

| Archivos | Cambios |
| --- | --- |
| `api/compromisos.py`, `api/urls.py` | Endpoints, validación de entrada, permisos, respuestas por perfil, control de versión y OpenAPI. |
| `servicios/transacciones.py`, `servicios/views.py` | Operaciones compartidas, alcance, bloqueo, historial y auditoría. |
| `servicios/models.py` | Ámbito de propagación a actividades y casos. |
| `laserena/settings.py` | Nombre estable del enum en OpenAPI. |
| `api/tests_compromisos.py` | Pruebas de integración y concurrencia con datos sintéticos. |
| `AUDITORIA_SGR.md`, `docs/DESPLIEGUE_EC2.md`, `docs/API_MOVIL.md`, `docs/PRUEBAS_API_MOVIL.md` | Contrato, registro real, preparación y rollback. |

**Ejecuciones:** línea base SQLite de 233 casos, con 232 aprobados y uno omitido. Las 11 pruebas nuevas aprobaron. La regresión SQLite ejecutó 244 casos, con 243 aprobados y uno omitido. OpenAPI validado sin errores ni advertencias, `check` sin incidencias y sin cambios de migración. MariaDB quedó bloqueado antes de la creación de la base temporal por `OperationalError 2003 / WinError 10013`. La etapa se verificó con datos sintéticos. Quedan pendientes MariaDB y la aceptación en EC2.

[Contrato API](docs/API_MOVIL.md) · [Registro y comandos](docs/PRUEBAS_API_MOVIL.md) · [Rollback en EC2](docs/DESPLIEGUE_EC2.md#10-etapa-8a2--api-móvil-de-compromisos)

## Etapa 8A.3 · Evidencias privadas · 8 de diciembre de 2026

Base verificada `9a11623d7add8bb3186a47e47b3894bbc2e52195` en `mejoras/etapa8a-api-movil`. Se incorporan seis operaciones de lista, carga multipart, detalle, descarga JWT, revisión y reenvío. El flujo de evidencias y la descarga por sesión comparten reglas con la API.

| Hallazgo | Corrección |
| --- | --- |
| La validación permitía una extensión que no correspondía al formato admitido y la subida conservaba el nombre de origen. | Comparar formato decodificado y extensión, verificar imagen y tamaño, retirar etiquetas privadas reconocidas de archivos nuevos y publicar un nombre generado. |
| El archivo se guardaba antes de completar la auditoría y sobrevivía a determinadas reversiones. | Verificar la huella del archivo persistido y compensar su escritura al fallar el almacenamiento o revertirse la transacción. |
| La descarga web dependía del decorador de sesión y la revisión bloqueaba la evidencia sin volver a verificar la delegación. | Reutilizar la entrega de archivos tras autorizar por recurso y credencial. Bloquear la ficha, la actividad y luego la evidencia en las escrituras, con ámbito comprobado bajo bloqueo. |
| El reenvío del portal y los reintentos móviles necesitaban mantener el flujo y su trazabilidad. | Extraer el reenvío del portal y registrar el cambio real. Limitar la clave UUID de carga a actividad y autor con restricción única y huella. |
| Al usar nombres generados en Windows, la validación canónica recibió separadores locales. | Convertir el nombre generado a POSIX antes de verificar ruta y archivos. |

| Archivos | Cambio |
| --- | --- |
| `api/evidencias.py`, `api/urls.py`, `api/compromisos.py` | Endpoints, permisos, documentación OpenAPI y reutilización del manejo de contención. |
| `servicios/models.py`, `servicios/transacciones.py`, `servicios/views.py`, `servicios/migrations/0017_evidencia_idempotencia.py` | Validación, escrituras compartidas, reenvío, limpieza e idempotencia. |
| `laserena/archivos.py`, `deploy/nginx.conf` | Entrega privada compartida, nombres de descarga y defensa contra enlaces en el proxy. |
| `api/tests_evidencias.py` | Suite sintética de evidencias y concurrencia. |
| `AUDITORIA_SGR.md`, `docs/API_MOVIL.md`, `docs/PRUEBAS_API_MOVIL.md`, `docs/DESPLIEGUE_EC2.md` | Contrato, evidencias de prueba, límites y rollback. |

La línea base SQLite registró 243 aprobadas y una omitida entre 244 pruebas. Aprobaron las 17 nuevas. La regresión completa registró 260 aprobadas y una omitida entre 261 pruebas, sin fallos ni errores. Pasaron las comprobaciones de dependencias, Django y OpenAPI, y la migración se ensayó en ambos sentidos en SQLite. MariaDB sigue pendiente por `OperationalError 2003 / WinError 10013`. La entrega Nginx y Gunicorn queda pendiente de validación en un entorno de ensayo. Las pruebas usaron imágenes y almacenamiento sintéticos.

[Contrato móvil](docs/API_MOVIL.md#etapa-8a3--evidencias-privadas) · [Resultados](docs/PRUEBAS_API_MOVIL.md#etapa-8a3--evidencias-privadas) · [Instalación y rollback](docs/DESPLIEGUE_EC2.md#11-etapa-8a3--evidencias-privadas)

## Etapa 8A.4 · Metas, indicadores y notificaciones · 8 de diciembre de 2026

Base GitHub verificada `1005ba9367cbc116155c044c03c524bd242d544f` en `mejoras/etapa8a-api-movil`. Se conservan las diez rutas solicitadas como operaciones de lectura. La API reutiliza el motor oficial, las reglas del calendario, el alcance de informes y los orígenes de avisos del portal.

| Hallazgo | Corrección |
| --- | --- |
| El cálculo colectivo solicitaba metas, avances, reconocimientos y datos de actividad por cada colaborador. | Obtener insumos por lote para el mismo cálculo individual y colectivo. El redondeo del Tubo permanece en la función de modelo compartida. |
| El centro web calculaba pendientes y alertas dentro de la vista HTML. | Extraer los datos compartidos y usar los mismos filtros y semáforo. Reusar el criterio del Tubo para avisos de plazo. |
| Los ceros internos del motor podían confundirse con falta de configuración al exponerlos a clientes. | Enviar nulos en totales sin metas, configuración explícita y valores decimales como cadenas. |
| El nombre OpenAPI `ambito` colisionó con el de compromisos al agregar el esquema colectivo. | Nombrar los dos enums por separado y validar el esquema sin advertencias. |

| Archivos | Cambio |
| --- | --- |
| `api/indicadores.py`, `api/serializers_indicadores.py`, `api/urls.py`, `laserena/settings.py` | Rutas, permisos, filtros, serialización decimal y OpenAPI. |
| `servicios/desempeno.py`, `servicios/models.py` | Insumos por lote, cálculo oficial y calendario precargable. |
| `servicios/informes.py`, `servicios/views.py`, `oficina/transacciones.py` | Reutilización de alcance, notificaciones, plazos y días de ausencia. |
| `api/tests_indicadores.py` | Batería sintética, autorización y medición de consultas. |
| `AUDITORIA_SGR.md`, `docs/API_MOVIL.md`, `docs/PRUEBAS_API_MOVIL.md`, `docs/DESPLIEGUE_EC2.md` | Contrato, resultados, limitaciones y rollback. |

SQLite registró 260 aprobadas y una omitida entre 261 casos en la línea base. Aprobaron las 14 pruebas nuevas. La regresión registró 274 aprobadas y una omitida entre 275 casos, sin fallos ni errores. Pasaron las comprobaciones de dependencias, Django y OpenAPI. MariaDB permanece pendiente por `OperationalError 2003 / WinError 10013`. Sigue pendiente la validación operativa de Gunicorn y Nginx de 8A.3. No hay cambios de esquema en 8A.4. El alcance histórico se atribuye a la ficha vigente, como en los informes. Se conservan el 85 % de ponderadores PYG y la penalización parametrizada por reclamos.

[Contrato](docs/API_MOVIL.md#etapa-8a4--períodos-metas-indicadores-y-notificaciones) · [Pruebas](docs/PRUEBAS_API_MOVIL.md#etapa-8a4--indicadores) · [Rollback](docs/DESPLIEGUE_EC2.md#12-etapa-8a4--consultas-de-indicadores)

## Etapa 8A.5 · Catálogos y aprobaciones · 8 de diciembre de 2026

Base GitHub `7a214f25dd67db706fea8fa13f229ab10161f105` en `mejoras/etapa8a-api-movil`. Se publican catorce consultas con JWT y el ámbito vigente del SGR. El índice expone los catálogos disponibles sin descargar sus registros. Las bandejas reutilizan las transacciones de revisión y reenvío.

| Hallazgo | Corrección o decisión |
| --- | --- |
| La bandeja web ofrecía acciones para actividades de la semana con período cerrado, fecha futura o feriado. | Compartir el criterio de calendario, ámbito y estado entre web y API. Diferenciar si se puede revisar o aprobar. |
| El subtipo se resolvía por su código, que es único solo dentro del tipo. | Validar el par padre-código y usarlo para las etiquetas y la forma de entrega. |
| Los formularios y la API necesitaban los mismos selectores operativos. | Compartir funciones registrables, servicios, unidades, atenciones y organizaciones seleccionables. |
| El colectivo histórico podía variar tras un traslado o baja. | Los casos sintéticos confirmaron la atribución a la ficha vigente y la exclusión del colectivo tras desactivación, con detalle histórico conservado. La reconstrucción de adscripciones requiere ratificación y datos históricos. |

| Archivos | Cambio |
| --- | --- |
| `api/catalogos.py`, `api/aprobaciones.py`, `api/urls.py`, `api/serializers.py` | Contratos, filtros, permisos y selectores móviles. |
| `servicios/catalogos.py`, `servicios/forms.py`, `servicios/models.py`, `organizaciones/selectores.py`, `oficina/forms.py` | Selectores compartidos y vínculo de tipo y subtipo. |
| `servicios/bandejas.py`, `servicios/views.py`, `templates/servicios/aprobaciones.html` | Selección compartida y controles que corresponden a cada estado. |
| `api/tests_catalogos.py`, `api/tests_aprobaciones.py` | Batería sintética y medición de consultas. |
| `AUDITORIA_SGR.md`, `docs/API_MOVIL.md`, `docs/PRUEBAS_API_MOVIL.md`, `docs/DESPLIEGUE_EC2.md` | Resultados, contratos, inventario y rollback. |

La línea base SQLite tuvo 274 aprobadas y una omitida. Aprobaron las 12 pruebas nuevas. La regresión final registró 286 aprobadas y una omitida entre 287 casos, sin fallos ni errores. Django y OpenAPI aprobaron sus comprobaciones. MariaDB sigue pendiente por `OperationalError 2003 / WinError 10013`. No hay migraciones nuevas. Se preservan los pendientes operativos de 8A.3 y la ratificación de Verificador y Usuario de Consulta.

## Etapas 8A.6, 8A.7 y 8A.8 · Candidata REST provisional

Se agregó el contrato generado y versionado de API 1.0.0, con 61 operaciones canónicas trazables. La revisión corrigió la documentación de las respuestas JWT y añadió `Cache-Control: private, no-store` y avisos de despliegue sobre la clave de firma. La prueba integrada recorre autenticación, catálogos, compromiso, tareas, foto, reintento, descarga, aislamiento, revisión, indicador, auditoría y revocación.

SQLite: línea base de 287 casos con 286 aprobados. Candidata de 290 casos con 289 aprobados. Ambas tuvieron una omisión por bloqueo de fila y cero fallos o errores. Pasó la reversión y reaplicación SQLite de 0017. [Seguridad](docs/SEGURIDAD_API_MOVIL.md) · [Manifiesto y rollback](docs/ENTREGA_API_MOVIL.md)

La validación posterior en GitHub Actions aprobó 290 pruebas en MariaDB 11.4.14, sin omisiones, y el ciclo de reversión y reaplicación de 0017. El resultado corresponde al SHA `c5ab60f6dbfd0962d951ae2eb3a4870e9a83403e` en un entorno descartable. Sigue pendiente la validación efectiva del proxy Linux y el escaneo de vulnerabilidades de dependencias. [Resultado de CI](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/runs/48022729513)
  
## Etapa 8B.1–8B.3 · Cliente iOS SGR

La rama iOS conserva como ancestro la candidata REST documental `ef17ffc8cb9dc804d06e5a66afebbe121479baa8`. Las ejecuciones REST 48022729513 y 48022720195 corresponden a `c5ab60f6dbfd0962d951ae2eb3a4870e9a83403e`. Se compararon código, dependencias, migraciones, configuración de CI del backend, 61 operaciones canónicas y contrato OpenAPI. La etapa iOS no requiere una migración de Django ni una actualización del servidor municipal.

Cliente nativo SwiftUI con iOS 16 como mínimo, MVVM, URLSession, Codable y Keychain. Implementa autenticación JWT, restauración y revocación, panel de indicadores oficiales, períodos, avisos y perfil. Los módulos operativos de actividades, compromisos, evidencias, aprobaciones, metas y catálogos quedan identificados como pendientes.

Se corrigió una carrera entre el cierre de sesión y la rotación de JWT. La interfaz permite reintentar una restauración transitoria. El indicador colectivo y los períodos pueden cargarse aunque falle el indicador personal. Se mantiene el porcentaje oficial y la distinción entre cero y ausencia de metas. El perfil carece de capacidades de escritura por acción, por lo que los controles de la API siguen resolviendo la autorización.

El entorno de trabajo es Debian 13. Se repitió la regresión con datos sintéticos. SQLite tuvo 289 aprobadas y una omisión por bloqueo de fila. MariaDB 11.4.14 aprobó las 290. La reversión de 0017 y su reaplicación pasaron en ambos motores.

En la ejecución iOS 48074045968, para `d4fd61a846188ec765e0b467c8f5571e6084828d`, Xcode 16.4 y Swift 6.1.2 compilaron Ensayo y Producción para simulador. Pasaron 14 XCTest y 2 XCUITest. La revisión del paquete de Producción en CI verificó configuración vacía, permisos de fotos y cámara ausentes, ATS sin excepciones y ausencia del modo de demostración. Las evidencias, el entorno observado y sus limitaciones constan en [pruebas iOS](docs/IOS_PRUEBAS.md), junto con la [integración](docs/IOS_INTEGRACION_API.md) y el [procedimiento de desarrollo](docs/IOS_MANUAL_DESARROLLO.md).

## Etapa 8B.2–8B.11 · Operación iOS y laboratorio de integración

El cliente ahora usa el Tubo, actividades vinculadas, tareas, catálogos, cámara, PhotosUI, carga idempotente, descarga privada, reenvío, aprobaciones y paneles oficiales. Los permisos efectivos se entregan como metadatos de lectura. Se agregaron los filtros del Tubo, el filtro de actividades propias y motivos de exclusión. La solicitud de antecedentes ahora coincide con la bandeja de aprobación. Esta rama conserva la API 1.0.0 con 61 operaciones y no cambia las reglas de cálculo ni incorpora migraciones.

La primera regresión detectó tres errores en exportaciones web por el acceso a parámetros de DRF desde una función compartida. La corrección conserva los parámetros de Django y DRF. La segunda regresión ejecutó 292 casos en ambos motores. SQLite aprobó 291, con una omisión por bloqueo de fila. MariaDB aprobó 292. `pip-audit` resolvió 26 dependencias y no devolvió vulnerabilidades conocidas en la fuente consultada. `check --deploy` mantiene dos avisos de política HSTS. La política del destino exige revisión municipal.

El recorrido HTTP con Nginx, Gunicorn, MariaDB y HTTPS pasó con base y datos sintéticos. Se verificaron alta visible en web, actividad y foto privadas, idempotencia, 401/404/413, coincidencia por hash, revisión web y avance de 0 a 100 sin doble aprobación. Los resultados nativos y los límites del laboratorio constan en [pruebas iOS](docs/IOS_PRUEBAS.md). [Procedimiento EC2](docs/DESPLIEGUE_EC2.md#15-laboratorio-y-actualización-autorizada-para-el-cliente-ios-operativo) · [Guion EVA4](docs/manuales/APLICACION_IOS.md)

La comprobación HTTPS desde el simulador respondió 200 antes de lanzar el cliente. En el ensayo sin firma, la app se detuvo al restaurar o iniciar sesión antes de enviar la solicitud JWT. El laboratorio agrega firma local y permisos simulados para el Keychain. Se conserva la separación entre la regresión de simulador, la integración nativa con backend, el iPhone físico y la aceptación municipal.

## Etapa 8C · Primera versión nativa de Android

La rama `mejoras/etapa8c-android` parte de `56be47dc6e660609a366d5580e681881974211be`. La app incorpora autenticación JWT con Android Keystore, perfil, panel oficial, avisos, Tubo, alta de actividades, tareas, evidencia fotográfica privada y bandejas de revisión. Usa Java 17 y requiere Android 8.0 o superior. La API 1.0.0, la app iOS y las migraciones se conservan.

La compilación local con JDK 17.0.21.1, Gradle 8.11.1 y SDK 35 generó los paquetes de depuración, producción sin firma institucional e instrumentación. `apksigner` verificó el APK de depuración. Android Lint encontró primero un atributo de tema que exigía API 27. Se movió al recurso correspondiente y el análisis final obtuvo cero errores. Quedaron cinco avisos de versiones disponibles y uno sobre reglas de respaldo de versiones anteriores a Android 12, en las que el manifiesto establece `allowBackup=false`. El intento inicial de CI llamó al paquete obsoleto `tools` del SDK. El flujo actualizado usa las herramientas instaladas en el ejecutor.

La regresión REST local en SQLite aprobó 107 casos. Se regeneró OpenAPI con validación estricta y el resultado fue idéntico al contrato versionado. La [primera ejecución con las correcciones de Lint](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/runs/48170164648) recibió HTTP 429 al descargar dependencias de Maven Central. CI usa su réplica de Google desde entonces. La [guía de instalación y prueba](mobile/android/README.md) y la [trazabilidad de la API](docs/TRAZABILIDAD_API_MOVIL.md) registran los distintos alcances de verificación.

La [ejecución Android final](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/runs/48171053620) sobre `dc7eea7dd94f954c3fb9dbf8b4886cbf3bc3fafe` compiló ambos paquetes, aprobó Lint y ejecutó cinco pruebas instrumentadas en Android 11 (API 30). Las cinco pasaron, sin fallos, errores ni omisiones. Cubrieron origen HTTPS, límites de lectura, porcentajes y nulos, almacenamiento y borrado JWT en Keystore y navegación de demostración. Se descargó el APK publicado y se verificó su firma. La aceptación en teléfono físico y el recorrido Android con el servidor HTTPS autorizado quedan pendientes. [APK de ensayo](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/runs/48171053620/artifacts/16221503110) · [Resultados de instrumentación](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/runs/48171053620/artifacts/16222377100)

### Android 0.2.0 · Diseño institucional y acceso guardado

Se actualizó la identidad visual del acceso, la navegación, las tarjetas, el panel de cumplimiento y los formularios. El panel usa los porcentajes y estados de la API. Los controles de acceso rápido aplican los mismos permisos del perfil. Guardar la URL puede hacerse sin iniciar sesión. El guardado opcional de usuario y contraseña exige una autenticación exitosa y usa AES-GCM con una clave independiente en Android Keystore y autenticación del origen HTTPS. Cerrar sesión revoca o borra el JWT según el flujo existente. **Olvidar acceso guardado** borra las credenciales elegidas. Se conservó el contrato REST y la actualización se instala en el teléfono.

La compilación local generó los APK de depuración, producción sin firma institucional e instrumentación. Lint registró cero errores y seis avisos conocidos. Las seis pruebas en Android 11 pasaron y cubrieron también cifrado, aislamiento por origen, persistencia tras cerrar sesión y borrado de credenciales guardadas. La primera exportación de capturas falló porque la acción ejecutó por separado las líneas del comando de instrumentación. El flujo posterior ejecuta la validación y captura en un único script. [Primer resultado instrumentado](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/runs/48212013834/artifacts/16242120626) · [Flujo de interfaz 0.2.0](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/runs/48212583371)

La ejecución final sobre `e07f5f9d1e4f770e2d062ad31c3914b022bfb95a` terminó correctamente. Repitió las seis pruebas sin fallos, errores ni omisiones y exportó capturas del panel y el Tubo con datos de demostración. [Capturas y pruebas](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/runs/48212583371/artifacts/16240898515) · [APK 0.2.0](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/runs/48212583371/artifacts/16240508173)

### Android 0.2.1 · Indicadores y revisión de actividades

El panel personal, de delegación y municipal usa una presentación común de hasta dos decimales. Los datos del cálculo oficial, el semáforo y las reglas por cargo se conservan. Android vuelve a consultar al retomar el panel y cada 30 segundos en primer plano. Las consultas de actualización preservan el último indicador ante un fallo transitorio. El detalle de la actividad muestra el estado pendiente junto a los motivos de exclusión devueltos por la API.

La regresión del flujo REST verificó que registrar una actividad o aprobar solo su evidencia conserva 0 % y que aprobar la actividad puntuable lleva el resultado a 100 % en el indicador personal, el de delegación y el municipal del escenario sintético. Una segunda aprobación se rechaza y el total se conserva. También se verificó el resultado del colaborador desde el alcance autorizado del delegado. Pasaron 18 pruebas dirigidas en SQLite, 18 en MariaDB 11.4.14 y siete en Android 11, sin errores ni omisiones. La validación de la actividad reportada por el usuario en EC2 queda pendiente. [APK 0.2.1](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/runs/48814982428/artifacts/16537189739) · [Resultados en Android](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/runs/48814982428/artifacts/16539995477)
