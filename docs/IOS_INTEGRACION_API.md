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

La primera revisión REST 8A expone `usuario`, `nombre`, `perfil`, `es_administrador`, `delegacion`, `cargo` y `ve_datos_sensibles`. El contrato carece de capacidades por acción y del indicador de ficha activa. Las etiquetas ayudan a identificar la cuenta. La autorización se obtiene del ámbito de las respuestas y de los controles de cada endpoint. TI y cuentas inactivas quedan sujetos a las reglas existentes. Una cuenta sin ficha elegible recibe la respuesta de acceso que determina el backend. Las extensiones operativas se describen más abajo.

Las páginas preservan `total`, `siguiente`, `anterior` y `resultados`. Para seguir una página se exige el origen autorizado y la misma ruta. El panel conserva cero, nulo, semáforos y la configuración del servidor. El 85 % de ponderadores puede mostrarse si la API lo informa.

El transporte interpreta 400, 401, 403, 404, 409, 413, 415, 429 y errores 5xx aunque el cuerpo sea HTML. Conserva `Retry-After` cuando existe. Para conflictos la UI pide actualizar. Las consultas transitorias tienen reintento explícito. El transporte admite JSON, binarios en memoria, multipart y encabezados ETag, If-Match e Idempotency-Key. La carga de evidencias conserva su clave y carga mientras esté pendiente de confirmación. La descarga persistente queda fuera de esta revisión.

[OpenAPI 1.0.0](openapi/sgr-api.yaml) · [Guía móvil del backend](INTEGRACION_CLIENTES_MOVILES.md) · [Permisos web](AUDITORIA_PERFILES_SGR.md)

## Contratos operativos que reutiliza Android

Esta ampliación mantiene las operaciones canónicas y añade filtros y campos a endpoints existentes. Para una instalación con las capacidades operativas, usa la revisión de API verificada en [las pruebas iOS](IOS_PRUEBAS.md). Una app que reciba el perfil anterior puede mostrar el panel de lectura y mantener ocultas las nuevas rutas operativas hasta conocer permisos.

| Función | Rutas y controles |
| --- | --- |
| Tubo | `GET/POST /api/compromisos/`, `GET/PATCH /api/compromisos/{id}/`, `historial/`, `actividades/`, `reasignar/`. Filtros opcionales `q`, `estado`, `desde`, `hasta`, `responsable` y `vencidos`. El filtro responsable requiere supervisión o Coordinación. El ámbito siempre se aplica primero. |
| Actividades | `GET/POST /api/actividades/`, `GET/PUT /api/actividades/{id}/`, `PUT /api/actividades/{id}/tareas/{tarea_pk}/`. `propias=true` filtra por ficha autenticada y el detalle devuelve `motivos_sin_puntaje` del servidor. |
| Evidencias | `GET/POST /api/actividades/{id}/evidencias/`, `/api/evidencias/{id}/`, `archivo/`, `revision/` y `reenviar/`. JPEG reencodificado, multipart, UUID estable por intento y Bearer en la descarga. |
| Revisión | `GET /api/aprobaciones/` y sus bandejas. Usar las decisiones autorizadas del registro. `POST /api/actividades/{id}/revision/` admite `solicitar` con observación, igual que el portal. |
| Selecciones e indicadores | `/api/catalogos/`, sus listas autorizadas, `/api/metas/`, `/api/periodos/`, indicadores individuales y territoriales, y `/api/notificaciones/`. Los catálogos paginan y validan el ámbito. |

El perfil añade `funcionario_id`, `delegacion_id` y `capacidades` como señales de interfaz. La escritura de fotos exige permiso, titularidad y estado. Para editar o reasignar usa el ETag exacto. El servidor devuelve 409 si cambió. El cliente también trata 412 como precondición vencida si la infraestructura lo devuelve. Los errores 400 se muestran junto a los campos reconocidos con etiquetas locales. Los mensajes del cuerpo de error no se reproducen directamente.

Para Android, conserva las relaciones compromiso → actividad → evidencia y reutiliza la misma API, paginación y reglas de errores. El servidor sigue siendo la única fuente de puntuación, calendario, estados y permisos.
