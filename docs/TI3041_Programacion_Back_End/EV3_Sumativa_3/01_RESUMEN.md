# Evaluación Sumativa 3 — Resumen

**Materia:** Programación Back End (TI3041)  
**Evaluación:** Sumativa N.° 3  
**Proyecto:** SGR con roles, CRUD y transacciones  
**Integrantes:** Cristhopher Rubio y Rodrigo Maximiliano Álvarez Montero

El código de esta evaluación vive en las ramas `cursor/eva-sumativa-3-backend` y posteriores. Este documento resume el alcance para la entrega académica.

## Objetivo

Pasar del MVP de EV2 (Django Admin + un único perfil staff) a un sistema con **perfiles**, **mantenedores propios** y **transacciones atómicas**, sin usar Django Admin en la operación diaria.

## Alcance

- Autenticación: login, logout, bloqueo tras 5 intentos y vistas protegidas.
- Grupos Django: `Administrador` (coordinación), `Supervisor` (delegado) y `Administrativo` (funcionario).
- Dashboard por perfil en `/panel/`.
- Mantenedores CRUD (grupo de 2 integrantes): usuarios y grupos, organizaciones comunitarias, cartas de Oficina de Partes y beneficios para niños (RUT chileno, módulo 11).
- Transacción **Registrar actividad** (`transaction.atomic`): actividad + tareas + auditoría. Tope 120 %, máximo 7 actividades por día, ingreso en los 5 días hábiles de la semana.
- Transacción **Registrar ausencia**: ajuste proporcional de metas y registro del semáforo; se puede anular.
- Recuperación de contraseña por correo con token de un solo uso (SMTP Gmail o respaldo a archivo).
- Importación de la base JJVV (2.709 organizaciones) en estado sin verificar.

## Cuentas demo (clave `Serena-demo-2026`)

`admin.demo` (Administrador), `delegado.demo` y `consulta.demo` (Supervisor), `funcionario.demo` (Administrativo).

## Documento complementario

- [`02_EVIDENCIAS_IA.md`](02_EVIDENCIAS_IA.md)
