# Diagnóstico de producción · Etapa 7

Las verificaciones de esta entrega se ejecutaron en laboratorio. El equipo municipal debe repetir las comprobaciones con una copia restaurada. Los bloques siguientes consultan datos y leen archivos; no modifican registros ni imprimen nombres, rutas de adjuntos, contraseñas o teléfonos.

## Formularios y selectores

Se inventariaron los formularios declarados en módulos institucionales, servicios, Oficina de Partes, organizaciones, importación e informes. Se añadieron las vistas con selectores escritos en plantilla y las cuatro variantes de gobernanza. Se compararon los valores de opción y las etiquetas normalizadas dentro del mismo grupo, con un catálogo y registros sintéticos. Los grupos de subatención separan etiquetas que pertenecen a categorías distintas. [Control reproducible](../qa/etapa7_auditoria.py)

El selector del Tubo permanece agrupado por solicitante normalizado, fecha y delegación. Respeta estados abiertos para nuevos vínculos y conserva un vínculo histórico al editar. Asegurar que el padrón de ensayo incluya registros homónimos y conceptos reales anonimizados antes de aprobar la interfaz. [Regla y consulta de duplicados](CORRECCION_SELECTOR_TUBO.md)

## Metas y actividades aprobadas

Se elige primero la meta personal del ítem y trimestre. La meta del cargo del funcionario se usa si falta la personal; una meta de otro período no sustituye a la de ese trimestre. El informe histórico usa los vínculos disponibles en la ficha vigente. El umbral colectivo excluye fichas sin metas del denominador. La auditoría de caso reprodujo meta de cargo de 2 y personal de 4 para una actividad puntuable, con 50 % y 25 % respectivamente. El panel personal, el delegado y las vistas de Coordinación coincidieron en el 25 % al aplicar la meta personal.

Ejecutar en la copia ya migrada. Identificar el período por un ID conocido y guardarlo bajo acceso autorizado. Los recuentos de motivos pueden superponerse.

```bash
cd /var/www/negocio
read -r -p 'ID del período que se va a revisar: ' SGR_PERIODO
export SGR_PERIODO
.venv/bin/python manage.py shell <<'PY'
from collections import Counter
import os
from institucional.models import Funcionario
from servicios.desempeno import metas_vigentes
from servicios.models import Actividad, Periodo
periodo = Periodo.objects.get(pk=int(os.environ["SGR_PERIODO"]))
metas = Counter()
for ficha in Funcionario.objects.filter(activo=True).select_related("cargo").iterator(chunk_size=250):
    vigentes = metas_vigentes(ficha, periodo)
    estado = "sin metas" if not vigentes else "ponderador distinto de 100" if sum(m.ponderador for m in vigentes) != 100 else "metas al 100"
    metas[estado] += 1
motivos = Counter()
aprobadas = sin_puntaje = 0
registros = Actividad.objects.filter(periodo=periodo, estado="validada").select_related("item", "funcionario__cargo").prefetch_related("tareas")
for actividad in registros.iterator(chunk_size=250):
    aprobadas += 1
    if actividad.motivos_sin_puntaje:
        sin_puntaje += 1
        motivos.update(actividad.motivos_sin_puntaje)
print("Metas:", dict(sorted(metas.items())))
print("Aprobadas:", aprobadas, "Aprobadas con motivos:", sin_puntaje)
print("Motivos:", dict(sorted(motivos.items())))
PY
unset SGR_PERIODO
```

Los motivos vigentes incluyen tareas pendientes, solicitante o teléfono ausente, falta de meta, ítem sin puntaje, tasa del Tubo medida por compromisos y cargo Delegado excluido. Una actividad puntuable puede no incrementar el total si el ítem ya alcanzó el tope, el ponderador es cero o la medición de emergencia ya alcanzó su máximo. Revisar también si el panel muestra un período distinto. No modificar las reglas para ajustar un resultado aislado. [Conciliación matemática](CONCILIACION_MATEMATICA_SCRUM_70.md)

## Integridad del almacenamiento de evidencias

En laboratorio se subió una imagen sintética y se cotejó su SHA-256 con el archivo devuelto al delegado autorizado. Se comprobó la denegación para una ficha inactiva y un archivo ausente. La regresión de SCRUM-68/69 cubre acceso cruzado, almacenamiento 0640 y el flujo por perfil. Para una restauración, ejecutar este inventario de lectura y comparar con un manifiesto anterior de confianza. Los archivos faltantes, no canónicos o ilegibles se registran como incidencias; preservar archivos y referencias para aclaración.

```bash
cd /var/www/negocio
.venv/bin/python manage.py shell <<'PY'
from collections import Counter
from hashlib import file_digest
from pathlib import Path
from django.conf import settings
from PIL import Image
from oficina.models import Reconocimiento
from servicios.models import Evidencia

raiz = Path(settings.MEDIA_ROOT).resolve()
fuentes = (
    ("evidencia", Evidencia.objects.values_list("archivo", flat=True)),
    ("respaldo", Reconocimiento.objects.exclude(respaldo="").values_list("respaldo", flat=True)),
)
formatos = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".webp": "WEBP"}
resultado = Counter()
huellas = []
for tipo, campos in fuentes:
    for nombre in campos.iterator(chunk_size=250):
        if not nombre:
            resultado[tipo + ": sin referencia"] += 1
            continue
        ruta = raiz / nombre
        try:
            destino = ruta.resolve()
            if not destino.is_relative_to(raiz) or ruta != destino:
                resultado[tipo + ": ruta no canónica"] += 1
                continue
            if not ruta.exists():
                resultado[tipo + ": archivo ausente"] += 1
                continue
            if not ruta.is_file():
                resultado[tipo + ": entrada no regular"] += 1
                continue
            if tipo == "evidencia":
                with Image.open(ruta) as archivo:
                    if formatos.get(ruta.suffix.lower()) != archivo.format:
                        resultado[tipo + ": extensión y formato distintos"] += 1
                    archivo.verify()
            with ruta.open("rb") as archivo:
                huellas.append((tipo, nombre, file_digest(archivo, "sha256").hexdigest()))
            resultado[tipo + ": legible"] += 1
        except (OSError, ValueError, RuntimeError, Image.DecompressionBombError):
            resultado[tipo + ": ilegible o inválido"] += 1
agregado = __import__("hashlib").sha256(repr(sorted(huellas)).encode()).hexdigest()
print(dict(sorted(resultado.items())))
print("SHA-256 agregado:", agregado)
PY
```

El hash agregado se compara únicamente entre inventarios con el mismo conjunto de referencias. Verificar además el cifrado y los hashes internos del respaldo. La lectura se valida con la cuenta del servicio Gunicorn; `MEDIA_X_ACCEL=false` conserva la entrega autorizada de la configuración ensayada. El inventario no comprueba malware, aptitud de documentos externos ni el estado de la instancia actual.

## Permisos y sesiones

Se revisó el uso de roles y ficha activa, alcance por delegación, manejo de adjuntos privados y cabeceras de respuestas autenticadas. La configuración web usa cookies HttpOnly, SameSite Lax y un plazo de dos horas; Secure, HSTS y la redirección TLS dependen de `HTTPS=True`. La API usa JWT con renovación, rotación y revocación. Confirmar TLS, cierre de sesión, expiración, usuarios desactivados y denegación cruzada en el proxy efectivo antes de habilitar acceso. El historial incluye datos cuya visibilidad ya se documentó. [Revisión de exposición](REVISION_REPOSITORIO.md)

## Rendimiento

Se midieron los paneles principal, de delegado, de Coordinación, municipal y el fragmento de equipo. La prueba agrega 5 y 20 fichas sintéticas con seis actividades aprobadas cada una. Por ruta se registra el número de consultas y la mediana de tres peticiones después de un calentamiento. Se examinó en MariaDB el plan de una lectura de actividades por período, ítem y estado. Los resultados describen la carga local y el perfil de consultas, sin estimar capacidad de EC2.

Los paneles de equipo repiten el cálculo por ficha y su número de consultas crece con la población. Antes del uso municipal, repetir la medición en un entorno de ensayo con volumen y concurrencia representativos, incluyendo los refrescos automáticos y la transferencia de evidencias. Registrar latencia y un umbral aprobado por el operador. [Resultados reproducibles](../evidencias/etapa7/ejecuciones.txt)
