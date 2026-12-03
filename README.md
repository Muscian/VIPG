# VisionDeck

VisionDeck is an open-source alpha for playing games with low vision on Steam Deck. I'm a developer and a player with a visual impairment. I started VisionDeck because I wanted a simple way to get back to my favorite games. I want to share what helps me with anyone who might need it too.

VisionDeck can magnify part of the screen, boost contrast, enhance edges, and read on-screen text aloud. You can apply filters to separate regions and switch between saved profiles during play. After you download the models, text recognition and speech run on the Deck.

— Lucas Musciano

## Install on Steam Deck

- **Desktop Mode.** Download the **Install VisionDeck** launcher and open it from Downloads. Choose **Install**, or **Update** if VisionDeck is already installed. The installer includes the Gaming Mode panel. Snapshot follows `main`. Stable releases are promoted manually. [Latest Snapshot](https://github.com/Muscian/VIPG/releases/tag/snapshot) · [GitHub Releases](https://github.com/Muscian/VIPG/releases)
- **Gaming Mode.** Start a game and hold **L4 + L5 + R4 + R5** to open the panel. VisionDeck uses the game's loaded Vulkan layer or automatically applies filters through compatible Gamescope sessions, including for OpenGL games. [Gaming Mode controls and filters](docs/INSTALLATION_STEAM_DECK.md#use-visiondeck-in-a-game)
- **Optional Decky integration.** Install the **VisionDeck-Decky** ZIP through Decky's developer settings to access VisionDeck from the Quick Access Menu. [Decky installation steps](docs/INSTALLATION_STEAM_DECK.md#optional-decky-integration)

The [installation guide](docs/INSTALLATION_STEAM_DECK.md) covers controller navigation, enabling filters for a game, and troubleshooting. If you try the alpha, tell us which game you used and where you got stuck. [Issue tracker](https://github.com/Muscian/VIPG/issues)

## Architecture

```text
 VisionDeck Gamescope panel ─┐
 Decky QAM ── Python bridge ─┤
 CLI / other interfaces ──────┴── HTTP + WebSocket / Unix socket
 RetroArch AI Service ─────────── HTTP / 127.0.0.1:17865
                                      │
                               apps/daemon
                         active profile and reader
                            /               \
           packages/core                   packages/ports
           profiles, ROI, events           typed contracts
                                                  │
                         ┌─────────────┬──────────┼───────────┐
                      vkBasalt      PipeWire   RapidOCR     Piper
                      RetroArch     grim/X11   ONNX CPU     espeak-ng
                         + Gamescope, Steam Input and X11 context
```

The panel adjusts filters during play. vkBasalt and Gamescope use the same shader functions and profile parameters. The reader compares pixels in the selected region before comparing recognized text. Each game stores overrides to the global profile and its own carousel membership.

| Component | Reference |
|---|---|
| Architecture, contracts, and acceptance | [Architecture](specs/01-architecture.md) · [IPC](specs/02-ipc-protocol.md) · [Accessibility](specs/03-accessibility-features.md) · [SteamOS](specs/04-steamos-constraints.md) |
| Models and profiles | [Profile schema](specs/profile.schema.json) · [Override schema](specs/profile-override.schema.json) |
| Regional filters and per-game carousel | [Design and acceptance](specs/06-regional-profiles.md) |
| Automatic Gamescope rendering | [Design and acceptance](specs/07-gamescope-renderer.md) |
| Adapters and builds | [Extension guide](docs/EXTENDING_FRAMEWORKS.md) |
| Completed tests and pending hardware checks | [Verification](docs/INSTALLATION_STEAM_DECK.md#verification) |

## Development

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[test]'
.venv/bin/pytest -q
(cd adapters/ui-decky && npm ci && npm run build)
```

## Build a release

The distribution guide covers the installer and Decky package. The distribution specification describes the installation flows and acceptance tests. [Distribution guide](docs/DISTRIBUTION.md) · [Distribution specification](specs/05-distribution.md)

## Roadmap

- **This alpha** includes manual and automatic subtitle reading, per-game profiles, three shaders adjustable during play, the Gaming Mode panel, a CLI, optional Decky integration, and RetroArch integration.
- **Next** is testing native Vulkan, DXVK, VKD3D, and EmuDeck on LCD and OLED Steam Decks and publishing latency and battery measurements.
- **Future work** includes consent-based Wayland portal capture, a Windows/ReShade adapter, and alternative OCR engines.

VisionDeck's own code uses the MIT license. Bundled native libraries, Decky code, and models retain their original licenses. [License](LICENSE) · [Third-party notices](docs/THIRD_PARTY.md)

Agents can deploy a commit, inspect a live Gamescope session and verify a visual change on a physical Steam Deck. [Hardware testing guide](docs/DECK_TESTING.md)

To connect a Codex Cloud environment to your physical Deck, follow the [tailnet and Cloud environment setup](docs/CODEX_CLOUD_DECK.md).
