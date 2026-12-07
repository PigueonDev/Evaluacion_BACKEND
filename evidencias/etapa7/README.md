# Evidencias de estabilización · Etapa 7

Se usaron base de pruebas y registros sintéticos. La suite de Chromium reproduce etapas 2 y 4, los 22 subcasos de etapa 3 y las regresiones SCRUM-68, SCRUM-69 y SCRUM-70. La auditoría dirigida cubre formularios, metas y paneles, autorización de archivos e instrumentación de consultas. Los procedimientos documentados de solo lectura se ejecutaron en una prueba temporal con MariaDB.

[Resultados y rendimiento](ejecuciones.txt) · [Revisión de exposición](privacidad.txt) · [Diagnóstico operativo](../../docs/ETAPA7_DIAGNOSTICO_OPERATIVO.md)

Para repetir el control dirigido, configurar un entorno descartable y ejecutar `python manage.py test qa.etapa7_auditoria -v 1`. Para repetir los flujos Chromium, instalar Playwright y Chromium y ejecutar:

```bash
SGR_EVIDENCIAS_DIR=/tmp/sgr7-capturas python manage.py test \
  qa.etapa2_interfaz qa.etapa3_interfaz qa.urgente_interfaz qa.etapa4_interfaz qa.scrum70_interfaz
```

La aceptación de la instalación municipal sigue pendiente. [Protocolo y registro de defectos](../../docs/ACEPTACION_MUNICIPAL.md#cierre-de-etapa-7-y-registro-de-defectos)
