# Pruebas y evidencias iOS del SGR

## Referencias verificadas

| Revisión | Evidencia |
| --- | --- |
| REST `c5ab60f6dbfd0962d951ae2eb3a4870e9a83403e` | Los registros de GitHub Actions del [pull request](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/runs/48022729513) y del [push](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/runs/48022720195) reportan ese mismo `headSha` y jobs SQLite y MariaDB aprobados. |
| REST documental `ef17ffc8cb9dc804d06e5a66afebbe121479baa8` | Cambia cuatro archivos de documentación respecto del SHA de código validado. Es el padre de la primera implementación iOS. |
| iOS `4faf162075620d71bef85d373874dde47adec342` | La [primera ejecución iOS](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/runs/48026794148) generó el proyecto, aprobó nueve XCTest y dos XCUITest y compiló Producción para simulador. |
| iOS `d4fd61a846188ec765e0b467c8f5571e6084828d` | Ensayo compiló. Pasaron 14 XCTest y 2 XCUITest, sin fallos, errores ni omisiones. Producción compiló para simulador sin firma y pasó la revisión del paquete. [Ejecución de la corrección](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/runs/48074045968). |

La máquina de trabajo de esta iteración usa Debian 13 con Python 3.12.14. Carece de Swift, Xcode, `xcodebuild`, SDK iOS y simulador. En ambas ejecuciones iOS, los logs registraron `macos-15-arm64`, Xcode 16.4 (16F6), Swift 6.1.2, SDK de simulador iOS 18.5, XcodeGen 2.49.0 y un iPhone 17 Pro con runtime iOS 26.2. El proyecto usa iOS 16 como mínimo. Ese runtime mínimo y los dispositivos físicos requieren verificación específica.

El commit que registra estos resultados cambia exclusivamente documentación respecto de la revisión iOS probada.

## Regresión local del backend preservado

| Comprobación en Debian 13 | Resultado |
| --- | --- |
| SQLite | 290 casos, 289 aprobados, una omisión por bloqueo de fila. Cero fallos o errores. |
| MariaDB 11.4.14 descartable | 290 casos aprobados, cero omisiones, fallos o errores. |
| Migraciones en ambos motores | Aplicación desde base vacía, reversión de `0017` a `0016`, reaplicación de `0017` y `manage.py check`. Pasó en ambas bases locales descartables. |
| Preservación | La comparación con `ef17ffc8cb9dc804d06e5a66afebbe121479baa8` muestra cambios del cliente iOS, el workflow iOS y documentación. OpenAPI, reglas, backend, migraciones y su workflow se mantienen idénticos. |

Las dos regresiones se ejecutaron con `python manage.py test --noinput`. La regresión MariaDB usó un contenedor local y el nombre de base de laboratorio, sin datos municipales. La revisión de preservación no convierte la candidata REST en una entrega de producción. Nginx, Gunicorn en el destino y el escaneo de dependencias REST conservan el estado del [manifiesto](ENTREGA_API_MOVIL.md).

## Cobertura automatizada

| Área | Cobertura |
| --- | --- |
| Transporte y DTO | Inicio de sesión JSON, perfil, pareja JWT, errores HTTP con cuerpo HTML, cancelación, host/puerto/ruta, enlaces de paginación, decimales, nulos y ausencia de metas. |
| Sesión | Inicio y restauración, credenciales incorrectas, rotación exitosa, 401 simultáneos, rechazo definitivo, segundo 401, revocación local sin red y cierre durante una rotación. |
| Estado y permisos | Restauración reintentable sin conexión, separación de consultas personal y colectiva, rechazo de alcance secundario, paginación de períodos y conservación de nulos. |
| XCUITest | Lanzamiento, formulario y validación con cuenta sintética, panel y alerta de ponderadores, aviso vacío, perfil, cierre de sesión y cuenta rechazada. |

Los datos son sintéticos. El recorrido XCUITest usa un repositorio de demostración inyectado. Las pruebas de red usan URLProtocol y un transporte simulado por separado. No se conectan a EC2 ni certifican que el cliente funcione con todas las configuraciones de un servidor real. Las pruebas de regresión REST cubren los contratos en Django. El recorrido iOS en un backend de ensayo autorizado con TLS, las pruebas en hardware y la distribución siguen pendientes.

Para ejecutar las suites, consulta los [comandos de Xcode](IOS_MANUAL_DESARROLLO.md). Para los resultados REST y las limitaciones de proxy y dependencias, consulta la [candidata provisional](ENTREGA_API_MOVIL.md).

## Finalización operativa 8B.2–8B.11

| Caso trazable | Resultado de la regresión |
| --- | --- |
| Línea base SQLite antes de cambiar el código | 290 casos, 289 aprobados y una omisión por bloqueo de fila. |
| Filtros, permisos y exportación web | El primer ensayo encontró tres errores de exportación por usar `request.query_params` en una función compartida con Django web. Se corrigió a `request.GET`. Pasaron las 22 pruebas dirigidas posteriores. |
| SQLite final | 292 casos, 291 aprobados, una omisión por bloqueo de fila, cero fallos y errores. |
| MariaDB 11.4.14 final | 292 casos, todos aprobados, cero omisiones, fallos o errores. |
| Esquema | `spectacular --validate --fail-on-warn` aprobó y conserva 61 operaciones canónicas. `makemigrations --check --dry-run` confirmó la ausencia de cambios de modelo. |
| Seguridad de dependencias | `pip check` y `pip-audit 2.10.1 -r requirements.txt` pasaron. La auditoría resolvió 26 dependencias sin omisiones ni vulnerabilidades conocidas en la fuente consultada. |
| Producción simulada de Django | `check --deploy` con claves sintéticas largas e independientes reportó `security.W005` y `security.W021`. HSTS de subdominios y precarga quedan sujetos a ratificación del dominio. |

### Integración HTTP independiente del cliente iOS

Se ejecutó el 8 de diciembre de 2026 en Debian 13 con Python 3.12.14, MariaDB 11.4.14, Gunicorn 23.0.0 y Nginx 1.31.10 con certificado temporal y validación de CA por el cliente. Se usaron la semilla y el recorrido de `qa/movil_e2e` sobre una base y un directorio de evidencias descartables. El script usa el protocolo HTTP y las vistas web reales. Su resultado no equivale a una prueba del binario iOS.

| Caso | Esperado | Obtenido |
| --- | --- | --- |
| Alta y seguimiento | Un compromiso publicado por REST aparece en el portal y conserva el historial. | Aprobado, una entrada de historial y compromiso visible en la vista web. |
| Trabajo vinculado y evidencia | La actividad pertenece al compromiso y la fotografía se guarda una vez al reintentar. | Aprobado, tarea marcada, un registro de evidencia con UUID estable y el mismo ID en la repetición. |
| Privacidad y límites | Foto binaria autorizada, 401 anónimo, 404 territorial, 413 por cuerpo superior a 6 MiB en el proxy. | Aprobado. La descarga web y JWT devuelven los mismos bytes al comprobar SHA-256. |
| Revisión y puntaje | Aprobar una foto conserva el total en 0. Aprobar la actividad aumenta a 100 y no se contabiliza dos veces. | Aprobado. Se usaron formularios web con sesión y CSRF. Operador, delegado y Coordinación consultaron el mismo total de 100 por REST. Los paneles web del delegado y Coordinación mostraron 100,00 % en la fila del mismo funcionario. Una segunda aprobación fue rechazada. |

Para reproducir la parte HTTP, prepara MariaDB local con base `sgr_ios_ci`, exporta las variables de [la configuración de laboratorio](../.github/workflows/sgr-ios-integracion.yml), migra y ejecuta `PYTHONPATH=. python qa/movil_e2e/semilla.py` en una base vacía. Inicia Gunicorn en `127.0.0.1:18088` detrás de la configuración HTTPS local de Nginx. Luego, con `SGR_IOS_LAB_DIR` apuntando al directorio que contiene `root.crt`, ejecuta `python qa/movil_e2e/recorrido.py` una vez por semilla descartable.

### Integración nativa iOS

La [regresión macOS](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/runs/48079974374) sobre `ef2aee161f6551e871874cc29f37f7c80c29bdcb` pasó. Ejecutó 16 XCTest y dos XCUITest de demostración, con cero fallos y omisiones. Xcode 16.4 y Swift 6.1.2 compilaron Ensayo y Producción para simulador. La inspección del paquete de Producción confirmó ATS, configuración vacía, política de cámara/selector y ausencia del modo sintético.

La [regresión macOS del ajuste del laboratorio](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/runs/48154703671) sobre `c627b256efd1ab10eb2023628c5d5eb1370ed84b` volvió a aprobar esas 18 pruebas, la compilación de Producción y la comprobación de su paquete. La prueba de integración real se ejecuta en un workflow separado.

El workflow [de integración HTTPS](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/workflows/sgr-ios-integracion.yml) monta un laboratorio local y usa XCUITest sobre la app real. Usar una imagen de prueba solo para alimentar el selector no sustituye la carga ni la descarga del servidor. Cámara física, firma, TestFlight, instalación en la EC2 municipal y aceptación por la Municipalidad son comprobaciones separadas.

El 8 de diciembre de 2026 pasaron el montaje de MariaDB, Nginx y Gunicorn y la comprobación HTTPS desde macOS. El panel de la aplicación no apareció después de enviar el formulario de acceso en [48079974445](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/runs/48079974445) ni en [48082790603](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/runs/48082790603). Ambas ejecuciones fallaron en ese punto. Las acciones posteriores del caso no aportan evidencia de éxito. El primer log registró una conexión rechazada a `::1:18443`; Nginx estaba configurado para IPv4. La captura del segundo intento muestra el error al recuperar la sesión incluso antes de escribir las credenciales. El binario se había generado sin firma. El [resultado y capturas del segundo intento](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/runs/48082790603/artifacts/16180097445) son evidencia diagnóstica, con retención de siete días.

El laboratorio ahora configura IPv4 explícito, comprueba la URL empaquetada y usa una firma local de simulador con un grupo Keychain dedicado a Ensayo. La configuración solo se genera en el ejecutor descartable. El proceso conserva la validación TLS y utiliza el almacenamiento de sesión real de la app.

En la [prueba IPv4 sin firma](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/runs/48154703635), la comprobación previa desde el simulador obtuvo 200 por HTTPS y quedó registrada en Nginx. El formulario de la app no llegó a emitir `POST /api/token/` y el caso agotó su tiempo. La evidencia orienta el diagnóstico al inicio de sesión local y motivó la firma del laboratorio.

Xcode completó la [primera compilación y firma local](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/runs/48157752356) sobre `18ad9f300b8c39a4eefc9f57c20d26b222abaa44`. La comprobación posterior falló porque buscó el entitlement de Keychain en los metadatos de firma. Xcode lo había generado como entitlement simulado y lo había enlazado en la biblioteca de depuración. Se ajustó su verificación para el ejecutable de ensayo y el caso de interfaz ahora termina al faltar el panel autenticado.

Se conservaron dos capturas originales de diagnóstico del segundo intento. [Restauración antes de escribir credenciales](../evidencias/etapa8b/01-simulador-error-restauracion.png) · [Resultado tras enviar el formulario](../evidencias/etapa8b/02-simulador-error-ingreso.png)

### Correspondencia con EVA4

Los requisitos de Ingeniería de Software se enlazan con código, escenarios de prueba y resultados en la [trazabilidad](TRAZABILIDAD_API_MOVIL.md). [Manual y guion de grabación](manuales/APLICACION_IOS.md).
