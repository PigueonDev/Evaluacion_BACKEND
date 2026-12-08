# Arquitectura iOS del SGR

Cliente nativo SwiftUI para iPhone y iPad con iOS 16 como mínimo. NavigationStack, TabView y controles del sistema permiten conservar compatibilidad con dispositivos anteriores a iOS 17. El proyecto utiliza Swift en modo de lenguaje 5 y no tiene dependencias de ejecución de terceros. XcodeGen genera el proyecto nativo a partir de una especificación versionada.

```mermaid
flowchart LR
    A[SwiftUI y navegación] --> B[AppModel en MainActor]
    B --> C[MobileRepository]
    C --> D[SessionRepository en actor]
    C -. Compilación de ensayo .-> M[Demostración sintética]
    D --> E[APIClient]
    D --> K[CredentialStore y Keychain]
    E --> U[URLSession efímera]
    U --> S[API REST SGR 1.0.0]
```

| Ubicación | Responsabilidad |
| --- | --- |
| `mobile/ios/Config` | Info.plist y configuración separada de Ensayo y Producción. |
| `SGR/App` | Composición por inyección y modo sintético de ensayo. |
| `SGR/Core` | Transporte, validación del origen, errores, sesión JWT y almacenamiento seguro. |
| `SGR/Domain` | Modelos de entrada y lectura derivados del contrato. |
| `SGR/Features` | Modelo de pantalla, estado de carga y vistas nativas de inicio, panel, avisos y perfil. |
| `SGRTests`, `SGRUITests` | Pruebas de transporte, repositorio, estado de pantallas y navegación. |

Se agrupan archivos por responsabilidad actual. Un módulo operativo nuevo puede introducir su carpeta cuando tenga flujos y contratos comprobados. Los porcentajes y semáforos se leen del servidor. `Decimal` conserva la precisión de los valores del contrato. Las fechas de calendario conservan `AAAA-MM-DD` sin desplazamiento. Los valores de consulta que el servidor omite en la presentación móvil quedan fuera del DTO de lectura.

El escudo se empaqueta desde el [recurso institucional original](../static/img/escudo_la_serena.png). El rojo de la interfaz clara se basa en la [hoja de estilos web](../static/css/estilos.css) y su variante clara mantiene contraste con fondos oscuros. La interfaz usa español de Chile, tamaño de texto del sistema, etiquetas para VoiceOver, foco de navegación nativo y semáforos identificados con texto. La revisión con VoiceOver y tamaños máximos de Dynamic Type en un dispositivo físico queda pendiente.

[Configuración y ejecución](IOS_MANUAL_DESARROLLO.md)

## Flujos operativos

`SGR/Core/OperationsRepository.swift` extiende la sesión autenticada con consultas y escrituras. La misma renovación de JWT y el mismo control de generación protegen cada petición. Los modelos operativos viven en `SGR/Domain/Operations.swift`. Las vistas de Tubo, actividades, fotografía y aprobación se agrupan en `SGR/Features/Operations/`. Las páginas validan el origen y la ruta antes de seguir `siguiente`.

Se conserva un estado acotado por pantalla con selección de catálogos, carga, confirmación del servidor y errores tipados. Los permisos de navegación salen de `/api/yo/` y las decisiones de revisión salen de las bandejas. La API vuelve a comprobar estado, ámbito y titularidad al ejecutar la escritura. No se recalculan metas ni semáforos en el teléfono.
