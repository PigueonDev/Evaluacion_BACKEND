# Manual de desarrollo iOS del SGR

## Abrir y ejecutar en macOS

Instala Xcode con un runtime de simulador iPhone e instala XcodeGen. Desde la raíz del repositorio:

```bash
cd mobile/ios
brew install xcodegen
xcodegen generate
open SGR.xcodeproj
```

Selecciona **SGR-Ensayo** y elige un iPhone disponible. Para la regresión habitual ejecuta los comandos de abajo o selecciona las pruebas en el navegador de Xcode. `LiveIntegrationTests` requiere el laboratorio HTTPS y su propia base sintética. La compilación y las pruebas de simulador funcionan sin Apple Developer Program ni firma de distribución. Para ejecutar sin servidor, agrega `--demo` a los argumentos de **Run** del esquema. Usa `demo` y una contraseña sintética no vacía.

```bash
xcodebuild -version
xcodebuild -list -project SGR.xcodeproj
xcrun simctl list devices available
xcodebuild test -project SGR.xcodeproj -scheme SGR-Ensayo \
  -destination 'platform=iOS Simulator,id=<UDID_DEL_IPHONE>' \
  -skip-testing:SGRUITests/LiveIntegrationTests \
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

## iPhone físico y distribución

1. En Xcode elige el target **SGR**. En **Signing & Capabilities** selecciona el equipo Apple autorizado y asigna un Bundle Identifier que ese equipo controle. Conserva identificadores distintos para Ensayo y Producción. Configura la firma en Xcode con el llavero del equipo.
2. Conecta el iPhone, acepta **Confiar** y habilita **Modo de desarrollador** en **Ajustes → Privacidad y seguridad** si iOS lo requiere. Define el origen HTTPS del laboratorio en `Config/Ensayo.local.xcconfig`. Selecciona el iPhone físico, **SGR-Ensayo** y **Product → Run**.
3. Para distribución, configura `Config/Produccion.local.xcconfig`, selecciona **SGR-Produccion** y **Any iOS Device**, y usa **Product → Archive**. En Organizer elige **Distribute App** y el canal autorizado. Para TestFlight, registra el identificador y la app en App Store Connect y usa el equipo inscrito en Apple Developer Program.
4. Con un equipo personal puede ensayarse en un dispositivo propio sujeto a las limitaciones de Apple. El simulador de GitHub no requiere firma de distribución. Una app firmada para dispositivo y TestFlight requieren capacidades y cuentas que el repositorio no contiene. Conserva certificados, perfiles y claves privadas fuera del repositorio y de los artefactos.

Esta revisión mantiene iOS 16 como objetivo de despliegue. Consultar el runtime que realmente ejecutó las pruebas antes de declarar compatibilidad comprobada con un dispositivo.

Para la instalación de ensayo por terminal, inicia sesión en el equipo autorizado desde Xcode y define los identificadores que le pertenecen. Usa el UDID que muestra `xctrace` para el destino de Xcode y el identificador de `devicectl` para instalar. Ejecuta desde `mobile/ios` con `Config/Ensayo.local.xcconfig` ya configurado.

```bash
xcodegen generate
xcrun xctrace list devices
xcrun devicectl list devices
SGR_APPLE_TEAM='ID_DEL_EQUIPO_AUTORIZADO'
SGR_BUNDLE_ID='IDENTIFICADOR_IOS_DE_ENSAYO_AUTORIZADO'
SGR_IPHONE_UDID='UDID_DEL_IPHONE_EN_XCODE'
SGR_COREDEVICE='IDENTIFICADOR_DEL_IPHONE_EN_DEVICECTL'

xcodebuild build -project SGR.xcodeproj -scheme SGR-Ensayo \
  -configuration Ensayo -destination "id=$SGR_IPHONE_UDID" \
  -derivedDataPath DerivedData -allowProvisioningUpdates \
  "DEVELOPMENT_TEAM=$SGR_APPLE_TEAM" "PRODUCT_BUNDLE_IDENTIFIER=$SGR_BUNDLE_ID" \
  CODE_SIGN_STYLE=Automatic &&
xcrun devicectl device install app --device "$SGR_COREDEVICE" \
  DerivedData/Build/Products/Ensayo-iphoneos/SGR.app &&
xcrun devicectl device process launch --device "$SGR_COREDEVICE" "$SGR_BUNDLE_ID"
```

La secuencia de instalación requiere el dispositivo físico y el aprovisionamiento del equipo. Su ejecución queda pendiente de esos recursos.
