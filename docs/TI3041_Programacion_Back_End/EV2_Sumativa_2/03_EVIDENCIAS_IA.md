# Evidencias de IA — Evaluación Sumativa 2

**Materia:** Programación Back End (TI3041)  
**Evaluación:** Sumativa N.° 2  
**Herramienta:** Cursor (modelos Grok 4.6 y asistencia posterior)  
**Proyecto:** SGR Delegaciones Municipales de La Serena

La evidencia general del repositorio está también en `EVIDENCIAS_IA.md` (raíz). Esta ficha cubre **solo EV2**, incluido el rediseño, el login de funcionarios, phpMyAdmin y la seguridad del sitio.

## Prompts utilizados

| # | Prompt (resumen) | Qué se aplicó |
|---|---|---|
| 1 | Transformar el proyecto Django desde JSON hacia modelos ORM | Apps `institucional` y `servicios` con ForeignKey y ManyToManyField |
| 2 | Diseñar entidades para delegaciones, funcionarios, actividades, metas y evidencias | `institucional/models.py` y `servicios/models.py` |
| 3 | Configurar variables de entorno para MySQL/MariaDB | `laserena/settings.py` + `.env.example` |
| 4 | Preparar despliegue en Amazon Linux EC2 con Gunicorn y Nginx | `deploy/laserena.service` y `deploy/nginx.conf` |
| 5 | Adaptar el diseño a la identidad de la Municipalidad de La Serena | `templates/base.html`, `static/css/estilos.css`, portada con Faro |
| 6 | Agregar un login en una esquina que lleve a phpMyAdmin para modificar sedes y recursos | `/acceso/`, `/administracion/`, Nginx `auth_request` |
| 7 | Ocultar los paneles SGR a los visitantes y proteger el sitio contra inyección SQL y robo de datos | `solo_personal`, CSP, bloqueo de login, evidencias privadas, rate limit |

## Respuestas obtenidas

La asistencia de IA propuso:

- Mantener las dos aplicaciones existentes.
- Crear modelos relacionados mediante ForeignKey y ManyToManyField.
- Registrar todos los modelos en Django Admin.
- Utilizar migraciones y consultas ORM.
- Cargar datos ficticios mediante un comando Django.
- Separar secretos mediante `.env`.
- Preparar archivos systemd y Nginx para Amazon Linux.
- Proteger phpMyAdmin con la sesión de Django, no dejarlo abierto a internet.
- No concatenar SQL: usar ORM, listas blancas y recorte de búsquedas.

## Aplicación en el desarrollo

Las propuestas se aplicaron en:

- `institucional/models.py`, `institucional/views.py`, `institucional/admin.py`
- `servicios/models.py`, `servicios/views.py`, `servicios/admin.py`
- `servicios/management/commands/cargar_datos_demo.py`
- `laserena/settings.py`, `laserena/seguridad.py`, `laserena/permisos.py`, `laserena/archivos.py`
- `deploy/laserena.service`, `deploy/nginx.conf`
- `templates/` (base, acceso, panel, dashboard, catálogo)
- `docs/TI3041_Programacion_Back_End/EV2_Sumativa_2/`

Toda respuesta se revisó. Antes de cada entrega se ejecutó `python manage.py check` y `python manage.py test`.
