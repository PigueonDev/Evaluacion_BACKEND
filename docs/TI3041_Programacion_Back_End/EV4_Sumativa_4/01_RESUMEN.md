# Evaluación Sumativa 4 — Resumen

**Materia:** Programación Back End (TI3041)  
**Evaluación:** Sumativa N.° 4  
**Proyecto:** API RESTful del SGR (JWT, Swagger, Excel y PDF)  
**Integrantes:** Cristhopher Rubio y Rodrigo Maximiliano Álvarez Montero

El código de esta evaluación vive en la rama `cursor/eva4-api-rest-jwt-e768` y ramas de integración. Este documento resume el alcance para la entrega académica.

## Objetivo

Exponer el SGR como **API JSON** autenticada con JWT, documentada con Swagger/OpenAPI, con permisos por perfil y exportaciones a Excel y PDF.

## Endpoints

| Recurso | Rutas | Operaciones |
|---|---|---|
| JWT | `/api/token/`, `/api/token/renovar/`, `/api/token/verificar/`, `/api/token/revocar/`, `/api/yo/` | obtener, renovar (rotación), verificar, revocar, perfil |
| Usuarios | `/api/usuarios/`, `/api/usuarios/<id>/` | GET, POST, PUT, DELETE (escritura solo Administrador) |
| Cartas | `/api/cartas/`, `/api/cartas/<id>/` | GET, POST, PUT, DELETE |
| Actividades | `/api/actividades/`, tareas, revisión | consultar, registrar atómico, modificar, anular, aprobar o rechazar |
| Exportaciones | `.../exportar/excel/` y `.../pdf/` | openpyxl y ReportLab |
| Documentación | `/api/swagger/`, `/api/redoc/`, `/api/esquema/` | Swagger UI con Authorize (Bearer) |

## Seguridad de la API

- Todo endpoint exige autenticación salvo token, esquema y Swagger.
- Access token 15 min; refresh 8 h con rotación y lista negra.
- El payload JWT no lleva correo ni datos personales.
- Límite de 10 intentos por minuto en `/api/token/`.
- Serializers distintos por perfil: Supervisor y Administrativo no reciben correos, teléfonos ni contactos.
- Filtro por delegación: un ID ajeno responde 404 (no revela que el registro existe).

## Prueba rápida

```bash
curl -s -X POST http://127.0.0.1:8000/api/token/ -H "Content-Type: application/json" \
     -d '{"username": "admin.demo", "password": "Serena-demo-2026"}'
curl -s http://127.0.0.1:8000/api/cartas/ -H "Authorization: Bearer <access>"
```

## Documento complementario

- [`02_EVIDENCIAS_IA.md`](02_EVIDENCIAS_IA.md)
