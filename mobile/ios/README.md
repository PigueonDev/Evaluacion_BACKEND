# SGR iOS · Etapa 8B.1–8B.3

Cliente SwiftUI con iOS 16 como mínimo. Esta versión permite usar NavigationStack y conserva un despliegue en dispositivos anteriores a iOS 17. La rama parte del backend ef17ffc8cb9dc804d06e5a66afebbe121479baa8 y consume API 1.0.0.

## Abrir en Xcode

1. En macOS, instala Xcode con un SDK iOS y al menos un simulador iPhone. Instala XcodeGen con brew install xcodegen.
2. Desde mobile/ios ejecuta xcodegen generate y abre SGR.xcodeproj. project.yml es la fuente del proyecto nativo e incluye tres targets y dos esquemas. La app carece de dependencias de ejecución de terceros.
3. Selecciona SGR-Ensayo y un iPhone disponible. Usa Product → Test para XCTest y XCUITest o ejecuta el comando de la guía de desarrollo.
4. Para un laboratorio autorizado, crea Config/Ensayo.local.xcconfig. Declara SLASH = / y SGR_BASE_URL = https:$(SLASH)$(SLASH)sgr-ensayo.example.invalid, y cambia el host por el de laboratorio. El origen HTTPS debe carecer de ruta, credenciales y parámetros. Produccion.local.xcconfig se reserva para una entrega autorizada.
5. Para una demostración local, añade --demo a los argumentos de lanzamiento del esquema Ensayo. Usa el usuario demo y cualquier texto sintético no vacío. El modo está identificado, usa datos locales y se excluye de Producción.

Panel, perfil, autenticación y notificaciones están integrados. Metas como módulo independiente, compromisos, actividades, evidencias, catálogos y aprobaciones están marcados como pendientes. El panel presenta los indicadores oficiales con período, decimales, estado de semáforo y configuración incompleta. La pantalla de notificaciones lista y pagina sin abrir todavía esos módulos.

[Arquitectura](../../docs/IOS_ARQUITECTURA.md) · [Contrato](../../docs/IOS_INTEGRACION_API.md) · [Pruebas](../../docs/IOS_PRUEBAS.md) · [Seguridad](../../docs/IOS_SEGURIDAD.md) · [Manual](../../docs/IOS_MANUAL_DESARROLLO.md)
