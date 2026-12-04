# Documento técnico — Evaluación Sumativa 2

**Materia:** Programación Back End (TI3041)  
**Institución:** INACAP  
**Proyecto:** Evolución del sitio de la Ilustre Municipalidad de La Serena  
**Evaluación:** Sumativa N.° 2  
**Período:** Primavera 2026  
**Estudiante:** Cristhopher Rubio  
**Profesor:** Alex Diaz  
**Fecha del documento original:** 29-09-2026  
**Actualización:** 04-12-2026 (rediseño, login de funcionarios, phpMyAdmin y seguridad)

Este documento utiliza exclusivamente datos ficticios de demostración. Las capturas reales de AWS, GitHub, MariaDB/phpMyAdmin y la ejecución final deben agregarse antes de entregar.

---

## 1. Descripción del proyecto

### 1.1 Objetivo

Desarrollar una aplicación web para centralizar el registro, seguimiento, validación y medición de actividades realizadas por funcionarios de las Delegaciones Municipales de La Serena.

El sistema permite registrar actividades y compromisos territoriales, asociar evidencias, validar resultados y consultar indicadores de gestión por funcionario, período y delegación.

### 1.2 Temática elegida

La temática corresponde a la gestión territorial de las Delegaciones Municipales de La Serena. Estas unidades acercan los servicios municipales a los territorios, canalizan solicitudes, coordinan respuestas y permiten realizar seguimiento de compromisos con la comunidad.

Delegaciones ficticias de demostración:

- Avenida del Mar
- Centro
- La Antena
- Las Compañías
- La Pampa
- Rural

### 1.3 Funcionalidades implementadas

- Administración de municipios, delegaciones, cargos, funcionarios y autoridades.
- Catálogo de servicios municipales.
- Configuración de períodos de medición.
- Configuración de ítems y metas.
- Registro de actividades con código único de evidencia.
- Registro de compromisos en agenda colectiva.
- Asociación de evidencias a actividades (PDF, JPG, PNG, WEBP, máximo 5 MB).
- Validación de evidencias mediante aprobación, rechazo o solicitud de corrección.
- Cálculo de avance aprobado, porcentaje de cumplimiento y resultado ponderado.
- Clasificación mediante semáforo verde, ámbar y rojo.
- Dashboard de indicadores (Panel SGR).
- Filtros y búsqueda en actividades, servicios y compromisos.
- Identidad visual de la Municipalidad de La Serena (barra negra, encabezado rojo, Faro, accesos rápidos).
- Login **Acceso funcionarios** (`/acceso/`) con panel `/administracion/` y enlaces a phpMyAdmin por tabla.
- phpMyAdmin publicado en `/phpmyadmin/` y protegido por sesión de personal (Nginx `auth_request`).
- Paneles SGR, Actividades, Agenda y Administración visibles solo para personal autenticado.
- Variables sensibles configurables mediante `.env`.
- Preparación de despliegue con Gunicorn y Nginx en Amazon Linux EC2.

---

## 2. Arquitectura

### 2.1 Arquitectura lógica

```
Navegador web
    |
    v
Nginx (puerto 80)
    |-- /static/            archivos estáticos
    |-- /phpmyadmin/        PHP-FPM, solo con sesión staff
    |-- /media-protegida/   interno (X-Accel-Redirect)
    v
Gunicorn → Django (URLs, vistas, ORM)
    |
    v
MariaDB/MySQL en EC2
    +-- evidencias en media/ (solo personal)
```

En desarrollo local se utiliza SQLite. En Amazon Linux EC2 se utiliza MariaDB/MySQL, configurable mediante variables de entorno.

### 2.2 Estructura de carpetas

```
gestion_municipal_delegacion/
├── laserena/                 # settings, urls, WSGI, seguridad
├── institucional/            # municipio, delegación, cargo, funcionario, autoridades
├── servicios/                # SGR: actividades, metas, evidencias, agenda
├── templates/
├── static/
├── deploy/                   # laserena.service y nginx.conf
├── docs/                     # documentos académicos (esta carpeta)
├── manage.py
├── requirements.txt
├── .env.example
└── README.md
```

### 2.3 Aplicaciones

**institucional:** Municipio, Delegación, Cargo, Funcionario, Autoridad.  
**servicios:** Servicio, Ítem de medición, Período, Meta, Actividad, Evidencia, Validación, Compromiso, Historial, Auditoría.

### 2.4 Base de datos

```
DB_ENGINE=mysql
DB_NAME=sgr_laserena
DB_USER=sgr_user
DB_PASSWORD=CLAVE_DE_LA_BASE
DB_HOST=127.0.0.1
DB_PORT=3306
```

Las credenciales no se almacenan en el repositorio. Se cargan desde `.env` mediante python-dotenv. MariaDB se inicia en modo `STRICT_TRANS_TABLES`.

---

## 3. Instalación y ejecución

### 3.1 Desarrollo local

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py cargar_datos_demo
python manage.py createsuperuser
python manage.py runserver
```

Rutas principales:

- http://127.0.0.1:8000/
- http://127.0.0.1:8000/acceso/
- http://127.0.0.1:8000/servicios/dashboard/ (solo personal)
- http://127.0.0.1:8000/admin/

### 3.2 Amazon Linux EC2

Ver [`04_GUIA_DESPLIEGUE_EC2.md`](04_GUIA_DESPLIEGUE_EC2.md). Resumen:

```bash
sudo dnf install -y python3 python3-pip git mariadb105-server nginx php php-fpm
git clone URL_DEL_REPOSITORIO /var/www/negocio
cd /var/www/negocio
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py cargar_datos_demo
python manage.py createsuperuser
python manage.py collectstatic --noinput
sudo cp deploy/laserena.service /etc/systemd/system/laserena.service
sudo cp deploy/nginx.conf /etc/nginx/conf.d/laserena.conf
sudo systemctl enable --now laserena nginx php-fpm
```

---

## 4. Modelos y relaciones

```
Delegacion 1 ─── N Funcionario
Cargo 1 ─── N Funcionario
Periodo 1 ─── N Meta
ItemMedicion 1 ─── N Meta
Funcionario 1 ─── N Actividad
Actividad 1 ─── N Evidencia
Evidencia 1 ─── N Validacion
Delegacion 1 ─── N Compromiso
Compromiso 1 ─── N HistorialCompromiso
```

Fórmulas en el modelo `Meta`:

- **Avance aprobado:** cantidad de actividades validadas del ítem (y funcionario o cargo).
- **Cumplimiento:** `min(avance / objetivo * 100, tope_cumplimiento)`.
- **Resultado ponderado:** `ponderador * cumplimiento / 100`.
- **Semáforo:** verde si el cumplimiento va al día o adelantado; ámbar si está sobre el umbral; rojo si va atrasado.

---

## 5. Evidencias requeridas para la entrega presencial

| # | Evidencia | Dónde tomarla |
|---|---|---|
| 1 | Instancia EC2 activa | Consola AWS |
| 2 | Terminal SSH | Conexión a la instancia |
| 3 | Aplicación en ejecución | `systemctl status laserena nginx` y el sitio en el navegador |
| 4 | Repositorio GitHub | Código, migraciones, README, `.gitignore`, historial |
| 5 | Modelos Django | `institucional/models.py` y `servicios/models.py` |
| 6 | Migraciones aplicadas | `python manage.py showmigrations` |
| 7 | Tablas y registros en phpMyAdmin | `/phpmyadmin/` autenticado como personal + `sgr_user` |
| 8 | Django Admin o panel `/administracion/` | CRUD de entidades |
| 9 | Pruebas | `python manage.py check` y `python manage.py test` |

---

## 6. Pruebas

Comandos:

```bash
python manage.py check
python manage.py test
python manage.py showmigrations
```

Resultados esperados:

- System check identified no issues.
- Pruebas de período, meta, avance, login, paneles privados e inyección SQL aprobadas.
- Migraciones institucionales y SGR aplicadas.
- Rutas públicas y paneles de personal disponibles.

---

## 7. Conclusiones y limitaciones

El proyecto evolucionó desde un sitio informativo con archivos JSON hacia una aplicación Django con persistencia relacional, administración de entidades, identidad visual municipal, login de funcionarios, phpMyAdmin protegido y un conjunto de cabeceras y reglas contra inyección SQL, fuerza bruta y acceso no autorizado a evidencias.

La versión de EV2 cubre el MVP académico de registro, agenda, medición básica, administración y despliegue. El trabajo posterior (EV3 y EV4) amplía roles, transacciones, API REST y JWT.

Las capturas de AWS, GitHub y phpMyAdmin deben corresponder al ambiente real utilizado durante la revisión presencial.
