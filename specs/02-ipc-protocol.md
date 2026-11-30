# IPC v1

API HTTP con JSON UTF-8 y eventos WebSocket. Socket privado en $XDG_RUNTIME_DIR/visiondeck/control.sock. El servidor valida tamaños y cuerpos y responde con {"error":"mensaje"} ante errores de aplicación. Una UI lee el estado inicial antes de editar. El socket de usuario delimita el acceso. Un segundo listener IPv4 en 127.0.0.1:17865 expone exclusivamente el servicio de RetroArch.

| Método y ruta | Entrada | Éxito |
|---|---|---|
| GET /v1/state | — | key, auto, profile efectivo, presets |
| PUT /v1/context | {"key":"auto"} o global, steam-123, exe-nombre | estado efectivo |
| PATCH /v1/profile | {"key":"steam-123","patch":{"reader":{"interval_ms":750}}} | estado; requiere que key siga activa |
| POST /v1/preset | {"key":"global","name":"contrast"} | estado; contrast, magnifier, edges, color |
| POST /v1/read | {} o {"full":true} | text y estado de lectura |
| POST /v1/speak | {"text":"Pausa"} | queued |
| POST /v1/cancel | {} | cancelled |
| GET /v1/health | — | capacidades, backend y último error |
| GET /v1/events | upgrade WebSocket | estado inicial y avisos de cambios con propiedad type |
| POST /retroarch | imagen base64 PNG/BMP en campo image | {"text":"..."} y narración local |

400 indica entrada inválida, 409 contexto obsoleto, 503 dispositivo o motor no disponible, 413 petición demasiado grande. Un cambio de perfil admite cambios parciales de coordenadas. Un cliente que recibe 409 debe volver a leer el estado. La voz manual acepta como máximo 4000 caracteres. No hay transporte de imágenes a Internet.
