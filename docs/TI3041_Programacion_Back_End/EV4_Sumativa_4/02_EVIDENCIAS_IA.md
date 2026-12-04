# Evidencias de IA — Evaluación Sumativa 4

**Materia:** Programación Back End (TI3041)  
**Evaluación:** Sumativa N.° 4  
**Herramienta:** Cursor (modelo Claude). Se pidió revisar la API como auditor de seguridad (OWASP API Security Top 10). Cada recomendación quedó con una prueba automática en `api/tests.py`.

| # | Prompt (resumen) | Recomendación | Aplicación | Prueba |
|---|---|---|---|---|
| 1 | ¿Qué endpoints quedan públicos? | Negar por defecto | `IsAuthenticated`; solo token, schema y Swagger son públicos | `test_endpoints_protegidos_exigen_token` |
| 2 | Configurar SimpleJWT | Access corto, refresh con rotación y lista negra | 15 min / 8 h, `ROTATE_REFRESH_TOKENS`, `token_blacklist` | `test_refresh_rota_y_el_anterior_queda_en_lista_negra` |
| 3 | ¿Qué va dentro del token? | No incluir correo, RUT ni datos personales | El token solo agrega `perfil` | `test_token_valido_entrega_access_refresh_y_perfil` |
| 4 | Evitar fuerza bruta en `/api/token/` | Límite por IP en Django y Nginx | 10 intentos por minuto | `test_limita_los_intentos_de_obtener_token` |
| 5 | Proteger datos sensibles por perfil | Serializers diferenciados; nunca serializar la contraseña | Serializers Admin / Usuario; Excel y PDF quitan las mismas columnas | `test_perfil_usuario_solo_ve_campos_publicos_de_su_delegacion` |
| 6 | Evitar IDOR (cambiar el ID) | Filtrar por ámbito y responder 404 | `_obtener()` busca dentro del ámbito | `test_administrativo_no_modifica_actividades_ajenas` |
| 7 | Permisos por operación HTTP | Mapear GET/POST/PUT/DELETE a permisos Django | `permiso_modelo()` | `test_perfil_usuario_no_crea_ni_modifica` |
