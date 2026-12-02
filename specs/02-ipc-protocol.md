# IPC v1

The HTTP API uses UTF-8 JSON and WebSocket events. Its private socket is at `$XDG_RUNTIME_DIR/visiondeck/control.sock`. The server validates request sizes and bodies and returns an object such as `{"error":"message"}` for application errors. Clients read the initial state before making changes. Socket permissions limit access to the user. A separate IPv4 listener on `127.0.0.1:17865` serves only the RetroArch integration.

| Method and path | Input | Success |
|---|---|---|
| GET /v1/state | — | `key`, `auto`, effective `profile`, `default_visual`, `library`, `carousel`, `active_saved`, `visual_revision`, `visual_backend`, and `visual_error` |
| PUT /v1/context | `{"key":"auto"}`, or a key like `global`, `steam-123`, or `exe-name` | Effective state |
| PATCH /v1/profile | `{"key":"steam-123","patch":{"reader":{"interval_ms":750}}}` | State, provided the key is still active. An optional `revision` rejects stale visual edits. |
| POST /v1/save-profile | `{"key":"steam-123","name":"Night scenes"}` | State and `saved_id`. Omit the name for an automatically numbered profile. |
| POST /v1/load-profile | `{"key":"steam-123","id":"…"}` | State after copying the library entry into the game default |
| POST /v1/carousel | `{"key":"steam-123","id":"…","included":true}` | State after updating game membership |
| POST /v1/cycle-profile | `{"key":"steam-123","direction":-1}` | State after moving one slot. Direction is `-1` or `1`. |
| POST /v1/read | `{}` or `{"full":true}` | Text and read status |
| POST /v1/speak | `{"text":"Pause"}` | `queued` |
| POST /v1/cancel | `{}` | `cancelled` |
| GET /v1/health | — | Capabilities, backends, and last error |
| GET /v1/events | WebSocket upgrade | Initial state and change events with a `type` property |
| GET /v1/magnifier | WebSocket upgrade, then `{"key":"steam-123","zoom":1.5,"x":0.5,"y":0.5}` | `{ "zoom": 1.5 }` or `{"error":"message"}` |
| GET /v1/region-preview | WebSocket upgrade, then `{"key":"steam-123","revision":1,"region":{"x":0.1,"y":0.2,"width":0.6,"height":0.5}}` | `{"preview":true}` or `{"error":"message"}` |
| GET /v1/panel/speech | WebSocket upgrade, then `{"text":"Regional filters. Add filter."}` | `{"status":"queued"}` or `{"error":"message"}` |
| POST /retroarch | Base64 PNG or BMP in the `image` field | `{"text":"..."}` and local speech |

Status 400 indicates invalid input, 409 a stale context, 503 an unavailable device or engine, and 413 an oversized request. A profile update can change individual coordinates. If a client receives 409, it should read the current state again. Manual speech accepts up to 4,000 characters. Images stay on the device.

The magnifier message contains the active profile key, a zoom from 1 to 6, and a normalized view center. The service clamps the sampled rectangle to the frame. Zoom can start with or without profile filters enabled. The connection owns the view until it sends 1×, disconnects, times out after three seconds of inactivity, or loses the active game. While zoomed, send the current view periodically.

The preview connection owns the temporary selection until it disconnects, times out after three seconds, or loses the active game or visual revision. The client sends the current rectangle periodically. To commit the filter, send the revised `visual.filters` list with the same revision via `PATCH /v1/profile`. State returns the library's IDs and names. A null `active_saved` represents the game default.

The panel speech connection pauses game capture while open. It speaks English panel labels at the profile's voice rate. The daemon resumes game reading when the panel disconnects.

The original `presets` state field and `POST /v1/preset` remain available to clients built against the earlier v1 contract.

`visual_backend` identifies `vkbasalt`, `gamescope`, or `unavailable` for the focused game. State and health return a renderer diagnostic in `visual_error` when one is available.
