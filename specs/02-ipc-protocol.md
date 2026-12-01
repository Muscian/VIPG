# IPC v1

The HTTP API uses UTF-8 JSON and WebSocket events. Its private socket is at `$XDG_RUNTIME_DIR/visiondeck/control.sock`. The server validates request sizes and bodies and returns an object such as `{"error":"message"}` for application errors. Clients read the initial state before making changes. Socket permissions limit access to the user. A separate IPv4 listener on `127.0.0.1:17865` serves only the RetroArch integration.

| Method and path | Input | Success |
|---|---|---|
| GET /v1/state | — | `key`, `auto`, effective `profile`, and `presets` |
| PUT /v1/context | `{"key":"auto"}`, or a key like `global`, `steam-123`, or `exe-name` | Effective state |
| PATCH /v1/profile | `{"key":"steam-123","patch":{"reader":{"interval_ms":750}}}` | State, provided the key is still active |
| POST /v1/preset | `{"key":"global","name":"contrast"}` | State. Available presets are `contrast`, `magnifier`, `edges`, and `color`. |
| POST /v1/read | `{}` or `{"full":true}` | Text and read status |
| POST /v1/speak | `{"text":"Pause"}` | `queued` |
| POST /v1/cancel | `{}` | `cancelled` |
| GET /v1/health | — | Capabilities, backends, and last error |
| GET /v1/events | WebSocket upgrade | Initial state and change events with a `type` property |
| GET /v1/magnifier | WebSocket upgrade, then `{"key":"steam-123","zoom":1.5,"x":0.5,"y":0.5}` | `{ "zoom": 1.5 }` or `{"error":"message"}` |
| GET /v1/panel/speech | WebSocket upgrade, then `{"text":"Visual presets. High contrast."}` | `{"status":"queued"}` or `{"error":"message"}` |
| POST /retroarch | Base64 PNG or BMP in the `image` field | `{"text":"..."}` and local speech |

Status 400 indicates invalid input, 409 a stale context, 503 an unavailable device or engine, and 413 an oversized request. A profile update can change individual coordinates. If a client receives 409, it should read the current state again. Manual speech accepts up to 4,000 characters. Images stay on the device.

The magnifier message contains the active profile key, a zoom from 1 to 6, and a normalized view center. The service clamps the sampled rectangle to the frame. Visual filters must be enabled. The connection owns the full-screen view until it sends 1×, disconnects, times out after three seconds of inactivity, or loses the active profile. While zoomed, send the current view periodically. Profile changes continue to use `PATCH /v1/profile`.

The panel speech connection pauses game screen capture while the panel is open. Each message replaces current speech and uses the English voice with the active profile's speech rate. Closing the connection stops panel speech and resumes game reading with the profile's language and settings.
