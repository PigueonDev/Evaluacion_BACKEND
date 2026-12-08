# Entrega provisional · API móvil del SGR

- API REST 1.0.0. Base de rollback `86e69fa3d744593bbd1c102d6ff1713b94e75a3d`. Revisión de código y pruebas `cf65cbbd46215328a954cc744458cb36aab3110a`. El SHA final de la entrega se obtiene de la revisión que contiene este manifiesto.
- Contrato y compatibilidad: [61 operaciones canónicas](TRAZABILIDAD_API_MOVIL.md), alias heredados conservados y [guía para clientes](INTEGRACION_CLIENTES_MOVILES.md).
- Entorno comprobado: Windows, Python 3.14, Django 5.2.20, DRF 3.18.3, SimpleJWT 5.5.1, PyJWT 2.15.1, drf-spectacular 0.27.2 con sidecar 2024.11.1. La instalación usada incluye Pillow 13.0.0, PyMySQL 1.2.4, Gunicorn 23.0.0, WhiteNoise 6.12.0, python-dotenv 1.2.4, openpyxl 3.1.5 y ReportLab 4.2.5. Los rangos declarados se mantienen en `requirements.txt`.
- Migraciones: sin nuevas migraciones. SQLite migró desde cero y se ensayó `servicios 0017 → 0016 → 0017`.
- Regresión SQLite: 290 ejecutadas, 289 aprobadas, una omitida por bloqueo de fila, cero fallos o errores. [Comandos, medidas y evidencia](PRUEBAS_API_MOVIL.md).
- MariaDB: conexión de laboratorio bloqueada por `OperationalError 2003 / WinError 10013`; falta comprobar migraciones, restricciones y contención efectiva por fila en ese motor.
- Infraestructura: Gunicorn y Nginx pendientes de ensayo Linux. Se comprobó entrega por Django y encabezados X-Accel en pruebas. El análisis automatizado de vulnerabilidades de dependencias quedó pendiente. [Controles y límites comprobados](SEGURIDAD_API_MOVIL.md).
- Integración continua: workflow SQLite y MariaDB descartable validado como YAML local. El resultado de su ejecución en GitHub queda pendiente de comprobación.
- Decisiones municipales pendientes: 85 % de ponderadores PYG, regla de reclamos, adscripción histórica, bajas y colectivos históricos, perfiles de Verificador y Consulta e ingresos tardíos.

## Uso y rollback

Esta revisión permite iniciar la integración iOS y Android con credenciales, archivos y datos sintéticos en un entorno de ensayo. La habilitación para datos municipales requiere verificar MariaDB, infraestructura, vulnerabilidades de dependencias y permisos efectivos en el destino. La candidata es provisional y no se etiqueta para producción.

Para revertir, restaura el SHA de 8A.5 en la instalación de ensayo y verifica los servicios. El cambio de código no requiere revertir el esquema. Mantén la migración 0017 y sus registros. El procedimiento y los requisitos de verificación están en [despliegue y rollback](DESPLIEGUE_EC2.md).
