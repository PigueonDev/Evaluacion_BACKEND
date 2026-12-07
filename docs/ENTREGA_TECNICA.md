# Entrega técnica municipal del SGR

**Candidata:** etiqueta anotada `sgr-rc-etapa6` de la rama `mejoras/auditoria-sgr`.

**Commit exacto:** el objeto commit apuntado por la etiqueta y publicado en el PR de entrega. Se obtiene con `git rev-parse 'sgr-rc-etapa6^{commit}'`.

**Estado:** candidata verificada en laboratorio. Aceptación municipal y cambio de servicio pendientes.

**Destino previsto:** Amazon Linux 2023, Python 3.11, Django 5.2, MariaDB, Nginx y Gunicorn.

## Consolidación de etapas

| Etapa | Resultado técnico | Verificación y límites |
| --- | --- | --- |
| 1 · Auditoría base | Calendario de lunes a viernes, límite de siete actividades, ausencias, tope del 120 %, integridad de metas y adjuntos privados. | Pruebas base y finales. Se conserva el detalle de cada ejecución en la auditoría histórica. |
| 2 · Trazabilidad e integridad | Ejecución, ingreso y aprobación como hitos distintos. Feriados, correcciones territoriales, gobernanza y RUT canónico en MariaDB. | Migraciones de ida y vuelta con datos sintéticos en ambos motores, prueba de interfaz y compatibilidad de la pila objetivo en laboratorio. |
| 3 · Auditoría integral | Casos propuestos de interfaz, permisos, pruebas de carga y concurrencia, foco de tablas, gráficos y estáticos de Swagger. | Los 22 casos propuestos pasaron en Chromium. Queda pendiente su aceptación formal en reemplazo del protocolo EVA3. |
| 4 · Consolidación funcional | Informes y cierres Excel/PDF, histórico, alertas, notificaciones, importación de metas, salud y respaldo cifrado. | Regresiones, capturas y restauración de base, archivo y configuración sintéticos. |
| 5 · SCRUM-70 | Conciliación matemática de seis referencias informadas, precisión decimal, avisos de metas y aislamiento de fichas operativas. | Casos independientes y coherencia de paneles y exportaciones. Persisten decisiones municipales sobre penalizaciones y reglas ambiguas. |
| 6 · Entrega definitiva | Documentación consolidada, instructivo EC2, protocolo, guion, revisión de credenciales y regresión final. | Candidata publicada para revisión. Los resultados de laboratorio se registran por motor. |

SCRUM-68 y SCRUM-69 se implementaron entre las etapas 3 y 4. La descarga privada por Gunicorn resuelve el caso reproducido con archivos 0640. La aprobación de una fotografía conserva el estado de la actividad. La aprobación de una actividad puntuable actualiza el cálculo compartido; el panel abierto consulta los cambios periódicamente. [Evidencia de corrección operativa](../evidencias/operativa/README.md)

## Defectos corregidos y riesgos abiertos

| Tema | Estado de entrega |
| --- | --- |
| 403 de evidencias | Reproducido con Nginx y Gunicorn. Se verificó la entrega autorizada con `MEDIA_X_ACCEL=false` y aislamiento. Validar propietarios y SELinux en la instancia objetivo. |
| Swagger en blanco | El bundle se recolecta en modo 0644 y los adjuntos conservan 0640. Volver a comprobar el alias activo en EC2. |
| Aprobación y puntaje | La evidencia y la actividad tienen sus propios estados. La repetición de aprobación no incrementa el puntaje dos veces. |
| Conteo, metas y territorio | Cupo serializado en MariaDB, trazabilidad de fechas, normalización de territorio y RUT y exclusión de fichas operativas sin ámbito activo. |
| Documentación y datos demo | Se retiró el padrón JJVV del árbol candidato y la contraseña fija del cargador. El perfil público no expone nombres de personas a partir de la semilla de demostración. [Revisión de exposición](REVISION_REPOSITORIO.md) |
| Descarga en EC2 | Excel y PDF se completaron y abrieron en Chromium local. Sigue pendiente reproducir el bloqueo reportado en el navegador y proxy de la instancia objetivo. |
| Fórmulas municipales | Planificación y Gestión suma 85 %. El reclamo usa 20 puntos predeterminados y la fuente informó una celda por 30. Quedan pendientes la excepción de ingreso tardío, el ajuste de Tubo y emergencia por ausencias y la exclusión operativa del cargo Delegado. [Conciliación](CONCILIACION_MATEMATICA_SCRUM_70.md) |
| Histórico y capacidad | El histórico usa la adscripción vigente. Quedan pendientes la capacidad en EC2 a volumen real, el recorrido manual de accesibilidad y el ensayo municipal de recuperación integral. |
| Historial del repositorio | El padrón retirado aún puede existir en commits anteriores. Queda pendiente una decisión del responsable municipal sobre la remediación del historial y copias. |

## Referencias de entrega

- [Auditoría histórica y resultados finales](../AUDITORIA_SGR.md)
- [Diagramas](DIAGRAMAS.md) · [Trazabilidad](TRAZABILIDAD.md) · [Evidencias de etapa 6](../evidencias/etapa6/README.md)
- [Protocolo de aceptación](ACEPTACION_MUNICIPAL.md) · [Guion de demostración](DEMOSTRACION.md)
- [Actualización y rollback en EC2](DESPLIEGUE_EC2.md) · [Respaldo y recuperación](OPERACION_SGR.md)
