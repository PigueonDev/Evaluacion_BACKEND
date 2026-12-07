# Evidencias de SCRUM-70

Las capturas corresponden al caso sintético de conciliación con 92,00 % para Planificación, 77,00 % para Apoyo y 84,50 % de promedio.

| Evidencia | Comprobación |
| --- | --- |
| [Panel del funcionario](70-01-funcionario.png) | Resultado individual de Planificación. |
| [Panel del delegado](70-02-delegado.png) | Promedio de su delegación. |
| [Panel de Coordinación](70-03-coordinacion.png) | Avisos de ponderadores al 85 % y de metas incompletas. |
| [Informe de desempeño](70-04-informe.png) | Resultado compartido con paneles y archivos. |

[Resultados de ejecución](ejecuciones.txt) · [Documento de conciliación](../../docs/CONCILIACION_MATEMATICA_SCRUM_70.md)

Para repetir la prueba, ejecutar `SGR_EVIDENCIAS_DIR=/tmp/sgr70 python manage.py test qa.scrum70_interfaz` con Chromium y Playwright en el entorno de QA. Con `pdftotext` instalado se verifican además los valores extraídos del PDF.
