# API móvil del SGR

## Etapa 8A.2 · Compromisos del Tubo

La API usa el token de acceso JWT en `Authorization: Bearer <access>`. Obtén el token en `POST /api/token/` y renuévalo en `POST /api/token/renovar/`. Las escrituras reciben `application/json`. El contrato OpenAPI está en `/api/esquema/` y se puede explorar en `/api/swagger/` o `/api/redoc/`.

| Método y ruta | Respuesta | Alcance |
| --- | --- | --- |
| `GET /api/compromisos/` | `200`, página de compromisos activos | Coordinación ve el municipio. Administrativo y Supervisor ven su delegación con ficha activa. |
| `POST /api/compromisos/` | `201`, compromiso ingresado y `ETag` | Coordinación y Administrativo con permiso de alta. El Administrativo publica en su delegación. |
| `GET /api/compromisos/{id}/` | `200`, detalle y `ETag` | Incluye los registros desactivados de la delegación autorizada. |
| `PATCH /api/compromisos/{id}/` | `200`, detalle actualizado y `ETag` | Coordinación puede editar compromisos abiertos. El Administrativo con permiso edita los suyos y conserva al responsable. |
| `GET /api/compromisos/{id}/historial/` | `200`, página de eventos | Aplica el ámbito del detalle. Los eventos incluyen autor, fecha, estados y observación. |
| `GET /api/compromisos/{id}/actividades/` | `200`, página de actividades | Exige acceso al compromiso y permiso de lectura de actividades. Aplica el ámbito territorial a ambos recursos. |
| `POST /api/compromisos/{id}/reasignar/` | `200`, detalle actualizado y `ETag` | Solo el Delegado activo puede transferir un compromiso abierto a otra ficha activa de su delegación. |

Los listados aceptan `pagina` y `tamano`, con 20 filas por defecto y máximo de 100. El cuerpo contiene `total`, `siguiente`, `anterior` y `resultados`. Compromisos se ordena por vencimiento, creación e ID. Historial se ordena por fecha e ID. Actividades se ordena por fecha e ID descendentes. RUT y teléfono del compromiso se incluyen en respuestas de Coordinación. Las actividades conservan la representación por perfil de su API.

### Publicar y editar

En el alta, envía los identificadores de `delegacion` y `responsable`, además de `origen`, `solicitante`, `territorio`, `descripcion` y `fecha_comprometida`. Los campos opcionales son `fecha_solicitud`, `ambito` (`interno` o `externo`), `rut`, `telefono`, `area_apoyo` y `observacion`. Las fechas usan `AAAA-MM-DD`. `territorio` es texto y `area_apoyo` admite un identificador o `null`. El alta establece `ingresado` y genera código e historial. El formulario valida los datos con las mismas reglas del portal. Una copia abierta con los mismos datos de solicitud responde `400`.

En `PATCH` envía únicamente los campos a modificar. Para avanzar el estado, usa `estado` y, opcionalmente, `observacion_cambio`. La secuencia es `ingresado → pendiente → proceso → realizado`. El movimiento de un compromiso a otra delegación requiere que las actividades vinculadas pertenezcan al ámbito de destino. Reasignar por el Delegado requiere `responsable` y `motivo` de hasta 280 caracteres.

### Versiones y errores

1. Consulta el detalle y guarda el valor completo de `ETag`, incluidas sus comillas.
2. Envía ese valor en `If-Match` al editar o reasignar.
3. Usa el nuevo `ETag` de la respuesta. Ante `409`, vuelve a consultar el detalle y comprueba los cambios antes de volver a enviar una operación.

| HTTP | Significado |
| --- | --- |
| `400` | Datos, transición o duplicado inválidos, o falta `If-Match`. |
| `401` | Se requiere un token de acceso válido. |
| `403` | El perfil o la ficha carecen de permiso para esa operación. |
| `404` | El recurso no existe, está fuera del ámbito o la página solicitada no existe. |
| `409` | La versión cambió o el motor devolvió una contención de escritura. |

Los errores usan el formato `{"error":{"codigo":400,"tipo":"solicitud_invalida","mensaje":"…","detalle":{}}}`. Consulta [las pruebas de la etapa](PRUEBAS_API_MOVIL.md) para reproducir los casos con datos sintéticos.
