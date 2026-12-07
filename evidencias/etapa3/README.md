# Protocolo propuesto de interfaz

22 casos ejecutados con Chromium en una base sintética. Cada caso abre un contexto de navegador propio; los perfiles identificados ingresan mediante el formulario. La columna de resultado consigna el código de la respuesta final y la presencia del texto esperado. Cada enlace abre la captura de ese caso. El docente aún debe validar la correspondencia de esta propuesta con EVA3.

| Caso | Actor | Acción | Resultado esperado | Obtenido | Estado y captura |
|---|---|---|---|---|---|
| UI-01 | anónimo | Abrir /acceso/ | 200 en /acceso/, «Acceso funcionarios» | 200 en /acceso/, texto visible | [aprobado](UI-01.png) |
| UI-02 | anónimo | Abrir /panel/ | 200 en /acceso/, «Acceso funcionarios» | 200 en /acceso/, texto visible | [aprobado](UI-02.png) |
| UI-03 | anónimo | Abrir /acceso/recuperar/ y solicitar enlace a una dirección sintética | 200 en /acceso/recuperar/enviado/, «Revisa tu correo» | 200 en /acceso/recuperar/enviado/, texto visible | [aprobado](UI-03.png) |
| UI-04 | admin-qa | Abrir /administracion/usuarios/ y buscar «operador-qa» | 200 en /administracion/usuarios/, «operador-qa» | 200 en /administracion/usuarios/, texto visible | [aprobado](UI-04.png) |
| UI-05 | admin-qa | Abrir /administracion/grupos/ y buscar «Supervisor» | 200 en /administracion/grupos/, «Supervisor» | 200 en /administracion/grupos/, texto visible | [aprobado](UI-05.png) |
| UI-06 | admin-qa | Abrir /servicios/panel-municipal/ | 200 en /servicios/panel-municipal/, «Actividades registradas» | 200 en /servicios/panel-municipal/, texto visible | [aprobado](UI-06.png) |
| UI-07 | admin-qa | Abrir /administracion/delegaciones/ y buscar «Delegación QA» | 200 en /administracion/delegaciones/, «Delegación QA» | 200 en /administracion/delegaciones/, texto visible | [aprobado](UI-07.png) |
| UI-08 | admin-qa | Abrir /administracion/territorios/ y buscar «CENTRO-QA» | 200 en /administracion/territorios/, «Centro QA» | 200 en /administracion/territorios/, texto visible | [aprobado](UI-08.png) |
| UI-09 | admin-qa | Abrir /administracion/trimestres/ | 200 en /administracion/trimestres/, «Período QA» | 200 en /administracion/trimestres/, texto visible | [aprobado](UI-09.png) |
| UI-10 | supervisor-qa | Abrir /servicios/aprobaciones/ | 200 en /servicios/aprobaciones/, «No hay actividades pendientes esta semana.» | 200 en /servicios/aprobaciones/, texto visible | [aprobado](UI-10.png) |
| UI-11 | supervisor-qa | Abrir /oficina/ausencias/registrar/ | 200 en /oficina/ausencias/registrar/, «Funcionario» | 200 en /oficina/ausencias/registrar/, texto visible | [aprobado](UI-11.png) |
| UI-12 | supervisor-qa | Abrir /oficina/felicitaciones-y-reclamos/ | 200 en /oficina/felicitaciones-y-reclamos/, «No hay felicitaciones ni reclamos registrados.» | 200 en /oficina/felicitaciones-y-reclamos/, texto visible | [aprobado](UI-12.png) |
| UI-13 | supervisor-qa | Abrir /oficina/cartas/ y buscar «QA-vacío» | 200 en /oficina/cartas/, «No hay cartas con esos filtros.» | 200 en /oficina/cartas/, texto visible | [aprobado](UI-13.png) |
| UI-14 | supervisor-qa | Abrir /organizaciones/ y buscar «Organización sintética QA» | 200 en /organizaciones/, «Organización sintética QA» | 200 en /organizaciones/, texto visible | [aprobado](UI-14.png) |
| UI-15 | supervisor-qa | Abrir /administracion/usuarios/ | 403 en /administracion/usuarios/, «Acceso restringido» | 403 en /administracion/usuarios/, texto visible | [aprobado](UI-15.png) |
| UI-16 | operador-qa | Abrir /servicios/actividades/nueva/ | 200 en /servicios/actividades/nueva/, «Guardar actividad» | 200 en /servicios/actividades/nueva/, texto visible | [aprobado](UI-16.png) |
| UI-17 | operador-qa | Abrir /servicios/casos/ y buscar «QA-vacío» | 200 en /servicios/casos/, «No hay casos para este filtro.» | 200 en /servicios/casos/, texto visible | [aprobado](UI-17.png) |
| UI-18 | operador-qa | Abrir /oficina/beneficios/ y buscar «QA-vacío» | 200 en /oficina/beneficios/, «No hay beneficios con esos filtros.» | 200 en /oficina/beneficios/, texto visible | [aprobado](UI-18.png) |
| UI-19 | operador-qa | Abrir /oficina/ausencias/ y buscar «QA-vacío» | 200 en /oficina/ausencias/, «No hay ausencias registradas.» | 200 en /oficina/ausencias/, texto visible | [aprobado](UI-19.png) |
| UI-20 | operador-qa | Abrir /servicios/aprobaciones/ | 403 en /servicios/aprobaciones/, «Acceso restringido» | 403 en /servicios/aprobaciones/, texto visible | [aprobado](UI-20.png) |
| UI-21 | operador-qa | Abrir /administracion/grupos/ | 403 en /administracion/grupos/, «Acceso restringido» | 403 en /administracion/grupos/, texto visible | [aprobado](UI-21.png) |
| UI-22 | operador-qa | Abrir /organizaciones/ y buscar «Organización sintética QA» | 200 en /organizaciones/, «Organización sintética QA» | 200 en /organizaciones/, texto visible | [aprobado](UI-22.png) |

## Otros recorridos y alcance

El ensayo transaccional se volvió a ejecutar en esta etapa. Incluye alta de un día no computable, rechazo del ingreso en feriado, justificación de trabajo de la misma semana, aprobación al día siguiente, vigencias, renombre territorial y Swagger. Las siete capturas complementan los casos de acceso y consulta.

[Capturas de transacciones](transacciones/) · [Observaciones de Chromium y axe](interfaz.json) · [Detecciones antes de corregir el foco](interfaz-antes.json)

## Reproducción

Instalar las dependencias de la aplicación, Playwright para Python y Chromium en un entorno de QA. Obtener axe-core 4.10.3 para repetir el análisis de contraste y accesibilidad. Ejecutar desde la raíz con una base de pruebas descartable y una caché de pruebas propia.

```bash
SGR_AXE=/ruta/a/axe.min.js SGR_EVIDENCIAS_DIR=/tmp/sgr-interfaz python manage.py test qa.etapa3_interfaz
SGR_EVIDENCIAS_DIR=/tmp/sgr-transacciones python manage.py test qa.etapa2_interfaz
python manage.py test qa.etapa3_calculo qa.etapa3_graficos qa.etapa3_carga qa.etapa2_migraciones
python manage.py test -v 2
```

Seleccionar los motores con DB_ENGINE=sqlite y DB_ENGINE=mysql. El segundo utiliza las variables DB_NAME, DB_HOST, DB_PORT, DB_USER y DB_PASSWORD; Django necesita poder crear y eliminar su base de prueba. Las ejecuciones en paralelo deben usar nombres de base y directorios CACHE_DIR distintos.
