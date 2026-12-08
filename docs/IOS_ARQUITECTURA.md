# Arquitectura iOS SGR

SwiftUI usa NavigationStack y TabView con un modelo observable de estado de pantalla. AppModel depende de MobileRepository. SessionRepository aísla el estado de sesión en un actor, centraliza los endpoints y recibe APIClient y CredentialStore. APIClient recibe un Transport, normalmente URLSession efímera. Las pruebas reemplazan el transporte y el almacenamiento.

Los DTO leen campos explícitos del esquema y toleran campos adicionales. Dashboard distingue las formas personal y colectiva por ambito. Los decimales del servidor se decodifican como Decimal y los valores nulos se conservan. Las fechas de calendario se conservan como texto de fecha del contrato sin desplazamiento horario. El cliente muestra los porcentajes y semáforos oficiales sin modificarlos.

La interfaz usa texto del sistema, etiquetas accesibles, colores adaptativos y semáforos escritos. El escudo es el recurso existente static/img/escudo_la_serena.png. Las pantallas operativas que requieren contratos o permisos más finos se reservan para próximas etapas.
