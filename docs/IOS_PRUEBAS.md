# Pruebas iOS

XCTest usa URLProtocol para errores HTTP sin JSON y un transporte sintético para credenciales, restauración, rotación, solicitudes 401 simultáneas, renovación rechazada, cierre sin conexión, origen de paginación, decimales y nulos. XCUITest cubre inicio, validación, cuenta rechazada, panel, avisos, perfil y cierre en demostración.

La estación Windows carece de Swift, Xcode, xcodebuild y simuladores iOS. El workflow macOS genera el proyecto, selecciona un iPhone instalado, ejecuta XCTest y XCUITest y compila la configuración Produccion para simulador sin firma. Los resultados y las versiones efectivas se comprueban en Actions.

La línea base backend SQLite dio 290 pruebas, 289 aprobadas y una omitida. La ejecución REST 48022729513 corresponde al SHA c5ab60f6dbfd0962d951ae2eb3a4870e9a83403e, con SQLite y MariaDB aprobados. El SHA documental ef17ffc8cb9dc804d06e5a66afebbe121479baa8 es el padre de la rama iOS. [Validación REST](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/runs/48022729513)
