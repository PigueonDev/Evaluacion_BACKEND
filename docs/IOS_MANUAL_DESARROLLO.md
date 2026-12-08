# Manual de desarrollo iOS · SGR

Instala Xcode, Swift incluido en Xcode, un SDK iOS y un simulador disponible. Instala XcodeGen y genera el proyecto desde mobile/ios con xcodegen generate. Abre SGR.xcodeproj o ejecuta los comandos siguientes desde ese directorio.

~~~bash
xcodebuild -list -project SGR.xcodeproj
xcrun simctl list devices available
xcodebuild test -project SGR.xcodeproj -scheme SGR-Ensayo \
  -destination 'platform=iOS Simulator,id=<UDID>' CODE_SIGNING_ALLOWED=NO
~~~

Ensayo y Produccion usan archivos .xcconfig separados. Las anulaciones locales quedan fuera de Git. El mínimo es iOS 16 y el modo de lenguaje es Swift 5. La compilación de simulador prescinde de firma de distribución.

Para rollback, identifica el commit anterior del cliente y revierte únicamente los archivos de mobile/ios y su integración continua mediante un commit revisable. La rama REST y la base de datos quedan independientes del cliente.
