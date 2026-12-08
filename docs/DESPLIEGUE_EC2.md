# Actualización del SGR en la EC2 existente

Procedimiento manual para Amazon Linux 2023, Python 3.11, Django 5.2, MariaDB, Nginx y Gunicorn administrado por `laserena`. La instalación permanece en `/var/www/negocio`. Ejecutar después de aprobar el [protocolo municipal](ACEPTACION_MUNICIPAL.md) y acordar una ventana de mantenimiento y recuperación. La candidata no se desplegó durante la auditoría.

## 1. Conectar e inventariar

Desde el equipo del operador, usar la IP o el DNS vigente y la clave SSH asignada. Validar la huella SSH por el canal autorizado al conectar por primera vez. Alternativamente abrir EC2 Instance Connect y empezar por `cd /var/www/negocio`.

```bash
ssh -i ~/.ssh/clave-ec2.pem ec2-user@HOST_EC2
cd /var/www/negocio
git status --short
git rev-parse HEAD
sudo systemctl show laserena -p User -p Group -p WorkingDirectory -p FragmentPath -p DropInPaths -p ActiveState
sudo nginx -t
df -h /var/www/negocio /var/backups
python3.11 --version
```

Detener la actualización si hay cambios locales que Git pueda sobrescribir, la unidad apunta a otro directorio o el disco no alcanza para el respaldo, ambos entornos virtuales y los estáticos. Guardar los cambios locales por el procedimiento del equipo. Inventariar el alias `/static/`, la ruta de certificados, el archivo Nginx que está activo y cualquier override de systemd. Confirmar que la BD configurada sea MariaDB y exista un archivo de opciones de respaldo administrado con modo 0600. Probar restauración en otra base antes de programar el cambio.

Si Python 3.11 o las herramientas faltan, instalar las necesarias en una ventana aprobada. Conservar la instalación MariaDB existente y su versión.

```bash
sudo dnf install python3.11 python3.11-pip nginx git gnupg2
command -v mariadb
command -v mariadb-dump
```

Usar el cliente de la familia MariaDB instalada. En el repositorio de AL2023 que ofrece MariaDB 10.5, el paquete de cliente es `mariadb105`. La aplicación usa PyMySQL incluido en sus dependencias.

## 2. Identificar la candidata y crear el respaldo

La etiqueta anotada identifica el commit exacto. Comparar el hash completo con el publicado en el PR antes de continuar. Si GitHub solicita autenticación, usar la credencial administrada del repositorio. Evitar tokens dentro de URLs o comandos.

```bash
cd /var/www/negocio
git fetch origin refs/heads/mejoras/auditoria-sgr:refs/remotes/origin/mejoras/auditoria-sgr
git fetch origin refs/tags/sgr-rc-etapa6:refs/tags/sgr-rc-etapa6
SGR_ANTERIOR=$(git rev-parse HEAD)
SGR_CANDIDATA=$(git rev-parse 'sgr-rc-etapa6^{commit}')
printf 'Anterior %s\nCandidata %s\n' "$SGR_ANTERIOR" "$SGR_CANDIDATA"
git merge-base --is-ancestor "$SGR_CANDIDATA" origin/mejoras/auditoria-sgr
```

Si se actualiza desde `141cf31`, la candidata de etapa 6 no introduce migraciones ni nuevas dependencias. Para una versión anterior, revisar las migraciones pendientes y ensayarlas con un volcado en un entorno aislado. No arrancar la candidata contra una base de producción sin ese ensayo.

Configurar las variables siguientes con los valores reales de la instalación. Si falta el archivo de opciones de MariaDB, crear el directorio con `sudo install -d -m 0750 /etc/sgr`, crear el archivo nuevo con `sudo install -m 0600 /dev/null /etc/sgr/mariadb-respaldo.cnf` y editarlo con `sudoedit`. Debe incluir una sección `[client]` con el host y la credencial de respaldo correspondiente. La huella GPG se obtiene por un canal independiente. Instalar solo la clave pública en el llavero de respaldo.

```bash
SGR_DB='REEMPLAZAR_NOMBRE_BD'
SGR_GPG='REEMPLAZAR_HUELLA_GPG_COMPLETA'
SGR_OPCIONES=/etc/sgr/mariadb-respaldo.cnf
SGR_BACKUPS=/var/backups/sgr
SGR_GNUPG=/etc/sgr/gpg
SGR_ID="previo-etapa6-$(date -u +%Y%m%dT%H%M%SZ)"

sudo install -d -m 0700 "$SGR_BACKUPS" "$SGR_GNUPG"
# En la preparación inicial, importar la clave pública verificada.
# sudo env GNUPGHOME="$SGR_GNUPG" gpg --import /ruta/autorizada/clave-publica.asc
sudo env GNUPGHOME="$SGR_GNUPG" gpg --list-keys "$SGR_GPG"
sudo test -r "$SGR_OPCIONES"
sudo test -r /var/www/negocio/.env
sudo test -d /var/www/negocio/media
```

Pausar tareas, integraciones y otros escritores. Detener el servicio para respaldar archivos y base en el mismo punto lógico. Si un comando falla, recuperar el servicio anterior antes de reabrir la ventana.

```bash
sudo install -d -m 0755 /usr/local/libexec/sgr
sudo install -m 0755 deploy/respaldo_sgr.py /usr/local/libexec/sgr/respaldo_sgr.py
sudo systemctl stop laserena
sudo env GNUPGHOME="$SGR_GNUPG" python3.11 /usr/local/libexec/sgr/respaldo_sgr.py crear \
  --proyecto /var/www/negocio --destino "$SGR_BACKUPS" --opciones "$SGR_OPCIONES" \
  --base "$SGR_DB" --nombre "$SGR_ID" --destinatario "$SGR_GPG" --revision "$SGR_ANTERIOR"
sudo test -s "$SGR_BACKUPS/sgr-$SGR_ID.tar.gpg"
sudo test -s "$SGR_BACKUPS/sgr-$SGR_ID.tar.gpg.sha256"
```

El paquete respalda MariaDB, `media/`, `.env` y el SHA. Para la configuración del servidor, conservar una copia cifrada de los archivos de Nginx y de la unidad efectiva fuera de Git. El siguiente ejemplo usa la ruta de unidad de referencia. Si `FragmentPath` o `DropInPaths` indican otras rutas, incluirlas en el archivo. Gestionar los certificados y las claves privadas de TLS con el respaldo del operador de certificados.

```bash
sudo bash -o pipefail -c '
  umask 077
  export GNUPGHOME="$1"
  tar -C / -czf - etc/nginx etc/systemd/system/laserena.service |
    gpg --batch --trust-model always --recipient "$2" --output "$3" --encrypt
' _ "$SGR_GNUPG" "$SGR_GPG" "$SGR_BACKUPS/$SGR_ID-servidor.tar.gz.gpg"
```

Verificar el paquete con `respaldo_sgr.py verificar` desde el entorno de recuperación con la clave privada. Registrar el resultado antes de continuar. [Preparación y recuperación del respaldo](OPERACION_SGR.md#respaldo-cifrado-de-etapa-4)

## 3. Actualizar código, dependencias y estáticos

Mantener `.env`, la base y `media/` en sus ubicaciones existentes. Ejecutar como propietario del proyecto, normalmente `ec2-user`. Si se usa la unidad de referencia, dejar Gunicorn enlazado a `127.0.0.1:8000`. El entorno anterior se conserva para rollback. Se instala el nuevo en la ruta definitiva porque los ejecutables del entorno virtual pueden contener esa ruta.

```bash
cd /var/www/negocio
git switch --detach "$SGR_CANDIDATA"
test "$(git rev-parse HEAD)" = "$SGR_CANDIDATA"
mv .venv ".venv-anterior-$SGR_ID"
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
```

Editar el `.env` existente localmente. No copiar el de ejemplo sobre él.

```bash
chmod 600 .env
nano .env
```

Comprobar `DEBUG=False`, `ALLOWED_HOSTS` con el dominio real, `DB_ENGINE=mysql`, las variables `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST` y `DB_PORT` y las claves existentes. Conservar `MEDIA_X_ACCEL=false` para la entrega privada probada. Mantener `HTTPS=True` si la configuración TLS ya funciona. Mantener bajo control los secretos de Django, JWT y SMTP y no exponerlos en terminal o registros. Revisar con el administrador si existen cuentas demo heredadas y retirarlas o rotarlas antes de la habilitación municipal.

```bash
.venv/bin/python manage.py check
.venv/bin/python manage.py migrate --plan
```

Comparar el plan con el ensayado. Desde SCRUM-70 debe estar vacío. Si el plan previamente aprobado contiene migraciones, ejecutarlas con la aplicación detenida.

```bash
.venv/bin/python manage.py migrate --noinput
.venv/bin/python manage.py migrate --check
test ! -L staticfiles
if [ -d staticfiles ]; then mv staticfiles "staticfiles-anterior-$SGR_ID"; fi
.venv/bin/python manage.py collectstatic --noinput
sudo nginx -t
sudo systemctl start laserena
sudo systemctl reload nginx
sudo systemctl status laserena --no-pager
```

Los estáticos de la versión usan permisos de lectura pública. Las evidencias conservan sus permisos privados. Revisar `sudo journalctl -u laserena -n 80 --no-pager` si el servicio no arranca. Ejecutar `sudo systemctl daemon-reload` antes de iniciar solo cuando se haya modificado la unidad o un override.

## 4. HTTPS y proxy

Si ya existe HTTPS válido, comprobar el certificado y que el bloque TLS envíe `X-Forwarded-Proto $scheme` en las ubicaciones con proxy. Preservar el bloque `internal` de adjuntos. Para habilitar TLS por primera vez, apuntar el DNS a la instancia, autorizar 80/443 según el método de validación y conservar 22 restringido. El puerto 8000 permanece local y 3306 queda restringido al origen autorizado.

Ejemplo con certificado ACME por webroot. Usar la configuración Nginx efectiva mostrada por `sudo nginx -T`. Agregar primero al bloque HTTP del dominio la ubicación siguiente, antes de activar la redirección.

```nginx
location ^~ /.well-known/acme-challenge/ {
    root /var/www/acme;
}
```

```bash
SGR_DOMINIO='REEMPLAZAR_DOMINIO'
SGR_EMAIL_CERT='REEMPLAZAR_CORREO_OPERATIVO'
sudo install -d -m 0755 /var/www/acme/.well-known/acme-challenge
sudo nginx -t
sudo systemctl reload nginx
sudo python3.11 -m venv /opt/sgr-certbot
sudo /opt/sgr-certbot/bin/pip install certbot
sudo /opt/sgr-certbot/bin/certbot certonly --webroot -w /var/www/acme \
  --agree-tos --non-interactive --email "$SGR_EMAIL_CERT" -d "$SGR_DOMINIO"
```

En el bloque que contiene las ubicaciones Django, fijar `server_name` al dominio, mover la escucha a `listen 443 ssl;` y configurar `ssl_certificate /etc/letsencrypt/live/DOMINIO/fullchain.pem;` y `ssl_certificate_key /etc/letsencrypt/live/DOMINIO/privkey.pem;`, sustituyendo DOMINIO. En otro bloque con `listen 80;` y el mismo nombre, mantener la ubicación ACME y agregar `location / { return 301 https://$host$request_uri; }`. Mantener el proxy, alias, cabeceras y límites existentes en el bloque 443. Ejecutar las comprobaciones antes de cambiar `HTTPS=True`.

```bash
sudo nginx -t
sudo systemctl reload nginx
curl -fsSI "https://$SGR_DOMINIO/acceso/"
sudo /opt/sgr-certbot/bin/certbot renew --dry-run
```

Configurar después `HTTPS=True` en `.env` y reiniciar `laserena`. Si se instaló Certbot en este procedimiento y todavía no existe una tarea de renovación, se puede configurar esta unidad y su temporizador.

```bash
sudo tee /etc/systemd/system/sgr-certbot-renew.service >/dev/null <<'UNIT'
[Unit]
Description=Renovación TLS del SGR
[Service]
Type=oneshot
ExecStart=/opt/sgr-certbot/bin/certbot renew --quiet --deploy-hook 'systemctl reload nginx'
UNIT
sudo tee /etc/systemd/system/sgr-certbot-renew.timer >/dev/null <<'UNIT'
[Unit]
Description=Comprobación diaria de certificados TLS del SGR
[Timer]
OnCalendar=daily
RandomizedDelaySec=1h
Persistent=true
[Install]
WantedBy=timers.target
UNIT
sudo systemctl daemon-reload
sudo systemctl enable --now sgr-certbot-renew.timer
sudo systemctl list-timers sgr-certbot-renew.timer
```

Ejecutar `.venv/bin/python manage.py check --deploy` y registrar las observaciones antes de la habilitación.

## 5. Comprobar funcionamiento

```bash
SGR_DOMINIO='REEMPLAZAR_DOMINIO'
sudo systemctl is-active laserena nginx
cd /var/www/negocio
git rev-parse HEAD
.venv/bin/python manage.py migrate --check
curl -fsS -o /dev/null -w '%{http_code}\n' "https://$SGR_DOMINIO/acceso/"
curl -fsS -o /dev/null -w '%{http_code} %{content_type}\n' \
  "https://$SGR_DOMINIO/static/drf_spectacular_sidecar/swagger-ui-dist/swagger-ui-bundle.js"
```

Abrir en navegador Swagger y comprobar que carga la interfaz. Probar con las cuentas de ensayo el acceso, la aprobación y la actualización de cumplimiento. Abrir Excel y PDF con el mismo período, revisar que finalicen y comparar con el panel. Verificar foto autorizada 200, otra delegación 404 y ubicación interna 404. Confirmar salud administrativa y respuesta no autorizada para otros perfiles. Aplicar el [protocolo de aceptación](ACEPTACION_MUNICIPAL.md) y reanudar los escritores únicamente después del visto bueno.

## 6. Respaldos programados

El respaldo coordina MariaDB y archivos. Si se automatiza con detención de Gunicorn, la ventana debe admitir ese tiempo sin servicio y cubrir otros escritores. En una instalación con escritores externos o sin ventana nocturna, usar instantáneas coordinadas del proveedor y documentar la recuperación equivalente.

Crear `/etc/sgr/respaldo.env` con modo 0600 y las variables `SGR_DB` y `SGR_GPG` verificadas. Preparar las rutas /etc/sgr/mariadb-respaldo.cnf, /etc/sgr/gpg y /var/backups/sgr de la sección 2. Instalar este ejecutable como `/usr/local/sbin/sgr-respaldo-nocturno`, propietario root y modo 0700. Solo se usa si detener Gunicorn pausa todas las escrituras pertinentes.

```bash
#!/bin/bash
set -euo pipefail
umask 077
cd /var/www/negocio
export GNUPGHOME=/etc/sgr/gpg
: "${SGR_DB:?Falta nombre de BD}" "${SGR_GPG:?Falta huella GPG}"
systemctl is-active --quiet laserena
trap 'systemctl start laserena' EXIT
systemctl stop laserena
python3.11 /usr/local/libexec/sgr/respaldo_sgr.py crear \
  --proyecto /var/www/negocio --destino /var/backups/sgr \
  --opciones /etc/sgr/mariadb-respaldo.cnf --base "$SGR_DB" \
  --nombre "programado-$(date -u +%Y%m%dT%H%M%SZ)" \
  --destinatario "$SGR_GPG" --revision "$(runuser -u ec2-user -- git rev-parse HEAD)"
```

En `/etc/systemd/system/sgr-respaldo.service`:

```ini
[Unit]
Description=Respaldo cifrado del SGR
[Service]
Type=oneshot
EnvironmentFile=/etc/sgr/respaldo.env
ExecStart=/usr/local/sbin/sgr-respaldo-nocturno
```

En `/etc/systemd/system/sgr-respaldo.timer`, ajustar la hora a la ventana acordada. Este ejemplo usa la zona chilena y evita ejecutar un respaldo atrasado al arrancar el servidor.

```ini
[Unit]
Description=Ventana nocturna de respaldo SGR
[Timer]
OnCalendar=*-*-* 03:00:00 America/Santiago
Persistent=false
[Install]
WantedBy=timers.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now sgr-respaldo.timer
sudo systemctl list-timers sgr-respaldo.timer
sudo journalctl -u sgr-respaldo.service -n 30 --no-pager
```

Copiar el paquete cifrado y su suma a un almacén privado fuera de la instancia, según la retención municipal. Revisar los resultados del temporizador, comprobar que `laserena` volvió a estar activo y practicar restauración periódica con la clave privada fuera del servidor.

## 7. Rollback

Si no hubo cambios de esquema, detener la candidata, recuperar código, entorno y estáticos anteriores. Conservar ambos estados para diagnóstico. Usar el SHA anterior y el identificador real del respaldo.

```bash
cd /var/www/negocio
sudo systemctl stop laserena
git switch --detach "$SGR_ANTERIOR"
mv .venv ".venv-fallida-$SGR_ID"
mv ".venv-anterior-$SGR_ID" .venv
if [ -d staticfiles ]; then mv staticfiles "staticfiles-fallida-$SGR_ID"; fi
if [ -d "staticfiles-anterior-$SGR_ID" ]; then
  mv "staticfiles-anterior-$SGR_ID" staticfiles
else
  .venv/bin/python manage.py collectstatic --noinput
fi
.venv/bin/python manage.py migrate --check
sudo nginx -t
sudo systemctl start laserena
sudo systemctl reload nginx
sudo systemctl status laserena --no-pager
```

Si se editó `.env` durante el cambio, recuperar los valores anteriores desde la copia verificada y revisar su destino de MariaDB antes de instalarlo. Por ejemplo, con el conjunto verificado accesible en `SGR_RESTORE_ROOT` y la cuenta de referencia:

```bash
sudo install -o ec2-user -g ec2-user -m 0600 \
  "$SGR_RESTORE_ROOT/verificado/configuracion.env" /var/www/negocio/.env
```

Realizar esta restauración antes de validar y arrancar la versión anterior. Si cambió Nginx o systemd, restaurar selectivamente los archivos de configuración respaldados, ejecutar `sudo nginx -t` y aplicar `sudo systemctl daemon-reload` si cambió la unidad. Revalidar permisos y HTTPS. En caso de cambios de esquema incompatibles, restaurar el respaldo verificado en una base y una ubicación de adjuntos nuevas en un entorno aislado. Comparar datos y funcionamiento antes de apuntar el servicio al conjunto restaurado. Conservar la base que recibió escrituras, registrar las operaciones posteriores al respaldo y reconciliarlas con el responsable. [Recuperación detallada](OPERACION_SGR.md#recuperación)

Para el ensayo de restauración con esquema incompatible, el DBA debe preparar una base vacía distinta de la activa y las cuentas necesarias. Desde el entorno aislado con clave privada, apuntar a una copia accesible del archivo cifrado y su suma.

```bash
umask 077
install -d -m 0700 "$SGR_RESTORE_ROOT"
python3.11 deploy/respaldo_sgr.py verificar "$SGR_PAQUETE" --recuperar "$SGR_RESTORE_ROOT/verificado"
mariadb --defaults-extra-file="$SGR_RESTORE_OPTIONS" "$SGR_DB_NUEVA" \
  < "$SGR_RESTORE_ROOT/verificado/mariadb.sql"
install -d -m 0700 "$SGR_RESTORE_ROOT/archivos"
tar -xzf "$SGR_RESTORE_ROOT/verificado/media.tar.gz" -C "$SGR_RESTORE_ROOT/archivos"
```

Usar la base nueva y el árbol `archivos/media` únicamente en la instalación aislada. Recuperar selectivamente los valores necesarios de `verificado/configuracion.env` y conservar las credenciales del destino de ensayo. Confirmar inventario, migraciones, adjuntos y cálculo antes de autorizar el cambio de servicio.

## 8. Actualizar a la candidata de etapa 7

La etiqueta anotada `sgr-rc-etapa7` identifica esta auditoría. Desde `ad80420`, la etapa solo incorpora documentación y pruebas de auditoría. La aplicación, sus dependencias, estáticos y migraciones permanecen iguales. Si el HEAD es anterior, revisar el plan completo desde la versión instalada y ensayarlo con un respaldo. Mantener `MEDIA_X_ACCEL=false` en la modalidad de entrega privada ensayada.

### Previo y respaldo

Conectarse como en la sección 1. Configurar las variables de la sección 2 con el nombre real de BD, el archivo de opciones privado y la huella pública GPG verificada. Confirmar aceptación, ventana y posibilidad de recuperación antes de pausar escritores. Ejecutar como propietario del proyecto y guardar el SHA anterior fuera de la terminal si puede cerrarse la sesión.

```bash
cd /var/www/negocio
git status --short
git diff --quiet && git diff --cached --quiet
SGR_ANTERIOR=$(git rev-parse HEAD)
printf 'SHA anterior: %s\n' "$SGR_ANTERIOR"
git fetch origin refs/tags/sgr-rc-etapa7:refs/tags/sgr-rc-etapa7
SGR_CANDIDATA=$(git rev-parse 'sgr-rc-etapa7^{commit}')
printf 'SHA candidato: %s\n' "$SGR_CANDIDATA"
```

Completar la sección 2 con el código anterior aún instalado. Usar la copia revisada de `respaldo_sgr.py` de propiedad de root y verificar el paquete, la suma y la recuperación. Guardar el `.env`, los certificados y configuración Nginx/systemd mediante los mecanismos citados; conservar la copia fuera de Git. No ejecutar tareas de limpieza durante el despliegue. [Vista previa de limpieza demo](ETAPA7_LIMPIEZA_DEMO.md)

### Actualización y comprobaciones

Tras el respaldo, en la ventana autorizada:

```bash
cd /var/www/negocio
git switch --detach "$SGR_CANDIDATA"
test "$(git rev-parse HEAD)" = "$SGR_CANDIDATA"
.venv/bin/python --version
.venv/bin/python -m pip check
.venv/bin/python manage.py check
.venv/bin/python manage.py migrate --plan
```

Si las dependencias difieren de la versión anterior, aplicar la preparación de entorno virtual de la sección 3. El plan debe estar vacío al partir de `ad80420`. Con un plan previamente ensayado y aprobado, ejecutar `.venv/bin/python manage.py migrate --noinput` con el servicio detenido.

```bash
.venv/bin/python manage.py migrate --check &&
.venv/bin/python manage.py collectstatic --noinput &&
sudo nginx -t &&
sudo systemctl restart laserena &&
sudo systemctl is-active laserena nginx
git rev-parse HEAD
```

Si cambió la configuración de Nginx, ejecutar `sudo systemctl reload nginx` tras la validación. Verificar acceso con TLS, foto privada desde la misma delegación, denegación cruzada, coincidencia de panel e informe, y descarga completa de Excel/PDF con el navegador municipal. Registrar el resultado en el protocolo. [Aceptación etapa 7](ACEPTACION_MUNICIPAL.md#cierre-de-etapa-7-y-registro-de-defectos)

### Recuperación sin cambios de esquema

Si solo se instaló esta etapa sobre `ad80420`, recuperar el SHA anterior y reiniciar. Si se cambiaron dependencias, configuraciones o esquema debido a una versión de origen anterior, aplicar el procedimiento completo de la sección 7.

```bash
cd /var/www/negocio
git switch --detach "$SGR_ANTERIOR" &&
sudo nginx -t &&
sudo systemctl restart laserena &&
sudo systemctl is-active laserena nginx
git rev-parse HEAD
```

## 9. Actualización de roles y responsabilidades

Esta actualización usa la etiqueta anotada `sgr-rc-perfiles` de la rama `mejoras/auditoria-sgr`. Desde `sgr-rc-etapa7`, el plan esperado contiene `servicios.0015_version_meta` y `servicios.0016_caso_titular`. Se agrega la tabla de versiones con el objetivo, ponderador y número vigentes. La titularidad de los nuevos casos se guarda al registrarlos; los casos históricos siguen disponibles para consulta territorial y Coordinación conserva su edición. Conserva las cuentas, membresías y grupos existentes. Django vuelve a sincronizar los permisos base de los grupos existentes al migrar.

### Verificaciones previas y respaldo

Usar SSH o EC2 Instance Connect como en la sección 1. Confirmar que TI tiene una cuenta técnica activa con `is_staff` e `is_superuser` y que Coordinación tiene una cuenta municipal activa en el grupo explícito `Administrador`, sin esas marcas técnicas. Hacer la revisión de cuentas autorizadas en privado. La actualización no cambia las marcas ni las membresías. Esta consulta muestra exclusivamente conteos.

```bash
cd /var/www/negocio
git status --short
git diff --quiet && git diff --cached --quiet
SGR_ANTERIOR=$(git rev-parse HEAD)
git fetch origin refs/heads/mejoras/auditoria-sgr:refs/remotes/origin/mejoras/auditoria-sgr
git fetch origin refs/tags/sgr-rc-perfiles:refs/tags/sgr-rc-perfiles
SGR_CANDIDATA=$(git rev-parse 'sgr-rc-perfiles^{commit}')
printf 'Anterior %s\nCandidata %s\n' "$SGR_ANTERIOR" "$SGR_CANDIDATA"
git merge-base --is-ancestor "$SGR_CANDIDATA" origin/mejoras/auditoria-sgr
git diff --name-status "$SGR_ANTERIOR" "$SGR_CANDIDATA"
.venv/bin/python manage.py shell -c '
from django.contrib.auth import get_user_model
cuentas = get_user_model().objects.filter(is_active=True)
print("Coordinación municipal:", cuentas.filter(groups__name="Administrador", is_staff=False, is_superuser=False).count())
print("TI:", cuentas.filter(is_staff=True, is_superuser=True).count())
print("Membresías CDD en cuentas técnicas:", cuentas.filter(groups__name="Administrador").exclude(is_staff=False, is_superuser=False).count())
'
```

Si alguna cuenta operativa depende de privilegios TI, resolver la asignación con los responsables municipales antes del cambio. Un resultado cero en Coordinación impide completar la validación. Registrar el SHA anterior fuera de la terminal. Ensayar el plan de migración y su reversión con una copia, retener un respaldo fuera de la instancia y coordinar la pausa de escritores. Ejecutar el respaldo cifrado de la sección 2 usando `SGR_ID="previo-perfiles-$(date -u +%Y%m%dT%H%M%SZ)"`. Verificar el paquete y su recuperación antes de continuar. Guardar también Nginx, systemd, certificados y sus configuraciones privadas según la misma sección.

### Instalación y validación

Ejecutar en la misma terminal. `MEDIA_X_ACCEL=false` corresponde a la modalidad de archivos privados probada. Mantener el `.env`, directorio `media/`, base MariaDB y configuración TLS activos en sus ubicaciones. Confirmar manualmente el resultado de cada bloque antes de avanzar.

```bash
cd /var/www/negocio
sudo systemctl stop laserena
git switch --detach "$SGR_CANDIDATA"
test "$(git rev-parse HEAD)" = "$SGR_CANDIDATA"
.venv/bin/python --version
.venv/bin/python -m pip check
.venv/bin/python manage.py check
.venv/bin/python manage.py migrate --plan
```

Si `git diff "$SGR_ANTERIOR" "$SGR_CANDIDATA" -- requirements.txt` muestra diferencias, aplicar la preparación de Python 3.11 de la sección 3, que conserva el entorno anterior. Desde etapa 7, el archivo de dependencias es el mismo. La etiqueta fija la revisión aun si la rama recibe cambios posteriores.

```bash
.venv/bin/python manage.py migrate --noinput &&
.venv/bin/python manage.py migrate --check &&
.venv/bin/python manage.py collectstatic --noinput &&
sudo nginx -t &&
sudo systemctl start laserena &&
sudo systemctl reload nginx &&
sudo systemctl is-active laserena nginx
git rev-parse HEAD
.venv/bin/python manage.py showmigrations servicios
```

Comprobar la respuesta HTTPS, la carga de Swagger y el acceso a evidencias de la sección 5. Con cuentas autorizadas de prueba, confirmar que CDD supervisa dos delegaciones y que la cuenta técnica carece de acceso municipal. Confirmar que PYG puede registrar, que otra cuenta autorizada aprueba y que el panel abierto actualiza. Probar una reasignación dentro del ámbito y otra rechazada fuera de él. Comprobar que una meta editada del trimestre abierto conserva su versión anterior. Completar los [casos AM-13 a AM-18](ACEPTACION_MUNICIPAL.md#aceptación-de-roles-y-responsabilidades).

### Rollback

Si se revierte esta revisión, conservar primero un respaldo adicional de la candidata para preservar las versiones de metas nuevas. Desde etapa 7, la migración es aditiva. El rollback de aplicación puede conservar la tabla adicional y mantener operativos los datos. El programa anterior omite escribir versiones mientras esté instalado. Antes de volver a desplegar, reconciliar cualquier meta modificada durante ese intervalo y ensayar los pasos con una copia.

```bash
cd /var/www/negocio
sudo systemctl stop laserena
git switch --detach "$SGR_ANTERIOR"
.venv/bin/python manage.py check &&
.venv/bin/python manage.py collectstatic --noinput &&
sudo nginx -t &&
sudo systemctl start laserena &&
sudo systemctl reload nginx &&
sudo systemctl is-active laserena nginx
git rev-parse HEAD
```

Si se preparó otro entorno virtual, restaurar el anterior antes del `check` según la sección 7. Si TI requiere un rollback de esquema, ensayar `.venv/bin/python manage.py migrate servicios 0014` bajo el código candidato y con la aplicación detenida. Comparar antes `migrate servicios 0014 --plan`. El reverso elimina la tabla adicional de versiones y la columna nueva de titulares de casos, así que se requiere el respaldo verificado de la candidata. Si el origen tiene otras migraciones pendientes, recuperar según la sección 7 y reconciliar escrituras sobre una base aparte.

## 10. Etapa 8A.2 · API móvil de compromisos

La candidata incorpora siete operaciones del Tubo sobre los modelos y tablas actuales. El cambio carece de migraciones y usa las versiones de dependencias de la rama base. Antes de aprobar una ventana de instalación, ensayar la [batería en MariaDB de laboratorio](PRUEBAS_API_MOVIL.md) con datos sintéticos, fijar la revisión autorizada y preparar y verificar el respaldo según la sección 2.

Después de activar la candidata mediante el procedimiento de esta guía, comprobar `/api/esquema/`, Swagger y el paso de `Authorization` e `If-Match` por el proxy. Con cuentas y datos sintéticos en una copia de ensayo, verificar el aislamiento por delegación, el historial, la reasignación y la respuesta `409` con un `ETag` anterior. El [contrato de la API](API_MOVIL.md) documenta las rutas y perfiles.

### Rollback de 8A.2

Pausar las escrituras de clientes móviles y conservar un respaldo verificable de la candidata para conciliación. Con la aplicación detenida, restaurar el commit exacto instalado antes de 8A.2 y aplicar las comprobaciones de la sección 7. La reversión de esta etapa requiere cambiar el código. Los datos, compromisos, eventos y auditorías registrados durante la ventana se conservan en las tablas existentes. Si hay que corregir escrituras, reconciliarlas en una copia antes de decidir una restauración de datos.

```bash
cd /var/www/negocio
test -n "$SGR_ANTERIOR" &&
sudo systemctl stop laserena &&
git switch --detach "$SGR_ANTERIOR" &&
test "$(git rev-parse HEAD)" = "$SGR_ANTERIOR" &&
.venv/bin/python manage.py check &&
.venv/bin/python manage.py collectstatic --noinput &&
sudo nginx -t &&
sudo systemctl start laserena &&
sudo systemctl reload nginx &&
sudo systemctl is-active laserena nginx
```

Comprobar el portal del Tubo, el historial y el acceso HTTPS al terminar el rollback. En Git, la reversión de la candidata puede prepararse con `git revert <SHA_8A2>` sobre la rama de desarrollo para revisión.

## 11. Etapa 8A.3 · Evidencias privadas

Antes de aprobar una ventana, ensayar la [batería en MariaDB descartable](PRUEBAS_API_MOVIL.md#etapa-8a3--evidencias-privadas). Fijar el commit de la candidata y conservar un respaldo verificable de base y archivos privados. La migración `servicios.0017_evidencia_idempotencia` agrega dos columnas anulables y una restricción compuesta. Aplicarla con `manage.py migrate --noinput` y verificar `manage.py migrate --check` antes de iniciar Gunicorn. Las evidencias existentes conservan su nombre, archivo y estado.

Con `MEDIA_X_ACCEL=false`, Gunicorn transmite mediante `FileResponse`. Con `MEDIA_X_ACCEL=true`, la ubicación `/media-protegida/` de Nginx debe ser `internal`, excluir enlaces simbólicos y apuntar al mismo directorio de archivos que `MEDIA_ROOT`. El bloque de ejemplo conserva `Cache-Control: private, no-store` y `X-Content-Type-Options: nosniff`. Ejecutar `sudo nginx -t` antes de recargar. Probar ambas modalidades en copias de ensayo, incluida la descarga JWT correcta, la denegación anónima y el acceso directo denegado al alias. Gunicorn necesita leer y escribir en el almacenamiento y Nginx solo necesita lectura si se activa la descarga delegada. Mantener el árbol privado fuera de ubicaciones públicas y restringir sus permisos a los procesos autorizados.

### Rollback de 8A.3

Pausar las cargas y conservar respaldo de la candidata. Seguir la sección 7 para detener Gunicorn y restaurar el commit y configuración Nginx anteriores. El esquema ampliado puede conservarse para un rollback de código porque las columnas de idempotencia admiten nulos. El cliente móvil debe detener el envío hasta recuperar el endpoint.

Si se requiere revertir el esquema, hacerlo bajo el código candidato, con el servicio detenido y previa revisión de `manage.py migrate servicios 0016 --plan`. Ejecutar `manage.py migrate servicios 0016` después de ensayar el reverso en una copia. Se pierden las claves de reintento y sus huellas. Las filas de evidencias, validaciones, eventos de auditoría y archivos permanecen. Conciliar los intentos móviles pendientes antes de volver a habilitar cargas.

Los fallos controlados de escritura o de base limpian el archivo recién creado y revierten los datos. Una caída abrupta del proceso o una falla del propio almacenamiento al borrar exige conciliación entre los archivos del árbol privado y las evidencias registradas. Investigar la diferencia con un respaldo, sin borrar archivos por nombre o fecha.

## 12. Etapa 8A.4 · Consultas de indicadores

El cambio usa el esquema instalado en 8A.3 y carece de nuevas migraciones. Antes de autorizar una ventana, ensayar la batería de indicadores en MariaDB descartable, ejecutar `check`, `migrate --check` y la validación de OpenAPI. En ensayo, comparar una ficha y su delegación contra el panel y un informe del mismo período. Verificar con JWT el aislamiento entre delegaciones y el encabezado `Cache-Control: private, no-store`. Confirmar que el proxy respete ese encabezado y las restricciones de la ruta.

Para rollback, usar el procedimiento de código de la sección 7 con el SHA exacto previo a 8A.4 y comprobar el panel, informes y operaciones de 8A.3. Esta etapa no requiere reversión de esquema. Mantener publicada para los clientes móviles la disponibilidad de las rutas correspondiente a la revisión instalada.

## 13. Etapa 8A.5 · Catálogos y aprobaciones

La etapa usa las tablas existentes. Descargar únicamente la revisión aprobada y ejecutar las comprobaciones de la sección anterior. Ensayar en MariaDB descartable el vínculo entre catálogos y formularios, las bandejas por rol y los controles de calendario con datos sintéticos. En una copia operativa, verificar que el proxy entregue los encabezados de no almacenamiento y que los POST existentes sigan aplicando sus transacciones y controles.

Para rollback, restaurar el SHA previo de 8A.4 mediante el procedimiento de la sección 7. La etapa carece de migraciones y el rollback de código conserva las revisiones, auditorías y registros existentes. Durante el rollback, usar para los clientes el inventario de rutas de la revisión que quedó instalada.

## Ensayo de la candidata REST y rollback

En Linux aislado, prepara una MariaDB descartable y concede acceso a la cuenta de pruebas solo en la base de ensayo y su base `test_`. Ejecuta `migrate`, revierte `servicios` a `0016`, reaplica `0017` y ejecuta pruebas dirigidas y regresión completa con `DB_ENGINE=mysql`. Registra especialmente la prueba de bloqueo de filas.

Con Gunicorn y Nginx de laboratorio ejecuta `nginx -t`, verifica estáticos, Swagger y ReDoc, y repite descargas autorizadas con `MEDIA_X_ACCEL=false` y `true`. Observa que el proxy entregue los bytes y que el acceso anónimo, cruzado o directo al alias interno quede denegado. Comprueba permisos, enlaces, TLS y rechazo por tamaño. Usa `check --deploy` con secretos sintéticos separados. Los resultados locales solo prueban FileResponse y el encabezado de entrega delegada.

El rollback restaura el SHA de 8A.5 `86e69fa3d744593bbd1c102d6ff1713b94e75a3d` con el procedimiento habitual. Esta candidata carece de cambios de esquema. Conserva la migración `0017` y sus claves de idempotencia. Coordina clientes y renovación de credenciales si hubo un cambio de clave de firma durante el ensayo.

## 15. Laboratorio y actualización autorizada para el cliente iOS operativo

La rama iOS conserva la API 1.0.0 y extiende respuestas y filtros que usa la app. Para un laboratorio integrado, selecciona en Git el **SHA probado que contiene las extensiones de API**, descrito en [las pruebas iOS](IOS_PRUEBAS.md). La app se instala desde Xcode o TestFlight. El servidor ejecuta Django, MariaDB, Gunicorn y Nginx. Usa una instancia autorizada y una base distinta de la municipal para el recorrido sintético.

### Inventario por SSH

Obtén el host vigente y la huella SSH de la consola o de un administrador autorizado. Confirma DNS y certificado antes de asignar un origen a iOS. Los valores históricos de IP y dominio sirven para localizar recursos, sujetos a comprobación.

```bash
ssh -i ~/.ssh/CLAVE_DE_LA_INSTANCIA.pem ec2-user@HOST_EC2
cd /var/www/negocio
git status --short
SGR_ANTERIOR=$(git rev-parse HEAD)
printf 'SHA anterior: %s\n' "$SGR_ANTERIOR"
df -h /var/www/negocio /var/backups
python3.11 --version
sudo systemctl is-active laserena nginx
sudo systemctl show laserena -p FragmentPath -p DropInPaths -p WorkingDirectory
sudo nginx -t
.venv/bin/python manage.py showmigrations servicios
```

Si existen cambios locales sobre archivos versionados, regístralos y resuélvelos antes de cambiar de versión. Conserva un inventario privado de la unidad Gunicorn, configuraciones Nginx, certificados y permisos. Verifica que Gunicorn escuche en la interfaz local y Nginx sea el único punto público.

### Respaldo coordinado

Confirma la base que usas, el nombre de la cuenta de respaldo, el archivo privado de opciones y la huella del destinatario respaldada por el equipo. Amazon Linux 2023 requiere GnuPG completo cuando la variante mínima carece de `--trust-model`. Si ya tienes el paquete mínimo, usa `sudo dnf swap gnupg2-minimal gnupg2-full` mientras el servicio sigue activo. Conserva la clave privada de recuperación fuera de EC2.

```bash
read -r -p 'Base MariaDB de esta instalación: ' SGR_DB
read -r -p 'Huella de la clave pública GPG autorizada: ' SGR_GPG
sudo install -d -m 0700 /etc/sgr/gpg /var/backups/sgr
sudo test -r /etc/sgr/mariadb-respaldo.cnf
sudo gpg --homedir /etc/sgr/gpg --list-keys "$SGR_GPG"
sudo mariadb --defaults-extra-file=/etc/sgr/mariadb-respaldo.cnf --database="$SGR_DB" -e 'SELECT 1'
printf '%s' 'prueba SGR' | sudo gpg --homedir /etc/sgr/gpg --batch --trust-model always \
  --recipient "$SGR_GPG" --output - --encrypt >/dev/null
```

Pausa todos los escritores, incluido Gunicorn. Con las comprobaciones aprobadas y dentro de la ventana acordada:

```bash
cd /var/www/negocio
SGR_ID="previo-ios-$(date -u +%Y%m%dT%H%M%SZ)"
SGR_PAQUETE="/var/backups/sgr/sgr-$SGR_ID.tar.gpg"
sudo install -d -m 0755 /usr/local/libexec/sgr
sudo install -m 0755 deploy/respaldo_sgr.py /usr/local/libexec/sgr/respaldo_sgr.py
sudo systemctl stop laserena &&
sudo env GNUPGHOME=/etc/sgr/gpg python3.11 /usr/local/libexec/sgr/respaldo_sgr.py crear \
  --proyecto /var/www/negocio --destino /var/backups/sgr \
  --opciones /etc/sgr/mariadb-respaldo.cnf --base "$SGR_DB" \
  --nombre "$SGR_ID" --destinatario "$SGR_GPG" --revision "$SGR_ANTERIOR" &&
test "$(sudo sha256sum "$SGR_PAQUETE" | cut -d ' ' -f1)" = "$(sudo cat "$SGR_PAQUETE.sha256")" &&
printf 'Respaldo y SHA-256 válidos: %s\n' "$SGR_PAQUETE"
```

Esta copia contiene MariaDB, evidencias y la configuración de aplicación. Respalda Nginx, systemd y TLS con el procedimiento de la sección 2. Descifra y verifica el paquete desde la estación de recuperación y ensaya una restauración a otra base. Si falla el respaldo, recupera el servicio anterior con `sudo systemctl start laserena`. Si hubo escrituras después de una verificación, toma un respaldo actualizado con escritores pausados.

### Código, migraciones y servicios

```bash
cd /var/www/negocio
git fetch origin refs/heads/mejoras/etapa8b-ios:refs/remotes/origin/mejoras/etapa8b-ios
read -r -p 'SHA completo aprobado para ensayo: ' SGR_CANDIDATA
git merge-base --is-ancestor "$SGR_ANTERIOR" "$SGR_CANDIDATA" &&
git merge-base --is-ancestor "$SGR_CANDIDATA" origin/mejoras/etapa8b-ios &&
git diff --quiet && git diff --cached --quiet &&
git switch --detach "$SGR_CANDIDATA"
```

Si cambiaron dependencias, conserva el entorno virtual anterior y prepara otro según la sección 3. Para instalar desde `requirements.txt` en ese entorno limpio, usa `.venv/bin/python -m pip install -r requirements.txt`. Comprueba Django, la lista de migraciones y las configuraciones antes de iniciar:

```bash
.venv/bin/python -m pip check &&
.venv/bin/python manage.py check &&
.venv/bin/python manage.py check --deploy &&
.venv/bin/python manage.py makemigrations --check --dry-run &&
.venv/bin/python manage.py spectacular --validate --fail-on-warn --file /tmp/sgr-ec2-openapi.yaml &&
.venv/bin/python manage.py showmigrations servicios &&
.venv/bin/python manage.py migrate --plan
```

Revisa en el archivo privado `.env` el dominio permitido, la conexión a la base, `DEBUG=False`, `HTTPS=True`, `MEDIA_X_ACCEL=false` cuando corresponde a la entrega probada, y `JWT_SIGNING_KEY` aleatoria de al menos 32 bytes e independiente de `SECRET_KEY`. Una rotación exige iniciar sesión otra vez. Conserva el certificado completo de TLS, las cabeceras del proxy y el límite de cuerpo Nginx de 6 MiB para admitir fotografías de hasta 5 MiB. El aviso HSTS de subdominios y precarga se ratifica según dominios autorizados. No conviertas el directorio de evidencias en estático público.

Comprueba que el plan coincide con el ensayado. Desde perfiles corresponde aplicar 0017. Las migraciones 0015 y 0016 dependen de la revisión instalada. Esta extensión iOS de API no agrega migraciones.

```bash
.venv/bin/python manage.py migrate --noinput &&
.venv/bin/python manage.py migrate --check &&
.venv/bin/python manage.py collectstatic --noinput &&
sudo nginx -t &&
sudo systemctl start laserena &&
sudo systemctl reload nginx &&
sudo systemctl is-active laserena nginx
```

```bash
read -r -p 'Dominio HTTPS autorizado: ' SGR_DOMINIO
git rev-parse HEAD
.venv/bin/python manage.py showmigrations servicios
curl -fsS -o /dev/null -w 'Acceso: %{http_code}\n' "https://$SGR_DOMINIO/acceso/"
curl -fsS -o /dev/null -w 'OpenAPI: %{http_code}\n' "https://$SGR_DOMINIO/api/esquema/"
curl -sS -o /dev/null -w 'Evidencia sin JWT: %{http_code}\n' "https://$SGR_DOMINIO/api/evidencias/1/archivo/"
```

Espera 401 para la última comprobación. Con datos de ensayo valida que un usuario autorizado reciba la misma fotografía por web y JWT, que otro territorio reciba 404, que se preserve el tipo real, y que un cuerpo superior al límite reciba 413 del proxy. En Xcode configura ese origen HTTPS y sigue el [recorrido funcional](manuales/APLICACION_IOS.md). La aprobación funcional de la instalación es independiente de la regresión automatizada.

### Recuperación

Guarda el SHA anterior, nuevo, plan, respaldo e inventario. Ante fallo después de migrar, conserva logs y estado de base sin compartir contraseñas o datos personales. Desde etapa 8A, estas extensiones son aditivas. Puede revertirse el código anterior conservando 0017 y sus columnas nulas si el ensayo confirma esa combinación. Recupera el entorno anterior si cambiaste dependencias.

```bash
sudo systemctl stop laserena
git switch --detach "$SGR_ANTERIOR" &&
.venv/bin/python manage.py check &&
.venv/bin/python manage.py collectstatic --noinput &&
sudo nginx -t &&
sudo systemctl start laserena &&
sudo systemctl reload nginx &&
sudo systemctl is-active laserena nginx
```

Para cambios de esquema incompatibles, restaura el respaldo verificado en una base y directorio separados. Concilia las escrituras realizadas después del respaldo antes de cambiar la base activa. Aplica el [procedimiento de recuperación](OPERACION_SGR.md#recuperación) con aprobación del responsable de datos.
