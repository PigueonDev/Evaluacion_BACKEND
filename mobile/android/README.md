# SGR Android

Cliente nativo para Android 8.0 (API 26) o superior. Usa Java 17, vistas Android, Android Keystore y el contrato REST 1.0.0 del SGR. La compilación requiere Android Studio con SDK 35 y JDK 17. Gradle Wrapper fija Gradle 8.11.1 con SHA‑256. Esta rama parte de `56be47dc6e660609a366d5580e681881974211be`.

## Instalar en un teléfono de prueba

1. Descarga **sgr-android-ensayo** desde [la compilación de ensayo](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/runs/48171053620/artifacts/16221503110) o desde una ejecución reciente de [GitHub Actions](https://github.com/PigueonDev/Evaluacion_BACKEND/actions/workflows/sgr-android.yml). Descomprime y abre `app-debug.apk`. Android puede pedir permiso para instalar desde esa aplicación. También puedes usar ADB desde un equipo autorizado:

   ```bash
   adb devices
   adb install -r app-debug.apk
   ```

2. Abre **SGR La Serena**. Puedes abrir **Demostración sin conexión** para comprobar la navegación con datos sintéticos, o ingresar el origen HTTPS de un servidor de ensayo compatible y una cuenta de prueba. Ingresa solo el origen, por ejemplo `https://sgr-ensayo.example.invalid`. El dominio de ejemplo se debe reemplazar por el servidor autorizado.
3. En el ensayo con servidor, registra un compromiso desde **Tubo** y, desde su detalle, registra la actividad vinculada. Marca la tarea, adjunta una fotografía y vuelve a abrirla. Entra como delegado para revisar evidencia y actividad. Actualiza el panel del funcionario y comprueba que el puntaje oficial solo cambia al aprobar la actividad puntuable. Comprueba con otra delegación que el acceso a la foto esté restringido.

El APK de ensayo está firmado para depuración. Para una entrega institucional se requiere firma de distribución, un servidor HTTPS autorizado y aceptación del recorrido en Android físico. En EC2 se aloja Django y su API. El APK se instala en Android.

## Compilar y probar

Desde la raíz del repositorio:

```bash
cd mobile/android
./gradlew :app:assembleDebug :app:assembleRelease :app:lintDebug
./gradlew :app:connectedDebugAndroidTest
```

En Windows, ejecuta `gradlew.bat` con los mismos argumentos. En Android Studio abre `mobile/android`, selecciona un emulador o un teléfono con depuración USB y ejecuta **app**. El flujo de CI usa un emulador x86_64 API 30 con aceleración. El APK de ensayo local queda en `app/build/outputs/apk/debug/app-debug.apk`.

## Funcionalidad y alcance

- Acceso, restauración, rotación y cierre JWT, perfil, panel oficial por período y avisos. Los 85 % de ponderadores PYG se muestran según el servidor.
- Listado y alta de compromisos, búsqueda por código o solicitante, detalle, historial e ingreso de una actividad asociada.
- Listado y alta de actividades, catálogo de ítems vigente, tareas y motivos de exclusión de puntaje cuando el servidor los retorna.
- Cámara del sistema, selector de archivos Android, previsualización, normalización de orientación, recodificación JPEG y carga privada por actividad. La descarga requiere JWT.
- Bandejas de revisión y decisiones declaradas por la API. El backend autoriza cada operación y mantiene las reglas municipales.
- La edición y reasignación de compromisos, la corrección de actividades, el reenvío de evidencias y la administración municipal siguen disponibles en el portal. Son pendientes de paridad en Android. Esta versión permite registrar una tarea desde el formulario móvil y consultar todas las tareas existentes.

## Seguridad y datos

La app usa TLS del sistema, rechaza redirecciones y valida origen, puerto y ruta para recursos protegidos. Guarda ambos JWT cifrados mediante AES-GCM y Android Keystore, en un único registro asociado al origen. El cierre intenta revocar el refresh después de borrar las credenciales locales. Un access emitido puede seguir vigente hasta expirar.

La captura temporal de cámara reside en una carpeta de caché privada compartida con la cámara mediante un permiso puntual. La app la elimina al volver o reiniciar. La previsualización, descarga y subida se mantienen en memoria. Al recodificar JPEG, se descartan EXIF y GPS. Si falla una carga, el reintento con el mismo texto y foto mantiene el UUID mientras el formulario esté abierto. Si se interrumpe el alta de una actividad o compromiso, revisa su lista antes de repetir el alta. Solo la carga de foto tiene una clave de idempotencia en esta versión. El cliente limita las fotografías a 5 MiB y la lectura de la selección de origen a 32 MiB.

La protección de pantallas privadas bloquea capturas del sistema. El modo demostración de la variante de depuración las permite con datos sintéticos. Los tests usan cuentas y JWT ficticios. El backend y sus migraciones se conservan.

[API móvil](../../docs/INTEGRACION_CLIENTES_MOVILES.md) · [Contrato OpenAPI](../../docs/openapi/sgr-api.yaml) · [Auditoría SGR](../../AUDITORIA_SGR.md)
