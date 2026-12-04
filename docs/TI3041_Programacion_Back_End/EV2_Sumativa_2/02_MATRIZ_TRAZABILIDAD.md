# Matriz de trazabilidad — Evaluación Sumativa 2

**Materia:** Programación Back End (TI3041)  
**Evaluación:** Sumativa N.° 2  
**Proyecto:** SGR Delegaciones Municipales de La Serena

La matriz relaciona el requerimiento académico, la implementación en código y la forma de verificarlo.

| ID | Requerimiento | Implementación | Verificación |
|---|---|---|---|
| RF-01 | Administración de municipio, delegaciones, cargos, funcionarios y autoridades | Modelos en `institucional/models.py`; Django Admin y panel `/administracion/` | CRUD en Admin o phpMyAdmin; `cargar_datos_demo` crea las 6 delegaciones |
| RF-02 | Catálogo de servicios municipales | `servicios.models.Servicio`; vistas `catalogo` y `detalle` | `/servicios/` con filtro de categoría y búsqueda `?q=` |
| RF-03 | Períodos de medición | `servicios.models.Periodo` | Admin; período demo 2026 abierto |
| RF-04 | Ítems y metas | `ItemMedicion`, `Meta` | Admin; meta demo ACT-001 objetivo 10 |
| RF-05 | Registro de actividades con código único | `Actividad.codigo_evidencia` (UUID) | `/servicios/actividades/` (solo personal) |
| RF-06 | Agenda colectiva de compromisos | `Compromiso`, `HistorialCompromiso` | `/servicios/agenda/` (solo personal) |
| RF-07 | Evidencias asociadas a actividades | `Evidencia` con archivo, autor y estado | Admin; archivos en `media/evidencias/` |
| RF-08 | Validación de evidencias | `Validacion` (aprobada, rechazada, corrección) | Admin |
| RF-09 | Avance aprobado | `Meta.avance_aprobado` cuenta solo actividades `validada` | Prueba `test_solo_actividad_validada_aporta_al_avance` |
| RF-10 | Porcentaje de cumplimiento con tope | `Meta.cumplimiento` | Prueba unitaria; Panel SGR |
| RF-11 | Resultado ponderado | `Meta.resultado_ponderado` | Modelo `Meta` |
| RF-12 | Semáforo verde / ámbar / rojo | `Meta.semaforo()` | Tabla de metas en `/servicios/dashboard/` |
| RF-13 | Dashboard de indicadores | `servicios.views.dashboard` | KPIs de funcionarios, actividades y compromisos |
| RF-14 | Filtros de actividades, servicios y compromisos | Querysets ORM + lista blanca de `estado`/`categoria` | `?estado=` y `?q=` |
| RF-15 | CRUD administrativo | Django Admin (`/admin/`) y panel `/administracion/` | Superusuario creado con `createsuperuser` |
| RF-16 | Secretos fuera del repositorio | `.env` + `.env.example` + python-dotenv | `.env` está en `.gitignore` |
| RF-17 | Despliegue Amazon Linux EC2 | `deploy/laserena.service`, `deploy/nginx.conf`, Gunicorn | `systemctl status laserena nginx` |
| RF-18 | Base MariaDB/MySQL | `DB_ENGINE=mysql` en settings | phpMyAdmin muestra `sgr_laserena` |
| RF-19 | Identidad visual Municipalidad de La Serena | `templates/base.html`, `static/css/estilos.css` | Portada con Faro, barra negra y encabezado rojo |
| RF-20 | Login de funcionarios | `/acceso/`, cuentas `is_staff` | Botón superior derecho; bloqueo a los 5 intentos |
| RF-21 | Acceso a phpMyAdmin para sedes y recursos | `/phpmyadmin/` + `auth_request` a `/acceso/verificar/` | Sin sesión redirige al login; con sesión abre las tablas |
| RF-22 | Paneles no visibles para visitantes | Decorador `solo_personal`; menú condicionado | Visitante no ve Panel SGR, Actividades, Agenda ni Administración |
| RF-23 | Protección contra inyección SQL | ORM parametrizado, lista blanca, recorte de búsqueda, SQL mode estricto | Pruebas `InyeccionSqlTest` |
| RF-24 | Evidencias no públicas | Vista `archivo_protegido` + `X-Accel-Redirect` | `/media/...` exige login; `/media-protegida/` es interno |

## Tablas MariaDB relevantes

`institucional_municipio`, `institucional_delegacion`, `institucional_cargo`, `institucional_funcionario`, `institucional_autoridad`, `servicios_servicio`, `servicios_itemmedicion`, `servicios_periodo`, `servicios_meta`, `servicios_actividad`, `servicios_evidencia`, `servicios_validacion`, `servicios_compromiso`, `servicios_historialcompromiso`, `servicios_auditoria`.
