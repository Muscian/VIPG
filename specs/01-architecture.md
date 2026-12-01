# Architecture and contracts v1

Core depends on the standard library and Pydantic. Ports depends on Core. Adapters and the runtime depend on Ports and Core. The daemon selects concrete implementations at its composition root, and user interfaces connect over IPC. Core is independent of Linux, Steam, HTTP, model runtimes, and hardware.

| Port | Contract |
|---|---|
| IVisualPipelineAdapter | `apply(VisualFilterConfig, fullscreen=…, selection=…)` applies filters and the temporary zoom or rectangle preview |
| IScreenCaptureAdapter | `capture(ScreenRegion)` returns a cropped PIL RGB image. `close()` releases the stream. |
| IOCREngineAdapter | `recognize(image)` returns lines in reading order |
| ITTSEngineAdapter | `speak(text, config, manual)` queues speech. `cancel()` and `close()` interrupt synthesis and playback. |
| IControlUIAdapter | `request(method, path, data)` sends a control operation |
| IGameContextAdapter | `current()` returns `steam-ID`, `exe-name`, or `global`. `hotkey()` detects a new shortcut press. |

`AccessibilityProfile` contains `visual` and `reader`. `ScreenRegion` uses normalized `x`, `y`, `width`, and `height` values relative to the upper-left corner. It requires a rectangle with positive area within the screen. `VisualFilterConfig` contains the master checkbox, an ordered list of regional filters, the existing global color controls and zones, and a magnifier. `ScreenReaderConfig` contains the region of interest, continuous mode, interval, language, and speech rate. The additive regional filter field uses schema version 1. The JSON schemas in this directory can be checked against the models.

The effective profile merges factory defaults, `global.json`, and the game's override in that order. Objects merge by key and lists replace inherited lists in full. Each file stores only explicit changes and `schema_version`. Profile IDs determine the paths. A single writer serializes updates, validates the affected profiles, and atomically replaces complete files. Core publishes change events after saving. Consumers that fall behind can fetch the current state.

Named visual snapshots live under `profiles/library`. Per-game carousel membership lives under `profiles/carousels`. The active carousel slot lives in memory. The game default and reader settings continue to use the existing profile files. [Regional profiles](06-regional-profiles.md)

The daemon tracks the automatic or explicit profile selection and coordinates the visual pipeline, capture, OCR, deduplication, and speech. A manual read cancels existing speech. Changing context discards stale reads. Expensive adapters initialize on demand.

The installed user service starts the Gaming Mode panel and follows the active Steam game through Gamescope. The panel, Decky and the CLI edit the game defaults through IPC. Full-screen zoom and rectangle selection use separate temporary connections. The daemon restores the active view when a connection ends or the game changes. Panning and previewing a rectangle update live shader parameters without writing a profile.

The controller panel claims input while navigating and uses its own narration connection. The daemon pauses game capture while the connection is open, including during rectangle selection. The connection uses the selected voice rate and English panel labels.
