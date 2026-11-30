# SteamOS isolation and performance

VisionDeck installs within the user's home directory, usually `/home/deck`. Configuration lives in `~/.config`, the app and models live in `~/.local/share`, and systemd runs the service as the user. The socket and temporary runtime files live in the user's runtime directory. The installer leaves `/usr` and the SteamOS read-only setting alone. Uninstallation preserves profiles and independent Decky installations.

The Vulkan layer is enabled per game and must match the process architecture. Steam Input can map F8 to a rear button. Gamescope provides the AppID through Xwayland and exposes a PipeWire video node when the session supports it. You can also specify a node directly. Desktop Mode supports grim or X11 capture. The health endpoint and panel report errors.

The reader reuses the OCR engine with limited parallelism. A single continuous loop keeps OCR jobs from overlapping. VisionDeck saves parameters and profiles and keeps images and recognized text in memory. The Vulkan layer avoids file I/O per pixel. Measure latency and battery impact on hardware with automatic reading enabled and disabled before committing to a performance budget. Check the game's anti-cheat requirements before enabling the Vulkan layer.

The distribution specification covers the graphical installer, Decky package, and acceptance tests. [Distribution specification](05-distribution.md)
