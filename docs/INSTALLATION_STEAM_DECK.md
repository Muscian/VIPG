# Install VisionDeck on Steam Deck

VisionDeck is an open-source alpha. The first installation needs internet access to download Python dependencies, OCR models, and voices.

Already installed and tested the voice? [Use VisionDeck in a game](#use-visiondeck-in-a-game).

## Install VisionDeck

### Desktop Mode

1. In Steam, select **Power → Switch to Desktop**.
2. Download the **Install-VisionDeck** launcher from your chosen release into **Downloads**. Open it from Dolphin and select **Install**. If Plasma asks whether to run the launcher, confirm that it came from VisionDeck and select **Execute**. [Latest Snapshot](https://github.com/Muscian/VIPG/releases/tag/snapshot) · [GitHub Releases](https://github.com/Muscian/VIPG/releases)
3. Select **Test voice** and listen for the test sentence. Return to Gaming Mode, start a game, and hold **L4 + L5 + R4 + R5** together to open VisionDeck. [Gaming Mode controls](#use-visiondeck-in-a-game)

### Update in Desktop Mode

Reopen the launcher and choose **Update**. It checks the latest build in its channel and updates the standalone panel, service, and filters while keeping your game profiles. It also saves the matching optional Decky ZIP in **Downloads → VisionDeck**. Use **Open ZIP folder** to find it. Use the Stable launcher for promoted builds or the Snapshot launcher for changes merged to `main`. If you still have a launcher pinned to an early alpha release, download the current launcher. Relaunch games that use the optional Vulkan layer to load updated shaders.

### Optional Decky integration

1. If you used the Stable or Snapshot desktop installer, find **VisionDeck-Decky.zip** under **Downloads → VisionDeck**. You can also download the ZIP from the release directly. Keep the file zipped. [GitHub Releases](https://github.com/Muscian/VIPG/releases)
2. In Gaming Mode, open **… → Decky → Settings**. Enable **Developer mode** in **General**. In **Developer → Third-Party Plugins**, select **Browse** under **Install Plugin from ZIP File** and choose the downloaded ZIP.
3. Open **… → Decky → VisionDeck**. Select **Set up VisionDeck** if prompted. Once setup finishes, select **Test voice**.

The store listing requires Decky's approval.

Both methods keep your profiles when you update. Install the current ZIP once to keep the Decky integration compatible with desktop runtime updates. To update the Decky integration itself, install the saved ZIP in Decky. If setup fails, check your connection and available disk space, then try again.

## Use VisionDeck in a game

### Open the VisionDeck panel

1. Start a game in Gaming Mode and hold **L4 + L5 + R4 + R5** together for a quarter second. The installed VisionDeck service follows the game in focus. Opening the panel and reading the screen require only the installation and the built-in Steam Deck controller.
2. The full-screen panel uses large white text on black. Move the white focus outline with the **D-pad** or **left stick**. Press **A** to select and **B** to return to the previous page or the game. Hold all four grips again to close the panel from any page.
3. VisionDeck speaks the page and focused option as you navigate. Press **X** to repeat the focus and control instructions. The panel uses an English voice at your profile's speech rate. Game text uses the language selected in your profile.

Gamescope routes input to VisionDeck while the panel is open. VisionDeck also grabs available Linux gamepad devices, including Steam Input's virtual pad, and releases them on close. The Steam and Quick Access buttons dismiss VisionDeck. Games that read raw HID directly can still receive controller reports. Steam Input can send grip bindings while you hold the shortcut to open the panel.

### Magnify the whole game frame

Use an Xwayland game that accepts a normal mouse pointer and has an [available visual renderer](#enable-visual-filters). In the game's Steam Input layout, set **Trackpads → Right Trackpad Behavior → As Mouse**. This setting lets VisionDeck divert the trackpad's mouse events while zoomed.

1. Open the VisionDeck panel, check **Enable visual filters**, and press **B** to return to the game.
2. Tap **R4**. On release, the center of the game frame fills the viewport at **1.5×**. Each tap increases zoom by **0.5×** up to **6×**. Tap **R5** to decrease by **0.5×**.
3. While zoomed, slide a finger on the right trackpad to move the view. Lift and touch down again to start another swipe. Zoom changes keep the current center within the available frame. At **1×**, VisionDeck restores the full frame with your profile filters and returns the trackpad to its Steam Input mouse behavior. The next zoom starts in the center.

During full-screen zoom, VisionDeck holds the Xwayland pointer, which also affects external mice and any other control mapped to mouse events. Use a normal gamepad binding for those controls if you need them while zoomed. Leaving the game for the Steam menu, switching games, or exiting the game releases the pointer and clears the temporary zoom.

Games that hold an exclusive pointer grab may require releasing the mouse from a game menu or changing the game's mouse capture setting. Native Wayland and games using raw relative mouse input can require a different integration.

### Read the screen

1. Start a game and pause on a menu or dialogue with visible text.
2. Open the VisionDeck panel and choose **Read full screen** or **Read selected region**. VisionDeck closes the panel before taking a capture. To read subtitles continuously, check **Read subtitles automatically**. The default region covers the lower portion of the screen and the default sample interval is 750 ms.
3. To adjust the region, voice language, or speech rate, use the CLI below or open **… → Decky → VisionDeck**. In Decky, use **Screen regions → Subtitles (OCR)** to adjust the rectangle. Decky and the CLI can trigger screen reading without a game launch option.

To read with the panel closed, bind **Keyboard → F8** to a spare button in the game's controller layout. If you use the standalone panel, keep its four grips free of game bindings.

### Enable visual filters

Start the game normally in Gaming Mode. Open **Regional filters → Add filter** in the VisionDeck panel. Adding your first filter enables visual filters. Use **Enable visual filters** to temporarily turn them off.

VisionDeck automatically uses Gamescope's ReShade support for a focused Xwayland game without a loaded VisionDeck Vulkan layer, including native OpenGL games. This path requires the Gamescope ReShade protocol. For Wagotabi's native Linux build, remove VisionDeck's launch wrapper from the game's launch options and launch it normally.

For a Vulkan game, you can choose the optional vkBasalt layer by closing the game and entering the following in **Game → ⚙ → Properties → General → Launch Options**.

```text
"/home/deck/.local/share/visiondeck/launch" %command%
```

Keep any existing launch arguments and use `%command%` once. Existing launch options with `--panel` also work. The launcher selects the VisionDeck configuration and disables the system vkBasalt layer for that process. Proton can use DXVK for Direct3D 9–11 or VKD3D-Proton for Direct3D 12.

**Anti-cheat.** Check whether the game allows post-processing layers before enabling them. Remove the launch option to play with the layer off.

### Adjust your game profile

1. Open **Regional filters** and choose an existing entry or **Add filter**. You can use the same filter in several regions. VisionDeck applies overlapping entries in list order.
2. Open **Filter parameters**. Press **A** to open a value, use up and down to change it, then press **A** to confirm or **B** to cancel. **Gamma and contrast** protects the luminance interval between **Preserve from** and **Preserve through**. **Bright background contrast** is an experimental filter for bright panels and dark text.
3. For the whole screen, check **Full-screen region** and choose **Save filter**. For a custom region, choose **Select rectangle in game**. Move the top-left corner with the left stick and the bottom-right corner with the right stick. **A** or **R4** saves the filter, and **B** or **R5** returns to its settings. VisionDeck keeps its gamepad grab during selection.
4. In **Saved profiles and carousel**, choose **Save current visual profile** to keep a copy. Select a saved entry to **Load as game default** or check **Include in this game's carousel**. Tap **L4** or **L5** with the panel closed to switch profiles. The next time the game gains focus, it starts with its default. Use Decky or the CLI to give a new saved profile a custom name.

In Decky, **Screen regions** still lets you adjust the reader rectangle and the first legacy dynamic zone. The subtitle magnifier has independent source and destination rectangles that you can also adjust from the CLI.

![A subtitle region at the bottom of the screen and a bordered magnified copy above it](regions.svg)

## Use the CLI

```bash
VD="$HOME/.local/share/visiondeck/venv/bin/visiondeck"
"$VD" state
"$VD" context global
"$VD" patch '{"reader":{"language":"en","interval_ms":900}}'
"$VD" context auto
"$VD" read --full
"$VD" speak 'Voice test'
"$VD" cancel
"$VD" save-profile 'Dark menus'
"$VD" patch '{"visual":{"magnifier":{"source":{"x":0.1,"y":0.72,"width":0.8,"height":0.2},"zoom":2.25}}}'
```

To configure a game outside a session, select it with `"$VD" context steam-123` or `"$VD" context exe-retroarch`. Make your changes, then return to automatic selection with `"$VD" context auto`. Use `load-profile`, `include-profile`, or `exclude-profile` with a saved profile ID from `state`.

## EmuDeck and RetroArch

For a standalone Vulkan emulator, add the launch option to the Steam shortcut created by Steam ROM Manager. To use the RetroArch preset, select the **vulkan** video driver, save, and restart RetroArch. Generate the extra configuration.

```bash
~/.local/share/visiondeck/emudeck
retroarch --appendconfig "$HOME/.config/visiondeck/retroarch.cfg"
```

For RetroArch installed via Flatpak:

```bash
flatpak run --filesystem="$HOME/.config/visiondeck:ro" \
  --filesystem="$HOME/.local/share/visiondeck/shaders:ro" \
  org.libretro.RetroArch --appendconfig "$HOME/.config/visiondeck/retroarch.cfg"
```

Add `--appendconfig "/home/deck/.config/visiondeck/retroarch.cfg"` to your existing RetroArch launcher arguments and keep your core and ROM paths. The Flatpak needs access to both directories and the host loopback interface. You can also load `visiondeck.slangp` from **Quick Menu → Shaders → Load Preset**. Under **Settings → Input → Hotkeys**, bind **AI Service** to send a screenshot to VisionDeck for narration. If RetroArch's own narrator is enabled, turn it off to avoid duplicate speech. Adjust the Slang preset's contrast and edges in RetroArch. Use the Decky panel for vkBasalt sessions.

## Troubleshooting

| Symptom | What to check |
|---|---|
| The panel reports a connection error | Run `systemctl --user restart visiondeck-daemon.service` and check `journalctl --user -u visiondeck-daemon.service -n 60`. |
| The four grips do nothing | Start a game from Steam in Gaming Mode, then hold all four built-in grips together for a quarter second. Check `systemctl --user status visiondeck-panel.service` and `journalctl --user -u visiondeck-panel.service -n 60`. Try turning off the Steam performance overlay. |
| The right trackpad still moves the game camera while zoomed | Confirm **Right Trackpad Behavior → As Mouse** in the selected layout. Games that use native Wayland, raw relative mouse events, or their own exclusive pointer grab may require a different input path. Return to 1× or turn off visual filters if the game needs those controls. |
| Capture shows a black screen | Check `visiondeck health` after a read. In Gaming Mode it should report `pipewire`. Use `pw-dump` to find the Gamescope Video/Source node. X11 capture may show only Xwayland windows. |
| The session needs a specific PipeWire node | Add `VISIONDECK_PIPEWIRE_NODE=42` to `~/.config/visiondeck/session.env`, using the actual node ID. Restart the service and check the ID again after changing sessions. |
| Wayland Desktop Mode returns no image | grim requires a compositor that exposes screencopy. X11 sessions use XCB. From the intended session, run `systemctl --user import-environment DISPLAY WAYLAND_DISPLAY XAUTHORITY` and restart the service. |
| F8 does nothing | Check the game's controller layout and the `input` field in the health output. On Xwayland, VisionDeck listens on the available Steam and game displays. If Wayland reserves the key, use the panel button. |
| The profile shows `global` | Check `xprop -root GAMESCOPE_FOCUSED_APP_GFX` on the main Gaming Mode display. You can also select the AppID explicitly from the CLI. |
| Filters are missing | Check **Enable visual filters** and confirm the filter was saved and enabled. Run `visiondeck health` while the game is focused. `visual_backend` reports `gamescope`, `vkbasalt`, or `unavailable`. `visual_error` can identify a missing Gamescope interface or a competing ReShade effect. |
| OCR is slow or confuses text with the background | Tighten the region around the text and increase the interval. The first read loads the models. Stylized letters, outlines, and animated text can affect accuracy. |
| The voice is silent | Run `visiondeck speak 'Voice test'`, check `tts_error` in the health output, and verify your audio output device. A missing voice falls back to `espeak-ng`. Playback uses `pw-play` or `aplay`. |
| Port 17865 is in use | Identify the process with `ss -ltnp`. Free the port or close the second instance before restarting the service. |
| A download failed | Reopen the installer once connected. Setup reuses models whose SHA-256 checksums already match. |

## Verification

Linux validation covered profiles, deduplication, IPC, events, and manual read priority. It also built the UI, recognized text with RapidOCR, and synthesized WAV audio in both languages. The capture test cropped an 80 × 60 region from a 160 × 120 PipeWire source. With Mesa lavapipe, Xvfb, and a 64-bit Vulkan process, the three shaders loaded and changed pixels during play. The i686 library was cross-compiled. Installation was tested in isolated directories with a substitute service manager, and the unit was checked with systemd-analyze. Reinstalling and uninstalling preserved an AppID profile and pre-existing vkBasalt settings. An end-to-end RetroArch test recognized a Spanish prompt meaning “Continue the mission” and produced a 22,050 Hz WAV. Both Slang preset stages were compiled and validated as SPIR-V.

The Gaming Mode panel has Linux tests for Deck report decoding, four-grip hold priority, D-pad and stick navigation, A/B selection, narration, releasing gamepad grabs on close, centered zoom, and trackpad limits. The panel follows two simulated games with empty launch options and reconnects when the graphical session changes. Xvfb verifies the opaque full-screen panel, white focus outline, X11 focus properties, and game pointer recovery. A Vulkan sample running on Mesa lavapipe verified the full-viewport shader at 1×, centered at 6×, panned to an edge, and restored to 1×.

For hardware acceptance, install or update from a build with the full-screen panel and open it in two games with empty Launch Options. Navigate with the built-in D-pad, left stick, A, and B. Check audible focus announcements, gamepad isolation, and input recovery after closing the panel or opening Quick Access. Check the displayed profile and read game text aloud. Test switching modes and suspending and resuming. For the optional Vulkan layer, test zoom, edge limits and right-trackpad recovery at 1× in an Xwayland game. Record SteamOS version, game architecture, rendering path, and capture backend.

Test Wagotabi's native OpenGL build with empty Launch Options on Steam Deck. Verify the automatic Gamescope backend, regional filters, rectangle selection, zoom, and that the effect clears on leaving the game.

## Uninstall

```bash
./scripts/uninstall-steamos.sh
```

Your profiles remain in `~/.config/visiondeck/profiles/`. Remove the Steam launch option and the additional RetroArch argument from any shortcuts you configured. If Decky manages the plugin directory, remove VisionDeck from Decky settings.

## Install from source

In Steam, select **Power → Switch to Desktop**. Open the repository folder in Dolphin, right-click, and choose **Open Terminal Here**.

```bash
./scripts/setup-steamos.sh
systemctl --user status visiondeck-daemon.service visiondeck-panel.service --no-pager
~/.local/share/visiondeck/venv/bin/visiondeck health
```

The script installs the standalone panel, verifies native libraries, sets up Python 3.12 and a virtual environment, installs RapidOCR, and downloads the Latin-script recognizer and the English and Spanish voices. Model downloads are checked against SHA-256 hashes, and the installer retrieves the voice model cards. You can rerun the installer to update while keeping your profiles. For the optional Decky integration from source, run `./scripts/install-steamos.sh` to package the Decky frontend.

| Path under your home directory | Contents |
|---|---|
| `.local/share/visiondeck/` | Environment with the standalone panel, models, shaders, and launcher |
| `.config/visiondeck/profiles/` | Global and per-game overrides |
| `.config/vkBasalt/visiondeck.conf` | VisionDeck shader configuration |
| `.local/share/vulkan/implicit_layer.d/visiondeck-*.json` | 32-bit and 64-bit manifests |
| `.config/systemd/user/visiondeck-{daemon,panel}.service` | User services |
| `homebrew/plugins/VisionDeck/` | Quick Access Menu plugin |

If the installer says Decky manages the plugin directory, turn on **Developer mode** and use **Install plugin from ZIP** with `~/.local/share/visiondeck/VisionDeck.zip`. Return to Gaming Mode or reload the plugin from Decky settings.
