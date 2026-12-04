# Evidencias de IA — Evaluación Sumativa 1

**Materia:** Programación Back End (TI3041)  
**Evaluación:** Sumativa N.° 1  
**Herramienta:** Cursor (modelo Grok 4.6)  
**Fecha:** 28 de agosto de 2026

## Descripción

Se desarrolló un sitio web modular con Django para presentar información institucional y de trámites de la Municipalidad de La Serena. El sistema no usa base de datos: las vistas leen archivos JSON, procesan listas con ciclos y condicionales, y envían el resultado a plantillas Bootstrap mediante el contexto.

El archivo `Contexto_Institucional_Municipalidad_La_Serena_2026.pdf` descargado correspondía a la página de inicio de sesión de INACAP (ADFS) y no al documento institucional. El contenido se construyó con información pública de la comuna (misión, visión, alcaldesa Daniela Norambuena y ejes 2025-2026).

## Prompts utilizados

### Prompt 1 (solicitud inicial)

> necesito hacer un backend y con estas instrucciones de la evaluación sumativa 1; la documentación está ahí; haz un entorno virtual, descarga las librerías y completa todo lo necesario.

### Prompt 2 (contexto de los PDFs)

Se adjuntaron:

- `Evaluación sumativa 1.pdf` (requerimientos oficiales del proyecto Django)
- `Contexto_Institucional_Municipalidad_La_Serena_2026.pdf` (archivo que resultó ser login INACAP)

## Respuestas obtenidas y cómo se incorporaron

| Apoyo de la IA | Incorporación en el proyecto |
|---|---|
| Arquitectura de dos apps Django y `urls.py` raíz con `include` | `laserena/urls.py`, `institucional/urls.py`, `servicios/urls.py` |
| Carga de JSON desde vistas | `laserena/json_utils.py` y lectura en ambas apps |
| Plantilla base con Bootstrap (navbar, header, footer) | `templates/base.html` + `{% extends %}` en todas las páginas |
| Componentes HTML/Bootstrap (cards, badges, breadcrumb, filtros) | Inicio, autoridades, catálogo y ficha de servicio |
| Bootstrap local (CSS/JS en `static/`) | Descarga en `generar_estaticos.py` |
| Imágenes locales por app | Faro/edificio en institucional; atención ciudadana en servicios |
| Entorno virtual y dependencias | `.venv`, `requirements.txt` (Django, WhiteNoise, Pillow) |

## Cumplimiento de requisitos EV1

1. Proyecto Django principal: `laserena`.
2. Dos aplicaciones: `institucional` y `servicios`.
3. Rutas principales que delegan a cada app.
4. Cada app tiene `urls.py` y al menos dos vistas.
5. Variables, tipos, operadores, funciones, `if` y `for` en las vistas.
6. Librería externa web: WhiteNoise; Pillow para imágenes.
7. Sin modelos ni uso de ORM; datos 100 % JSON.
8. Bootstrap almacenado en `static/css` y `static/js`.
9. `base.html` con navegación, encabezado, pie y `{% static %}`.
10. Herencia con `{% extends %}` y `{% block %}`.
11. Navegación global a ambas aplicaciones.
12. Imágenes locales con `{% static %}`.
