# Protocolo final de aceptación municipal

**Versión:** etiqueta `sgr-rc-etapa6`. Registrar el SHA completo de la versión ensayada.

**Estado inicial:** pendiente de ejecución y firma municipal. Las pruebas automatizadas de laboratorio son evidencia auxiliar.

## Preparación

1. Identificar la instancia de ensayo, fecha, navegadores, versiones y evaluadores técnico y funcional. Configurar HTTPS y una base descartable independiente.
2. Crear datos sintéticos. Preparar un funcionario de cada una de dos delegaciones, sus delegados y una cuenta de Coordinación. Configurar un trimestre en curso, uno cerrado, metas conocidas y una foto de prueba de hasta 5 MB.
3. Elegir una jornada hábil y anotar el día computable para el semáforo. Preparar además casos de feriado, ingreso de otra semana, ausencia, reclamo, felicitación y compromisos del Tubo.
4. Por caso guardar las capturas o archivos bajo el identificador correspondiente. Usar estados **Aprobado**, **Fallido**, **Bloqueado** o **Pendiente**, con resultado obtenido, versión, fecha y responsable del registro. Las descargas de ensayo deben abrirse en los programas utilizados por el municipio.

## Casos

| Caso | Actor y acción | Resultado esperado | Registro inicial |
| --- | --- | --- | --- |
| AM-01 | Los tres perfiles inician sesión y consultan su panel. Probar un usuario anónimo. | Panel correspondiente y denegación de operaciones privadas al anónimo. | Pendiente |
| AM-02 | El funcionario agrega siete actividades válidas y prueba una octava, un feriado y una fecha futura. | Siete registradas y rechazo de los otros intentos. Las pendientes todavía carecen de puntaje oficial. | Pendiente |
| AM-03 | Registrar trabajo anterior en la semana con y sin justificación y probar una semana cerrada. | Justificación obligatoria dentro de la semana vigente. La semana cerrada y la modificación retroactiva de fecha quedan bloqueadas. Ejecución e ingreso conservan sus fechas. | Pendiente |
| AM-04 | Marcar tareas, cargar una foto, revisar la foto y después aprobar la actividad. Repetir la aprobación. | Foto 200 para el delegado de la misma delegación. Revisar la foto no suma puntaje. Una aprobación elegible se registra una vez y actualiza los paneles abiertos. | Pendiente |
| AM-05 | Delegado de otra delegación intenta ver la foto, la actividad y una exportación ajena. | Acceso denegado. La ubicación interna de Nginx tampoco permite acceso directo. | Pendiente |
| AM-06 | Comparar el caso conocido de conteo, emergencia, Tubo, ausencia y reconocimiento. | Cálculo según el vector aprobado, tope 120 %, semáforo al día, restitución de meta al anular y consistencia de promedio, panel y PDF. | Pendiente |
| AM-07 | Coordinación revisa una ficha incompleta y Planificación y Gestión. | Avisos de metas y ponderadores. La suma de 85 % se muestra y se conserva. | Pendiente |
| AM-08 | Filtrar informes por cargo, persona, trimestre y delegación. Descargar Excel y PDF, y obtener el cierre del trimestre terminado. | Descargas completas y archivos legibles con el mismo ámbito y resultados. El cierre rechaza un trimestre abierto. | Pendiente |
| AM-09 | Importar un CSV sintético con errores y otro apto. | Vista previa sin escritura, errores por línea, lote válido guardado al confirmar y reenvío sin duplicados. | Pendiente |
| AM-10 | Revisar calendario y catálogo, vincular una organización a un territorio, registrar membresía y nombramiento. | Validaciones de límites, RUT y vigencia aplicadas. La normalización conserva los enlaces. | Pendiente |
| AM-11 | Abrir Swagger, consultar salud con Coordinación y revisar interfaz con teclado y zoom. | Swagger muestra operaciones, salud exige Coordinación, controles y tablas se pueden recorrer. | Pendiente |
| AM-12 | Restaurar un respaldo cifrado en una base aislada y ensayar el retorno a la versión anterior. | Integridad comprobada y verificación de registros, archivos y acceso. Registrar tiempos de recuperación y medidas para conciliar escrituras. | Pendiente |

## Decisiones y cierre

Registrar responsables y resoluciones sobre los 85 % de Planificación y Gestión, el descuento por reclamos de 20 frente a 30 puntos, el ingreso tardío justificado, el puntaje de emergencia y Tubo durante ausencias y la exclusión del cargo Delegado. Enlazar acta, fecha y fundamento. [Conciliación SCRUM-70](CONCILIACION_MATEMATICA_SCRUM_70.md)

La aceptación requiere la aprobación de casos obligatorios, la revisión explícita de bloqueos y discrepancias, un respaldo recuperable y el visto bueno del responsable técnico y funcional.

**Registro de cierre:** SHA, entorno, fecha, evaluador funcional, evaluador técnico, resultado, excepciones, enlaces de evidencias y firmas.

## Cierre de etapa 7 y registro de defectos

Usar la candidata `sgr-rc-etapa7` y registrar el SHA de la etiqueta. Las pruebas de etapa 7 se ejecutaron con datos sintéticos en laboratorio. Repetir AM-01 a AM-12 contra la copia municipal autorizada. Cada resultado debe quedar vinculado al SHA, al entorno y al rol que lo obtuvo.

| Caso | Comprobación final | Criterio | Resultado municipal |
| --- | --- | --- | --- |
| AM-13 | Recorrer formularios y filtros con los tres perfiles, incluidos homónimos y Administración desde dos delegaciones. | Las opciones tienen valores inequívocos. El Tubo muestra una opción por combinación dentro de cada delegación, conserva vínculos al editar y excluye cerrados de nuevos vínculos. | Pendiente |
| AM-14 | Ejecutar la vista previa de demo contra una copia restaurada. | Inventario reproducible y clasificación aprobada de datos demo, reales, mixtos o indeterminados. La vista previa no cambia datos. | Pendiente |
| AM-15 | Calcular aprobadas sin puntaje y faltantes de metas. | Los motivos se entienden y el mismo funcionario, ítem y trimestre da el mismo resultado en paneles e informes. | Pendiente |
| AM-16 | Validar integridad del respaldo y acceso a evidencias bajo HTTPS. | Una evidencia propia se abre, una ajena se deniega y la huella coincide con el inventario. Examinar faltantes o archivos ilegibles. | Pendiente |
| AM-17 | Medir carga de los paneles con el volumen y concurrencia esperados. | Se registran latencia, tiempos de respuesta y consumo del refresco. El operador valida los umbrales que acordó antes del ensayo. | Pendiente |
| AM-18 | Confirmar fin de sesión, ficha desactivada y accesos de archivo y API. | Cierre y revocación conforme a la vía de acceso. La otra delegación y las fichas inactivas carecen de acceso territorial. | Pendiente |

### Registro de defectos y riesgos de aceptación

Para cada incidencia registrar **ID, caso, severidad, estado, SHA, entorno, perfil, pasos, resultado esperado, obtenido, evidencia, responsable, fecha de corrección y repetición**. Estados propuestos: abierto, en revisión, corregido en laboratorio, verificado en ensayo y cerrado. Mantener adjuntos y datos personales en los canales del municipio.

| ID | Hallazgo | Estado y acción requerida |
| --- | --- | --- |
| EST7-01 | Etiquetas repetidas en Ingreso al tubo por filas con solicitante y fecha compartidos. | Corregido y verificado en laboratorio. Repetir AM-13 en ensayo. |
| EST7-02 | Padrón histórico y contraseña demo anterior accesibles desde el historial publicado. | El árbol vigente queda saneado en esos puntos. El custodio debe decidir sobre accesos, historial y copias. Confirmar cuentas demo y rotación antes de habilitar el servicio. |
| EST7-03 | Planificación suma 85 %, reclamos de 20 frente a 30 puntos y excepciones de ingreso y ausencias pendientes de ratificación. | Decisión funcional pendiente. Vincular el acta y repetir AM-03, AM-06 y AM-15 si se aprueba un cambio. |
| EST7-04 | Una descarga Excel quedó pendiente en EC2 según el reporte del usuario. | Regresión de descarga aprobada en Chromium de laboratorio. Repetir AM-08 tras Nginx con el navegador habitual. |
| EST7-05 | Consultas de equipo crecen con el número de colaboradores. | Medido en laboratorio. El operador debe confirmar capacidad y latencia en ensayo representativo. |
| EST7-06 | La ubicación Nginx efectiva y los permisos de evidencias de la instancia requieren verificación. | Repetir AM-05, AM-11 y AM-16. Verificar TLS y cualquier advertencia de servidores virtuales duplicados. |
| EST7-07 | El histórico reconstruye categorías con el cargo y la delegación vigentes. | Limitación documentada. Validar traslados y cierres con quien custodia el registro documental. |

El acta debe indicar qué casos se aprobaron, qué excepciones recibió la autoridad municipal y qué defectos bloquean la habilitación. Una verificación de laboratorio no equivale a una aprobación municipal.

## Aceptación de roles y responsabilidades

Todos los casos quedan pendientes de ejecución municipal. Registrar el commit, entorno, fecha, resultado obtenido, evidencia sintética y responsable en el registro de aceptación.

| Caso | Recorrido con cuentas de ensayo | Resultado esperado |
| --- | --- | --- |
| AM-13 | Entrar como CDD, consultar dos delegaciones y probar una ruta técnica. Repetir con TI. | CDD ve resultados municipales y carece de acceso técnico. TI se autentica para administración técnica y carece de acceso municipal. |
| AM-14 | Registrar como PYG, adjuntar evidencia y probar autorrevisión por web y API. Un delegado de su delegación aprueba la actividad y se deja abierto el panel PYG. | El contador aumenta al registrar y el cumplimiento después de una aprobación válida. La propia revisión y la segunda aprobación se rechazan. |
| AM-15 | Reasignar un compromiso dentro de la delegación y repetir con un responsable externo, un compromiso cerrado y el usuario COS. | La reasignación válida conserva código y estado y muestra el motivo. Las otras se deniegan. COS conserva su panel operativo y carece de acceso a la administración de períodos. |
| AM-16 | Consultar organizaciones y sus integrantes por URL desde dos territorios. Enviar a Oficina una referencia ajena por REST. | Las referencias ajenas se deniegan y el listado y sus contadores solo muestran el territorio correspondiente. |
| AM-17 | Cambiar objetivo y ponderador de una meta abierta de prueba, comprobar el historial y repetir tras cerrar el trimestre. | Se conservan la versión anterior y la nueva. El trimestre cerrado se consulta y rechaza la edición. |
| AM-18 | Como SOC, registrar un caso y una gestión. Como COS de la misma delegación, consultar el caso e intentar editar por URL. | El titular tramita su caso. El otro funcionario lo consulta y recibe 403 al editar. Coordinación conserva acceso a casos históricos. |
