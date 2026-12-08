# Integración iOS con la API 1.0.0

| Flujo | Contrato |
| --- | --- |
| Entrar | POST /api/token/ con username y password. Los tokens se guardan juntos tras consultar GET /api/yo/. |
| Restaurar | GET /api/yo/ con access. Ante 401, un actor coordina una sola rotación y un único reintento. La verificación separada de JWT resulta innecesaria en este flujo. |
| Salir | POST /api/token/revocar/ con refresh. La app limpia la sesión local incluso si el servidor queda inaccesible. |
| Panel | GET /api/indicadores/ y /api/indicadores/personales/ cuando existe el dato. GET /api/periodos/ para selección. |
| Avisos | GET /api/notificaciones/ y enlace siguiente con origen y ruta validados. |

El perfil devuelve etiquetas, delegación, cargo y ve_datos_sensibles. Carece de un conjunto de permisos detallados por acción. La UI no deduce autorización de escritura por nombre de perfil. Los endpoints de lectura determinan el alcance y la API sigue aplicando sus permisos, incluidos TI, PYG y cuentas sin ficha activa.

401 expira una sesión tras fallar la renovación definitiva. 403, 404, 409, 413, 415 y 429 se distinguen aunque el cuerpo sea HTML. Los conflictos requieren una lectura nueva. Se conserva Retry-After y se evita la repetición automática fuera del reintento único por autenticación. APIClient ya permite métodos de escritura, carga multipart, JSON y binarios, ETag, If-Match e Idempotency-Key para etapas posteriores.

[OpenAPI 1.0.0](openapi/sgr-api.yaml) · [Guía móvil del backend](INTEGRACION_CLIENTES_MOVILES.md)
