# Guía de despliegue en Amazon Linux EC2 — Evaluación Sumativa 2

**Materia:** Programación Back End (TI3041)  
**Evaluación:** Sumativa N.° 2

## 1. Grupo de seguridad

| Tipo | Puerto | Origen |
|---|---|---|
| SSH | 22 | My IP |
| HTTP | 80 | 0.0.0.0/0 |
| HTTPS | 443 | 0.0.0.0/0 (solo si hay certificado) |

No abrir el puerto 3306. MariaDB solo escucha en localhost.

## 2. Actualizar el código en `/var/www/negocio`

```bash
cd /var/www/negocio
git pull origin main
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
```

Si `git pull` se detiene por cambios locales en `deploy/nginx.conf`:

```bash
cp deploy/nginx.conf ~/nginx.conf.respaldo
git checkout -- deploy/nginx.conf
git pull origin main
```

## 3. `.env`

```
SECRET_KEY=<salida de python3 -c "import secrets; print(secrets.token_urlsafe(50))">
DEBUG=False
ALLOWED_HOSTS=IP_PUBLICA_EC2,localhost
DB_ENGINE=mysql
DB_NAME=sgr_laserena
DB_USER=sgr_user
DB_PASSWORD=TU_CLAVE
DB_HOST=127.0.0.1
DB_PORT=3306
PHPMYADMIN_URL=/phpmyadmin/
HTTPS=False
```

```bash
chmod 600 /var/www/negocio/.env
```

Con `DEBUG=False` el sitio no arranca si `SECRET_KEY` está vacía o es la de ejemplo.

## 4. phpMyAdmin y PHP-FPM

```bash
sudo dnf install -y php php-fpm php-mysqlnd php-mbstring php-xml php-json
sudo systemctl enable --now php-fpm
cd /tmp
curl -LO https://www.phpmyadmin.net/downloads/phpMyAdmin-latest-all-languages.tar.gz
sudo mkdir -p /usr/share/phpmyadmin
sudo tar xzf phpMyAdmin-latest-all-languages.tar.gz --strip-components=1 -C /usr/share/phpmyadmin
sudo cp /usr/share/phpmyadmin/config.sample.inc.php /usr/share/phpmyadmin/config.inc.php
CLAVE=$(openssl rand -hex 16)
sudo sed -i "s|\$cfg\['blowfish_secret'\] = '';|\$cfg['blowfish_secret'] = '$CLAVE';|" /usr/share/phpmyadmin/config.inc.php
sudo mkdir -p /usr/share/phpmyadmin/tmp
sudo chown -R apache:apache /usr/share/phpmyadmin/tmp
```

Permisos de sesión PHP (error “Permission denied /var/lib/php/session”):

```bash
PHPUSER=$(ps -o user= -C php-fpm | grep -v root | head -1)
sudo chown -R root:$PHPUSER /var/lib/php/session
sudo chmod 770 /var/lib/php/session
sudo systemctl restart php-fpm
```

## 5. Nginx y Gunicorn

```bash
cd /var/www/negocio
sudo cp deploy/nginx.conf /etc/nginx/conf.d/laserena.conf
# Si hay otro .conf antiguo en conf.d que también escucha en el puerto 80, muévelo a un respaldo.
sudo nginx -t && sudo systemctl reload nginx
sudo cp deploy/laserena.service /etc/systemd/system/laserena.service
sudo systemctl daemon-reload
sudo systemctl restart laserena
sudo systemctl status laserena nginx php-fpm
```

## 6. Comprobaciones

```bash
curl -sI http://localhost/ | head -5
curl -sI http://localhost/phpmyadmin/ | head -5
# Debe redirigir a /acceso/?next=/phpmyadmin/ si no hay sesión.
```

En el navegador usa `http://` (no `https://`) si todavía no hay certificado. Si Chrome insiste en HTTPS, abre una ventana de incógnito.

phpMyAdmin pide el usuario de MariaDB (`sgr_user`), no el usuario de Django.

## 7. Fallos frecuentes

| Síntoma | Qué hacer |
|---|---|
| ERR_CONNECTION_REFUSED | Probar `http://`, confirmar la IP pública (`curl -s http://checkip.amazonaws.com`) y que Nginx escuche en `:80` (`sudo ss -tlnp \| grep :80`) |
| 404 de Django en `/phpmyadmin/` | Nginx está usando un `.conf` viejo; dejar solo `laserena.conf` |
| 502 Bad Gateway | `sudo journalctl -u laserena -n 50` |
| phpMyAdmin “session_start Permission denied” | Paso 4, carpeta `/var/lib/php/session` |
| Sitio sin estilos | `collectstatic` y permisos de `/var/www/negocio` |
| 400 Bad Request | Falta la IP en `ALLOWED_HOSTS` |
