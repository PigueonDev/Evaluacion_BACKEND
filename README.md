# Ilustre Municipalidad de La Serena — sitio informativo Django
# Sistema de Gestión de Resultados (SGR) · Evaluaciones Sumativas 3 y 4

## Qué incluye
Proyecto Django con tres aplicaciones (`institucional`, `servicios` y `organizaciones`) para registrar delegaciones, funcionarios, actividades, evidencias, compromisos, períodos de medición y organizaciones comunitarias. Toda la operación se hace con Django Templates y Bootstrap: **Django Admin está desactivado**.

### Evaluación Sumativa 3
- **Autenticación:** login, logout, bloqueo tras 5 intentos fallidos y vistas protegidas.
- **Perfiles con Grupos de Django:** `Administrador` (coordinación, crea usuarios), `Supervisor` (delegado) y `Administrativo` (funcionario). La migración `institucional/0006_roles_a_grupos` traslada el antiguo campo `rol` a grupos (el rol "consulta" pasa a Supervisor) y `0007` elimina el campo. Los permisos de cada grupo se definen en un solo módulo, `laserena/permisos.py` (matriz por perfil y por acción), y se sincronizan tras cada `migrate`. La matriz vigente se ve en `/administracion/grupos/`.
- **Panel por perfil** en `/panel/`.
- **Mantenedores CRUD (4, grupo de 2 integrantes):** usuarios y grupos (`/administracion/usuarios/`, `/administracion/grupos/`), organizaciones comunitarias (`/organizaciones/`), cartas de Oficina de Partes (`/oficina/cartas/`: folio correlativo, derivación, estado y respuesta) y beneficios para niños (`/oficina/beneficios/`: RUT chileno validado por módulo 11 y único en todas las delegaciones). Todos con búsqueda, filtros y paginación.
- **Transacción "Registrar actividad"** (`servicios/transacciones.py`, `transaction.atomic`): actividad + tareas preparatorias + auditoría. Las tareas no suman; la actividad suma al cumplimiento solo con todas sus tareas realizadas y la aprobación del Supervisor. Tope 120 % por ítem, máximo 7 actividades por día, ingreso solo dentro de los 5 días hábiles de su semana; al cerrar la semana todo queda bloqueado y no se traspasa.
- **Transacción "Registrar ausencia"** (`oficina/transacciones.py`, `transaction.atomic`): ausencia + ajuste proporcional de las metas del período (crea la meta personal si solo existe la del cargo) + registro del semáforo antes/después + auditoría. Si algo falla no queda nada a medias. Se puede anular y las metas se restituyen.
- **Recuperación de contraseña por correo con token** (`/acceso/recuperar/`): enlace firmado de un solo uso que vence en una hora. Se envía por SMTP de Gmail (contraseña de aplicación en `.env`: `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`) en HTML y texto, solo a cuentas activas con ese correo. Sin credenciales, los correos se guardan en `correos_enviados/` y el sitio sigue funcionando; un error SMTP se registra en el log sin romper la página.

### Evaluación Sumativa 4: API RESTful
App `api` con Django REST Framework (vistas basadas en funciones con `@api_view`), autenticación JWT con SimpleJWT y documentación Swagger/OpenAPI con drf-spectacular.

| Recurso | Endpoints | Operaciones |
|---|---|---|
| JWT | `/api/token/`, `/api/token/renovar/`, `/api/token/verificar/`, `/api/token/revocar/`, `/api/yo/` | obtener, renovar (con rotación), verificar, revocar, perfil actual. Las rutas anteriores (`refresh/`, `verify/`, `blacklist/`) siguen respondiendo, pero no aparecen en Swagger |
| Mantenedor 1: usuarios | `/api/usuarios/`, `/api/usuarios/<id>/` | GET, POST, PUT, DELETE (escritura solo Administrador) |
| Mantenedor 2: cartas de Oficina de Partes | `/api/cartas/`, `/api/cartas/<id>/` | GET, POST, PUT, DELETE |
| Transacción «Registrar actividad» | `/api/actividades/`, `/api/actividades/<id>/`, `.../tareas/<id>/`, `.../revision/` | consultar, registrar (atómica, con tareas), modificar, anular (DELETE), marcar tarea, aprobar o rechazar |
| Exportaciones | `/api/cartas/exportar/excel/` y `/pdf/`, `/api/actividades/exportar/excel/` y `/pdf/` | Excel (openpyxl) y PDF (ReportLab); también con botones en `/oficina/cartas/` y `/servicios/actividades/` |
| Documentación | `/api/swagger/`, `/api/redoc/`, `/api/esquema/`, `/api/schema/swagger/`, `/api/schema/redoc/` | Swagger y ReDoc se abren sin token. **Authorize** usa el esquema BearerAuth: se pega solo el `access` de `POST /api/token/` |

El perfil **Administrador** recibe todos los campos. **Supervisor** y **Administrativo** (perfil Usuario) solo reciben campos públicos de su delegación: nunca contraseñas, correos, teléfonos ni contactos personales, tampoco en Excel o PDF. Todas las respuestas son JSON y en español; los errores usan el formato `{"error": {"codigo", "tipo", "mensaje", "detalle"}}` y los listados `{"total", "siguiente", "anterior", "resultados"}`. Solo el par de credenciales (`username`, `password`) y los tokens (`access`, `refresh`) conservan los nombres del estándar JWT. Las recomendaciones de seguridad obtenidas con IA y su prueba están en `EVIDENCIAS_IA.md` (sección 8).

Prueba rápida:

```bash
curl -s -X POST http://127.0.0.1:8000/api/token/ -H "Content-Type: application/json" \
     -d '{"username": "admin.demo", "password": "Serena-demo-2026"}'
curl -s http://127.0.0.1:8000/api/cartas/ -H "Authorization: Bearer <access>"
```

Integrantes: Cristhopher Rubio y Rodrigo Maximiliano Álvarez Montero.

## Requisitos
- Python 3.11 o superior
- SQLite para desarrollo local o MariaDB/MySQL para EC2

## Instalación y ejecución
En PowerShell, desde la carpeta del proyecto:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py cargar_matriz
python manage.py cargar_datos_demo
python manage.py importar_jjvv datos\base-datos-jjvv-sin-verificar.xlsx
python manage.py runserver
```

Cuentas demo (clave `Serena-demo-2026`), una por cargo de la matriz municipal:

| Cuenta | Cargo | Perfil |
|---|---|---|
| `admin.demo` | Coordinación de Delegaciones | Administrador |
| `delegado.demo` | Delegado | Supervisor |
| `consulta.demo` | Profesional de Planificación y Gestión | Supervisor |
| `funcionario.demo` | Territorial de Organizaciones Comunitarias (código COM1) | Administrativo |
| `apoyo.demo` | Apoyo Administrativo | Administrativo |
| `social.demo` | Gestor Social | Administrativo |
| `coserco.demo` | Coordinador de Servicios Comunitarios | Administrativo |
| `seguridad.demo` | Gestor de Seguridad | Administrativo |

Pruebas: `python manage.py test` (incluye las reglas de la transacción, permisos por grupo, mantenedores de la Oficina de Partes y beneficios, la transacción de ausencias e importación).

Abrir http://127.0.0.1:8000/

## Rutas
| URL | Aplicación | Vista |
|---|---|---|
| `/` | institucional | Inicio / presentación |
| `/autoridades/` | institucional | Autoridades y delegaciones (ORM) |
| `/servicios/` | servicios | Catálogo filtrable (ORM) |
| `/servicios/<slug>/` | servicios | Ficha de trámite |
| `/servicios/panel-municipal/` | servicios | Panel municipal: metas y semáforo (solo Administrador; `/servicios/dashboard/` redirige aquí) |
| `/servicios/actividades/` | servicios | Actividades y filtros (solo personal) |
| `/servicios/actividades/nueva/` | servicios | Registrar actividad con período abierto (SCRUM-10) |
| `/servicios/actividades/codigo/` | servicios | Consultar el código de evidencia según ámbito (SCRUM-15) |
| `/servicios/casos/` | servicios | Casos de atención y hasta tres gestiones (SCRUM-12) |
| `/servicios/agenda/` | servicios | Agenda ordenada y filtrable (SCRUM-16) |
| `/servicios/agenda/nueva/` | servicios | Publicar compromiso en el ámbito autorizado (SCRUM-16) |
| `/servicios/agenda/resumen/` | servicios | Resumen de pendientes, próximos, vencidos y realizados (SCRUM-18) |
| `/servicios/consulta/` | servicios | Consulta operativa de solo lectura (SCRUM-21) |
| `/servicios/aprobaciones/` | servicios | Supervisor aprueba o rechaza actividades de su delegación |
| `/servicios/matriz/resumen/` | servicios | Resumen de la matriz: cumplimiento ponderado, semáforo y ranking por colaborador (SCRUM-18) |
| `/acceso/` | institucional | Login (solo cuentas con grupo SGR) |
| `/acceso/recuperar/` | institucional | Recuperación de contraseña por correo con token |
| `/panel/` | institucional | Dashboard según el grupo |
| `/oficina/cartas/` | oficina | CRUD de cartas de Oficina de Partes |
| `/oficina/beneficios/` | oficina | CRUD de beneficios para niños |
| `/oficina/ausencias/` | oficina | Transacción Registrar ausencia |
| `/oficina/felicitaciones-y-reclamos/` | oficina | Felicitaciones y reclamos escritos que suman o descuentan cumplimiento |
| `/administracion/` | institucional | Dashboard del Administrador |
| `/administracion/usuarios/` | institucional | CRUD de usuarios |
| `/administracion/grupos/` | institucional | CRUD de grupos y matriz de permisos por perfil |
| `/administracion/cargos/` | institucional | Cargos de la matriz, perfil, sigla y metas del trimestre |
| `/administracion/unidades/` | institucional | Unidades municipales para derivar tubo, cartas y actividades |
| `/organizaciones/` | organizaciones | CRUD de organizaciones comunitarias y verificación |
| `/acceso/verificar/` | institucional | Verificación de sesión usada por Nginx para proteger phpMyAdmin (solo Administrador) |

## Acceso funcionarios y phpMyAdmin

En la esquina superior derecha de todas las páginas está el botón **Acceso funcionarios**. Cada perfil llega a su propio panel. phpMyAdmin queda solo como herramienta técnica del Administrador.

La URL de phpMyAdmin se configura con `PHPMYADMIN_URL` en `.env` (por defecto `/phpmyadmin/`). En EC2, `deploy/nginx.conf` publica phpMyAdmin en `/phpmyadmin/` y usa `auth_request` contra `/acceso/verificar/`: sin sesión de Administrador en Django, Nginx redirige al login.

```bash
sudo dnf install -y php php-fpm php-mysqlnd php-mbstring php-xml php-json
sudo systemctl enable --now php-fpm
cd /tmp && curl -LO https://www.phpmyadmin.net/downloads/phpMyAdmin-latest-all-languages.tar.gz
sudo mkdir -p /usr/share/phpmyadmin
sudo tar xzf phpMyAdmin-latest-all-languages.tar.gz --strip-components=1 -C /usr/share/phpmyadmin
sudo cp /usr/share/phpmyadmin/config.sample.inc.php /usr/share/phpmyadmin/config.inc.php
# Edita config.inc.php y define $cfg['blowfish_secret'] con 32 caracteres aleatorios.
sudo mkdir -p /usr/share/phpmyadmin/tmp && sudo chown -R apache:apache /usr/share/phpmyadmin/tmp
sudo cp deploy/nginx.conf /etc/nginx/conf.d/laserena.conf
sudo nginx -t && sudo systemctl reload nginx
```

phpMyAdmin seguirá pidiendo el usuario de MariaDB (por ejemplo `sgr_user`), por lo que el acceso queda protegido por dos capas: la sesión de Django y las credenciales de la base de datos.

## Seguridad

### Protecciones en la aplicación

- **Paneles privados:** Panel SGR, Actividades, Agenda y Administración exigen una sesión de personal (`is_staff`). Un visitante que entra por URL es enviado a `/acceso/`, y esos enlaces no se muestran en el menú, en el pie de página ni en la portada. El catálogo, las fichas y las autoridades siguen siendo públicos.
- **Inyección SQL:** todas las consultas usan el ORM de Django (consultas parametrizadas). Los filtros `estado` y `categoria` solo aceptan valores de una lista blanca, las búsquedas se recortan a 100 caracteres y MariaDB trabaja en modo `STRICT_TRANS_TABLES`.
- **Fuerza bruta:** después de 5 intentos fallidos por IP y usuario, el login queda bloqueado 15 minutos. `/admin/login/` usa la misma vista, así que tampoco sirve para saltarse el bloqueo. Nginx además limita ambos logins a 10 peticiones por minuto por IP.
- **Contraseñas:** mínimo 10 caracteres, no pueden ser solo números, ni contraseñas comunes, ni parecidas al usuario.
- **XSS y clickjacking:** las plantillas escapan todo el contenido. La cabecera `Content-Security-Policy` solo permite scripts del propio sitio, y `X-Frame-Options: DENY` impide meter el sitio en un iframe.
- **Evidencias privadas:** los archivos de `/media/` solo se entregan al personal con sesión. Django revisa el permiso y Nginx entrega el archivo con `X-Accel-Redirect`. Solo se aceptan PDF, JPG, PNG y WEBP de hasta 5 MB, y se bloquean rutas con `../`.
- **Sesión y cookies:** las cookies de sesión y CSRF son `HttpOnly` y `SameSite=Lax`, y la sesión dura 2 horas y se cierra al cerrar el navegador. Las páginas vistas con sesión se envían con `Cache-Control: no-store`.
- **Registro de accesos:** cada login exitoso, fallido y cierre de sesión queda registrado con usuario e IP. Se ven con `sudo journalctl -u laserena | grep seguridad`.
- **Nginx:** oculta su versión, bloquea archivos ocultos (`.env`, `.git`) y bloquea las carpetas internas de phpMyAdmin (`setup`, `libraries`, `vendor`, etc.).
- Si `DEBUG=False` y no se definió `SECRET_KEY`, la aplicación no arranca.

### Endurecer el servidor EC2

1. **`SECRET_KEY` propia y `.env` privado:**

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(50))"   # copia el resultado en SECRET_KEY
chmod 600 /var/www/negocio/.env
```

2. **HTTPS (lo más importante contra el robo de contraseñas):** sin HTTPS, las claves viajan sin cifrar. Let's Encrypt necesita un dominio; puedes usar uno gratis de [DuckDNS](https://www.duckdns.org) que apunte a la IP de tu EC2. En el grupo de seguridad abre el puerto 443 y luego:

```bash
sudo dnf install -y certbot python3-certbot-nginx
sudo certbot --nginx -d tusitio.duckdns.org --redirect
```

Después agrega `HTTPS=True` y el dominio en `ALLOWED_HOSTS` dentro de `.env`, y ejecuta `sudo systemctl restart laserena`. Con eso las cookies quedan `Secure`, se activa HSTS y Django redirige todo a HTTPS.

3. **phpMyAdmin:** prohíbe entrar como `root` y acorta la sesión.

```bash
echo "\$cfg['Servers'][1]['AllowRoot'] = false;" | sudo tee -a /usr/share/phpmyadmin/config.inc.php
echo "\$cfg['LoginCookieValidity'] = 1800;" | sudo tee -a /usr/share/phpmyadmin/config.inc.php
```

4. **MariaDB:** ejecuta `sudo mysql_secure_installation` (clave de root, sin usuarios anónimos, sin base `test`). Usa `sgr_user` solo con permisos sobre `sgr_laserena` y nunca abras el puerto 3306 en el grupo de seguridad.
5. **Grupo de seguridad:** HTTP 80 y HTTPS 443 abiertos a todos; SSH 22 solo desde **My IP**.
6. **Actualizaciones:** `sudo dnf upgrade -y` y `pip install -U -r requirements.txt` cada cierto tiempo.

## Librería externa
Además de Django se usa **WhiteNoise** para servir archivos estáticos y **Pillow** para generar las imágenes institucionales locales. La API usa **djangorestframework 3.18.3**, **djangorestframework-simplejwt 5.5.1**, **drf-spectacular 0.27.2** (con **drf-spectacular-sidecar**, para servir Swagger sin CDN), **openpyxl** y **reportlab 4.2.5**, versiones compatibles con Python 3.11 o superior y Django 5.2 LTS.

## Datos y dominio SGR

`python manage.py cargar_matriz` carga lo que pide la matriz SGR trimestral de la municipalidad: los cargos de las delegaciones con su perfil y sigla, los ítems de medición, las metas y ponderadores de cada cargo para el trimestre en curso (período abierto «IV Trimestre 2026», por ejemplo) y el catálogo de unidades municipales. Es idempotente; `--fecha AAAA-MM-DD` prepara otro trimestre y `--actualizar-metas` vuelve a dejar los objetivos de la matriz.

`python manage.py cargar_datos_demo` llama a `cargar_matriz`, crea las seis delegaciones territoriales y deja las cuentas de demostración de la tabla anterior con actividades aprobadas, ingresos al tubo, una ausencia y felicitaciones/reclamos de ejemplo, de modo que el semáforo muestre colores distintos. El Administrador crea otras cuentas en `/administracion/usuarios/`. Los datos reales de ciudadanos o funcionarios no deben utilizarse.

El dominio incluye delegaciones, cargos, funcionarios, servicios, ítems de medición, períodos, metas, actividades, evidencias, validaciones, compromisos, historial y auditoría. Las fórmulas de cumplimiento y semáforo están implementadas en el modelo `Meta`.

## Variables de entorno

Copia `.env.example` como `.env`. Para MariaDB/MySQL usa `DB_ENGINE=mysql` y completa las credenciales. En local, si no defines `DB_ENGINE`, se usa SQLite.

## Amazon Linux 2023 / EC2

```bash
sudo dnf update -y
sudo dnf install -y python3.11 python3.11-pip git mariadb105-server nginx
sudo systemctl enable --now mariadb
sudo mysql_secure_installation
mysql -u root -p
```

En MariaDB crea una base y un usuario de aplicación, luego configura `.env` con `DB_HOST=127.0.0.1`, `DB_PORT=3306`, `DB_NAME=sgr_laserena`, `DB_USER=sgr_user` y `DB_PASSWORD`.

```bash
git clone URL_DEL_REPOSITORIO
cd gestion_municipal_delegacion
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py cargar_matriz
python manage.py cargar_datos_demo
python manage.py importar_jjvv datos/base-datos-jjvv-sin-verificar.xlsx
python manage.py collectstatic --noinput
gunicorn --bind 0.0.0.0:8000 laserena.wsgi:application
```

Amazon Linux 2023 conserva Python 3.9 como intérprete del sistema. Crea la aplicación con `python3.11` y verifica `.venv/bin/python --version` antes de migrar. En un servidor existente que todavía usa Python 3.9, prepara un entorno nuevo para revisión antes de cambiar el servicio systemd.

En el grupo de seguridad de EC2 permite SSH (22) y HTTP (80). Para una ejecución persistente, configura Gunicorn como servicio systemd y usa Nginx como proxy inverso. No publiques el puerto de desarrollo en producción.

Archivos preparados en `deploy/`:

```bash
sudo cp deploy/laserena.service /etc/systemd/system/laserena.service
sudo cp deploy/nginx.conf /etc/nginx/conf.d/laserena.conf
sudo systemctl daemon-reload
sudo systemctl enable --now laserena
sudo systemctl enable --now nginx
sudo systemctl status laserena nginx
```

## Evidencias

La matriz inicial de trazabilidad está en `docs/MATRIZ_TRAZABILIDAD.md`. Debes complementarla con los commits, pruebas y capturas de tu equipo.


PROFE TUVE QUE CAMBIAR DE IDEA PORQUE LA ORIGINAL ERA UN BLOCKBUSTER TODO ORDINARIO DE HECHO ESTA EL BACKUP AHI GUARDADO XD

### Manuales del SGR

- [Funcionario](docs/manuales/FUNCIONARIO.md)
- [Delegado](docs/manuales/DELEGADO.md)
- [Coordinador](docs/manuales/COORDINADOR.md)
- [Instalación, respaldo y recuperación](docs/OPERACION_SGR.md)
