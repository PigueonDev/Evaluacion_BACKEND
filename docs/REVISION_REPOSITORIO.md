# Revisión de exposición en el repositorio

## Hallazgos y correcciones

| Hallazgo | Tratamiento |
| --- | --- |
| Padrón JJVV con 2709 registros y columna de domicilio legal. Su publicación podía incluir domicilios de uso particular. | Retirado del árbol candidato y excluido del seguimiento futuro en `datos/`. La importación por ruta sigue disponible. Mantener los archivos autorizados fuera de Git. |
| Contraseña fija conocida del cargador demo y ejemplo Swagger con esa contraseña. | El comando exige un entorno aislado con DEBUG habilitado y una clave suministrada por el operador, de al menos 16 caracteres. El comando no la imprime. Swagger usa un marcador y las pruebas usan una clave sintética distinta. |
| Fichas de autoridades en el contenido de demostración. | La semilla ahora contiene fichas sintéticas identificadas como tales. Los datos ya cargados bajo administración municipal se preservan. |
| Identidad institucional pública. | Permanecen escudo, nombres institucionales, dirección de la municipalidad y canales públicos. Estos datos se distinguen de padrones, adjuntos y cuentas operativas. |

## Alcance y pendientes

Se buscaron patrones de claves privadas PEM, identificadores AWS, tokens GitHub y Slack, y URL de bases con usuario y contraseña en archivos de texto y objetos del historial alcanzable desde las referencias disponibles localmente. Se distinguieron las claves de pruebas, los valores en plantillas de configuración y el defecto de la clave demo conocida. El análisis no inspecciona sistemas externos, secretos en EC2, registros privados ni contenido incrustado en todos los binarios. [Resumen de escaneo](../evidencias/etapa6/privacidad.txt)

El padrón y la contraseña anterior pueden seguir presentes en commits históricos o en copias de terceros. La remoción del árbol candidato no borra esas copias. El responsable municipal debe decidir si corresponde restringir la visibilidad o sanear el historial y coordinar cualquier cambio con los mantenedores. Verificar en la instancia las cuentas demo heredadas y desactivarlas o rotarlas antes de habilitar acceso municipal. El código de la candidata no cambia automáticamente esas cuentas.
