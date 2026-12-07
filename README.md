# Sistema de Gestión de Resultados de La Serena

Aplicación para registrar actividades territoriales, revisar evidencias, calcular el cumplimiento trimestral y emitir informes por funcionario, cargo y delegación. Incluye Oficina de Partes, ausencias, reconocimientos, compromisos del Tubo y organizaciones comunitarias.

La candidata de entrega se identifica con la etiqueta `sgr-rc-etapa6` en la rama `mejoras/auditoria-sgr`. Su aceptación municipal y el despliegue son decisiones separadas. [PR de entrega](https://github.com/PigueonDev/Evaluacion_BACKEND/pull/15)

## Perfiles

| Perfil | Operación |
| --- | --- |
| Funcionario | Registra actividades y evidencias, consulta sus metas e informes y atiende los módulos autorizados. |
| Delegado | Revisa las actividades y evidencias de su delegación, consulta el desempeño del equipo y gestiona los módulos de supervisión. |
| Coordinación | Administra cuentas, delegaciones, metas y períodos. Consulta el desempeño municipal, la salud del sistema y la auditoría. |

## Puesta en marcha local

Requiere Python 3.11 o superior. El entorno objetivo usa Django 5.2, MariaDB, Nginx y Gunicorn. SQLite está disponible para desarrollo y regresión.

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
DB_ENGINE=sqlite DEBUG=True .venv/bin/python manage.py migrate
DB_ENGINE=sqlite DEBUG=True .venv/bin/python manage.py runserver 127.0.0.1:8000
```

Para preparar datos sintéticos en una base descartable, define `SGR_DEMO_PASSWORD` de forma interactiva y ejecuta el cargador. Este exige `DEBUG=True` y una clave de al menos 16 caracteres. El comando muestra las cuentas creadas sin imprimir la clave.

```bash
read -rs -p 'Clave de las cuentas de demostración: ' SGR_DEMO_PASSWORD
printf '\n'
export SGR_DEMO_PASSWORD
DB_ENGINE=sqlite DEBUG=True .venv/bin/python manage.py cargar_datos_demo
unset SGR_DEMO_PASSWORD
```

El importador JJVV recibe un archivo autorizado por ruta explícita. Los padrones municipales se administran fuera de Git. Para probar, usa un archivo sintético con la estructura que indica `python manage.py importar_jjvv --help`.

## Rutas y verificación

| Ruta | Uso |
| --- | --- |
| `/acceso/` y `/panel/` | Inicio de sesión y panel del perfil. |
| `/servicios/informes/` | Informe comparativo y descargas Excel/PDF. |
| `/servicios/informes/cierre/` | Informes de trimestres cerrados y terminados. |
| `/servicios/notificaciones/` | Pendientes y alertas de cumplimiento. |
| `/administracion/salud/` | Salud de base de datos y almacenamiento para Coordinación. |
| `/api/swagger/`, `/api/redoc/`, `/api/esquema/` | Documentación OpenAPI. Los endpoints operativos usan JWT. |

`python manage.py test` ejecuta la suite de aplicación. La guía de entrega identifica los módulos Chromium, los resultados por motor y los requisitos de aceptación.

## Documentación

- [Entrega técnica de las seis etapas](docs/ENTREGA_TECNICA.md) · [Auditoría](AUDITORIA_SGR.md) · [Trazabilidad final](docs/TRAZABILIDAD.md)
- [Arquitectura, entidad-relación, casos de uso y despliegue](docs/DIAGRAMAS.md)
- [Protocolo municipal](docs/ACEPTACION_MUNICIPAL.md) · [Guion de demostración](docs/DEMOSTRACION.md)
- [Funcionario](docs/manuales/FUNCIONARIO.md) · [Delegado](docs/manuales/DELEGADO.md) · [Coordinación](docs/manuales/COORDINADOR.md)
- [Actualización y recuperación en EC2](docs/DESPLIEGUE_EC2.md) · [Operación](docs/OPERACION_SGR.md)
