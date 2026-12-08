# Seguridad y privacidad del cliente iOS

- La pareja de tokens se guarda en un único registro Keychain con `kSecAttrAccessibleWhenUnlockedThisDeviceOnly`. El origen y el identificador de la aplicación separan servidores y configuraciones. En esta revisión el esquema Ensayo usa un identificador propio, por lo que se requiere iniciar sesión nuevamente al cambiar desde la variante anterior.
- El actor de sesión coordina la rotación y protege los cambios con una generación de sesión. Si se cierra durante una renovación, se invalida la aplicación local de su resultado. Si la respuesta de la renovación llega, se intenta revocar el refresh nuevo, porque SimpleJWT ya puso el anterior en lista negra. La UI comunica un fallo al borrar Keychain y permite repetir la limpieza. El access ya emitido puede permanecer vigente hasta expirar.
- Una falla transitoria de red durante la restauración permite reintentar sin escribir los tokens en otro almacenamiento. Si se pierde la respuesta de una rotación completada en el servidor, el siguiente intento puede requerir autenticar otra vez.
- URLSession efímera carece de caché de disco, almacenamiento URLCredential y cookies. Se exige HTTPS y el host y puerto configurados, se acotan las rutas a `/api/` y se bloquean redirecciones. ATS y la validación TLS de Apple se conservan. Los mensajes de interfaz son locales y evitan reproducir cuerpos o encabezados del servidor.
- El cliente mantiene el perfil y los resultados privados en memoria para la sesión visible y los descarta al cerrarla. La política del módulo de evidencias se describe más abajo. Una futura descarga persistente deberá usar protección completa de iOS, exclusión de respaldo y eliminación al cerrar sesión.
- La demostración sintética requiere `--demo` en Ensayo. El workflow comprueba el paquete de Producción con configuración vacía, los permisos esperados para cámara y selector de fotos, sin excepciones ATS y sin archivos de credenciales con nombres o extensiones habituales. El workflow no publica binarios ni el paquete de resultados como artefactos. La comprobación del paquete complementa la revisión de cambios y no equivale a un escaneo de vulnerabilidades o a una certificación.

[Accesibilidad de Keychain](https://developer.apple.com/documentation/security/ksecattraccessiblewhenunlockedthisdeviceonly) · [Auditoría defensiva REST](SEGURIDAD_API_MOVIL.md)

## Fotografías y escrituras operativas

El selector de PhotosUI entrega únicamente la fotografía elegida. La app solicita la cámara cuando se abre desde una actividad. ImageIO carga una miniatura con orientación normalizada, reencodifica JPEG sin copiar EXIF/GPS y valida el máximo de 5 MiB. Las vistas previas, la carga y la descarga se mantienen en memoria. Al cerrar sesión se descarta la navegación privada. La app carece de un flujo que escriba en la galería pública.

Cada fotografía tiene una identidad de carga. Si la conexión se corta, se conserva el mismo UUID, el mismo texto y el mismo archivo hasta confirmar o descartar el intento. El cliente evita guardar dos veces por pulsaciones repetidas. Los compromisos incluyen ETag e If-Match para evitar sobrescribir una versión ajena. Django conserva el control de duplicidad, permisos, rango territorial, trazabilidad, aprobaciones y actualización del indicador.

El paquete de Producción incluye la explicación de uso de cámara. El selector de fotos del sistema mantiene el acceso acotado a la selección. La opción de fotografía sintética se limita a compilaciones de ensayo y se verifica su ausencia en Producción. Los vínculos privados y los enlaces de paginación pasan por HTTPS, origen configurado y ruta esperada. No se añade una base offline, sesión persistente de fotos ni analítica.

La revisión de ENSAYO de los flujos cubre control de acceso, integridad por hash, protección de datos, disponibilidad y trazabilidad como correspondencias académicas con ISO/IEC 27000. La comparación no constituye certificación.
