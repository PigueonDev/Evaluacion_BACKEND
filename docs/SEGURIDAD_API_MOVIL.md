# Auditoría defensiva de la API móvil

Alcance local y sintético. Se tomaron las categorías [OWASP API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/). La correspondencia con ISO/IEC 27000 es académica y describe prácticas de control.

| Categoría OWASP | Control y estado | Correspondencia académica |
| --- | --- | --- |
| API1 y API5, objeto y función | Selectores territoriales, permisos por acción y verificación de titularidad. Suites de compromisos, evidencias, indicadores y aprobaciones y flujo completo entre dos delegaciones. TI, fichas inactivas y falta de ficha se cubren en escenarios existentes. | Control de acceso y separación de funciones |
| API2, autenticación | Verificación JWT, vigencia, rotación y revocación. Las respuestas de tokens ahora llevan no-store. Los avisos api.W001 y api.W002 comprueban longitud y separación en check --deploy sin exponer la clave. | Gestión de identidades y secretos |
| API3, propiedades | Modelos de entrada delimitados y serializers diferenciados por perfil. Catálogos excluyen datos administrativos y evidencias ocultan las rutas físicas. | Minimización y clasificación |
| API4 y API6, consumo y flujos | Paginación, límites de solicitudes y tamaño, máximo diario, deduplicación, control de versión y auditoría. La prueba de bloqueo de fila pasó en MariaDB de CI. | Gestión de capacidad y trazabilidad |
| API7, solicitudes del servidor | En los flujos revisados las fotos entran por multipart; no se recuperan desde una URL que proporcione el cliente. | Validación de entradas |
| API8, configuración | Descarga Django protegida y pruebas de cabecera X-Accel existentes. HTTPS, enlaces, tamaño 413 y entrega efectiva dependen del ensayo Linux pendiente. | Configuración segura |
| API9, inventario | YAML generado y comparación con el esquema servido. Matriz de 61 operaciones canónicas y compatibilidad de alias. | Gestión de activos y cambios |
| API10, dependencias | pip check aprobó. pip-audit no estaba instalado y el índice accesible no devolvió una distribución. Auditoría de vulnerabilidades de dependencias pendiente. | Gestión de proveedores y vulnerabilidades |

Las pruebas dirigidas verifican autenticación en las operaciones canónicas marcadas Bearer. La autorización por perfil y objeto se comprueba en escenarios representativos de las suites; la revisión no equivale a probar cada combinación de objeto y perfil.

El metadato de contacto del esquema usa el nombre del equipo. Los ejemplos con nombres, datos de contacto o valores de credencial se retiraron o reemplazaron por ejemplos operativos sintéticos.

`check --deploy --fail-level WARNING` con `DEBUG=False`, `HTTPS=True` y claves sintéticas independientes quedó con `security.W005` y `security.W021` por la política HSTS de subdominios y precarga. Su activación requiere verificar todos los dominios de la instalación real.

En ensayo configura una clave JWT aleatoria e independiente de Django con al menos 32 bytes para HS256. Al cambiar la clave de firma, coordina nueva autenticación. Los avisos no cambian los secretos cargados ni la configuración municipal. [RFC 7518, sección 3.2](https://www.rfc-editor.org/rfc/rfc7518#section-3.2)

SQLite cubre lógica de cupo, doble alta, repetición de clave, ETag desactualizado y compensación de archivos. El limitador de aplicación no sustituye la comprobación operativa del proxy ni es una garantía de exactitud entre trabajadores.

La suite existente de bloqueo de fila y concurrencia pasó en MariaDB 11.4.14 descartable en GitHub Actions. Permanecen pendientes los escenarios concurrentes específicos de reasignación y revisión que no cubre esa suite, junto con los ensayos de carga y del proxy. [Ejecución de CI](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/runs/48022729513)
