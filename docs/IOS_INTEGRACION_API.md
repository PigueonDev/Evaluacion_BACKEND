# Integración iOS con la API 1.0.0

Contratos revisados sobre `ef17ffc8cb9dc804d06e5a66afebbe121479baa8`. Los DTO admiten campos adicionales y leen los nombres del esquema sin renombrarlos.

| Flujo | Contrato y tratamiento |
| --- | --- |
| Entrar | `POST /api/token/` con `username` y `password`. Después de recibir `access` y `refresh`, `GET /api/yo/` confirma que la cuenta corresponde al SGR antes de persistir la pareja. |
| Restaurar | `GET /api/yo/` por HTTPS con Bearer. La restauración transitoria puede repetirse explícitamente. Un rechazo definitivo del perfil cierra la sesión. |
| Renovar | `POST /api/token/renovar/` con `refresh`. Una sola rotación por pareja de tokens rechazada. Una sola repetición de cada consulta tras el 401 inicial. |
| Verificar JWT | `POST /api/token/verificar/` existe. Se consulta `/api/yo/` durante la restauración porque también confirma el acceso al perfil. |
| Salir | `POST /api/token/revocar/` con el último `refresh` conocido. La limpieza local se inicia antes de la llamada. |
| Panel | `GET /api/indicadores/` decide el ámbito. Si devuelve un colectivo, `GET /api/indicadores/personales/` puede añadir la ficha propia. Un 403 o 404 del segundo recurso conserva el panel colectivo. |
| Períodos | `GET /api/periodos/` con paginación. Se envía `periodo` al consultar indicadores históricos. Las páginas de períodos cargan de forma independiente del panel. |
| Avisos | `GET /api/notificaciones/` con paginación. Los enlaces se validan antes de enviar el Bearer. Las acciones o fichas enlazadas quedan para módulos posteriores. |

El perfil expone `usuario`, `nombre`, `perfil`, `es_administrador`, `delegacion`, `cargo` y `ve_datos_sensibles`. El contrato carece de capacidades por acción y del indicador de ficha activa. Las etiquetas ayudan a identificar la cuenta. La autorización se obtiene del ámbito de las respuestas y de los controles de cada endpoint. TI y cuentas inactivas quedan sujetos a las reglas existentes. Una cuenta sin ficha elegible recibe la respuesta de acceso que determina el backend. La aplicación no amplía el contrato ni incorpora aprobación, carga o edición.

Las páginas preservan `total`, `siguiente`, `anterior` y `resultados`. Para seguir una página se exige el origen autorizado y la misma ruta. El panel conserva cero, nulo, semáforos y la configuración del servidor. El 85 % de ponderadores puede mostrarse si la API lo informa.

El transporte interpreta 400, 401, 403, 404, 409, 413, 415, 429 y errores 5xx aunque el cuerpo sea HTML. Conserva `Retry-After` cuando existe. Para conflictos la UI pide actualizar. Las consultas transitorias tienen reintento explícito. El transporte admite JSON, binarios en memoria, multipart y encabezados ETag, If-Match e Idempotency-Key. Una operación resguardada por idempotencia necesitará conservar su propia clave y carga al implementar el módulo. La descarga persistente y la carga de evidencias quedan pendientes.

[OpenAPI 1.0.0](openapi/sgr-api.yaml) · [Guía móvil del backend](INTEGRACION_CLIENTES_MOVILES.md) · [Permisos web](AUDITORIA_PERFILES_SGR.md)
