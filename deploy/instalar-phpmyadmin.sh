#!/bin/bash
# Instala PHP-FPM y phpMyAdmin en Amazon Linux 2 o Amazon Linux 2023.
# Uso: sudo bash deploy/instalar-phpmyadmin.sh
set -euo pipefail

if [[ ${EUID} -ne 0 ]]; then
	echo "Ejecuta este script con sudo." >&2
	exit 1
fi

OS_ID=$(. /etc/os-release && echo "${ID}")
OS_VERSION=$(. /etc/os-release && echo "${VERSION_ID}")

if [[ "${OS_ID}" != "amzn" ]]; then
	echo "Este script está pensado para Amazon Linux (detectado: ${OS_ID})." >&2
	exit 1
fi

echo "Instalando PHP-FPM y phpMyAdmin en Amazon Linux ${OS_VERSION}..."

if [[ "${OS_VERSION}" == "2" ]]; then
	if command -v amazon-linux-extras >/dev/null 2>&1; then
		amazon-linux-extras enable nginx1 >/dev/null || true
		amazon-linux-extras enable php8.2 >/dev/null \
			|| amazon-linux-extras enable php8.1 >/dev/null \
			|| amazon-linux-extras enable php8.0 >/dev/null \
			|| true
		yum clean metadata >/dev/null
	fi
	yum install -y php php-fpm php-mysqlnd php-mbstring php-xml php-json php-gd nginx
else
	dnf install -y php php-fpm php-mysqlnd php-mbstring php-xml php-json php-gd nginx
fi

systemctl enable --now php-fpm

SOCKET_AL2=/var/run/php-fpm/www.sock
SOCKET_AL2023=/run/php-fpm/www.sock
if [[ -S "${SOCKET_AL2}" && ! -S "${SOCKET_AL2023}" ]]; then
	mkdir -p /run/php-fpm
	ln -sfn "${SOCKET_AL2}" "${SOCKET_AL2023}"
	echo "Enlace del socket PHP-FPM de Amazon Linux 2: ${SOCKET_AL2023} -> ${SOCKET_AL2}"
fi

# Nginx debe poder usar el socket que PHP-FPM crea como usuario apache.
if getent group apache >/dev/null && getent passwd nginx >/dev/null; then
	usermod -aG apache nginx || true
fi

if [[ -f /etc/php-fpm.d/www.conf ]]; then
	sed -i 's/^listen.acl_users =.*/listen.acl_users = apache,nginx/' /etc/php-fpm.d/www.conf
	systemctl restart php-fpm
fi

mkdir -p /usr/share/phpmyadmin
if [[ ! -f /usr/share/phpmyadmin/index.php ]]; then
	curl -fsSL -o /tmp/phpMyAdmin-latest-all-languages.tar.gz \
		https://www.phpmyadmin.net/downloads/phpMyAdmin-latest-all-languages.tar.gz
	tar xzf /tmp/phpMyAdmin-latest-all-languages.tar.gz --strip-components=1 -C /usr/share/phpmyadmin
	rm -f /tmp/phpMyAdmin-latest-all-languages.tar.gz
fi

if [[ ! -f /usr/share/phpmyadmin/config.inc.php ]]; then
	cp /usr/share/phpmyadmin/config.sample.inc.php /usr/share/phpmyadmin/config.inc.php
fi

SECRETO=$(python3 -c "import secrets; print(secrets.token_urlsafe(32)[:32])")
python3 - "${SECRETO}" <<'PY'
import pathlib
import re
import sys

secreto = sys.argv[1]
ruta = pathlib.Path("/usr/share/phpmyadmin/config.inc.php")
texto = ruta.read_text(encoding="utf-8")
texto = re.sub(
    r"\$cfg\['blowfish_secret'\]\s*=\s*'';",
    f"$cfg['blowfish_secret'] = '{secreto}';",
    texto,
    count=1,
)
if "AllowRoot" not in texto:
    texto += (
        "\n$cfg['Servers'][1]['host'] = '127.0.0.1';\n"
        "$cfg['Servers'][1]['AllowRoot'] = false;\n"
        "$cfg['LoginCookieValidity'] = 1800;\n"
        "$cfg['DefaultLang'] = 'es';\n"
    )
ruta.write_text(texto, encoding="utf-8")
PY

mkdir -p /usr/share/phpmyadmin/tmp
if getent passwd apache >/dev/null; then
	chown -R apache:apache /usr/share/phpmyadmin/tmp
else
	chown -R nginx:nginx /usr/share/phpmyadmin/tmp
fi
chmod 700 /usr/share/phpmyadmin/tmp

if command -v getenforce >/dev/null && [[ "$(getenforce)" != "Disabled" ]]; then
	setsebool -P httpd_can_network_connect_db 1 || true
	restorecon -Rv /usr/share/phpmyadmin >/dev/null || true
fi

echo
echo "phpMyAdmin queda en /phpmyadmin/ (Nginx debe tener deploy/nginx.conf)."
echo "En el login de phpMyAdmin usa:"
echo "  usuario:     sgr_user"
echo "  contraseña:  la de DB_PASSWORD en /var/www/negocio/.env"
echo "No uses root: en Amazon Linux 2 root solo entra con sudo mysql."
echo "Si aún no existe sgr_user: edita deploy/crear-base.sql y corre sudo mysql < deploy/crear-base.sql"
