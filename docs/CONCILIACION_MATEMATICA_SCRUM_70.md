# Conciliación matemática del SGR · SCRUM-70

**Fecha:** 7 de diciembre de 2026.
**Fuente:** seis referencias comunicadas tras la inspección directa de la planilla municipal. El libro no se incorporó al repositorio. Se contrastan las observaciones recibidas con el motor vigente y con casos sintéticos calculados independientemente.

| Celda | Observación informada | Criterio del SGR y resultado |
| --- | --- | --- |
| `PLAN y CON!D3:D6` | Pesos de 15 %, 30 %, 5 % y 35 %. Suman 85 %. | Se conservan RSE 15, SPU 30, EME 5 y TUB 35, según el catálogo. El 15 % restante queda pendiente de aclaración. Coordinación ve el aviso y el Excel conserva el 85 %. |
| `PLAN y CON!G6` | Valor fijo 125 %. | Tubo con 100 % de compromisos realizados y meta de 80 % da 125 % bruto. El SGR reconoce 120 %, o un tope de período inferior. Con peso 35 %, el aporte es 42 puntos. |
| `PLAN y CON!D11` | Penalización de reclamos de −30 %. | El SGR resta el valor configurado por cada reclamo vigente. Con gestión 92, bono 30 y un reclamo, el total es 102 con los 20 puntos predeterminados y 92 al ensayar 30. Falta ratificar el alcance de la celda. |
| `RESUMEN!G14` | Referencia duplicada a `SEMAFORO!M14`. | El SGR calcula cada fila por funcionario y período. Planificación obtiene 92 y Apoyo 77. El promedio es 84,50 %. Una ficha sin metas queda fuera del denominador. |
| `SEMAFORO!M8` | Referencia al subtotal de gestión `COOR DISERCO!I12`. | Conteo 15, Tubo 18 y emergencia 5 dan subtotal 38 en el caso DISERCO. Un reclamo de 20 deja cumplimiento oficial 18. El semáforo individual usa el total oficial. |
| `AP ADM.!I8` | Excluye el ponderado de emergencias de la fila 7. | Apoyo obtiene 77 en el vector sintético: 72 de conteo más 5 de emergencia. El cálculo incluye todos los ítems elegibles con meta. |

## Reglas verificadas

- **Conteo.** Las actividades deben estar aprobadas y cumplir los requisitos de puntuación. Para 18 sobre una meta de 10, el porcentaje bruto es 180 %, el oficial queda en 120 % y un tope configurado de 110 % se respeta.
- **Tubo.** El denominador usa compromisos activos con vencimiento dentro del período. Tres de cuatro y una meta de 80 % producen 93,75 %. Uno de tres da avance 33,33 % y cumplimiento 41,6625 % antes de presentar.
- **Emergencia.** Sin atención y objetivo 1, da cero. Una o más atenciones elegibles dan 100 % salvo tope inferior. Sin atención y con objetivo 0,75, la regla vigente reconoce 25 %. Esta última política queda indicada para ratificación municipal.
- **Ausencias.** Una ausencia de un día entre cuatro computables aplica factor 3/4. El Tubo baja de 80 a 60 y la emergencia de 1 a 0,75. La anulación restituye la base. El ajuste de metas conserva el redondeo a centésimas con mitad hacia arriba.
- **Reconocimientos.** Cuatro felicitaciones con respaldo y una sin respaldo generan tres bonificaciones de 10 con los parámetros predeterminados. Los reclamos vigentes se descuentan dentro del piso cero y el máximo configurable del período.
- **Colectivo.** La meta personal sustituye la del cargo para el mismo ítem y trimestre. El colectivo promedia los resultados oficiales de las fichas con metas. El mínimo colectivo y el semáforo son indicadores distintos. Los límites rojo, naranjo y verde se evalúan con el avance de días hábiles.
- **Precisión.** Los cálculos y umbrales usan decimales. La tasa base del Tubo se lleva a dos decimales con empate al par, criterio de redondeo de Python ya utilizado para la tasa. Los paneles y las exportaciones presentan los resultados oficiales a dos decimales. El semáforo se determina antes del redondeo de presentación.
- **Alertas.** Coordinación ve los códigos de ítems esperados ausentes según el catálogo, fichas sin metas y sumas de ponderadores distintas de 100 %. El aviso es informativo.

## Seguridad y alcance de la verificación

Se revisaron los controles de rol y alcance en paneles e informes, exportaciones web y API, altas territoriales, revisiones y adjuntos. Se corrigió la apertura de alcance que podía ocurrir cuando faltaba una ficha activa. Las pruebas cubren denegación de altas web y API, filtros cruzados, CSRF y el flujo privado de evidencias. El catálogo municipal de organizaciones conserva su alcance vigente. Los informes históricos se reconstruyen con la adscripción de la ficha vigente; queda pendiente una fuente de historial de traslados para atribuir resultados a la delegación anterior.

Chromium descargó y abrió el Excel en laboratorio y se comprobó el contenido del PDF con extracción de texto. El incidente del gestor de descargas de la EC2 queda fuera de esa verificación local.

[Resultados y capturas](../evidencias/scrum-70/README.md)
