# Evidencias operativas de SCRUM-68 y SCRUM-69

Los usuarios, actividades y archivos de la prueba son ficticios.

- [Registro pendiente y contador diario](01-registro-sin-puntaje.png)
- [Delegado visualiza la fotografía desde Django](02-delegado-visualiza-foto.png)
- [Panel del funcionario tras el refresco](03-cumplimiento.png)
- [Panel del delegado tras el refresco](04-cumplimiento.png)
- [Panel de coordinación tras el refresco](05-cumplimiento.png)
- [Nginx devuelve 403 con X-Accel y archivos privados](nginx-accel.png)
- [Nginx muestra las dos fotos con transmisión autorizada desde Gunicorn](nginx-stream.png)
- [Respuestas y error de lectura en el proxy](nginx-gunicorn.txt)

El archivo `qa/urgente_interfaz.py` ejecuta el flujo en una base de pruebas. Para repetirlo, instalar Playwright y Chromium y ejecutar `SGR_EVIDENCIAS_DIR=/tmp/sgr-operativa python manage.py test qa.urgente_interfaz`. Usar `DB_ENGINE=sqlite` o las variables de conexión a una instancia MariaDB descartable. Se pueden usar directorios separados para las capturas de ambos motores. El reloj de Chromium se adelanta 60 segundos para esperar el refresco sin recargar la página. La prueba examina los datos persistidos después del envío y el reenvío.
