# SGR iOS · Etapa 8B

Cliente SwiftUI con iOS 16 como mínimo. Esta versión permite usar NavigationStack y conserva un despliegue en dispositivos anteriores a iOS 17. La rama parte del backend ef17ffc8cb9dc804d06e5a66afebbe121479baa8 y consume API 1.0.0.

## Abrir en Xcode

1. En macOS, instala Xcode con un SDK iOS y al menos un simulador iPhone. Instala XcodeGen con brew install xcodegen.
2. Desde mobile/ios ejecuta xcodegen generate y abre SGR.xcodeproj. project.yml es la fuente del proyecto nativo e incluye tres targets y dos esquemas. La app carece de dependencias de ejecución de terceros.
3. Selecciona SGR-Ensayo y un iPhone disponible. Ejecuta el comando de regresión de la guía de desarrollo. El caso `LiveIntegrationTests` usa un laboratorio HTTPS separado.
4. Para un laboratorio autorizado, crea Config/Ensayo.local.xcconfig. Declara SLASH = / y SGR_BASE_URL = https:$(SLASH)$(SLASH)sgr-ensayo.example.invalid, y cambia el host por el de laboratorio. El origen HTTPS debe carecer de ruta, credenciales y parámetros. Produccion.local.xcconfig se reserva para una entrega autorizada.
5. Para una demostración local, añade --demo a los argumentos de lanzamiento del esquema Ensayo. Usa el usuario demo y cualquier texto sintético no vacío. El modo está identificado, usa datos locales y se excluye de Producción.

## Recorridos

- **Panel, Avisos y Perfil** consultan indicadores oficiales y conservan la sesión en Keychain.
- **Tubo** contiene listado, filtros, alta, detalle, historial, edición versionada y reasignación según el servidor.
- **Actividades** permite registrar trabajo propio, asociar un compromiso, completar tareas y consultar exclusiones del puntaje.
- **Evidencias** incluye cámara nativa, selector de fotos, vista previa, carga idempotente, descarga JWT y reenvío.
- **Aprobaciones, metas e indicadores** están en el panel según las capacidades efectivas. Los avisos son de consulta, sin registro de leído. La configuración administrativa de metas permanece en el portal.

Para el recorrido operativo usa un laboratorio HTTPS con la revisión de API compatible. `--demo` de Ensayo permite revisar el panel sintético y los estados de inicio de sesión. El flujo real con MariaDB, HTTPS y datos descartables vive en `qa/movil_e2e` y en el workflow **SGR iOS integración HTTPS**.

[Arquitectura](../../docs/IOS_ARQUITECTURA.md) · [Contrato](../../docs/IOS_INTEGRACION_API.md) · [Pruebas](../../docs/IOS_PRUEBAS.md) · [Seguridad](../../docs/IOS_SEGURIDAD.md) · [Manual de desarrollo y firma](../../docs/IOS_MANUAL_DESARROLLO.md) · [Manual de usuario y guion EVA4](../../docs/manuales/APLICACION_IOS.md)
