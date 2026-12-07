# Diagramas del SGR

El repositorio incluye las [rutas principales](../laserena/urls.py), la [configuración de referencia de Nginx](../deploy/nginx.conf) y la [unidad Gunicorn](../deploy/laserena.service).

## Arquitectura

```mermaid
flowchart LR
  P[Navegador del personal] -->|Sesión web y CSRF| N[Nginx]
  I[Cliente API] -->|JWT en rutas operativas| N
  N -->|Proxy inverso| G[Gunicorn]
  N -->|Archivos públicos| S[staticfiles]
  G --> D[Django 5.2]
  D --> R[Grupo municipal, cargo, propiedad y territorio]
  D --> TI[Subconsulta de acceso técnico]
  R --> F[Actividad, Oficina y organizaciones]
  F --> M[Motor de desempeño]
  M --> X[Paneles e informes Excel y PDF]
  F --> B[(MariaDB)]
  M --> B
  R -->|Descarga autorizada| E[(media privado)]
```

Swagger y ReDoc publican la descripción de la API. Django comprueba sesión y autorización antes de servir evidencias con `MEDIA_X_ACCEL=false`.

## Entidad-relación

La vista expone relaciones operativas principales. Incluye el responsable de la meta, actividades y asignaciones de oficina. La relación de la meta con cargo o funcionario es exclusiva.

```mermaid
erDiagram
  USUARIO o|--o| FUNCIONARIO : tiene_ficha
  TERRITORIO ||--o{ DELEGACION : ubica
  TERRITORIO ||--o{ ORGANIZACION : ubica
  TERRITORIO ||--o{ COMPROMISO : ubica
  DELEGACION ||--o{ FUNCIONARIO : agrupa
  DELEGACION ||--o{ COMPROMISO : gestiona
  DELEGACION ||--o{ CASO : registra
  FUNCIONARIO o|--o{ CASO : tiene_titularidad
  CASO ||--o{ GESTION : contiene
  DELEGACION ||--o{ CARTA : tramita
  DELEGACION ||--o{ BENEFICIO : entrega
  CARGO ||--o{ FUNCIONARIO : asigna
  CARGO o|--o{ META : define
  FUNCIONARIO o|--o{ META : personaliza
  PERIODO ||--o{ META : agrupa
  ITEM_MEDICION ||--o{ META : cuantifica
  META ||--o{ VERSION_META : conserva_objetivo_y_ponderador
  PERIODO ||--o{ DIA_NO_COMPUTABLE : excluye
  FUNCIONARIO ||--o{ ACTIVIDAD : ejecuta
  ITEM_MEDICION ||--o{ ACTIVIDAD : clasifica
  PERIODO ||--o{ ACTIVIDAD : contiene
  ACTIVIDAD ||--o{ TAREA : desglosa
  ACTIVIDAD ||--o{ EVIDENCIA : respalda
  TAREA o|--o{ EVIDENCIA : acredita
  EVIDENCIA ||--o{ VALIDACION : recibe
  FUNCIONARIO ||--o{ COMPROMISO : responde
  COMPROMISO ||--o{ HISTORIAL_COMPROMISO : registra_estados_y_reasignaciones
  FUNCIONARIO ||--o{ AUSENCIA : registra
  PERIODO ||--o{ AUSENCIA : agrupa
  AUSENCIA ||--o{ AJUSTE_META : genera
  META ||--o{ AJUSTE_META : recibe
  FUNCIONARIO ||--o{ RECONOCIMIENTO : recibe
  PERIODO ||--o{ RECONOCIMIENTO : agrupa
  ORGANIZACION ||--o{ INTEGRANTE : identifica
  INTEGRANTE ||--o{ MEMBRESIA : acredita
  ORGANIZACION ||--o{ DIRECTIVA : documenta
  DIRECTIVA ||--o{ NOMBRAMIENTO : incluye
  MEMBRESIA ||--o{ NOMBRAMIENTO : habilita
  CARGO_DIRECTIVO ||--o{ NOMBRAMIENTO : clasifica
```

## Casos de uso por perfil

```mermaid
flowchart LR
  F[Funcionario] --> FA[Registrar actividad y adjuntar evidencia]
  F --> IP[Consultar avance e informes propios]
  D[Delegado] --> DE[Revisar evidencia]
  D --> DA[Aprobar o rechazar actividad]
  D --> DO[Gestionar ausencias y reconocimientos]
  D --> ID[Consultar informes de su delegación]
  D --> RE[Reasignar compromisos abiertos de su delegación]
  PY[Planificación y Gestión] --> FA
  PY --> ID
  T[Cuenta TI] --> AT[Acceso técnico protegido]
  C[Coordinación de Delegaciones] --> CM[Administrar cuentas, metas y períodos]
  C --> IC[Consultar informes municipales y cierre]
  C --> SA[Revisar salud y auditoría]
  DA --> P[Desempeño oficial si la actividad es puntuable]
  DO --> P
```

## Despliegue existente

```mermaid
flowchart TB
  U[Personal autorizado] -->|HTTPS 443| N[Nginx en Amazon Linux 2023]
  O[Operador autorizado] -->|SSH restringido| EC[EC2]
  subgraph EC[EC2 La Serena]
    N -->|Alias público| ST[/staticfiles/]
    N -->|127.0.0.1:8000| S[systemd laserena y Gunicorn]
    S --> D[Django en /var/www/negocio]
    D -->|Cuenta de aplicación| DB[(MariaDB)]
    D -->|Cuenta ec2-user| A[(media privado)]
    D --> V[.env privado]
    B[Respaldo coordinado] --> DB
    B --> A
    B --> V
  end
  B -->|Paquete cifrado| R[(Repositorio privado de respaldos)]
```

MariaDB puede residir fuera de la instancia si la configuración existente lo requiere. El acceso al puerto de base queda limitado a los orígenes autorizados. [Procedimiento EC2](DESPLIEGUE_EC2.md)
