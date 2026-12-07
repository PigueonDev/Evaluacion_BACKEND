# Instalación y recuperación del SGR

Procedimiento para una instancia de ensayo aislada. El servicio de referencia trabaja en `/var/www/negocio`, usa el usuario `ec2-user` y escucha en `127.0.0.1:8000`. El archivo `deploy/nginx.conf` publica los estáticos. Antes de adoptar la guía en una instancia existente, contrastar estas rutas con `systemctl cat laserena` y `nginx -T`.

## Instalación de ensayo

1. Obtener el SHA revisado del PR 15 y hacer un checkout de ese SHA en un directorio nuevo. Registrar también el SHA y las dependencias de la versión anterior.
2. Con Python 3.11 o superior disponible, ejecutar `python3.11 -m venv .venv`, `.venv/bin/pip install -r requirements.txt` y `.venv/bin/pip check`. El proyecto incluye PyMySQL para conectarse a MariaDB.
3. Crear una base MariaDB de ensayo y una cuenta limitada a esa base. Copiar `.env.example` a `.env` con modo 0600. Configurar SECRET_KEY, DEBUG=False, ALLOWED_HOSTS, DB_ENGINE=mysql, DB_NAME, DB_HOST, DB_PORT, DB_USER y DB_PASSWORD. Configurar HTTPS según el proxy y probar la recuperación de contraseña con un buzón de ensayo. Mantener secretos fuera de Git.
4. Crear respaldo antes de cambiar un esquema existente. Ejecutar `.venv/bin/python manage.py showmigrations --plan`, `.venv/bin/python manage.py migrate --plan` y luego `.venv/bin/python manage.py migrate --noinput`. Confirmar con `.venv/bin/python manage.py migrate --check`. Si se detectan RUT o metas ambiguas, conservar los registros y resolver la discrepancia con el responsable de los datos en una copia.
5. Para una instalación nueva, revisar período y metas antes de ejecutar `.venv/bin/python manage.py cargar_matriz`. Ese comando crea catálogos y metas. El modificador de actualización sobreescribe valores y sube versiones. La decisión requiere revisión funcional.
6. Ejecutar `.venv/bin/python manage.py collectstatic --noinput` en un STATIC_ROOT nuevo; archivos previos con igual fecha pueden conservar su modo anterior. Verificar lectura de estáticos por el trabajador Nginx y el control de acceso a adjuntos privados. Revisar `.venv/bin/python manage.py check --deploy`, unidad de servicio y `nginx -t` antes de iniciar el servicio en ensayo.
7. Probar la salud del servicio, el acceso, una operación sintética y `/api/swagger/` con navegador. El bundle en `/static/drf_spectacular_sidecar/swagger-ui-dist/swagger-ui-bundle.js` debe devolver 200 y JavaScript; comprobar además que la interfaz presenta los endpoints.

## Respaldo coordinado

Pausar escrituras y procesos de fondo durante la copia coordinada de BD y adjuntos. Para tablas InnoDB, usar una instantánea consistente y evitar cambios de esquema durante el dump. En estos ejemplos el operador ya ha definido DB_NAME, DB_RESTORE y BACKUP_DIR y usa un archivo privado de opciones de MariaDB (`DB_OPTIONS`, modo 0600). Crear un directorio de respaldo nuevo para cada ensayo.

```bash
umask 077
mkdir -p "$BACKUP_DIR"
mariadb-dump --defaults-extra-file="$DB_OPTIONS" --single-transaction --routines --events --triggers "$DB_NAME" > "$BACKUP_DIR/base.sql"
tar -C /var/www/negocio -czf "$BACKUP_DIR/adjuntos.tar.gz" media
(cd "$BACKUP_DIR" && sha256sum base.sql adjuntos.tar.gz > SHA256SUMS)
```

Comprobar el código de salida de cada operación. Guardar configuración, secretos y claves por el canal cifrado municipal; registrar el SHA del código, la versión de Python/MariaDB y el instante de la copia. Cifrar el respaldo y conservar una copia independiente con acceso restringido.

## Recuperación

1. Preparar una instancia aislada con el código del mismo SHA. Crear una base **vacía** distinta del origen. Deshabilitar envíos de correo y conexiones externas durante el ensayo.
2. Verificar las sumas con `(cd "$BACKUP_DIR" && sha256sum -c SHA256SUMS)`. Restaurar con `mariadb --defaults-extra-file="$DB_OPTIONS" "$DB_RESTORE" < "$BACKUP_DIR/base.sql"`. Extraer el archivo de adjuntos en el directorio vacío de recuperación. Restaurar propietarios y permisos según las cuentas de servicio.
3. Apuntar la configuración a la base recuperada. Comparar cantidades por entidad, relaciones, migraciones aplicadas y una muestra de archivos con el inventario del respaldo. Ejecutar `manage.py migrate --check`, verificar un cálculo conocido, el acceso por perfil y la descarga autorizada de un adjunto.
4. Para recuperar una versión anterior con esquema incompatible, restaurar código, base, configuración y archivos del mismo punto de respaldo en un entorno separado. Registrar escrituras posteriores que requerirían conciliación. Cambiar tráfico solo tras validar el conjunto recuperado y obtener autorización operativa.
5. Registrar tiempos reales de recuperación, pérdida de datos admisible y responsable de la aceptación. El ensayo de esta auditoría cubrió el dump y la restauración de una base sintética. La recuperación integral de la instancia municipal y sus adjuntos requiere un ensayo propio.

## Comprobaciones previas al despliegue

- [ ] Aprobación municipal de la matriz, las excepciones de ingreso y el protocolo funcional.
- [ ] SHA revisado, suites en ambos motores, evidencias y defectos abiertos revisados.
- [ ] Compatibilidad del Python, MariaDB, espacio en disco y permisos verificados en la instancia destinataria.
- [ ] Inventario de migraciones y respaldo recuperable de base, configuración y adjuntos.
- [ ] Variables de producción revisadas, HTTPS válido, límites de acceso y correo probados.
- [ ] Aislamiento de delegaciones, ingreso, aprobación, cierre semanal y cálculo verificados en ensayo.
- [ ] Swagger, estáticos, tablas navegables y gráficos revisados desde el proxy con navegador.
- [ ] Latencia aceptada al volumen municipal; responsables, ventana, monitorización y recuperación acordados.

## Evidencias privadas en AWS

La configuración recomendada es `MEDIA_X_ACCEL=false` en el `.env` del servicio. Gunicorn abre y transmite el archivo después de autorizar al usuario. En la unidad de referencia, Gunicorn trabaja como `ec2-user`. Debe tener permiso de lectura sobre los adjuntos históricos y nuevos y de paso sobre los directorios. Las cargas nuevas mantienen modo `0640`. Nginx conserva la ubicación `/media-protegida/` como `internal`. La URL `/media/` debe llegar a Django por el proxy.

1. En el ensayo, verificar el usuario y grupo con `systemctl show laserena -p User -p Group`, identificar la ruta con `namei -l /ruta/al/adjunto-sintetico.png` y probar la lectura con `sudo -u ec2-user test -r /ruta/al/adjunto-sintetico.png`. Sustituir el usuario por el de la unidad activa si difiere.
2. Inventariar propietarios, grupos y permisos del histórico. Si un adjunto está fuera del alcance del usuario del servicio, corregir ese propietario o aplicar una ACL privada y acotada. Verificar los directorios padre. Mantener las restricciones de acceso y evitar permisos de lectura general. Con SELinux activo, revisar también las denegaciones y etiquetas aplicables.
3. Configurar `MEDIA_X_ACCEL=false` y reiniciar Gunicorn en la ventana de ensayo. `collectstatic` se aplica a estáticos públicos y no cambia los adjuntos.
4. Probar desde Nginx con una cuenta de la delegación, otra de una delegación distinta y una sesión anónima. La propia debe recibir 200 e imagen, la ajena 404, la anónima una redirección a acceso y la ubicación interna directa 404. Comprobar `Cache-Control: private, no-store`.
5. Si se decide activar `MEDIA_X_ACCEL=true`, el trabajador Nginx también necesita lectura privada del árbol y permiso de paso en sus ancestros. Usar grupo o ACL dedicada para archivos existentes y nuevos, verificar las etiquetas SELinux y repetir las cuatro comprobaciones. Con un trabajador distinto del propietario y sin permiso de grupo, Nginx devuelve 403 aunque Django autorice.

La entrega directa ocupa un trabajador Gunicorn mientras se transmite el archivo. Evaluar duración y concurrencia en el ensayo antes de habilitar delegación a Nginx. Mantener la autorización en Django en ambos modos.

## Respaldo cifrado de etapa 4

`deploy/respaldo_sgr.py` crea una copia del dump MariaDB, el árbol `media`, el archivo `.env` y el SHA de código. Conserva un manifiesto SHA-256 interno y una suma del archivo cifrado. La creación solo necesita la clave pública de recuperación. La verificación interna requiere la clave privada y debe realizarse en un entorno aislado del servicio.

Antes de la copia, coordinar la suspensión de escrituras y tareas programadas para tomar la base y los archivos en un mismo punto lógico. Usar un archivo de opciones de MariaDB con modo 0600, una cuenta de respaldo con los permisos que requieran las tablas y objetos, un destino privado 0700 fuera del repositorio y espacio para los temporales. Confirmar por un canal independiente la huella de la clave pública. Documentar el estado y versión de la unidad systemd y Nginx si difieren de la revisión registrada.

```bash
python3 deploy/respaldo_sgr.py crear \
  --proyecto "$SGR_ROOT" --destino "$BACKUP_DIR" --opciones "$DB_OPTIONS" \
  --base "$DB_NAME" --nombre "$BACKUP_ID" --destinatario "$GPG_FINGERPRINT" \
  --revision "$SGR_REVISION"

python3 deploy/respaldo_sgr.py verificar "$BACKUP_DIR/sgr-$BACKUP_ID.tar.gpg" \
  --recuperar "$RESTORE_NEW_DIR"
```

Conservar juntos el archivo cifrado y su suma, en un almacenamiento con control de acceso. La suma detecta corrupción; preservar además la procedencia mediante acceso restringido al almacén y sus registros. La verificación comprueba la estructura del paquete, el contenido de cada componente y que los adjuntos no contengan enlaces ni rutas que salgan de `media`.

En recuperación, usar un directorio nuevo bajo un padre privado 0700. Restaurar `mariadb.sql` en una base vacía de ensayo, extraer `media.tar.gz` en el directorio de la instalación aislada y copiar `configuracion.env` con modo 0600 únicamente a ese entorno. Ajustar la conexión a la BD de ensayo antes de iniciar el servicio. Conciliar propietarios y permisos privados, verificar el SHA del código y ejecutar `manage.py migrate --check`. Después probar una descarga autorizada, una denegación de otra delegación y un resultado conocido de cumplimiento. Mantener los componentes extraídos bajo acceso restringido y aplicar la retención aprobada.

La prueba de etapa 4 comprobó el cifrado, la verificación, la detección de corrupción y la restauración de una fila MariaDB, una evidencia y el archivo de configuración sintéticos.
