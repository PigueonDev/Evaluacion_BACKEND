# Matriz final de trazabilidad

Los estados de verificación se refieren al entorno de laboratorio. Los casos **AM** identifican la aceptación municipal pendiente. [Protocolo](ACEPTACION_MUNICIPAL.md) · [Resultados finales](../evidencias/etapa6/README.md)

| Requisito | Implementación | Prueba o evidencia | Aceptación |
| --- | --- | --- | --- |
| Roles, autenticación y aislamiento | `laserena/permisos.py`, permisos API y autorización de adjuntos | `laserena.tests_permisos`, `api.tests`, `tests_scrum70`, Chromium operativo | AM-01, AM-05 |
| Jornada, feriados, ingreso y cupo | `servicios/reglas.py`, calendario por trimestre y transacción de registro | `servicios.tests_auditoria`, flujos de interfaz de etapas 2 y 3 | AM-02, AM-03 |
| Evidencias, aprobación y refresco | Archivos privados, revisiones independientes y actualización de paneles | `qa.urgente_interfaz`, pruebas Nginx/Gunicorn de SCRUM-68/69 | AM-04, AM-05 |
| Cálculo, ausencias, bonos y penalizaciones | `servicios/desempeno.py`, `Meta`, transacciones de oficina | `servicios.tests_scrum70`, `oficina.tests_matriz`, [conciliación](CONCILIACION_MATEMATICA_SCRUM_70.md) | AM-06 |
| Disponibilidad de metas y ponderaciones | Avisos de Coordinación derivados del catálogo y metas efectivas | `qa.scrum70_interfaz`, caso de 85 % y metas faltantes | AM-07 |
| Comparación, reportes y cierre | `servicios/informes.py`, `api/exportar.py` | `servicios.tests_etapa4`, `qa.etapa4_interfaz` y `qa.scrum70_interfaz` | AM-08 |
| Importación revisada | Alta de metas personales por CSV, vista previa y confirmación revalidada | `servicios.tests_etapa4` y `qa.etapa4_interfaz` | AM-09 |
| Territorios, RUT y organizaciones | Catálogos normalizados, unicidad de RUT y relaciones de gobernanza | `institucional.tests_etapa2`, `organizaciones.tests_gobernanza` y `qa.etapa2_migraciones` | AM-10 |
| Notificaciones, salud, Swagger y accesibilidad | Paneles y rutas de coordinación con actualización por sesión | `qa.etapa3_interfaz`, `qa.etapa4_interfaz` y `api.tests` | AM-01, AM-11 |
| Respaldo cifrado y actualización | `deploy/respaldo_sgr.py`, systemd y procedimiento de recuperación | Restauración sintética de etapa 4 y [procedimiento EC2](DESPLIEGUE_EC2.md) | AM-12 |
| Privacidad del paquete de entrega | Exclusión del padrón, semilla sintética y clave demo no fija | Revisión de árbol e historial, prueba de comando demo | Revisión del responsable de datos |
| Entregables profesionales | README, diagramas, manuales, protocolo y guion | [Entrega técnica](ENTREGA_TECNICA.md) | Firma municipal |
| Separación de cuentas TI y CDD; los diez cargos | Perfil municipal explícito, ámbito territorial, exclusión técnica en mantenedores y API | `servicios.tests_perfiles`, Chromium y [matriz de permisos](AUDITORIA_PERFILES_SGR.md) | AM-13 |
| Planificación y Gestión, registro y revisión independiente | Ficha PYG, validaciones transaccionales y refresco del panel | `servicios.tests_perfiles`, capturas 01–02 de perfiles | AM-14 |
| Reasignación de Tubo y diferenciación COS/CDD | Acción territorial DEL con evento y auditoría | `servicios.tests_perfiles`, capturas 03–04 de perfiles | AM-15 |
| Gobernanza y referencias de Oficina | Filtro compartido de organizaciones por territorio en web y REST de Oficina | Accesos directos de `servicios.tests_perfiles` | AM-16 |
| Historia de metas y ponderadores | `VersionMeta`, migración 0015 y edición restringida al trimestre abierto | `servicios.tests_perfiles`, `servicios.tests_matriz` y `oficina.tests` | AM-17 |
| Titularidad de casos y gestiones | Ficha titular asignada al crear, migración 0016 y validación por URL | `servicios.tests_perfiles` | AM-18 |

Los casos de etapa 3 mantienen su condición de propuesta. [Trazabilidad de etapa 3](TRAZABILIDAD_ETAPA3.md)
