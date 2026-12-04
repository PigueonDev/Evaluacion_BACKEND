# Evaluación Sumativa 1 — Resumen

**Materia:** Programación Back End (TI3041)  
**Evaluación:** Sumativa N.° 1  
**Proyecto:** Sitio informativo de la Ilustre Municipalidad de La Serena  
**Estudiante:** Cristhopher Rubio  
**Fecha de referencia:** 28-08-2026

## Objetivo

Construir un sitio web Django modular que presente información institucional y un catálogo de trámites, **sin base de datos**. Las vistas leen archivos JSON, recorren listas con ciclos y condicionales, y envían el resultado a plantillas Bootstrap.

## Alcance implementado

- Proyecto Django `laserena` con dos aplicaciones: `institucional` y `servicios`.
- Rutas raíz que delegan a cada app (`include`).
- Cada app tiene `urls.py` y al menos dos vistas.
- Datos en `institucional/data/institucion.json` y `servicios/data/servicios.json`.
- Plantilla `templates/base.html` con navbar, encabezado, pie y `{% static %}`.
- Herencia `{% extends %}` / `{% block %}` en todas las páginas.
- Bootstrap 5 almacenado en `static/css` y `static/js` (no CDN en producción).
- Imágenes locales (Faro, edificio consistorial, atención ciudadana, escudo).
- Librerías externas: WhiteNoise (estáticos) y Pillow (generación de imágenes de apoyo).

## Páginas

| Ruta | Vista | Contenido |
|---|---|---|
| `/` | `institucional.views.inicio` | Presentación, misión, visión, delegaciones |
| `/autoridades/` | `institucional.views.autoridades` | Alcaldía y concejo |
| `/servicios/` | `servicios.views.catalogo` | Catálogo filtrable por categoría |
| `/servicios/<slug>/` | `servicios.views.detalle` | Ficha de un trámite |

## Qué no incluye esta evaluación

No hay modelos, migraciones ni ORM. El contenido se lee en las vistas y se envía al template por contexto. La persistencia relacional, el panel SGR, phpMyAdmin y el despliegue en EC2 corresponden a la **Evaluación Sumativa 2**.

## Documento complementario

- [`02_EVIDENCIAS_IA.md`](02_EVIDENCIAS_IA.md) — prompts, respuestas y cumplimiento de la pauta.
