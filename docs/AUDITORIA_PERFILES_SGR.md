# Auditoría de perfiles y responsabilidades del SGR

Auditoría de la rama `mejoras/auditoria-sgr` con datos sintéticos. Se revisaron los grupos Django, las rutas web y REST operativas, los controles por objeto y el [descriptor transcrito de los diez cargos](../servicios/matriz.py). La guía municipal original con el alcance de Verificador y Usuario de Consulta queda pendiente de cotejo.

## Hallazgos y correcciones

| Hallazgo | Corrección y resultado comprobado |
| --- | --- |
| PYG tenía metas individuales, pero el grupo Supervisor impedía registrar actividades. | La ficha activa del cargo PYG habilita registro, edición, anulación, tareas y fotografías de sus propias actividades. El panel conserva la supervisión territorial y muestra el contador propio y el cumplimiento oficial con el motor común. El grupo Supervisor conserva sus permisos base. |
| Al combinar registro y supervisión, el mismo usuario podía revisar su actividad o la evidencia de la que era autor. | Se verifica el autor y el titular en la transacción de revisión. Las colas omiten las revisiones propias. La aprobación de una fotografía sigue siendo independiente de la aprobación de la actividad. |
| El privilegio técnico `is_superuser` se convertía en Coordinación Municipal. Coordinación podía gestionar cuentas TI y autorizar la entrada web a phpMyAdmin. | Las cuentas `is_staff` o `is_superuser` quedan fuera de los perfiles, listados y mantenedores municipales, incluso con alguna membresía histórica. La subconsulta de Nginx para phpMyAdmin requiere una cuenta técnica activa con ambos indicadores. CDD gestiona las cuentas y grupos municipales y conserva la supervisión, metas, informes, alertas y auditoría de todas las delegaciones. |
| El delegado podía consultar los compromisos de su delegación. Carecía de un flujo específico para reasignarlos. | Para un compromiso abierto, DEL puede seleccionar un responsable activo de su propia delegación y debe justificar el cambio. Una transacción conserva código y estado, comprueba duplicados, guarda el movimiento en el historial y deja los identificadores previo y nuevo y el autor en auditoría. CDD conserva su edición municipal con auditoría de cambios de delegación o responsable. |
| El catálogo de organizaciones y su gobernanza se consultaban sin acotar territorio. | Listados, contadores, detalles, verificación, formularios, gobernanza y referencias de Oficina se filtran por el territorio de la delegación. Las cartas REST validan las referencias enviadas. CDD revisa el catálogo municipal. Dos delegaciones configuradas con el mismo territorio comparten el catálogo de ese territorio. Compromisos, actividades y Oficina siguen usando su propia delegación. |
| El objetivo y el ponderador de una meta podían sobrescribirse. El mantenedor admitía editar metas personales con el trimestre cerrado. | `servicios.0015_version_meta` conserva una copia de la versión vigente por meta existente en el momento de instalar y registra versiones futuras con objetivo y ponderador. Se comprobó el versionado de edición personal, carga de la matriz y ajustes por ausencia mediante las pruebas listadas abajo. El mantenedor, la importación CSV y la carga de matriz impiden actualizar metas cerradas. |
| Casos y gestiones podían editarse por cualquier funcionario de la misma delegación. | La ficha de quien registra queda como titular del caso. Solo su titular o CDD puede cambiarlo, añadir, editar o desactivar gestiones. Un funcionario solo vincula actividades propias a sus gestiones. Los casos anteriores siguen disponibles para consulta territorial, con escritura a cargo de CDD. |
| Cambios concurrentes podían adjuntar o reenviar evidencias con un estado desactualizado. | La carga y el reenvío obtienen el estado vigente bajo bloqueo, junto con las comprobaciones de propiedad y aprobación. Las revisiones de actividad y fotografía continúan usando sus transacciones independientes. |

La migración conserva la numeración vigente. Para cambios anteriores sobreviven los ajustes de ausencia y la auditoría disponibles. La migración carece de fuentes para reconstruir ponderadores anteriores. Los informes siguen calculando con la meta efectiva del período. Un informe emitido antes de una revisión de metas puede diferir de uno emitido después. Los ponderadores de PYG conservan el total de 85 % ratificado por las celdas revisadas en SCRUM-70. La ratificación municipal dla suma incompleta sigue pendiente. [Conciliación SCRUM-70](CONCILIACION_MATEMATICA_SCRUM_70.md)

## Correspondencia de cargos

| Cargo | Perfil efectivo | Responsabilidad revisada |
| --- | --- | --- |
| CDD · Coordinación de Delegaciones | Administrador | Supervisión municipal, mantenedores, metas, calendarios, períodos, alertas, informes, cierre y auditoría. La cuenta TI se administra por el canal técnico. |
| DEL · Delegado | Supervisor | Revisa actividades y evidencias de otras personas en su delegación. Gestiona Oficina, organizaciones, ausencias y reconocimientos. Reasigna compromisos abiertos del equipo. |
| PYG · Planificación y Gestión | Supervisor con registro propio | Sigue el avance territorial y registra sus metas individuales. Otra persona habilitada revisa su trabajo. Conserva facultades históricas del grupo Supervisor. |
| APA · Apoyo Administrativo | Administrativo | Atención, agenda, inventario y llamadas según los ítems del cargo. |
| COM · Territorial de Organizaciones Comunitarias | Administrativo | Trabajo territorial y asesoría según ítems del cargo. Lectura del catálogo y gobernanza del territorio. Su verificación y edición están reservadas al perfil Supervisor o CDD. La elaboración registral descrita en el descriptor queda para ratificación municipal. |
| SOC · Gestor Social | Administrativo | Registro de casos y gestiones, visitas, derivaciones y beneficios dentro de su ámbito. |
| COS · Coordinador de Servicios Comunitarios | Administrativo | Coordinación operativa con DISERCO, cuadrillas y emergencias. Usa el panel, metas e informes de su ficha y los permisos administrativos territoriales. |
| SEG · Gestor de Seguridad | Administrativo | Registro de gestiones de seguridad y mediación dentro de su delegación. |
| ATP · Atención de Público | Administrativo | Atención presencial y telefónica, registro y derivación territorial. |
| GCP · Gestor de Compras y Proyectos | Administrativo | Registro del trabajo de adquisiciones y proyectos según sus ítems. |
| Verificador · actor de guía | Pendiente de ratificación | La función efectiva de revisión se realiza por Supervisor o CDD según ámbito y autoría. Falta validar si la guía exige una identidad revisora separada. |
| Usuario de Consulta · actor de guía | Pendiente de ratificación | La consulta operativa existente se filtra por rol y delegación. `consulta.demo` usa Supervisor y sus permisos operativos. Falta validar qué datos podría ver un perfil exclusivamente de consulta. |

Los siete cargos Administrativos comparten el mismo grupo técnico. Sus ítems válidos y metas aplicables distinguen el trabajo medible. La auditoría preserva permisos comunes existentes de Oficina. La asignación de facultades exclusivas de un descriptor requiere ratificación, especialmente COM y la supervisión heredada de PYG.

## Matriz efectiva por recurso y acción

**Municipio** equivale a todas las delegaciones. **Delegación** equivale a la ficha activa. **Propio** exige coincidencia de titular o responsable. **Territorio** equivale al catálogo territorial de la delegación. Las acciones de escritura requieren también un estado editable. La columna Administrativo cubre APA, COM, SOC, COS, SEG, ATP y GCP.

| Recurso y acción | CDD | DEL | PYG | Administrativo | Canales |
| --- | --- | --- | --- | --- | --- |
| Actividad y tareas, listar y consultar | Municipio | Delegación por consulta y aprobaciones | Delegación por supervisión; registro propio | Delegación; panel personal propio | Web y REST |
| Actividad, registrar, editar o anular; tarea, cambiar estado | Municipio | Denegado | Propio | Propio | Web y REST |
| Actividad, revisar | Municipio, otra persona | Delegación, otra persona | Delegación, otra persona | Denegado | Web y REST |
| Evidencia, cargar o reenviar | Municipio | Denegado | Propio | Propio | Web |
| Evidencia privada, descargar | Municipio | Delegación | Delegación | Delegación, por permiso de lectura | Web autenticada |
| Evidencia, revisar | Municipio, otra persona | Delegación, otra persona | Delegación, otra persona | Denegado | Web |
| Tubo, consultar | Municipio | Delegación | Delegación | Delegación | Web |
| Tubo, publicar o editar | Municipio | Denegado | Denegado | Publicar en delegación y editar propios | Web |
| Tubo, reasignar con motivo | Edición municipal auditada existente | Solo abiertos a responsable activo de la delegación | Denegado | Denegado al editar | Web |
| Casos y gestiones | Municipio | Sin mantenimiento | Sin mantenimiento | Consultar en la delegación; registrar caso propio y tramitar gestiones del caso propio | Web |
| Oficina de Partes, consultar | Municipio | Delegación | Delegación | Cartas asignadas | Web y REST |
| Oficina de Partes, crear, editar, eliminar | Municipio | Delegación | Delegación | Cambiar seguimiento de cartas asignadas | Web y REST |
| Beneficios, consultar o tramitar | Municipio | Delegación | Delegación | Delegación, con permisos de alta y cambio | Web |
| Ausencias, consultar y registrar/anular | Municipio | Delegación | Delegación | Consulta propia | Web |
| Felicitaciones y reclamos, consultar y registrar/editar | Municipio | Delegación | Delegación | Consulta propia | Web |
| Organizaciones y gobernanza, consultar | Municipio | Territorio | Territorio | Territorio | Web |
| Organizaciones y gobernanza, crear/editar/verificar | Municipio | Territorio | Territorio | Denegado | Web |
| Organizaciones, eliminar o desactivar desde el mantenedor | Municipio | Denegado | Denegado | Denegado | Web |
| Períodos, calendario y metas, configurar | Municipio | Denegado | Denegado | Denegado | Web |
| Matriz, informes y exportaciones; notificaciones y alertas | Municipio | Delegación | Delegación | Informes y notificaciones propias; exportación REST de actividades con el ámbito territorial existente | Web y exportaciones REST disponibles |
| Cierre trimestral, salud y auditoría global | Municipio | Denegado | Denegado | Denegado | Web |
| Cuentas, consultar directorio | Municipio, cuentas municipales | Directorio público interno de su delegación | Directorio público interno de su delegación | Directorio público interno de su delegación | Web administrativa y REST según perfil |
| Cuentas municipales, gestionar; grupos, administrar | Municipio | Denegado | Denegado | Denegado | Web y REST para cuentas |
| phpMyAdmin y cuentas TI | Denegado | Denegado | Denegado | Denegado | Subconsulta Nginx y operación TI |

Las cuentas técnicas y las cuentas sin perfil tienen denegadas las operaciones municipales. Las cuentas de Supervisor o Administrativo sin ficha activa no obtienen un ámbito operativo. La aplicación conserva la lectura territorial de actividades y evidencias para el personal autorizado. El acceso fuera de la delegación o territorio devuelve 404 en las rutas de detalle. Un grupo sin facultad recibe 403. Las páginas de sesión redirigen a autenticación cuando falta un perfil válido. Swagger y el catálogo institucional mantienen su carácter público.

## Límites comprobados y pendientes de aceptación

- Una actividad registrada y pendiente cuenta para el cupo diario. Solo una actividad aprobada y puntuable computa para la meta. Las tareas y la aprobación de fotografías son independientes.
- El motor conserva la jornada computable, siete actividades por día y el tope de 120 % por ítem. El panel sigue actualizando automáticamente con la sesión abierta.
- La migración de titularidad de casos crea una referencia opcional y conserva los casos históricos sin inventar titular. CDD debe tramitar las correcciones de esos casos y acordar su asignación con el área responsable.
- La atribución de un compromiso abierto en el indicador del Tubo sigue al responsable actual. Las actividades ya registradas conservan su titular. Reasignar un compromiso no reabre un cierre ni mueve actividades.
- La atribución de organizaciones con delegaciones que comparten territorio, el reparto de supervisión entre DEL y PYG y el alcance de los actores Verificador y Consulta requieren ratificación municipal. El acceso a registros operativos y adjuntos se debe validar con la instalación de contingencia en EC2 antes de producción.
- No se ejecutaron cambios en la instancia EC2 durante esta auditoría. El ensayo se ejecutó en bases descartables de laboratorio.

## Evidencias y reproducción

Consultar los resultados de [regresión y Chromium](../evidencias/perfiles/README.md). Los casos específicos están en [pruebas web y API](../servicios/tests_perfiles.py) y [recorrido Chromium](../qa/perfiles_interfaz.py). Las pruebas previas de las etapas 2 a 6 siguen cubriendo Nginx/Gunicorn, límite diario, calendario, exportaciones, conciliación y cumplimiento hasta el 120 % por ítem. [Auditoría general](../AUDITORIA_SGR.md)
