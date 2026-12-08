# Integración de clientes móviles SGR · API 1.0.0

Configura la URL base por entorno, por ejemplo `https://sgr-ensayo.example.invalid`. Conserva las rutas canónicas, sus barras finales y los nombres de JSON. Usa TLS válido y evita registrar cabeceras, fotos, identificadores personales o cuerpos de autenticación.

| Flujo | Contrato |
| --- | --- |
| Entrar | `POST /api/token/` con `username` y `password`. Envía `Authorization: Bearer <access>` en las rutas protegidas. |
| Renovar | `POST /api/token/renovar/` con `refresh`. Serializa renovaciones concurrentes y sustituye atómicamente ambos tokens tras la rotación. |
| Salir | `POST /api/token/revocar/` con el refresh vigente y limpia tokens y datos locales. El access ya emitido puede seguir vigente hasta expirar. |
| Paginación | Conserva filtros al seguir `siguiente` y valida que corresponda al origen configurado antes de enviar el token. `resultados` contiene la página. |
| Actualizar | Lee el `ETag` e inclúyelo íntegro en `If-Match` al editar o reasignar compromisos. Tras `409`, vuelve a leer y concilia el cambio. |
| Fotografías | Usa multipart con campo `archivo`, `texto_tarea` y UUID `Idempotency-Key`. Reintenta con los mismos bytes, extensión, texto y UUID. Descarga por ID autenticado. |
| Indicadores | Interpreta porcentajes como decimales en escala de 100, conserva `null` y usa el semáforo devuelto por el servidor. |

En Swift, usa `URLSession`, `URLRequest` para los encabezados y `download(for:)` para el binario, con Keychain para las credenciales. En Kotlin usa Retrofit con OkHttp, un interceptor de autorización por origen, `MultipartBody.Part` y descarga streaming. Cifra el almacenamiento de tokens mediante claves protegidas por Android Keystore. Solicita permiso de cámara al iniciar la captura y usa el selector de fotos disponible. Para un archivo privado, usa almacenamiento de la aplicación con borrado al cerrar sesión, según la política municipal.

`401` admite una sola renovación y repetición controlada. `403` indica permiso insuficiente y `404` recurso no disponible en el ámbito. `409` requiere conciliación o el reintento de una carga idempotente. `413` indica límite en el proxy y puede traer un cuerpo no JSON. `415` exige corregir el tipo de contenido. `429` requiere esperar `Retry-After` cuando esté disponible. Si falla la red durante una escritura sin clave, consulta el estado antes de repetirla. Aplica espera incremental a consultas transitorias.

Ejemplo sintético de entrada de renovación: `{"refresh":"REFRESH_SINTETICO"}`. En una foto se admite hasta 5 MiB en PNG, JPEG o WebP. El [contrato versionado](openapi/sgr-api.yaml) y la [matriz de rutas](TRAZABILIDAD_API_MOVIL.md) guían el tipado, los campos nulos y la compatibilidad. Todo cambio de contrato requiere volver a generar el esquema y verificar diff y pruebas.
