# Seguridad del sitio — Evaluación Sumativa 2

**Materia:** Programación Back End (TI3041)  
**Evaluación:** Sumativa N.° 2 (ampliación de seguridad del MVP)

## Qué queda público

Inicio, autoridades, catálogo de servicios y fichas de trámites.

## Qué exige sesión de personal (`is_staff`)

Panel SGR, Actividades, Agenda, Administración, Django Admin, phpMyAdmin y cualquier archivo de `/media/` (evidencias).

Un visitante que escribe la URL a mano es enviado a `/acceso/?next=...`. Esos enlaces no aparecen en el menú, el pie ni la portada.

## Inyección SQL

- Todas las consultas pasan por el ORM de Django (parámetros, nunca concatenación).
- Los filtros `estado` y `categoria` solo aceptan valores de una lista blanca.
- Las búsquedas `q` se recortan a 100 caracteres.
- MariaDB usa `STRICT_TRANS_TABLES`.
- Pruebas automáticas envían `' OR '1'='1`, `DROP TABLE`, `UNION SELECT` y `SLEEP` y comprueban que no tienen efecto.

## Fuerza bruta

- Tras 5 intentos fallidos por IP y usuario, el login responde 429 durante 15 minutos.
- `/admin/login/` usa la misma vista (no hay puerta trasera).
- Nginx limita `/acceso/` y `/admin/login/` a 10 peticiones por minuto por IP.

## Datos y archivos

- Las evidencias de `/media/` solo se entregan al personal. Django autoriza y Nginx sirve el archivo con `X-Accel-Redirect` desde una ubicación `internal`.
- Se bloquean rutas con `../`.
- Solo se aceptan PDF, JPG, PNG y WEBP de hasta 5 MB.
- Las páginas con sesión se envían con `Cache-Control: no-store`.
- Cookies de sesión y CSRF: `HttpOnly`, `SameSite=Lax`, 2 horas, se cierran al cerrar el navegador.

## Cabeceras

`Content-Security-Policy` (solo scripts propios), `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy: same-origin`, `Permissions-Policy`.

## Nginx

- Oculta su versión (`server_tokens off`).
- Bloquea `.env`, `.git` y otros archivos ocultos.
- Bloquea carpetas internas de phpMyAdmin (`setup`, `libraries`, `vendor`, `tmp`).
- phpMyAdmin exige sesión staff (`auth_request`).

## Contraseñas

Mínimo 10 caracteres; no comunes, no solo números, no parecidas al usuario. Con `DEBUG=False` hace falta un `SECRET_KEY` propio.

## Auditoría de acceso

Cada login exitoso, fallido y cierre de sesión queda en el log con usuario e IP:

```bash
sudo journalctl -u laserena | grep seguridad
```

## Pendiente en el servidor (no es código)

El sitio en HTTP envía las contraseñas sin cifrar. Para HTTPS: dominio (puede ser DuckDNS), puerto 443, `certbot --nginx` y `HTTPS=True` en `.env`. Detalle en el README del repositorio.
