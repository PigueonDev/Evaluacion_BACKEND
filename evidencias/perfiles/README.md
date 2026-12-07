# Evidencias de la auditoría de perfiles

Datos sintéticos en bases descartables. Python 3.12.14, Django 5.2.20, SQLite y MariaDB 11.4.14. Chromium 156.0.8078.79.

| Ejecución | Resultado obtenido |
| --- | --- |
| Línea base SQLite aislada, `fb24da4` | 225 casos, 224 aprobados y uno omitido por bloqueo de fila. |
| Regresión completa SQLite | 233 casos, 232 aprobados y uno omitido por bloqueo de fila. Duración 156,006 s. |
| Regresión completa MariaDB | 233 de 233 aprobados. Duración 154,756 s. |
| Chromium con SQLite | 6 de 6 pruebas de navegador aprobadas. Incluyen 22 subcasos del protocolo propuesto. Duración 164,377 s. |
| Chromium con MariaDB | 6 de 6 pruebas de navegador aprobadas. Incluyen 22 subcasos del protocolo propuesto. Duración 178,576 s. |
| Casos explícitos de QA | Cinco pruebas de migraciones y auditoría de etapa 7 aprobadas en cada motor. |
| Ensayo de migración y reversión | Se ejecutó `0014 → 0016 → 0014` en ambos motores con una meta versión 7. Se verificaron el objetivo 13,25, el ponderador 48,50, la conservación de la cuenta y la membresía de prueba. La actualización conservó el caso anterior sin asignarle titular. El reverso retiró el esquema adicional y conservó la meta, el caso, la cuenta y su grupo. |

Las pruebas web y REST usan los diez cargos, una cuenta TI con una membresía municipal histórica y una cuenta sin perfil. El recorrido Chromium nuevo cubre PYG, DEL, COS y CDD. [Auditoría y matriz](../../docs/AUDITORIA_PERFILES_SGR.md)

## Capturas del recorrido Chromium con MariaDB

| Caso | Resultado obtenido |
| --- | --- |
| Registro PYG | El panel muestra 1 / 7 y 0,00 % con la actividad pendiente. [Captura](perfiles-01-pyg-pendiente.png) |
| Aprobación independiente | DEL aprueba la actividad y el panel PYG abierto pasa a 15,00 % con el refresco programado. [Captura](perfiles-02-pyg-aprobado.png) |
| Compromiso | DEL reasigna dentro de la delegación y se muestra el motivo en el historial. [Captura](perfiles-03-del-reasignacion.png) |
| COS | Accede a su panel y recibe 403 al abrir el mantenedor de trimestres por URL. [Captura](perfiles-04-cos-denegacion.png) |

El [registro de 22 subcasos con MariaDB](recorrido-protocolo-mariadb.json) conserva resultados de navegación y hallazgos automatizados de accesibilidad. Los nombres `UI-*.png` de ese registro corresponden a los archivos de la ejecución local del protocolo. Las capturas publicadas en esta carpeta corresponden al flujo específico de perfiles.

## Reproducción

Ejecutar con la configuración de laboratorio de SQLite y repetir con las variables `DB_ENGINE=mysql`, `DB_NAME`, `DB_HOST`, `DB_PORT`, `DB_USER` y `DB_PASSWORD` de un servidor descartable MariaDB. Django crea la base de pruebas temporal. Para las capturas, usar un directorio de destino fuera del repositorio.

```bash
python manage.py test --noinput
python manage.py test qa.etapa2_migraciones qa.etapa7_auditoria --noinput
export SGR_EVIDENCIAS_DIR=/tmp/sgr-perfiles-capturas
python manage.py test qa.etapa2_interfaz qa.etapa3_interfaz qa.urgente_interfaz \
  qa.etapa4_interfaz qa.scrum70_interfaz qa.perfiles_interfaz.PerfilesInterfazTest --noinput
```

Axe no informó violaciones en los 22 subcasos del protocolo propuesto en ninguno de los motores con las reglas WCAG A y AA configuradas. La aceptación municipal debe comprobar el flujo con Amazon Linux 2023, Python 3.11, Nginx y Gunicorn de la instalación receptora.
