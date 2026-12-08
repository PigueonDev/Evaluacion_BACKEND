# Trazabilidad de la API móvil

61 operaciones canónicas de la versión 1.0.0 generadas a partir del esquema. La última columna identifica suites por familia; una suite puede cubrir un flujo de varias operaciones. El alcance de cada acción se comprueba en su permiso y selector de objetos. CandidataMovilTest compara el esquema servido con el publicado y verifica el requisito de autenticación en cada operación que declara Bearer.

| Método y ruta | Operación | Alcance de la familia | Suites asociadas |
| --- | --- | --- | --- |
| `GET /api/actividades/` | `actividades_list` | Personal con permiso; escritura según titularidad y PYG; revisión por permiso | ActividadesAPITest, AprobacionesTest, EvidenciasAPITest |
| `POST /api/actividades/` | `actividades_create` | Personal con permiso; escritura según titularidad y PYG; revisión por permiso | ActividadesAPITest, AprobacionesTest, EvidenciasAPITest |
| `GET /api/actividades/{id}/` | `actividades_retrieve` | Personal con permiso; escritura según titularidad y PYG; revisión por permiso | ActividadesAPITest, AprobacionesTest, EvidenciasAPITest |
| `PUT /api/actividades/{id}/` | `actividades_update` | Personal con permiso; escritura según titularidad y PYG; revisión por permiso | ActividadesAPITest, AprobacionesTest, EvidenciasAPITest |
| `DELETE /api/actividades/{id}/` | `actividades_destroy` | Personal con permiso; escritura según titularidad y PYG; revisión por permiso | ActividadesAPITest, AprobacionesTest, EvidenciasAPITest |
| `GET /api/actividades/{id}/evidencias/` | `actividad_evidencias_list` | Personal con permiso; escritura según titularidad y PYG; revisión por permiso | ActividadesAPITest, AprobacionesTest, EvidenciasAPITest |
| `POST /api/actividades/{id}/evidencias/` | `actividades_evidencias_create` | Personal con permiso; escritura según titularidad y PYG; revisión por permiso | ActividadesAPITest, AprobacionesTest, EvidenciasAPITest |
| `POST /api/actividades/{id}/revision/` | `actividades_revision_create` | Personal con permiso; escritura según titularidad y PYG; revisión por permiso | ActividadesAPITest, AprobacionesTest, EvidenciasAPITest |
| `PUT /api/actividades/{id}/tareas/{tarea_pk}/` | `actividades_tareas_update` | Personal con permiso; escritura según titularidad y PYG; revisión por permiso | ActividadesAPITest, AprobacionesTest, EvidenciasAPITest |
| `GET /api/actividades/exportar/{formato}/` | `actividades_exportar_retrieve` | Personal con permiso; escritura según titularidad y PYG; revisión por permiso | ActividadesAPITest, AprobacionesTest, EvidenciasAPITest |
| `GET /api/aprobaciones/` | `aprobaciones_retrieve` | Coordinación o supervisión con permiso específico | AprobacionesTest |
| `GET /api/aprobaciones/actividades/` | `aprobaciones_actividades_list` | Coordinación o supervisión con permiso específico | AprobacionesTest |
| `GET /api/aprobaciones/evidencias/` | `aprobaciones_evidencias_list` | Coordinación o supervisión con permiso específico | AprobacionesTest |
| `GET /api/cartas/` | `cartas_list` | Permisos de Oficina y alcance territorial | CartasAPITest, ExportacionesTest |
| `POST /api/cartas/` | `cartas_create` | Permisos de Oficina y alcance territorial | CartasAPITest, ExportacionesTest |
| `GET /api/cartas/{id}/` | `cartas_retrieve` | Permisos de Oficina y alcance territorial | CartasAPITest, ExportacionesTest |
| `PUT /api/cartas/{id}/` | `cartas_update` | Permisos de Oficina y alcance territorial | CartasAPITest, ExportacionesTest |
| `DELETE /api/cartas/{id}/` | `cartas_destroy` | Permisos de Oficina y alcance territorial | CartasAPITest, ExportacionesTest |
| `GET /api/cartas/exportar/{formato}/` | `cartas_exportar_retrieve` | Permisos de Oficina y alcance territorial | CartasAPITest, ExportacionesTest |
| `GET /api/catalogos/` | `catalogos_retrieve` | Ficha operativa o Coordinación; atención a filtros y permisos de selección | CatalogosTest |
| `GET /api/catalogos/cargos/` | `catalogo_cargos` | Ficha operativa o Coordinación; atención a filtros y permisos de selección | CatalogosTest |
| `GET /api/catalogos/delegaciones/` | `catalogo_delegaciones` | Ficha operativa o Coordinación; atención a filtros y permisos de selección | CatalogosTest |
| `GET /api/catalogos/funcionarios/` | `catalogo_funcionarios` | Ficha operativa o Coordinación; atención a filtros y permisos de selección | CatalogosTest |
| `GET /api/catalogos/items/` | `catalogo_items` | Ficha operativa o Coordinación; atención a filtros y permisos de selección | CatalogosTest |
| `GET /api/catalogos/organizaciones/` | `catalogo_organizaciones` | Ficha operativa o Coordinación; atención a filtros y permisos de selección | CatalogosTest |
| `GET /api/catalogos/servicios/` | `catalogo_servicios` | Ficha operativa o Coordinación; atención a filtros y permisos de selección | CatalogosTest |
| `GET /api/catalogos/subtipos-atencion/` | `catalogo_subtipos_atencion` | Ficha operativa o Coordinación; atención a filtros y permisos de selección | CatalogosTest |
| `GET /api/catalogos/territorios/` | `catalogo_territorios` | Ficha operativa o Coordinación; atención a filtros y permisos de selección | CatalogosTest |
| `GET /api/catalogos/tipos-atencion/` | `catalogo_tipos_atencion` | Ficha operativa o Coordinación; atención a filtros y permisos de selección | CatalogosTest |
| `GET /api/catalogos/unidades-municipales/` | `catalogo_unidades_municipales` | Ficha operativa o Coordinación; atención a filtros y permisos de selección | CatalogosTest |
| `GET /api/compromisos/` | `compromisos_list` | Lectura territorial; edición titular o Coordinación; reasignación Delegado | CompromisosAPITest, ConcurrenciaCompromisoTest |
| `POST /api/compromisos/` | `compromisos_create` | Lectura territorial; edición titular o Coordinación; reasignación Delegado | CompromisosAPITest, ConcurrenciaCompromisoTest |
| `GET /api/compromisos/{id}/` | `compromisos_retrieve` | Lectura territorial; edición titular o Coordinación; reasignación Delegado | CompromisosAPITest, ConcurrenciaCompromisoTest |
| `PATCH /api/compromisos/{id}/` | `compromisos_partial_update` | Lectura territorial; edición titular o Coordinación; reasignación Delegado | CompromisosAPITest, ConcurrenciaCompromisoTest |
| `GET /api/compromisos/{id}/actividades/` | `compromisos_actividades_retrieve` | Lectura territorial; edición titular o Coordinación; reasignación Delegado | CompromisosAPITest, ConcurrenciaCompromisoTest |
| `GET /api/compromisos/{id}/historial/` | `compromisos_historial_retrieve` | Lectura territorial; edición titular o Coordinación; reasignación Delegado | CompromisosAPITest, ConcurrenciaCompromisoTest |
| `POST /api/compromisos/{id}/reasignar/` | `compromisos_reasignar_create` | Lectura territorial; edición titular o Coordinación; reasignación Delegado | CompromisosAPITest, ConcurrenciaCompromisoTest |
| `GET /api/evidencias/{id}/` | `evidencias_retrieve` | Lectura territorial; revisión por permiso; reenvío por titular habilitado | EvidenciasAPITest, EvidenciasConcurrenciaTest |
| `GET /api/evidencias/{id}/archivo/` | `evidencias_archivo_retrieve` | Lectura territorial; revisión por permiso; reenvío por titular habilitado | EvidenciasAPITest, EvidenciasConcurrenciaTest |
| `POST /api/evidencias/{id}/reenviar/` | `evidencias_reenviar_create` | Lectura territorial; revisión por permiso; reenvío por titular habilitado | EvidenciasAPITest, EvidenciasConcurrenciaTest |
| `POST /api/evidencias/{id}/revision/` | `evidencias_revision_create` | Lectura territorial; revisión por permiso; reenvío por titular habilitado | EvidenciasAPITest, EvidenciasConcurrenciaTest |
| `GET /api/indicadores/` | `indicadores_retrieve` | Personal por ámbito; colectivos de supervisión o Coordinación | IndicadoresAPITest |
| `GET /api/indicadores/delegaciones/` | `indicadores_delegaciones_list` | Personal por ámbito; colectivos de supervisión o Coordinación | IndicadoresAPITest |
| `GET /api/indicadores/delegaciones/{id}/` | `indicadores_delegaciones_retrieve` | Personal por ámbito; colectivos de supervisión o Coordinación | IndicadoresAPITest |
| `GET /api/indicadores/funcionarios/{id}/` | `indicadores_funcionarios_retrieve` | Personal por ámbito; colectivos de supervisión o Coordinación | IndicadoresAPITest |
| `GET /api/indicadores/personales/` | `indicadores_personales_retrieve` | Personal por ámbito; colectivos de supervisión o Coordinación | IndicadoresAPITest |
| `GET /api/metas/` | `metas_list` | Personal por ficha o ámbito de supervisión | IndicadoresAPITest |
| `GET /api/metas/{id}/` | `metas_retrieve` | Personal por ficha o ámbito de supervisión | IndicadoresAPITest |
| `GET /api/notificaciones/` | `notificaciones_list` | Ficha operativa o Coordinación; avisos por ámbito | IndicadoresAPITest |
| `GET /api/periodos/` | `periodos_list` | Ficha operativa o Coordinación | IndicadoresAPITest |
| `GET /api/periodos/{id}/` | `periodos_retrieve` | Ficha operativa o Coordinación | IndicadoresAPITest |
| `POST /api/token/` | `token_create` | Credenciales o JWT según operación; límite por IP | JWTTest |
| `POST /api/token/renovar/` | `token_renovar_create` | Credenciales o JWT según operación; límite por IP | JWTTest |
| `POST /api/token/revocar/` | `token_revocar_create` | Credenciales o JWT según operación; límite por IP | JWTTest |
| `POST /api/token/verificar/` | `token_verificar_create` | Credenciales o JWT según operación; límite por IP | JWTTest |
| `GET /api/usuarios/` | `usuarios_list` | Lectura según alcance, escrituras de Coordinación | UsuariosAPITest |
| `POST /api/usuarios/` | `usuarios_create` | Lectura según alcance, escrituras de Coordinación | UsuariosAPITest |
| `GET /api/usuarios/{id}/` | `usuarios_retrieve` | Lectura según alcance, escrituras de Coordinación | UsuariosAPITest |
| `PUT /api/usuarios/{id}/` | `usuarios_update` | Lectura según alcance, escrituras de Coordinación | UsuariosAPITest |
| `DELETE /api/usuarios/{id}/` | `usuarios_destroy` | Lectura según alcance, escrituras de Coordinación | UsuariosAPITest |
| `GET /api/yo/` | `yo_retrieve` | Cuenta autenticada con perfil SGR | JWTTest, CandidataMovilTest |

## Operación iOS y continuidad Android

| Requisito de 8B | Contrato preservado o extendido | Código y evidencia |
| --- | --- | --- |
| Identidad y acceso | `GET /api/yo/` ofrece IDs y capacidades compatibles con los permisos vigentes. | `api/views.py`, `Core/Session.swift`. |
| Registro, filtros y seguimiento de compromisos | `/api/compromisos/`, `historial/`, `actividades/`, `reasignar/`, ETag e If-Match. | `Features/Operations/Commitments.swift`, `api/tests_compromisos.py`. |
| Actividad ligada, tareas y motivo de exclusión | `/api/actividades/`, `propias=true`, detalle, tareas y motivos de puntuación. | `Features/Operations/Activities.swift`, `api/tests_candidata.py`. |
| Fotografía privada | Multipart de evidencia, idempotencia y descarga JWT del archivo privado. | `Features/Operations/EvidenceViews.swift`, `SGRTests/OperationsTests.swift`. |
| Revisión y resultado oficial | Bandejas y POST de revisión, incluida solicitud de antecedentes para actividad. | `Features/Operations/ReviewViews.swift`, `api/tests_candidata.py`. |
| Integración HTTPS | Backend MariaDB, Nginx y Gunicorn en laboratorio local. | `qa/movil_e2e/`, registro [de pruebas y evidencias](IOS_PRUEBAS.md). |
