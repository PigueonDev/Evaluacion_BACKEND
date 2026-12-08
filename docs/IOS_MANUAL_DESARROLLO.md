# Manual de desarrollo iOS del SGR

## Abrir y ejecutar en macOS

Instala Xcode con un runtime de simulador iPhone e instala XcodeGen. Desde la raíz del repositorio:

```bash
cd mobile/ios
brew install xcodegen
xcodegen generate
open SGR.xcodeproj
```

Selecciona **SGR-Ensayo**, elige un iPhone disponible y usa **Product → Test**. La compilación y pruebas de simulador funcionan sin Apple Developer Program ni firma de distribución. Para ejecutar sin servidor, agrega `--demo` a los argumentos de **Run** del esquema. Usa `demo` y una contraseña sintética no vacía.

```bash
xcodebuild -version
xcodebuild -list -project SGR.xcodeproj
xcrun simctl list devices available
xcodebuild test -project SGR.xcodeproj -scheme SGR-Ensayo \
  -destination 'platform=iOS Simulator,id=<UDID_DEL_IPHONE>' \
  -parallel-testing-enabled NO CODE_SIGNING_ALLOWED=NO
xcodebuild build -project SGR.xcodeproj -scheme SGR-Produccion \
  -configuration Produccion -destination 'generic/platform=iOS Simulator' CODE_SIGNING_ALLOWED=NO
```

## Configurar un servidor

Crea `Config/Ensayo.local.xcconfig` para el laboratorio autorizado. Git ignora los archivos `.local.xcconfig`. El valor es un origen HTTPS con certificado válido, sin ruta, credenciales ni parámetros. El siguiente dominio reservado funciona como ejemplo de configuración:

```xcconfig
SLASH = /
SGR_BASE_URL = https:$(SLASH)$(SLASH)sgr-ensayo.example.invalid
```

Usa `Config/Produccion.local.xcconfig` solo para una entrega autorizada. En un dispositivo físico, configura un equipo de firma autorizado en Xcode. Las variantes se instalan con identificadores distintos y credenciales separadas.

## Rollback del cliente

Cierra sesión y distribuye la revisión iOS previa que haya sido validada, según el canal institucional. Para corregir la rama, revierte los commits del cliente mediante un commit revisable. El backend, su esquema y la base de datos se gestionan por separado. La rama `mejoras/etapa8a-api-movil` permanece como fuente de la candidata REST.

[Resultados de pruebas y limitaciones](IOS_PRUEBAS.md)
