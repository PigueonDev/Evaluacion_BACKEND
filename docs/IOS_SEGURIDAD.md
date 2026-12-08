# Seguridad y privacidad del cliente iOS

Keychain guarda la pareja access y refresh en un solo registro asociado al origen mediante kSecAttrAccessibleWhenUnlockedThisDeviceOnly. URLSession efímera prescinde de caché, cookies y almacenamiento URLCredential. Solo se admiten HTTPS, el host y el puerto configurados y rutas bajo /api/. Se rechazan redirecciones, incluso entre rutas del mismo origen. ATS y la verificación TLS se mantienen activas. Los mensajes de error de interfaz son locales.

Al cerrar sesión se elimina la información privada en memoria y se intenta revocar el refresh. Un access ya emitido puede permanecer válido hasta su vencimiento, como indica el contrato. Ante una caída de red durante la rotación se conserva la sesión para un reintento explícito si el servidor aún acepta el refresh original. El actor evita que una renovación en curso reinstale una sesión cerrada.

En esta etapa las fotografías quedan pendientes. No se solicitan permisos de cámara o galería ni se escriben fotografías o respuestas privadas al disco. La configuración del servidor se entrega por entorno y el modo sintético de pruebas solo existe en compilaciones debug.

[Accesibilidad de Keychain, documentación de Apple](https://developer.apple.com/documentation/security/ksecattraccessiblewhenunlockedthisdeviceonly)
