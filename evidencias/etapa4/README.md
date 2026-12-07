# Evidencias de etapa 4

Pruebas con cuentas, metas, archivos y actividades sintéticos. Las capturas corresponden a Chromium y SQLite.

| Prueba | Resultado visible |
| --- | --- |
| [Informe comparativo](01-informe-comparativo.png) | Trimestre y funcionario filtrados, comparación histórica y descarga comprobada en Excel y PDF. |
| [Informe de cierre](02-cierre-trimestral.png) | Trimestre cerrado y terminado, con resultados al corte. |
| [Notificaciones en móvil](03-notificaciones-movil.png) | Contador de pendientes y alertas rojas en 390 px. El documento no desbordó horizontalmente. |
| [Errores de importación](04-informe-de-errores.png) | Objetivo inválido y confirmación deshabilitada por ausencia de una vista previa válida. |
| [Vista previa válida](05-vista-previa-valida.png) | Una meta válida antes de confirmar. Chromium confirmó el lote y observó el mensaje de éxito. |
| [Salud administrativa](06-salud-administrativa.png) | Estado de base y almacenamiento visible para Coordinación. |

[Resultados de verificación](ejecuciones.txt)

Para repetir las capturas, instalar Playwright y Chromium en el entorno de pruebas y ejecutar `SGR_EVIDENCIAS_DIR=/tmp/sgr-evidencias python manage.py test qa.etapa4_interfaz`. Usar `DB_ENGINE=sqlite` o una base MariaDB descartable. La suite `python manage.py test` ejecuta además la regresión de permisos, filtros, importación, integridad y cierres.
