# Manual del coordinador

## Gestión municipal

1. Abre **Mi panel** para ver el avance por persona y el ámbito municipal. En **Informes de desempeño**, combina los filtros de delegación, cargo, funcionario y trimestre. Compara con un trimestre anterior y descarga Excel o PDF.
2. En **Notificaciones internas**, revisa actividades pendientes y alertas de bajo cumplimiento con el semáforo vigente. En **Salud del sistema** verifica que la base y el directorio de evidencias estén disponibles. Si se requiere revisión, comunica la incidencia al operador técnico.
3. Para el cierre, revisa las metas, ponderadores y pendientes con la delegación. Cierra el trimestre desde el mantenedor cuando corresponda y descarga **Informe de cierre trimestral**. Guarda el PDF y Excel aprobados conforme a la política documental municipal, pues descargas futuras se reconstruyen con los datos disponibles.
4. Revisa el cargo Profesional de Planificación y Gestión. La transcripción vigente suma 85 %. Conserva sus valores hasta cotejarlos con la matriz municipal original.

## Importación de metas personales

1. En **Importar metas personales**, elige un trimestre abierto y prepara un CSV UTF-8 con cabecera `funcionario,item,objetivo,ponderador`. Usa códigos exactos, separador coma y punto decimal. Ejemplo ficticio `QA-001,QA,4.00,20.00`.
2. Valida el archivo. La vista previa muestra hasta 100 filas, con su número de línea y sus errores. Las metas existentes, duplicados, funcionarios con ausencias vigentes y datos inválidos requieren revisión.
3. Confirma solo después de revisar los objetivos y pesos. El sistema vuelve a comprobar el lote y guarda todas las filas juntas. Si la vista previa caduca o cambia el trimestre, vuelve a validar.
4. Usa el mantenedor de metas para los casos individuales que requieren ajustar un objetivo existente o una ausencia. Revisa el total de pesos vigentes después de incorporar metas personales.

[Operación, respaldo y recuperación](../OPERACION_SGR.md)

## Aceptación y paso a operación

Registrar el SHA revisado, los resultados del protocolo y las decisiones pendientes sobre ponderadores o reclamos. Confirmar que un respaldo se pueda verificar y recuperar antes de solicitar la actualización. Los Excel y PDF del cierre se conservan según la política documental y las evidencias se comparten solo por canales autorizados.

[Protocolo municipal](../ACEPTACION_MUNICIPAL.md) · [Actualización de EC2](../DESPLIEGUE_EC2.md)

## Coordinación Municipal y TI

Ingresa con una cuenta municipal del grupo **Administrador** para supervisar todas las delegaciones. El sistema conserva las versiones de objetivo y ponderador desde la instalación de la actualización. Las metas de un trimestre cerrado quedan disponibles para consulta. Usa una cuenta técnica separada para administración de la plataforma y pide al operador que gestione su alta, cambios y acceso a phpMyAdmin. Si registras una actividad en nombre de un funcionario, respeta la separación entre el titular, el autor de la evidencia y la persona que revisa.

[Matriz de permisos y responsabilidades](../AUDITORIA_PERFILES_SGR.md)
