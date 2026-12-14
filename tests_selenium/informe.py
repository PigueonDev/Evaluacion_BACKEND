"""Informe académico a partir de los registros de la ejecución."""

CASOS = (
    ("Inicio válido", "Enviar las credenciales de un funcionario ficticio.", "Panel propio, cookie de sesión y cumplimiento de 0 %."),
    ("Inicio inválido", "Enviar un usuario válido y una contraseña incorrecta.", "Alerta de credenciales y ausencia de sesión."),
    ("Acceso anónimo", "Solicitar el panel desde un navegador nuevo.", "Redirección a acceso con parámetro next."),
    ("Registro de actividad", "Completar el formulario con una tarea y guardar.", "Registro pendiente, tarea guardada y 0 % en el panel."),
    ("Carga fotográfica", "Completar la tarea y enviar un PNG por multipart.", "Archivo guardado, miniatura cargada, evidencia pendiente y 0 %."),
    ("Revisión del delegado", "Abrir la cola de evidencias y aprobar la foto como DEL.", "Evidencia aprobada con validación del delegado. La actividad sigue pendiente y el cumplimiento en 0 %."),
    ("Aprobación de actividad", "Registrar la actividad, completar la tarea, aprobar la foto y aprobar la actividad.", "Una actividad aprobada y puntuable. El panel pasa de 0 % a 50 %."),
    ("Consistencia entre perfiles", "Aprobar una actividad y leer la misma ficha como COS, DEL y CDD.", "Los tres paneles muestran 50 % para el funcionario consultado."),
    ("Restricción territorial", "Solicitar una actividad de otra delegación como DEL y luego CDD.", "DEL recibe HTTP 404. CDD puede consultar el registro."),
    ("Cierre de sesión", "Cerrar la sesión con el formulario web y volver al panel protegido.", "Sesión eliminada de Django y navegador, con redirección al login."),
)


def escribir_informe(destino, datos):
    entorno = "\n".join(f"- {k} **{v}**" for k, v in datos["entorno"].items())
    resultados = {c["id"]: c for c in datos["casos"]}
    filas = []
    for i, (nombre, pasos, esperado) in enumerate(CASOS, 1):
        id_caso = f"SEL-{i:02d}"
        caso = resultados.get(id_caso)
        if caso:
            observado = esperado if caso.get("estado") == "aprobada" else f'Ver registro de {id_caso}.'
            resultado = f'{caso.get("estado", "sin resultado")} ({caso.get("segundos", "?")} s). {observado}'
        else:
            resultado = "No ejecutada"
        filas.append(f"| {id_caso} {nombre} | {pasos} | {esperado} | {resultado} |")
    tabla = "\n".join(filas)
    capturas = "\n".join(
        f"- [{archivo}](capturas/{archivo})" for archivo in datos["capturas"]
    ) or "La ejecución no produjo capturas."
    incidencias = "\n".join(
        f'- **{i["estado"]}**. [Traceback]({i["traceback"]})'
        + (f' · [Captura]({i["captura"]})' if "captura" in i else "")
        for i in datos["incidencias"]
    ) or "El registro de esta ejecución no contiene fallos ni errores."
    avisos = "\n".join(f"- {a}" for a in datos["advertencias"]) or "Sin advertencias de Python registradas."
    totales = datos["totales"]
    (destino / "Informe_pruebas_Selenium.md").write_text(f"""# Informe de pruebas Selenium del SGR

Guía Formulación de Proyecto 4, INACAP. Sistema de Gestión de Resultados de la Ilustre Municipalidad de La Serena.

## Objetivo, alcance y justificación

Verificar desde un navegador los accesos y las transiciones operativas de una actividad del SGR. Selenium WebDriver ejecuta formularios, redirecciones, sesiones con cookies y carga multipart sobre un navegador real. Las aserciones cotejan la interfaz, la respuesta HTTP y el estado persistido en las tablas de pruebas.

El alcance comprende autenticación, registro de actividad, evidencia, revisión, aprobación, lectura del indicador y separación territorial en la aplicación web.

## Configuración y precondiciones

- Repositorio **PigueonDev/Evaluacion_BACKEND**.
- Commit original citado en el encargo **d6387297acf98fd144159c30174fa80058aed27f**.
- Commit SGR evaluado **{datos.get("commit_evaluado", "No verificado")}**. Se usa el estado actualizado de **mejoras/etapa8a-api-movil**, según la instrucción posterior.
- HEAD de ejecución **{datos.get("commit_checkout", "No verificado")}**. Los cambios de instrumentación corresponden a pruebas, dependencias de testing y el flujo de QA.
- Django sirve en loopback con StaticLiveServerTestCase, migraciones reales, SQLite en memoria, medios temporales, correos en memoria y caché local.
- Cada prueba crea un contexto independiente. Se usa la fixture sintética de perfiles del SGR, con COS, DEL, CDD y dos delegaciones. Fecha funcional fijada al 17 de junio de 2026. La meta personal tiene objetivo 2 y ponderador 100 %. Se generan una contraseña efímera y una imagen sintética.
- Chrome headless, WebDriverWait, ventana de 1440 × 1150 y recursos HTTPS externos bloqueados durante el recorrido.

### Herramientas y versiones observadas

{entorno}

## Procedimientos, resultados esperados y resultados obtenidos

| Caso | Procedimiento | Resultado esperado | Resultado observado |
|---|---|---|---|
{tabla}

## Resumen cuantitativo

| Inició (Chile) | Terminó (Chile) | Duración | Ejecutadas | Aprobadas | Fallidas | Errores | Omitidas | Salida |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| {datos["inicio"]} | {datos["fin"]} | {datos["duracion_segundos"]} s | {totales["ejecutadas"]} | {totales["aprobadas"]} | {totales["fallidas"]} | {totales["errores"]} | {totales["omitidas"]} | {datos["codigo_salida"]} |

La duración total incluye verificación de Git, preparación de Django y cierre. La duración de cada caso incluye su preparación y la sesión del navegador.

## Incidencias, correcciones y advertencias

La consola Windows falló al resolver PyPI y el servidor de Chrome for Testing. Se preparó GitHub Actions como entorno alternativo de QA con autorización del usuario. Los archivos de prueba reutilizan la interfaz y los servicios de negocio del SGR.

El [primer intento](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/runs/49219647034) registró 5 aprobadas y 5 errores de Selenium en 35,811 s. ChromeDriver informó ElementClickInterceptedException al pulsar Guardar actividad fuera del área visible de la ventana. Se ajustó la automatización para centrar el botón, esperar que su centro reciba el clic y pulsarlo con WebDriver. El artefacto del primer intento conserva las trazas y capturas de ese estado.

{incidencias}

{avisos}

## Evidencias gráficas

{capturas}

El [JSON](resultados_selenium.json), el [log](ejecucion_selenium.log) y el [entorno](entorno_selenium.txt) permiten cotejar los resultados.

## Relación con las pruebas previas, limitaciones y conclusión

La suite reutiliza los datos sintéticos de servicios/tests_perfiles.py y complementa las pruebas de Django y los recorridos Chromium/Playwright de qa/. Se ejecuta por separado mediante el patrón casos_*.py. La ejecución caracteriza la aplicación web con SQLite, Chrome y una ventana de escritorio. Safari, Firefox, MariaDB, aplicaciones móviles y producción quedan fuera de esta ejecución.

Resultado medido **{totales["aprobadas"]} casos aprobados de {len(CASOS)} previstos**.

## Reproducción

Usar un checkout limpio del SHA SGR consignado y copiar el directorio tests_selenium desde codigo_pruebas/ a la raíz del proyecto. Copiar requirements-testing.txt a la misma raíz. Crear y activar un entorno virtual de Python con Chrome o Chromium disponible e instalar las dependencias.

    python -m pip install -r requirements.txt -r requirements-testing.txt

Selenium Manager resuelve el controlador compatible si tiene acceso de red. Para ejecutables instalados, establecer SGR_CHROME y SGR_CHROMEDRIVER con sus rutas absolutas. Usar un directorio de salida nuevo y fuera del checkout. Comando registrado para esta ejecución:

    {datos["comando"]}
""", encoding="utf-8")
