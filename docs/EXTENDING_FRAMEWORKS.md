# Add an adapter

Core owns the profile and its rules. The runtime uses the protocols defined by `visiondeck_ports`. The `compose()` function in `apps/daemon/server.py` selects the implementations. Other deployments can create a Runtime with the same interfaces.

## Use Tesseract for OCR

Create a package in `adapters/ocr-tesseract` and register its import name in `tool.setuptools.package-dir` and `packages`. This adapter uses the Tesseract executable with the Spanish and English language packages installed.

```python
import io
import subprocess
from PIL import Image

class TesseractOCR:
    def recognize(self, image: Image.Image) -> str:
        buf = io.BytesIO()
        image.save(buf, format="PNG")
        result = subprocess.run(
            ["tesseract", "stdin", "stdout", "-l", "spa+eng"],
            input=buf.getvalue(), capture_output=True, check=True, timeout=10,
        )
        return result.stdout.decode("utf-8").strip()
```

Import `TesseractOCR` in the composition root and pass `TesseractOCR()` as Runtime's `ocr` argument. The runtime calls `recognize` on a worker thread and continues to handle deduplication, speech queuing, and IPC errors. Return an empty string when the image contains no text.

## Connect another UI over IPC

This desktop client uses the same protocol as Decky. It reads the profile key before sending a change so that a concurrent game switch returns HTTP 409.

```python
import asyncio
from visiondeck_daemon.cli import Client

async def set_zoom() -> None:
    client = Client()
    state = await client.request("GET", "/v1/state")
    await client.request("PATCH", "/v1/profile", {
        "key": state["key"],
        "patch": {"visual": {"enabled": True, "magnifier": {"enabled": True, "zoom": 2.0}}},
    })

asyncio.run(set_zoom())
```

A WebSocket client receives the initial state and subsequent changes from `/v1/events`. After disconnection, reconnect or read `/v1/state`. A client in another language needs HTTP over a Unix socket. If you change the transport, expose a local interface with equivalent access control and preserve the operation contracts.

## Use another graphics backend

Implement `apply(config: VisualFilterConfig) -> None`. Coordinates are fractions of the framebuffer, measured from the upper-left corner. A zone combines a rectangle, contrast, saturation, and inversion. The `magnifier.source` and `magnifier.destination` fields define independent rectangles. With the main switch off, return the original image.

On Windows, a ReShade add-on could receive state over a user-owned named pipe and update effect uniforms through the ReShade API. The Windows host must provide capture, process detection, and transport. It can reuse the profiles and Core tests. The vkBasalt adapter shows how to map the full model onto shader inputs.

### Shared shader uniform layout

The daemon maps a profile and its temporary view into 37 little-endian float4 vectors. vkBasalt reads them from an atomically replaced `visiondeck.bin` at most once every 50 ms. The Gamescope adapter sends the same vectors by name through the ReShade protocol. The first twelve positions retain compatibility with earlier vkBasalt snapshots. [Automatic Gamescope rendering](../specs/07-gamescope-renderer.md)

| Slot | Contents in x, y, z, w order |
|---|---|
| 0 | Main switch, contrast, saturation, inversion |
| 1 | Edge intensity, kernel (0 Sobel, 1 Laplacian), color correction (0–3), outside dimming |
| 2 | Zone count, magnifier enabled, zoom, full-screen zoom flag |
| 3–4 | Source rectangle and destination rectangle |
| 5–10 | For each zone, a rectangle followed by contrast, saturation, inversion, and a reserved value |
| 11 | Selection rectangle |
| 12 | Enabled regional filter count |
| 13–36 | Up to eight filters, each with a rectangle and two parameter vectors |

`scripts/build-native.sh` pins vkBasalt to a commit. The extension consists of `live.patch` and `live_uniform.hpp`. The bundled libraries were built with GCC 10 on Debian Bullseye, Vulkan and SPIR-V headers from Bookworm, and a statically linked libstdc++. The capture library links GStreamer 1.x and requests BGRx, BGRA, RGBx, or RGBA buffers. The Python process receives only the pixels in the region of interest.

To rebuild on a multilib x86_64 Linux SDK, install g++, Meson, Ninja, pkg-config, glslangValidator, Vulkan and SPIR-V headers, X11 development files for both architectures, and GStreamer app and video development files. Run from the repository root.

```bash
./scripts/build-native.sh "$PWD/build/native"
file build/native/{x86_64,i686}/libvisiondeck_vkbasalt.so
```

Make the SDK headers available to the cross-compiler. Set `PKG_CONFIG_LIBDIR_I686` if you need to point to the 32-bit X11 pkg-config files. The build writes to a separate directory from the shipped binaries. When replacing those binaries, regenerate `scripts/native.sha256` and verify that changing filters still works during play.

## Verify an adapter

Test the contract in isolation, then inject the adapter into `Runtime`. `tests/test_runtime.py` uses test doubles for capture, OCR, and speech and exercises real HTTP and WebSocket endpoints. For capture, test screen corners, one-pixel regions, resolution changes, and stream cleanup when continuous mode is disabled. For speech, verify that a manual read cancels synthesis and playback already in progress.
