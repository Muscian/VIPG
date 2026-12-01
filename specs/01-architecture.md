# Architecture and contracts v1

Core depends on the standard library and Pydantic. Ports depends on Core. Adapters and the runtime depend on Ports and Core. The daemon selects concrete implementations at its composition root, and user interfaces connect over IPC. Core is independent of Linux, Steam, HTTP, model runtimes, and hardware.

| Port | Contract |
|---|---|
| IVisualPipelineAdapter | `apply(VisualFilterConfig, fullscreen=…)` applies the visual configuration and any temporary full-screen view |
| IScreenCaptureAdapter | `capture(ScreenRegion)` returns a cropped PIL RGB image. `close()` releases the stream. |
| IOCREngineAdapter | `recognize(image)` returns lines in reading order |
| ITTSEngineAdapter | `speak(text, config, manual)` queues speech. `cancel()` and `close()` interrupt synthesis and playback. |
| IControlUIAdapter | `request(method, path, data)` sends a control operation |
| IGameContextAdapter | `current()` returns `steam-ID`, `exe-name`, or `global`. `hotkey()` detects a new shortcut press. |

`AccessibilityProfile` contains `visual` and `reader`. `ScreenRegion` uses normalized `x`, `y`, `width`, and `height` values relative to the upper-left corner. It requires a rectangle with positive area within the screen. `VisualFilterConfig` contains the main switch, contrast, saturation, edge enhancement, inversion, color correction, up to three zones, and a magnifier. `ScreenReaderConfig` contains the region of interest, continuous mode, interval, language, and speech rate. The initial schema version is 1. The JSON schemas in this directory can be checked against the models.

The effective profile merges factory defaults, `global.json`, and the game's override in that order. Objects merge by key and lists replace inherited lists in full. Each file stores only explicit changes and `schema_version`. Profile IDs determine the paths. A single writer serializes updates, validates the affected profiles, and atomically replaces complete files. Core publishes change events after saving. Consumers that fall behind can fetch the current state.

The daemon tracks the automatic or explicit profile selection and coordinates the visual pipeline, capture, OCR, deduplication, and speech. A manual read cancels existing speech. Changing context discards stale reads. Expensive adapters initialize on demand.

The installed user service starts the Gaming Mode panel and follows the active Steam game through Gamescope. The panel edits the active profile through IPC just like Decky and the CLI. It sends focus announcements through a speech connection and pauses game capture until the panel closes. Its full-screen zoom state is temporary and travels over a separate IPC connection. The daemon restores the profile's visual settings when that connection ends or the profile changes. Panning replaces the live shader parameters without writing a profile.
