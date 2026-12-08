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

## Etapa 8A.3 · Evidencias privadas

Todas las rutas requieren `Authorization: Bearer <access>`. Los listados aceptan `pagina` y `tamano` (20 por defecto, máximo 100). El orden es de la evidencia más reciente a la más antigua, con el ID como desempate.

| Método y ruta | Resultado |
| --- | --- |
| `GET /api/actividades/{id}/evidencias/` | `200` con página de evidencias de la actividad autorizada. |
| `POST /api/actividades/{id}/evidencias/` | `201` al crear, `200` al repetir una carga con la misma clave y contenido. |
| `GET /api/evidencias/{id}/` | `200` con estado, fecha, tarea, observación y URL privada de API. |
| `GET /api/evidencias/{id}/archivo/` | `200` con binario PNG, JPEG o WebP, nombre generado y encabezados `private, no-store` y `nosniff`. |
| `POST /api/evidencias/{id}/revision/` | `200` con la evidencia revisada. JSON con `decision` (`aprobar`, `rechazar` o `solicitar`) y `motivo`, obligatorio en las dos últimas decisiones. |
| `POST /api/evidencias/{id}/reenviar/` | `200` con la evidencia resultante. Con cuerpo vacío, devuelve `antecedentes` a `pendiente` y conserva el archivo y la observación. Para `pendiente` o `rechazada` se conserva el estado. Una evidencia aprobada o actividad validada devuelve `400`. |

La lectura requiere permiso de evidencia y ficha activa en la delegación correspondiente, con alcance municipal para Coordinación. La carga exige permiso operativo y titularidad, salvo Coordinación. La revisión requiere `aprobar_evidencia` y una persona distinta de quien cargó la foto y del titular de la actividad. Aprobar una foto registra su validación y auditoría sin aprobar la actividad. El reenvío usa el flujo del portal y exige un titular habilitado o Coordinación.

La carga recibe `multipart/form-data` con `texto_tarea` y `archivo`. Usa PNG, JPEG o WebP de hasta 5 MiB (5.242.880 bytes), con extensión que coincida con el formato detectado. Convierte HEIC antes del envío. El texto puede coincidir con una tarea realizada o describir una tarea libre, según la regla del portal. El servidor verifica la imagen, retira etiquetas personales reconocidas de las capturas nuevas cuando están presentes y usa nombres opacos. La limpieza no modifica el archivo guardado anteriormente en capturas históricas. El contenido visual sigue sujeto a los permisos de la evidencia.

### Reintentos y errores

Genera un UUID por carga y conserva el mismo valor de `Idempotency-Key` junto con los mismos bytes, extensión y texto si reintentas. La clave se guarda por actividad y autor mientras la evidencia exista. Una repetición devuelve el estado vigente y no crea otro archivo. Al guardar se recorta el texto y se normaliza a minúsculas la extensión para comparar la huella. Reusar la clave con otra carga devuelve `409`. Sin clave se aplica el control del portal contra duplicados pendientes. Una clave nueva tampoco permite saltar ese control.

`400` indica validación o transición inválida, `401` token ausente o inválido, `403` falta de permiso, `404` recurso fuera de ámbito o archivo ausente, `409` conflicto o contención y `415` formato de solicitud incorrecto. El proxy de ejemplo limita el cuerpo completo a 6 MiB y puede responder `413` antes de Django. Tras un fallo de red o una contención de carga, reintenta con la misma clave y datos. Ante `409` por clave reutilizada con otros datos, conserva la clave anterior solo para el archivo original.

### Carga y descarga sintéticas

```bash
curl --fail-with-body "$SGR_URL/api/actividades/42/evidencias/" \
  -H "Authorization: Bearer $SGR_ACCESS" \
  -H "Idempotency-Key: $SGR_CARGA_UUID" \
  -F 'texto_tarea=Registro sintético del taller' \
  -F 'archivo=@foto-sintetica.jpg;type=image/jpeg'

curl --fail-with-body "$SGR_URL/api/evidencias/123/archivo/" \
  -H "Authorization: Bearer $SGR_ACCESS" \
  -o evidencia-123.jpg
```

En iOS, arma las partes multipart con UTF-8 para el texto y los bytes de la cámara o galería. Añade `Authorization` e `Idempotency-Key` al `URLRequest` y define el mismo límite de partes en `Content-Type: multipart/form-data; boundary=…` y en el cuerpo. Envía con `URLSession.upload(for:from:)` y acepta `200` o `201`. Para descargar usa `URLSession.download(for:)` con un `URLRequest` que incluya el token, confirma el estado `200` y mueve el temporal a almacenamiento privado de la aplicación.

En Android, `foto` debe construirse con `MultipartBody.Part.createFormData("archivo", nombre, cuerpoDeImagen)`. Usa el cuerpo devuelto por `archivo` como flujo y ciérralo después de guardarlo en almacenamiento privado.

```kotlin
interface EvidenciasApi {
    @Multipart
    @POST("api/actividades/{id}/evidencias/")
    suspend fun cargar(
        @Path("id") id: Long,
        @Header("Authorization") bearer: String,
        @Header("Idempotency-Key") clave: String,
        @Part("texto_tarea") texto: RequestBody,
        @Part foto: MultipartBody.Part
    ): Response<EvidenciaDto>

    @Streaming
    @GET("api/evidencias/{id}/archivo/")
    suspend fun archivo(
        @Path("id") id: Long,
        @Header("Authorization") bearer: String
    ): Response<ResponseBody>
}
```

Si el token expira durante un reintento, renueva el acceso y vuelve a enviar los mismos datos con la misma clave. La descarga de API lleva JWT en el encabezado y sigue funcionando aunque el dispositivo carezca de sesión de Django.

## Etapa 8A.4 · Períodos, metas, indicadores y notificaciones

Las diez rutas son de lectura y usan un token JWT de acceso. Se conservan las rutas propuestas. `/api/indicadores/` resuelve el ámbito habitual del perfil y las rutas específicas sirven para navegación o comparaciones de clientes móviles.

| Ruta GET | Resultado | Filtros |
| --- | --- | --- |
| `/api/periodos/` | Página de períodos por fecha de inicio, más reciente primero. | `estado` (`abierto` o `cerrado`), `vigente` (`true` o `false`) |
| `/api/periodos/{id}/` | Datos del trimestre, días computables y umbrales configurados. | |
| `/api/metas/` | Página de metas autorizadas. Para un colaborador prevalece la personal por ítem y se usa la del cargo si falta la personal. | `periodo`, `delegacion`, `funcionario`, `cargo` |
| `/api/metas/{id}/` | Datos de la meta y versiones registradas de objetivo y ponderador. | |
| `/api/indicadores/` | Municipal para Coordinación, de la delegación para Supervisión y propio para Administrativo. | `periodo`, `delegacion`, `cargo` |
| `/api/indicadores/personales/` | Cumplimiento de la ficha activa de la cuenta. | `periodo` |
| `/api/indicadores/funcionarios/{id}/` | Cumplimiento de la ficha autorizada, incluidos registros históricos elegibles. | `periodo` |
| `/api/indicadores/delegaciones/` | Página de indicadores colectivos. | `periodo`, `delegacion`, `cargo`, `semaforo` |
| `/api/indicadores/delegaciones/{id}/` | Indicador colectivo de la delegación autorizada. | `periodo`, `cargo` |
| `/api/notificaciones/` | Página de avisos del centro de notificaciones y de los plazos existentes del Tubo. | `tipo` |

`periodo` y los demás identificadores son enteros positivos. Si no se indica período, metas e indicadores usan el de `periodo_del_panel()` o, cuando no hay un abierto, el último disponible. `vigente=true` selecciona el período abierto elegido por el panel, que puede ser el abierto más reciente cuando la fecha cae fuera de los abiertos. El historial corta el cálculo al fin del período. Conserva la adscripción vigente de la ficha, igual que el informe web. El colectivo usa fichas activas como los paneles. Las fichas sin metas salen del promedio.

Las páginas usan `pagina` y `tamano`, con 20 por defecto y máximo 100. Sus campos son `total`, `siguiente`, `anterior` y `resultados`. Los errores `400` indican filtros mal formados, `401` ausencia o invalidez del token, `403` falta de perfil o ámbito operativo y `404` recurso inexistente o fuera de alcance.

### Decimales, ceros y nulos

Los porcentajes y otros resultados decimales viajan como cadenas con punto decimal, sin signo `%`. Por ejemplo, `"120.00"` significa 120 %, `"41.6625"` conserva la precisión de cálculo y `"0"` es cero calculado. Los clientes deben usar un tipo decimal y presentar el semáforo que envía el servidor. El semáforo y el mínimo colectivo son resultados distintos. Los totales de fichas sin metas y el promedio de una delegación sin fichas con metas son `null`. La ausencia de metas también devuelve `filas: []`, `configuracion: "sin_metas"` y `semaforo: "sin_metas"` en el personal. `meta_original` usa la base registrada del ajuste por ausencia cuando existe, y `meta_ajustada` es el objetivo oficial del período. Los ajustes se informan sin motivos de ausencia ni datos de contacto.

### Alcance y notificaciones

Coordinación mantiene el alcance municipal del SGR. Supervisión, incluido PYG con ese perfil, conserva el ámbito de su delegación usado por los informes web. Administrativo consulta su ficha y sus metas efectivas. TI técnico queda fuera del alcance operativo. Las cuentas inactivas y las fichas operativas inactivas carecen de acceso según las reglas vigentes. La configuración de metas, ponderadores y períodos permanece en las vistas administrativas.

Los avisos se recalculan en cada consulta y traen `tipo`, `recurso`, `recurso_id` y `url` relativa para navegación. Los tipos son `actividad_pendiente`, `actividad_antecedentes`, `cumplimiento_bajo`, `metas_faltantes`, `ponderadores_incompletos`, `compromiso_vencido` y `compromiso_proximo`. Se conserva la ventana de revisión del centro web. Los compromisos usan el vencimiento y la ventana de siete días del resumen web. Para un Administrativo se incluyen los compromisos a su cargo. Los avisos no tienen estado de lectura. Las respuestas de estas rutas usan `Cache-Control: private, no-store`.

```bash
curl --fail-with-body "$SGR_URL/api/indicadores/personales/?periodo=12" \
  -H "Authorization: Bearer $SGR_ACCESS"
curl --fail-with-body "$SGR_URL/api/notificaciones/?tipo=actividad_antecedentes&tamano=10" \
  -H "Authorization: Bearer $SGR_ACCESS"
```

## Etapa 8A.5 · Catálogos y bandejas de aprobación

Todas las rutas nuevas son `GET` y requieren JWT y ámbito operativo. Las respuestas llevan `Cache-Control: private, no-store`. Las listas usan `pagina` y `tamano` (20 por defecto, máximo 100). El índice `/api/catalogos/` devuelve solo claves y URL autorizadas.

| Ruta bajo `/api/catalogos/` | Filtros adicionales a `q` y `activo` |
| --- | --- |
| `delegaciones/` | `territorio` |
| `cargos/` | Busca también por sigla |
| `funcionarios/` | `delegacion`, `cargo` |
| `servicios/` | Busca también por slug |
| `items/` | `cargo`, `funcionario` |
| `territorios/` | Busca también por código |
| `unidades-municipales/` | Busca también por sigla |
| `organizaciones/` | `territorio`, `delegacion` |
| `tipos-atencion/` | Busca también por código |
| `subtipos-atencion/` | `tipo`, identificador del tipo padre activo |

`activo` vale `true` por defecto. Incluye solo las organizaciones seleccionables en cartas. Consultar organizaciones inactivas requiere el permiso de consulta de organizaciones. Consultar fichas inactivas requiere el permiso de consulta de funcionarios. Las organizaciones se acotan por territorio, como en el portal. Si dos delegaciones comparten territorio, comparten el catálogo de organizaciones de ese territorio. Los ítems del formulario se acotan al cargo titular y excluyen la tasa del Tubo. La ficha operativa consulta sus ítems de registro. Coordinación puede elegir un funcionario. Si el cargo carece de funciones asignadas se conserva el conjunto de ítems registrables del formulario. Servicios e ítems son campos independientes en el modelo. Los períodos ya se consultan en `/api/periodos/?estado=abierto`. Si el catálogo activo de atención queda vacío, la web conserva su selección heredada por código. La API devuelve un catálogo vacío para evitar asignar identificadores ficticios.

Un filtro mal formado o que no aplica al catálogo devuelve `400`. Un identificador explícito de delegación, territorio, tipo o titular de ítems fuera del ámbito devuelve `404`. La búsqueda utiliza nombre y los códigos públicos indicados en la tabla. La ficha de funcionario devuelve únicamente `id`, `nombre`, `cargo`, `delegacion` y `activo`.

```json
{
  "total": 1,
  "siguiente": null,
  "anterior": null,
  "resultados": [
    {"id": 21, "cargo": 7, "delegacion": 3, "activo": true, "nombre": "Ficha sintética"}
  ]
}
```

`/api/aprobaciones/` ofrece contadores y enlaces para `actividades/` y `evidencias/`. Un grupo sin permiso para una bandeja recibe `null` en esa sección. Sin permiso para ambas recibe `403`. Las bandejas aceptan `estado`, `periodo` y `situacion`. Sin filtros muestran pendientes y antecedentes. Las actividades bloqueadas por período o calendario permanecen visibles con `situacion: "bloqueada"`. Las ya revisadas se pueden consultar con el filtro `situacion=revisada`.

| Campo | Uso en el cliente |
| --- | --- |
| `puede_aprobar` | Habilita la decisión de aprobación. Si faltan tareas en una actividad revisable, aún se puede rechazar o pedir antecedentes. |
| `decisiones` | Acciones admitidas para el estado consultado. Una lista vacía deshabilita el formulario. |
| `url_revision` | Ruta de la transacción existente. Es `null` si el registro está bloqueado o revisado. |
| `url_detalle` | Enlace a la lectura existente cuando el perfil tiene permiso de consulta del recurso. |

El calendario y período condicionan la revisión de actividades. Las evidencias mantienen su propia regla de estado, autor y titular, sin heredar el cierre semanal de la actividad. Las tareas incompletas bloquean la aprobación de la actividad. La transacción actual no exige una fotografía como condición general de aprobación. La bandeja carece de facultad para cambiar estado. Usa los `POST` de revisión y reenvío existentes y procesa su resultado como autoridad final. Para consultar decisiones anteriores están las bandejas con filtro y los detalles existentes. La auditoría permanece en el backend.

Coordinación conserva su ámbito municipal. Delegado y PYG con permisos de Supervisión revisan dentro de su delegación, excluyendo su propio trabajo. Administrativo conserva el acceso a catálogos de selección. TI técnico carece de atribuciones operativas por su condición de administrador. Verificador y Usuario de Consulta siguen pendientes de ratificación municipal como roles separados. [Auditoría de perfiles](AUDITORIA_PERFILES_SGR.md)

## Inventario de rutas para Swift y Kotlin

Rutas de negocio del esquema OpenAPI. El contrato HTTP detallado y las respuestas de error están en `/api/esquema/`. Swagger está en `/api/swagger/` y ReDoc en `/api/redoc/`.

| Ruta | Métodos |
| --- | --- |
| `/api/actividades/` | `GET`, `POST` |
| `/api/actividades/{id}/` | `GET`, `PUT`, `DELETE` |
| `/api/actividades/{id}/evidencias/` | `GET`, `POST` |
| `/api/actividades/{id}/revision/` | `POST` |
| `/api/actividades/{id}/tareas/{tarea_pk}/` | `PUT` |
| `/api/actividades/exportar/{formato}/` | `GET` |
| `/api/aprobaciones/` | `GET` |
| `/api/aprobaciones/actividades/` | `GET` |
| `/api/aprobaciones/evidencias/` | `GET` |
| `/api/cartas/` | `GET`, `POST` |
| `/api/cartas/{id}/` | `GET`, `PUT`, `DELETE` |
| `/api/cartas/exportar/{formato}/` | `GET` |
| `/api/catalogos/` | `GET` |
| `/api/catalogos/cargos/` | `GET` |
| `/api/catalogos/delegaciones/` | `GET` |
| `/api/catalogos/funcionarios/` | `GET` |
| `/api/catalogos/items/` | `GET` |
| `/api/catalogos/organizaciones/` | `GET` |
| `/api/catalogos/servicios/` | `GET` |
| `/api/catalogos/subtipos-atencion/` | `GET` |
| `/api/catalogos/territorios/` | `GET` |
| `/api/catalogos/tipos-atencion/` | `GET` |
| `/api/catalogos/unidades-municipales/` | `GET` |
| `/api/compromisos/` | `GET`, `POST` |
| `/api/compromisos/{id}/` | `GET`, `PATCH` |
| `/api/compromisos/{id}/actividades/` | `GET` |
| `/api/compromisos/{id}/historial/` | `GET` |
| `/api/compromisos/{id}/reasignar/` | `POST` |
| `/api/evidencias/{id}/` | `GET` |
| `/api/evidencias/{id}/archivo/` | `GET` |
| `/api/evidencias/{id}/reenviar/` | `POST` |
| `/api/evidencias/{id}/revision/` | `POST` |
| `/api/indicadores/` | `GET` |
| `/api/indicadores/delegaciones/` | `GET` |
| `/api/indicadores/delegaciones/{id}/` | `GET` |
| `/api/indicadores/funcionarios/{id}/` | `GET` |
| `/api/indicadores/personales/` | `GET` |
| `/api/metas/` | `GET` |
| `/api/metas/{id}/` | `GET` |
| `/api/notificaciones/` | `GET` |
| `/api/periodos/` | `GET` |
| `/api/periodos/{id}/` | `GET` |
| `/api/token/` | `POST` |
| `/api/token/renovar/` | `POST` |
| `/api/token/revocar/` | `POST` |
| `/api/token/verificar/` | `POST` |
| `/api/usuarios/` | `GET`, `POST` |
| `/api/usuarios/{id}/` | `GET`, `PUT`, `DELETE` |
| `/api/yo/` | `GET` |

## Candidata de integración REST

La API 1.0.0 publica el [esquema generado](openapi/sgr-api.yaml), que se compara en pruebas con el esquema servido. Consulta la [trazabilidad](TRAZABILIDAD_API_MOVIL.md) para las operaciones y la [guía de integración](INTEGRACION_CLIENTES_MOVILES.md) para los flujos iOS y Android. La [entrega provisional](ENTREGA_API_MOVIL.md) identifica las validaciones pendientes.
