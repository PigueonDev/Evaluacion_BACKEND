# Evidencias de IA — Evaluación Sumativa 3

**Materia:** Programación Back End (TI3041)  
**Evaluación:** Sumativa N.° 3  
**Herramienta:** Cursor (modelo Claude), usado como asistente. Las decisiones de negocio las tomó el estudiante.

| # | Prompt (resumen) | Respuesta de la IA | Cómo se aplicó |
|---|---|---|---|
| 1 | Analizar la pauta de la Eva 3 y los requerimientos del cliente (matriz, base JJVV, descriptor) | Tabla RF-039 a RF-058, preguntas abiertas y plan por rúbrica | El estudiante definió 3 grupos, consulta → Supervisor, tope 120 %, 7 por día, cierre semanal e importar 2.709 organizaciones |
| 2 | Migrar el campo `rol` a Grupos de Django | Migraciones `0006` y `0007`, decoradores por grupo, `post_migrate` | Se revisó el mapeo y se ejecutó `migrate` |
| 3 | Recuperación de contraseña por correo con token | Vistas de Django, plantillas Bootstrap, SMTP y backend de archivo | Flujo completo probado; tokens reutilizados o alterados rechazados |
| 4 | Transacción Registrar actividad con tareas, aprobación, 7 por día y cierre semanal | `servicios/transacciones.py` con `transaction.atomic` y pruebas | El estudiante validó sábados, semana anterior y anuladas |
| 5 | Comando para importar la base JJVV sin verificar | `importar_jjvv` idempotente con informe de calidad | 2.709 filas; el informe detectó domicilios, territorios y socios incompletos |
| 6 | Grupo de 2 integrantes: cartas, beneficios y registrar ausencia | App `oficina`, validador de RUT, transacción de ausencias | Fórmula de ajuste proporcional revisada por el equipo |
| 7 | Restaurar recuperación de contraseña con Gmail SMTP real | `EMAIL_*` en `.env`, HTML/texto, errores SMTP sin caída | Contraseña de aplicación de Gmail y envío real desde EC2 |

Antes de cada commit: `python manage.py check` y `python manage.py test`.
