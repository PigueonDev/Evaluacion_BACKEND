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
